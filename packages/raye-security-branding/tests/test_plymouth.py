# SPDX-License-Identifier: GPL-3.0-or-later
"""Raye Shade Plymouth script, localizations, initramfs hook and boot scripts."""
import re
import shutil
import stat
import subprocess

import pytest

from conftest import BRANDING, render_script, runtime_theme

PLYMOUTH = BRANDING / "plymouth"
HOOK = BRANDING / "initramfs" / "raye-shade-plymouth"
SCRIPTS = BRANDING / "initramfs" / "scripts"
LANGS = ("en", "fr", "es", "de", "pt", "it")
OLD_BRAND = "Rif" + "tOS"
OLD_SLUG = "rif" + "tos"
OLD_OS_NAME = "Raye " + "Linux Security"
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


def test_theme_descriptor_uses_script_module_and_raye_shade_paths():
    text = (PLYMOUTH / "raye-shade.plymouth").read_text()
    assert "[Plymouth Theme]" in text
    assert "Name=Raye Shade" in text
    assert "Description=Raye Shade, the Cybersecurity Edition of Raye Linux" in text
    assert "ModuleName=script" in text
    assert "ImageDir=/usr/share/plymouth/themes/raye-shade" in text
    assert "ScriptFile=/usr/share/plymouth/themes/raye-shade/raye-shade.script" in text
    assert OLD_BRAND not in text and OLD_SLUG not in text.lower()
    assert OLD_OS_NAME not in text


def test_script_in_keeps_layout_tokens_protocol_and_raye_theme_architecture():
    script = (PLYMOUTH / "raye-shade.script.in").read_text()
    for needle in ("RING_ON = 1;", "BLOCK_SHARE = 0.36;", "BLOCK_W = 1100;",
                   "BLOCK_H = 760;", "anim_build(u)", "anim_draw(t)",
                   'Image("lockup.png")', "raye-theme 1.0.30"):
        assert needle in script, needle
    for key in PROTOCOL_KEYS:
        assert key in script, key
    # palette kept from the supplied Raye Shade master artwork
    assert "0.659, 0.722, 0.824" in script
    assert "0.941, 0.965, 1.0" in script
    assert "0.725, 0.659, 0.839" not in script
    assert OLD_BRAND not in script and OLD_SLUG not in script.lower()
    assert OLD_OS_NAME not in script
    assert "@" not in re.sub(r"@[a-z0-9_]+@", "", script)


def test_shipped_english_script_matches_rendered_output(tmp_path):
    result, _theme = render_script(tmp_path, "en", "")
    assert result.returncode == 0, result.stderr
    shipped = (PLYMOUTH / "raye-shade.script").read_text()
    assert shipped == result.stdout
    assert OLD_BRAND not in shipped and OLD_SLUG not in shipped.lower()
    assert "Raye Shade" in shipped
    for key in PROTOCOL_KEYS:
        assert key in shipped, key
    assert "Type the disk password or the recovery key to start Raye Shade." in shipped


def test_all_languages_have_same_keys_and_no_old_branding():
    en = None
    for lang in LANGS:
        path = PLYMOUTH / f"strings-{lang}"
        raw_text = path.read_text()
        entries = {}
        for raw in raw_text.splitlines():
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
        assert OLD_BRAND not in raw_text and OLD_SLUG not in raw_text.lower(), lang
        assert OLD_OS_NAME not in raw_text, lang
        assert "Raye Shade" in raw_text, lang
    keys_in_script = set(re.findall(r"@([a-z0-9_]+)@",
                                    (PLYMOUTH / "raye-shade.script.in").read_text()))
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
    assert {"password_title", "keyboard", "updates", "firmware",
            "kernel_title"} <= set(en)
    for key in ("updates", "upgrade", "kernel_wait", "typed_count",
                "wrong_tries", "fsck"):
        assert re.search(r"\{[a-z]+\}", en[key]), key


