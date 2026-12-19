# SPDX-License-Identifier: GPL-3.0-or-later
"""RiftOS Plymouth script, localizations, initramfs hook and boot scripts."""
import os
import re
import shutil
import stat
import subprocess

import pytest

from conftest import (ASSETS, BRANDING, DEBIAN, PKG, render_script,
                      runtime_theme)

PLYMOUTH = BRANDING / "plymouth"
HOOK = BRANDING / "initramfs" / "riftos-plymouth"
SCRIPTS = BRANDING / "initramfs" / "scripts"
LANGS = ("en", "fr", "es", "de", "pt", "it")
PROTOCOL_KEYS = (
    "raye:remove-usb", "raye:finishing-updates", "raye:go-back",
    "raye:go-back-failed", "raye:mode:", "raye:kernel-code:",
    "raye:kernel-installed", "raye:firmware-step:", "raye:slow-step",
    "raye:slow-step-done", "raye:clear", "raye:tpm-failed", "raye:disk-open",
    "raye:handoff", "raye:fsck:",
)


def strip_comments(script):
    return "\n".join(line for line in script.splitlines()
                     if not line.lstrip().startswith("#"))


def visible_raye(script):
    """Text shown on screen: no comments, no raye:* protocol keys."""
    body = strip_comments(script)
    body = re.sub(r"raye:[a-z:-]*", "", body)
    return re.findall(r"Raye", body, re.I)


def test_theme_descriptor_uses_script_module():
    text = (PLYMOUTH / "riftos.plymouth").read_text()
    assert "[Plymouth Theme]" in text
    assert "Name=RiftOS" in text
    assert "ModuleName=script" in text
    assert "ImageDir=/usr/share/plymouth/themes/riftos" in text
    assert "ScriptFile=/usr/share/plymouth/themes/riftos/riftos.script" in text
    assert "Raye" in text  # attribution in Description is allowed
    assert "the edition of Raye Linux" in text


def test_script_in_keeps_layout_tokens_and_protocol():
    script = (PLYMOUTH / "riftos.script.in").read_text()
    for needle in ("RING_ON = 1;", "BLOCK_SHARE = 0.36;", "BLOCK_W = 1100;",
                   "BLOCK_H = 760;", "anim_build(u)", "anim_draw(t)",
                   'Image("lockup.png")'):
        assert needle in script, needle
    for key in PROTOCOL_KEYS:
        assert key in script, key
    # palette unified with RiftOS text colours, not Raye's purple
    assert "0.659, 0.722, 0.824" in script
    assert "0.941, 0.965, 1.0" in script
    assert "0.725, 0.659, 0.839" not in script
    assert visible_raye(script) == []
    # no leftover template directive that would render literally
    assert "@" not in re.sub(r"@[a-z0-9_]+@", "", script)


def test_shipped_english_script_matches_rendered_output(tmp_path):
    result, _theme = render_script(tmp_path, "en", "")
    assert result.returncode == 0, result.stderr
    shipped = (PLYMOUTH / "riftos.script").read_text()
    assert shipped == result.stdout
    assert visible_raye(shipped) == []
    for key in PROTOCOL_KEYS:
        assert key in shipped, key
    assert "Type the disk password or the recovery key to start RiftOS." in shipped


def test_all_languages_have_same_keys_and_no_visible_raye():
    en = None
    for lang in LANGS:
        path = PLYMOUTH / f"strings-{lang}"
        entries = {}
        for raw in path.read_text().splitlines():
            if not raw or raw.startswith("#"):
                continue
            assert "=" in raw, (lang, raw)
            key, value = raw.split("=", 1)
            assert re.fullmatch(r"[a-z0-9_]+", key), (lang, key)
            entries[key] = value
        if en is None:
            en = entries
        assert set(entries) == set(en), lang
        assert entries, lang
        assert "Raye" not in path.read_text(), lang
    # every placeholder in the script has a localized value (the _a/_b
    # placeholders split a base key at its {name} part; keyboard_line is
    # built by the hook from the keyboard translation)
    keys_in_script = set(re.findall(r"@([a-z0-9_]+)@", (PLYMOUTH / "riftos.script.in").read_text()))
    needed = set()
    for key in keys_in_script:
        if key == "keyboard_line":
            needed.add("keyboard")
        elif key in en:
            needed.add(key)
        elif key.endswith(("_a", "_b")):
            base = key[:-2]
            assert "{" in en[base] and "}" in en[base], (key, en.get(base))
            needed.add(base)
        else:
            raise AssertionError(f"no localization for {key}")
    assert needed <= set(en)
    assert {"password_title", "keyboard", "updates", "firmware", "kernel_title"} <= set(en)
    for key in ("updates", "upgrade", "kernel_wait", "typed_count", "wrong_tries", "fsck"):
        assert re.search(r"\{[a-z]+\}", en[key]), key


