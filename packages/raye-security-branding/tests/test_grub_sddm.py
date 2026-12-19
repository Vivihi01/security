# SPDX-License-Identifier: GPL-3.0-or-later
"""GRUB theme, SDDM theme and install-time layout checks (no host changes)."""
import re

from conftest import ASSETS, BRANDING, DEBIAN, PKG
OLD_BRAND = "Rif" + "tOS"
OLD_SLUG = "rif" + "tos"
OLD_OS_NAME = "Raye " + "Linux Security"

GRUB_THEME = ASSETS / "grub" / "raye-shade"
GRUB_CFG = BRANDING / "grub" / "70-raye-shade-theme.cfg"
SDDM_SRC = BRANDING / "sddm" / "raye-shade"
SDDM_ASSETS = ASSETS / "sddm" / "raye-shade"


def test_grub_theme_references_existing_assets():
    text = (BRANDING / "grub" / "theme.txt").read_text()
    for directive in (
        'desktop-image: "background.png"',
        'desktop-image-scale-method: "stretch"',
        'terminal-font: "GNU Unifont Regular 16"',
        'item_font = "Inter Regular 20"',
        'selected_item_font = "Inter SemiBold Regular 20"',
        'selected_item_pixmap_style = "select_*.png"',
        'bar_style = "timer_*.png"',
        'highlight_style = "timer_fill_*.png"',
        'icon_width = 32',
        'icon_height = 32',
        'file = "logo.png"',
        'file = "hint.png"',
    ):
        assert directive in text, directive
    for name in re.findall(r'(?:file|desktop-image)\s*[:=]\s*"([^"*]+)"', text):
        assert (GRUB_THEME / name).is_file(), name
    for prefix in ("select_", "timer_", "timer_fill_"):
        assert (GRUB_THEME / (prefix + "c.png")).is_file()
    body = "\n".join(line for line in text.splitlines()
                     if not line.lstrip().startswith("#"))
    assert OLD_SLUG not in body.lower()
    assert "Raye Shade" not in body  # branding lives in the pictures
    assert not list(GRUB_THEME.rglob("*.pf2"))


def test_grub_theme_names_icons_for_actual_raye_classes():
    """Raye 3.0 sets GRUB_DISTRIBUTOR="Raye Linux" in 50-raye.cfg.

    GRUB 10_linux derives --class from the first word lowercased, which is
    "raye", so the theme needs icons/raye.png for Raye entries and
    icons/os.png for other systems.
    """
    icons = sorted(p.name for p in (GRUB_THEME / "icons").iterdir() if p.is_file())
    assert icons == ["os.png", "raye.png"]
    assert not (GRUB_THEME / "icons" / (OLD_SLUG + ".png")).exists()


def test_grub_dropin_only_selects_theme_and_sorts_after_raye_config():
    cfg = GRUB_CFG.read_text()
    lines = [line.strip() for line in cfg.splitlines()
             if line.strip() and not line.strip().startswith("#")]
    assert lines == [
        "GRUB_THEME=/boot/grub/themes/raye-shade/theme.txt",
        "GRUB_GFXMODE=auto",
    ]
    # Official Raye 3.0 files in /etc/default/grub.d; ours must load last
    # and never override Raye's distributor, timeout, kernel command line
    # or graphics ladder.
    for official in ("50-raye.cfg", "50-raye-theme.cfg", "62-raye-eac.cfg",
                     "63-raye-amdfix.cfg"):
        assert official < GRUB_CFG.name, official
    assert GRUB_CFG.name.endswith(".cfg")
    for forbidden in ("GRUB_DISTRIBUTOR", "GRUB_CMDLINE", "GRUB_DEFAULT",
                      "GRUB_TIMEOUT", "GRUB_THEME=\"/boot/grub/themes/raye/"):
        assert forbidden not in "\n".join(lines), forbidden
    assert "GRUB_THEME=/boot/grub/themes/raye-shade/theme.txt" in lines
    assert re.search(r"themes/raye(?!-shade)", "\n".join(lines)) is None
    assert "Raye Linux" not in "\n".join(lines)  # never claims base identity


def test_sddm_theme_files_and_metadata_are_raye_shade():
    required = {
        SDDM_SRC / "Main.qml",
        SDDM_SRC / "metadata.desktop",
        SDDM_SRC / "theme.conf",
        SDDM_ASSETS / "preview.png",
        SDDM_ASSETS / "logo.png",
        ASSETS / "logo" / "raye-shade-lockup.png",
    }
    for path in required:
        assert path.is_file(), path
    meta = (SDDM_SRC / "metadata.desktop").read_text()
    for line in ("[SddmGreeterTheme]", "Theme-Id=raye-shade", "Theme-API=2.0",
                 "QtVersion=6", "MainScript=Main.qml", "ConfigFile=theme.conf",
                 "Screenshot=preview.png", "Type=sddm-theme",
                 "Author=Raye Shade contributors", "Name=Raye Shade"):
        assert line in meta, line
    assert OLD_BRAND not in meta and OLD_OS_NAME not in meta
    conf = (SDDM_SRC / "theme.conf").read_text()
    assert "[General]" in conf
    assert re.search(r"^background=\s*$", conf, re.M)
    assert re.search(r"^needsFullUserModel=true$", conf, re.M)
    assert "Theme=raye" not in conf