@pytest.mark.parametrize("lang", LANGS)
def test_rendering_every_language_succeeds_with_raye_shade_wording(tmp_path, lang):
    result, _theme = render_script(tmp_path, lang, "")
    assert result.returncode == 0, result.stderr
    assert result.stderr == ""
    script = result.stdout
    assert OLD_BRAND not in script and OLD_SLUG not in script.lower()
    assert OLD_OS_NAME not in script
    assert "Raye Shade" in script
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
    runtime_theme(themes / "raye-shade")
    for bad in ("../en", "EN", "xx"):
        result = subprocess.run(
            ["sh", str(HOOK), "render", bad, ""],
            env={"PATH": "/usr/bin:/bin", "RAYE_SHADE_PLYMOUTH_ROOT": str(root)},
            capture_output=True, text=True)
        assert result.returncode == 0, (bad, result.stderr)
        assert result.stdout == good.stdout, bad


def test_render_fails_when_a_translation_key_is_missing(tmp_path):
    root = tmp_path / "r"
    theme = root / "usr/share/plymouth/themes/raye-shade"
    runtime_theme(theme)
    lines = [line for line in (theme / "strings-fr").read_text().splitlines()
             if not line.startswith("password_title=")]
    (theme / "strings-fr").write_text("\n".join(lines) + "\n")
    result = subprocess.run(
        ["sh", str(HOOK), "render", "fr", ""],
        env={"PATH": "/usr/bin:/bin", "RAYE_SHADE_PLYMOUTH_ROOT": str(root)},
        capture_output=True, text=True)
    assert result.returncode != 0
    assert "no text for password_title" in result.stderr


def test_hook_prereqs_lists_plymouth():
    for script in (HOOK, SCRIPTS / "init-premount" / "raye-shade-plymouth-tpm",
                   SCRIPTS / "init-bottom" / "raye-shade-plymouth"):
        result = subprocess.run(["sh", str(script), "prereqs"],
                                capture_output=True, text=True, check=True)
        assert result.stdout.strip() == ("" if script != HOOK else "plymouth")
        syntax = subprocess.run(["sh", "-n", str(script)], capture_output=True, text=True)
        assert syntax.returncode == 0, syntax.stderr
        assert script.stat().st_mode & stat.S_IXUSR


def make_initramfs_root(tmp_path, tpm=True, locale="fr_FR.UTF-8",
                        keyboard="fr"):
    root = tmp_path / "sysroot"
    theme = runtime_theme(root / "usr/share/plymouth/themes/raye-shade")
    scripts = root / "usr/share/initramfs-tools/scripts"
    for rel in ("init-premount/raye-shade-plymouth-tpm",
                "init-bottom/raye-shade-plymouth"):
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
    if (root / "usr/share/plymouth/themes/raye-shade/raye-shade.plymouth").exists() and \
            not (destdir / "usr/share/plymouth/themes/raye-shade/raye-shade.plymouth").exists():
        shutil.copytree(root / "usr/share/plymouth/themes/raye-shade",
                        destdir / "usr/share/plymouth/themes/raye-shade")
    env = {
        "PATH": "/usr/sbin:/usr/bin:/sbin:/bin",
        "RAYE_SHADE_PLYMOUTH_ROOT": str(root),
        "DESTDIR": str(destdir),
    }
    if extra_env:
        env.update(extra_env)
    return subprocess.run(["sh", str(HOOK)], env=env, capture_output=True, text=True)


def test_initramfs_hook_full_boot_with_tpm(tmp_path):
    root = make_initramfs_root(tmp_path, tpm=True)
    base = root / "usr/share/plymouth/plymouthd.defaults"
    base.parent.mkdir(parents=True, exist_ok=True)
    base.write_text("[Daemon]\nTheme=raye\nShowDelay=0\n")
    dest = tmp_path / "initramfs"
    result = run_initramfs_hook(root, dest)
    assert result.returncode == 0, result.stderr
    theme = dest / "usr/share/plymouth/themes/raye-shade"
    rendered = (theme / "raye-shade.script").read_text()
    assert "Raye Shade" in rendered and OLD_BRAND not in rendered
    assert "French (France)" in rendered
    assert not (theme / "raye-shade.script.in").exists()
    assert not list(theme.glob("strings-*"))
    assert (theme / "tpm.png").read_bytes() == (theme / "tpm-marker.png").read_bytes()
    fontconf = dest / "etc/fonts/conf.d/10-raye-shade-plymouth.conf"
    assert fontconf.is_file()
    assert '<const>none</const>' in fontconf.read_text()
    bottom = dest / "scripts/init-bottom/raye-shade-plymouth"
    tpm_script = dest / "scripts/init-premount/raye-shade-plymouth-tpm"
    assert bottom.is_file() and bottom.stat().st_mode & stat.S_IXUSR
    assert tpm_script.is_file() and tpm_script.stat().st_mode & stat.S_IXUSR
    run_ply = (theme / "run.plymouth").read_text()
    assert "/run/plymouth/themes/raye-shade" in run_ply
    assert "/usr/share/plymouth/themes/raye-shade" not in run_ply
    defaults = (theme / "run.defaults").read_text()
    assert "Theme=raye-shade" in defaults and "Theme=raye\n" not in defaults
    assert "ShowDelay=0" in defaults
    # no Raye base theme files touched by the add-on hook
    assert not (dest / "usr/share/plymouth/themes/raye").exists()