@pytest.mark.parametrize("lang", LANGS)
def test_rendering_every_language_succeeds_without_visible_raye(tmp_path, lang):
    result, _theme = render_script(tmp_path, lang, "")
    assert result.returncode == 0, result.stderr
    assert result.stderr == ""
    script = result.stdout
    assert visible_raye(script) == []
    assert "RiftOS" in script
    assert not re.search(r"@[a-z0-9_]+@", "\n".join(
        line for line in script.splitlines() if not line.lstrip().startswith("#")))
    for key in PROTOCOL_KEYS:
        assert key in script, key
    assert "RING_ON = 1;" in script


def test_rendered_languages_differ_and_keyboard_line_is_filled(tmp_path):
    en, _ = render_script(tmp_path, "en", "")
    fr, _ = render_script(tmp_path, "fr", "French (France)")
    assert en.stdout != fr.stdout
    assert "Clavier" in fr.stdout
    assert "French (France)" in fr.stdout
    assert "Enter the password for this disk" in en.stdout
    assert "French (France)" not in en.stdout


def test_invalid_language_argument_falls_back_to_english(tmp_path):
    good, _ = render_script(tmp_path, "en", "")
    root = tmp_path / "r"
    themes = root / "usr/share/plymouth/themes"
    themes.mkdir(parents=True)
    runtime_theme(themes / "riftos")
    for bad in ("../en", "EN", "xx"):
        result = subprocess.run(
            ["sh", str(HOOK), "render", bad, ""],
            env={"PATH": "/usr/bin:/bin", "RIFTOS_PLYMOUTH_ROOT": str(root)},
            capture_output=True, text=True)
        # strings names are only letters a-z; anything else, unknown
        # languages and missing files all fall back to strings-en
        assert result.returncode == 0, (bad, result.stderr)
        assert result.stdout == good.stdout, bad


def test_render_fails_when_a_translation_key_is_missing(tmp_path):
    root = tmp_path / "r"
    theme = root / "usr/share/plymouth/themes/riftos"
    runtime_theme(theme)
    lines = [line for line in (theme / "strings-fr").read_text().splitlines()
             if not line.startswith("password_title=")]
    (theme / "strings-fr").write_text("\n".join(lines) + "\n")
    result = subprocess.run(
        ["sh", str(HOOK), "render", "fr", ""],
        env={"PATH": "/usr/bin:/bin", "RIFTOS_PLYMOUTH_ROOT": str(root)},
        capture_output=True, text=True)
    assert result.returncode != 0
    assert "no text for password_title" in result.stderr


def test_hook_prereqs_lists_plymouth():
    for script in (HOOK, SCRIPTS / "init-premount" / "riftos-plymouth-tpm",
                   SCRIPTS / "init-bottom" / "riftos-plymouth"):
        result = subprocess.run(["sh", str(script), "prereqs"],
                                capture_output=True, text=True, check=True)
        assert result.stdout.strip() == ("" if script != HOOK else "plymouth")
        syntax = subprocess.run(["sh", "-n", str(script)], capture_output=True, text=True)
        assert syntax.returncode == 0, syntax.stderr
        assert script.stat().st_mode & stat.S_IXUSR