def test_sddm_qml_uses_only_qtquick_and_raye_shade_identity():
    qml = (SDDM_SRC / "Main.qml").read_text()
    imports = re.findall(r"^import\s+([^\s]+)", qml, re.M)
    assert imports == ["QtQuick"], imports
    for forbidden in ("QtQuick.Controls", "QtQuick.Layouts", "Qt.labs",
                      "console.log", "XMLHttpRequest", OLD_BRAND, OLD_SLUG,
                      OLD_OS_NAME):
        assert forbidden not in qml, forbidden
    for needed in (
        "TextInput", "echoMode: TextInput.Password",
        "sddm.login(", "userModel.lastUser", "sessionModel.lastIndex",
        "function onLoginFailed()", "function onLoginSucceeded()",
        "sddm.reboot()", "sddm.powerOff()",
        'source: "raye-shade-lockup.png"',
        "file:///usr/share/wallpapers/Raye-Shade/contents/images/1920x1080.png",
        "Raye Shade \\u00b7 Cybersecurity Edition of Raye Linux",
        "Sign in", "Restart", "Shut down",
    ):
        assert needed in qml, needed
    assert (ASSETS / "logo" / "raye-shade-lockup.png").is_file()
    assert (ASSETS / "wallpapers" / "Raye-Shade" / "contents" / "images" /
            "1920x1080.png").is_file()


def test_sddm_qml_is_structurally_balanced():
    qml = (SDDM_SRC / "Main.qml").read_text()
    cleaned = []
    i = 0
    n = len(qml)
    while i < n:
        ch = qml[i]
        if qml.startswith("//", i):
            nl = qml.find("\n", i)
            i = n if nl < 0 else nl
        elif qml.startswith("/*", i):
            end = qml.find("*/", i + 2)
            i = n if end < 0 else end + 2
        elif ch in "\"'":
            quote = ch
            i += 1
            while i < n and qml[i] != quote:
                i += 2 if qml[i] == "\\" else 1
            i += 1
        else:
            cleaned.append(ch)
            i += 1
    stack = []
    pairs = {")": "(", "]": "[", "}": "{"}
    for ch in "".join(cleaned):
        if ch in "([{":
            stack.append(ch)
        elif ch in ")]}":
            assert stack and stack[-1] == pairs[ch], f"unbalanced {ch}"
            stack.pop()
    assert stack == []
    assert re.search(r"^\s*Rectangle\s*\{", qml, re.M)


def test_sddm_config_selects_raye_shade_after_official_files():
    conf = (BRANDING / "sddm" / "zz-raye-shade-branding.conf").read_text()
    lines = [line.strip() for line in conf.splitlines()
             if line.strip() and not line.strip().startswith("#")]
    assert lines == ["[Theme]", "Current=raye-shade"]
    # SDDM reads /etc/sddm.conf.d in name order: ours must come after
    # Raye's sddm-raye.conf and sddm-theme-raye.conf, and touch nothing else.
    assert "sddm-raye.conf" < "sddm-theme-raye.conf" < "zz-raye-shade-branding.conf"
    assert "Current=raye" not in lines


def test_desktop_assets_and_wallpaper_use_unique_paths():
    install = (DEBIAN / "install").read_text()
    assert "assets/icons/* usr/share/icons/hicolor" in install
    assert "assets/pixmaps/raye-shade-logo.png usr/share/pixmaps" in install
    assert "assets/wallpapers/Raye-Shade usr/share/wallpapers" in install
    assert "branding/grub/70-raye-shade-theme.cfg etc/default/grub.d" in install
    assert "branding/sddm/zz-raye-shade-branding.conf etc/sddm.conf.d" in install
    assert "branding/identity/raye-shade-release usr/lib/raye-shade" in install
    assert (ASSETS / "pixmaps" / "raye-shade-logo.png").is_file()
    for size in (16, 22, 24, 32, 48, 64, 96, 128, 256, 512):
        assert (ASSETS / "icons" / f"{size}x{size}" / "apps" /
                "raye-shade-logo.png").is_file()
    assert not list(ASSETS.rglob("icon-theme.cache"))
    for dest in install.splitlines():
        assert "themes/raye/" not in dest and "themes/raye " not in dest
        assert "wallpapers/Raye/" not in dest