def test_initramfs_hook_without_tpm_omits_watcher_and_marker(tmp_path):
    root = make_initramfs_root(tmp_path, tpm=False, locale=None, keyboard=None)
    dest = tmp_path / "initramfs"
    result = run_initramfs_hook(root, dest)
    assert result.returncode == 0, result.stderr
    theme = dest / "usr/share/plymouth/themes/raye-shade"
    assert not (theme / "tpm.png").exists()
    assert not (dest / "scripts/init-premount/raye-shade-plymouth-tpm").exists()
    assert (dest / "scripts/init-bottom/raye-shade-plymouth").is_file()
    rendered = (theme / "raye-shade.script").read_text()
    assert "Enter the password for this disk" in rendered


def test_initramfs_hook_cleans_up_when_raye_shade_not_selected(tmp_path):
    root = make_initramfs_root(tmp_path, tpm=True)
    shutil.rmtree(root / "usr/share/plymouth/themes/raye-shade")
    dest = tmp_path / "initramfs"
    stale = [dest / "scripts/init-premount/raye-shade-plymouth-tpm",
             dest / "scripts/init-bottom/raye-shade-plymouth"]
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
    text = (SCRIPTS / "init-premount" / "raye-shade-plymouth-tpm").read_text()
    for var in ("RAYE_SHADE_PROC", "RAYE_SHADE_TICK", "RAYE_SHADE_PATIENCE",
                "RAYE_SHADE_TICKS"):
        assert var in text, var
    assert "clevis-decrypt*" in text and "plymouth askpass" in text
    assert "plymouth display-message --text=raye:tpm-failed" in text
    assert "/run/raye-shade-plymouth-tpm.pid" in text
    assert "raye-shade-plymouth" in text
    assert OLD_SLUG not in text.lower()


def test_init_bottom_script_contract():
    text = (SCRIPTS / "init-bottom" / "raye-shade-plymouth").read_text()
    assert "/run/raye-shade-plymouth-tpm.pid" in text
    assert "plymouth display-message --text=raye:disk-open" in text
    assert "theme=/usr/share/plymouth/themes/raye-shade" in text
    assert "mkdir -p /run/plymouth/themes/raye-shade" in text
    assert "mv /run/plymouth/themes/raye-shade/run.plymouth /run/plymouth/themes/raye-shade/raye-shade.plymouth" in text
    assert "rm -f /run/plymouth/themes/raye-shade/run.defaults /run/plymouth/themes/raye-shade/tpm.png" in text
    assert "cp \"$theme/run.defaults\" /run/plymouth/plymouthd.defaults" in text
    assert OLD_SLUG not in text.lower()


def test_retain_splash_dropin_keeps_handshake_and_display_manager_check():
    path = (BRANDING / "initramfs" / "plymouth-quit.service.d" /
            "raye-shade-retain-splash.conf")
    text = path.read_text()
    assert "[Service]" in text
    assert "ExecStart=\n" in text
    assert "display-manager.service" in text
    assert "plymouth display-message --text=raye:handoff" in text
    assert "/usr/bin/plymouth quit --retain-splash" in text
    assert "exec /usr/bin/plymouth quit'" in text
    assert OLD_SLUG not in text.lower()


def test_initramfs_hook_mentions_only_own_theme_paths():
    text = HOOK.read_text()
    assert "raye-shade.script.in" in text
    assert "/usr/share/plymouth/themes/raye-shade" in text
    assert "raye:disk-open" not in text
    assert "themes/raye/" not in text
    assert OLD_SLUG not in text.lower()