def make_initramfs_root(tmp_path, tpm=True, locale="fr_FR.UTF-8",
                        keyboard="fr"):
    root = tmp_path / "sysroot"
    theme = runtime_theme(root / "usr/share/plymouth/themes/riftos")
    scripts = root / "usr/share/initramfs-tools/scripts"
    for rel in ("init-premount/riftos-plymouth-tpm", "init-bottom/riftos-plymouth"):
        dst = scripts / rel
        dst.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(SCRIPTS / rel, dst)
        dst.chmod(0o755)
    if locale:
        (root / "etc/default").mkdir(parents=True, exist_ok=True)
        (root / "etc/default/locale").write_text(f"LANG={locale}\n")
    if keyboard:
        (root / "etc/default").mkdir(parents=True, exist_ok=True)
        (root / "etc/default/keyboard").write_text(
            f'XKBLAYOUT="{keyboard}"\nXKBVARIANT=""\n')
        xkb = root / "usr/share/X11/xkb/rules/evdev.lst"
        xkb.parent.mkdir(parents=True, exist_ok=True)
        xkb.write_text("! layout\n  fr              French (France)\n"
                       "  us              English (US)\n"
                       "! variant\n  latin9          fr: France\n")
    if tpm:
        (root / "etc").mkdir(parents=True, exist_ok=True)
        (root / "etc/crypttab").write_text(
            "# comment\nroot_crypt UUID=1234 none luks,discard,tpm2-device=auto\n")
    return root


def run_initramfs_hook(root, destdir, extra_env=None):
    (destdir / "usr/share/plymouth/themes").mkdir(parents=True, exist_ok=True)
    # the plymouth hook copies the selected theme before our hook runs
    if (root / "usr/share/plymouth/themes/riftos/riftos.plymouth").exists() and \
            not (destdir / "usr/share/plymouth/themes/riftos/riftos.plymouth").exists():
        shutil.copytree(root / "usr/share/plymouth/themes/riftos",
                        destdir / "usr/share/plymouth/themes/riftos")
    env = {
        "PATH": "/usr/sbin:/usr/bin:/sbin:/bin",
        "RIFTOS_PLYMOUTH_ROOT": str(root),
        "DESTDIR": str(destdir),
    }
    if extra_env:
        env.update(extra_env)
    return subprocess.run(["sh", str(HOOK)], env=env, capture_output=True, text=True)


def test_initramfs_hook_full_boot_with_tpm(tmp_path):
    root = make_initramfs_root(tmp_path, tpm=True)
    # base defaults with a Raye theme entry that must be replaced
    base = root / "usr/share/plymouth/plymouthd.defaults"
    base.parent.mkdir(parents=True, exist_ok=True)
    base.write_text("[Daemon]\nTheme=raye\nShowDelay=0\n")
    dest = tmp_path / "initramfs"
    result = run_initramfs_hook(root, dest)
    assert result.returncode == 0, result.stderr
    theme = dest / "usr/share/plymouth/themes/riftos"
    rendered = (theme / "riftos.script").read_text()
    assert "RiftOS" in rendered and visible_raye(rendered) == []
    assert "French (France)" in rendered  # localized keyboard name
    assert not (theme / "riftos.script.in").exists()
    assert not list(theme.glob("strings-*"))
    assert (theme / "tpm.png").read_bytes() == (theme / "tpm-marker.png").read_bytes()
    # fontconfig for grey antialiasing
    fontconf = dest / "etc/fonts/conf.d/10-riftos-plymouth.conf"
    assert fontconf.is_file()
    assert '<const>none</const>' in fontconf.read_text()
    # boot scripts copied and executable
    bottom = dest / "scripts/init-bottom/riftos-plymouth"
    tpm_script = dest / "scripts/init-premount/riftos-plymouth-tpm"
    assert bottom.is_file() and bottom.stat().st_mode & stat.S_IXUSR
    assert tpm_script.is_file() and tpm_script.stat().st_mode & stat.S_IXUSR
    # /run copies for the shutdown screen
    run_ply = (theme / "run.plymouth").read_text()
    assert "/run/plymouth/themes/riftos" in run_ply
    assert "/usr/share/plymouth/themes/riftos" not in run_ply
    defaults = (theme / "run.defaults").read_text()
    assert "Theme=riftos" in defaults and "Theme=raye" not in defaults
    assert "ShowDelay=0" in defaults


