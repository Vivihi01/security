# SPDX-License-Identifier: GPL-3.0-or-later
"""GRUB theme, SDDM theme and install-time layout checks (no host changes)."""
import re
from pathlib import Path

from conftest import ASSETS, BRANDING, DEBIAN, PKG

GRUB_THEME = ASSETS / "grub" / "riftos"
GRUB_CFG = BRANDING / "grub" / "50-riftos-theme.cfg"
SDDM_SRC = BRANDING / "sddm" / "riftos"
SDDM_ASSETS = ASSETS / "sddm" / "riftos"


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
    # every static picture referenced exists
    for name in re.findall(r'(?:file|desktop-image)\s*[:=]\s*"([^"*]+)"', text):
        assert (GRUB_THEME / name).is_file(), name
    # wildcard styles have their mandatory center piece
    for prefix in ("select_", "timer_", "timer_fill_"):
        assert (GRUB_THEME / (prefix + "c.png")).is_file()
    # no visible Raye branding in the theme file (comments may attribute)
    body = "\n".join(line for line in text.splitlines()
                     if not line.lstrip().startswith("#"))
    assert "raye" not in body.lower()
    # no compiled fonts are shipped: Secure Boot falls back to GRUB's Unifont
    assert not list(GRUB_THEME.rglob("*.pf2"))


def test_grub_theme_names_icons_for_its_classes():
    icons = sorted(p.name for p in (GRUB_THEME / "icons").iterdir() if p.is_file())
    assert icons == ["os.png", "riftos.png"]
    # GRUB 10_linux derives --class from the first word of GRUB_DISTRIBUTOR,
    # lowercased; 50-riftos-theme.cfg sets it to RiftOS -> class riftos.
    cfg = GRUB_CFG.read_text()
    distributor = re.search(r'^GRUB_DISTRIBUTOR="?([^"\n]+)"?$', cfg, re.M).group(1)
    assert distributor == "RiftOS"
    assert distributor.split()[0].lower() + ".png" in icons


def test_grub_dropin_selects_riftos_theme_without_touching_raye():
    cfg = GRUB_CFG.read_text()
    lines = [line.strip() for line in cfg.splitlines()
             if line.strip() and not line.strip().startswith("#")]
    assert "GRUB_THEME=/boot/grub/themes/riftos/theme.txt" in lines
    assert "GRUB_GFXMODE=auto" in lines
    assert 'GRUB_DISTRIBUTOR="RiftOS"' in lines
    assert not any("raye" in line.lower() for line in lines)
    assert not any(re.match(r"GRUB_CMDLINE|GRUB_DEFAULT|GRUB_TIMEOUT", line) for line in lines)
    # loaded lexicographically after Raye's drop-in
    assert "50-raye-theme.cfg" < GRUB_CFG.name
    assert GRUB_CFG.name.endswith(".cfg")
    # theme path lives in /boot where GRUB can read it with encrypted root
    assert "/boot/grub/themes/riftos/theme.txt" in cfg
    assert "themes/raye" not in "\n".join(lines)


def test_sddm_theme_files_and_metadata():
    required = {
        SDDM_SRC / "Main.qml",
        SDDM_SRC / "metadata.desktop",
        SDDM_SRC / "theme.conf",
        SDDM_ASSETS / "preview.png",
        SDDM_ASSETS / "logo.png",
        ASSETS / "logo" / "riftos-lockup.png",
    }
    for path in required:
        assert path.is_file(), path
    meta = (SDDM_SRC / "metadata.desktop").read_text()
    for line in ("[SddmGreeterTheme]", "Theme-Id=riftos", "Theme-API=2.0",
                 "QtVersion=6", "MainScript=Main.qml", "ConfigFile=theme.conf",
                 "Screenshot=preview.png", "Type=sddm-theme",
                 "Author=RiftOS / Raye Linux Security contributors"):
        assert line in meta, line
    assert "Name=RiftOS" in meta
    conf = (SDDM_SRC / "theme.conf").read_text()
    assert "[General]" in conf
    assert re.search(r"^background=\s*$", conf, re.M)
    assert re.search(r"^needsFullUserModel=true$", conf, re.M)
    assert "Theme=raye" not in conf