def test_initramfs_hook_without_tpm_omits_watcher_and_marker(tmp_path):
    root = make_initramfs_root(tmp_path, tpm=False, locale=None, keyboard=None)
    dest = tmp_path / "initramfs"
    result = run_initramfs_hook(root, dest)
    assert result.returncode == 0, result.stderr
    theme = dest / "usr/share/plymouth/themes/riftos"
    assert not (theme / "tpm.png").exists()
    assert not (dest / "scripts/init-premount/riftos-plymouth-tpm").exists()
    assert (dest / "scripts/init-bottom/riftos-plymouth").is_file()
    # English default without locale/keyboard
    rendered = (theme / "riftos.script").read_text()
    assert "Enter the password for this disk" in rendered


def test_initramfs_hook_cleans_up_when_riftos_not_selected(tmp_path):
    root = make_initramfs_root(tmp_path, tpm=True)
    shutil.rmtree(root / "usr/share/plymouth/themes/riftos")
    dest = tmp_path / "initramfs"
    stale = [dest / "scripts/init-premount/riftos-plymouth-tpm",
             dest / "scripts/init-bottom/riftos-plymouth"]
    for path in stale:
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text("stale")
    themes = dest / "usr/share/plymouth/themes"
    if themes.exists():
        shutil.rmtree(themes)
    result = run_initramfs_hook(root, dest)
    assert result.returncode == 0, result.stderr
    for path in stale:
        assert not path.exists()


def test_initramfs_hook_copies_inter_fonts_when_available(tmp_path):
    root = make_initramfs_root(tmp_path, tpm=False)
    fonts = root / "usr/share/fonts/opentype/inter"
    fonts.mkdir(parents=True)
    (fonts / "Inter-Regular.otf").write_bytes(b"font-regular")
    (fonts / "Inter-SemiBold.otf").write_bytes(b"font-semibold")
    dest = tmp_path / "initramfs"
    result = run_initramfs_hook(root, dest)
    assert result.returncode == 0, result.stderr
    out = dest / "usr/share/fonts/opentype/inter"
    assert (out / "Inter-Regular.otf").read_bytes() == b"font-regular"
    assert (out / "Inter-SemiBold.otf").read_bytes() == b"font-semibold"


def test_tpm_watcher_script_contract():
    text = (SCRIPTS / "init-premount" / "riftos-plymouth-tpm").read_text()
    assert "RIFTOS_PROC" in text and "RIFTOS_TICK" in text
    assert "RIFTOS_PATIENCE" in text and "RIFTOS_TICKS" in text
    assert "clevis-decrypt*" in text and "plymouth askpass" in text
    assert "plymouth display-message --text=raye:tpm-failed" in text
    assert "/run/riftos-plymouth-tpm.pid" in text
    assert "riftos-plymouth initramfs hook" in text
    assert "raye-plymouth" not in text


def test_init_bottom_script_contract():
    text = (SCRIPTS / "init-bottom" / "riftos-plymouth").read_text()
    assert "/run/riftos-plymouth-tpm.pid" in text
    assert "plymouth display-message --text=raye:disk-open" in text
    assert "theme=/usr/share/plymouth/themes/riftos" in text
    assert "mkdir -p /run/plymouth/themes/riftos" in text
    assert "mv /run/plymouth/themes/riftos/run.plymouth /run/plymouth/themes/riftos/riftos.plymouth" in text
    assert "rm -f /run/plymouth/themes/riftos/run.defaults /run/plymouth/themes/riftos/tpm.png" in text
    assert "cp \"$theme/run.defaults\" /run/plymouth/plymouthd.defaults" in text


def test_retain_splash_dropin_keeps_handshake_and_display_manager_check():
    path = (BRANDING / "initramfs" / "plymouth-quit.service.d" /
            "riftos-retain-splash.conf")
    text = path.read_text()
    assert "[Service]" in text
    assert "ExecStart=\n" in text
    assert "display-manager.service" in text
    assert "plymouth display-message --text=raye:handoff" in text
    assert "/usr/bin/plymouth quit --retain-splash" in text
    assert "exec /usr/bin/plymouth quit'" in text
    assert "raye-plymouth" not in text


def test_initramfs_hook_mentions_only_own_theme_paths():
    text = HOOK.read_text()
    assert "riftos.script.in" in text
    assert "/usr/share/plymouth/themes/riftos" in text
    assert "raye:disk-open" not in text  # done by the init-bottom script
    assert "raye-plymouth" not in text
    assert "themes/raye" not in text