def test_sddm_qml_uses_only_qtquick_and_real_login_api():
    qml = (SDDM_SRC / "Main.qml").read_text()
    imports = re.findall(r"^import\s+([^\s]+)", qml, re.M)
    assert imports == ["QtQuick"], imports
    for forbidden in ("QtQuick.Controls", "QtQuick.Layouts", "Qt.labs",
                      "console.log", "XMLHttpRequest"):
        assert forbidden not in qml, forbidden
    for needed in (
        "TextInput", "echoMode: TextInput.Password",
        "sddm.login(", "userModel.lastUser", "sessionModel.lastIndex",
        "function onLoginFailed()", "function onLoginSucceeded()",
        "sddm.reboot()", "sddm.powerOff()",
        'source: "riftos-lockup.png"',
        "file:///usr/share/wallpapers/RiftOS/contents/images/1920x1080.png",
        "RiftOS \\u00b7 Cybersecurity Edition",
        "Sign in", "Restart", "Shut down",
    ):
        assert needed in qml, needed
    # quoted local image files exist in the runtime theme directory
    assert re.search(r'source:\s*"riftos-lockup\.png"', qml)
    assert (ASSETS / "logo" / "riftos-lockup.png").is_file()
    assert (ASSETS / "wallpapers" / "RiftOS" / "contents" / "images" /
            "1920x1080.png").is_file()


def test_sddm_qml_is_structurally_balanced():
    qml = (SDDM_SRC / "Main.qml").read_text()
    # strip comments and string literals in one pass, so file:/// URLs and
    # apostrophes in comments do not confuse the bracket check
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
    cleaned = "".join(cleaned)
    stack = []
    pairs = {")": "(", "]": "[", "}": "{"}
    for ch in cleaned:
        if ch in "([{":
            stack.append(ch)
        elif ch in ")]}":
            assert stack and stack[-1] == pairs[ch], f"unbalanced {ch}"
            stack.pop()
    assert stack == []
    # root must be a single item with a property named like a Rectangle
    assert re.search(r"^\s*Rectangle\s*\{", qml, re.M)


def test_sddm_config_selects_riftos_after_raye():
    conf = (BRANDING / "sddm" / "zz-riftos-branding.conf").read_text()
    lines = [line.strip() for line in conf.splitlines()
             if line.strip() and not line.strip().startswith("#")]
    assert "[Theme]" in lines
    assert "Current=riftos" in lines
    # loaded after sddm-raye.conf (lexicographic order in /etc/sddm.conf.d)
    assert "sddm-raye.conf" < "zz-riftos-branding.conf"
    assert "Current=raye" not in conf


def test_desktop_assets_and_wallpaper_land_in_standard_paths():
    install = (DEBIAN / "install").read_text()
    assert "assets/icons/* usr/share/icons/hicolor" in install
    assert "assets/pixmaps/riftos-logo.png usr/share/pixmaps" in install
    assert "assets/wallpapers/RiftOS usr/share/wallpapers" in install
    assert "branding/grub/50-riftos-theme.cfg etc/default/grub.d" in install
    assert "branding/sddm/zz-riftos-branding.conf etc/sddm.conf.d" in install
    assert (ASSETS / "pixmaps" / "riftos-logo.png").is_file()
    for size in (16, 22, 24, 32, 48, 64, 96, 128, 256, 512):
        assert (ASSETS / "icons" / f"{size}x{size}" / "apps" / "riftos-logo.png").is_file()
    # icon theme index not shipped: hicolor lookup works by directory name
    assert not list(ASSETS.rglob("icon-theme.cache"))
