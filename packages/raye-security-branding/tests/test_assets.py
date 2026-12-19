# SPDX-License-Identifier: GPL-3.0-or-later
"""Package contents, artwork, modes, policy and metadata checks."""
import json
import os
import re
import stat
import struct
from pathlib import Path

import pytest

pytest.importorskip("PIL")
from PIL import Image  # noqa: E402

from conftest import ASSETS, BRANDING, DEBIAN, PKG, TEST_TARGETS  # noqa: E402

EXPECTED_PNG = {
    "grub/riftos/background.png": (1920, 1080, "RGB"),
    "grub/riftos/hint.png": (240, 26, "RGBA"),
    "grub/riftos/icons/os.png": (32, 32, "RGBA"),
    "grub/riftos/icons/riftos.png": (32, 32, "RGBA"),
    "grub/riftos/logo.png": (220, 220, "RGBA"),
    "grub/riftos/select_c.png": (4, 44, "RGBA"),
    "grub/riftos/select_e.png": (22, 44, "RGBA"),
    "grub/riftos/select_w.png": (22, 44, "RGBA"),
    "grub/riftos/timer_c.png": (2, 28, "RGBA"),
    "grub/riftos/timer_fill_c.png": (2, 28, "RGBA"),
    "logo/riftos-lockup.png": (1100, 760, "RGBA"),
    "logo/riftos-mark.png": (1024, 1024, "RGBA"),
    "pixmaps/riftos-logo.png": (256, 256, "RGBA"),
    "plymouth/background.png": (480, 270, "RGB"),
    "plymouth/bullet.png": (10, 10, "RGBA"),
    "plymouth/field.png": (360, 40, "RGBA"),
    "plymouth/lockup.png": (1100, 760, "RGBA"),
    "plymouth/ring-36.png": (600, 500, "P"),
    "plymouth/ring-36-track.png": (50, 50, "RGBA"),
    "plymouth/ring-48.png": (816, 680, "P"),
    "plymouth/ring-48-track.png": (68, 68, "RGBA"),
    "plymouth/ring-64.png": (1080, 900, "P"),
    "plymouth/ring-64-track.png": (90, 90, "RGBA"),
    "plymouth/ring-96.png": (1608, 1340, "P"),
    "plymouth/ring-96-track.png": (134, 134, "RGBA"),
    "plymouth/tpm-marker.png": (1, 1, "RGBA"),
    "sddm/riftos/logo.png": (1024, 1024, "RGBA"),
    "sddm/riftos/preview.png": (480, 270, "RGB"),
    "wallpapers/RiftOS/contents/images/1920x1080.png": (1920, 1080, "RGB"),
    "wallpapers/RiftOS/contents/images/3840x2160.png": (3840, 2160, "RGB"),
}
for _size in (16, 22, 24, 32, 48, 64, 96, 128, 256, 512):
    EXPECTED_PNG[f"icons/{_size}x{_size}/apps/riftos-logo.png"] = (_size, _size, "RGBA")


@pytest.fixture(scope="module")
def png_files():
    return sorted(p.relative_to(ASSETS).as_posix() for p in ASSETS.rglob("*.png"))


def test_exact_generated_asset_set(png_files):
    assert set(png_files) == set(EXPECTED_PNG)


def test_png_sizes_modes_and_bit_depth(png_files):
    for rel in png_files:
        path = ASSETS / rel
        raw = path.read_bytes()
        assert raw[:8] == b"\x89PNG\r\n\x1a\n", rel
        width, height, depth, ctype = struct.unpack(">IIBB", raw[16:26])
        exp_w, exp_h, exp_mode = EXPECTED_PNG[rel]
        assert (width, height) == (exp_w, exp_h), rel
        assert depth == 8, rel
        mode_for_ctype = {2: "RGB", 3: "P", 6: "RGBA"}
        assert mode_for_ctype[ctype] == exp_mode, rel
        with Image.open(path) as im:
            assert im.size == (exp_w, exp_h)
            assert im.mode == exp_mode
            im.load()


def test_grub_assets_are_truecolor_8bit_with_center_pieces():
    """GRUB's PNG reader only handles 8-bit RGB/RGBA (no palette, no grey)."""
    grub = ASSETS / "grub" / "riftos"
    raws = list(grub.rglob("*.png"))
    assert len(raws) == 10
    for path in raws:
        with Image.open(path) as im:
            assert im.mode in ("RGB", "RGBA"), path.name
            assert im.info.get("interlace", 0) == 0
    names = {p.name for p in grub.iterdir() if p.is_file()}
    assert {"select_c.png", "select_e.png", "select_w.png"} <= names
    assert {"timer_c.png", "timer_fill_c.png"} <= names
    assert not list(grub.rglob("*.pf2"))
    # 32x32 menu icons; RiftOS class icon present, no Raye class icon
    for icon in ("os.png", "riftos.png"):
        with Image.open(grub / "icons" / icon) as im:
            assert im.size == (32, 32)
    assert not (grub / "icons" / "raye.png").exists()


def test_lockup_is_centred_and_has_content():
    for rel in ("logo/riftos-lockup.png", "plymouth/lockup.png"):
        with Image.open(ASSETS / rel) as im:
            rgba = im.convert("RGBA")
            bbox = rgba.getchannel("A").getbbox()
            assert bbox is not None
            x0, y0, x1, y1 = bbox
            assert abs((x0 + x1) / 2 - rgba.width / 2) <= 1.5, rel
            assert abs((y0 + y1) / 2 - rgba.height / 2) <= 1.5, rel
            assert (x1 - x0) > 400 and (y1 - y0) > 400, rel


def test_riftos_palette_is_cyan_blue():
    """The artwork keeps the RiftOS cyan/blue palette (no hue drift)."""
    with Image.open(ASSETS / "logo" / "riftos-lockup.png") as im:
        rgba = im.convert("RGBA")
        opaque = [px[:3] for px in rgba.getdata() if px[3] > 200]
    assert opaque
    avg = tuple(sum(c[i] for c in opaque) / len(opaque) for i in range(3))
    assert avg[2] > avg[0] and avg[1] > avg[0], avg  # blue/cyan over red
    with Image.open(ASSETS / "plymouth" / "ring-64.png") as im:
        frame = im.convert("RGBA")
        lit = [px[:3] for px in frame.getdata() if px[3] > 200]
    assert lit
    avg = tuple(sum(c[i] for c in lit) / len(lit) for i in range(3))
    assert avg[2] >= avg[1] > avg[0], avg
    # the blue gradient background stays dark blue
    with Image.open(ASSETS / "plymouth" / "background.png") as im:
        bg = im.convert("RGB")
    r, g, b = bg.getpixel((240, 135))
    assert b > g > r and b < 80, (r, g, b)


def test_wallpaper_metadata_and_assets_attribution():
    meta = json.loads((ASSETS / "wallpapers" / "RiftOS" / "metadata.json").read_text())
    plugin = meta["KPlugin"]
    assert plugin["Id"] == "RiftOS"
    assert plugin["License"] == "GPL-3.0-or-later"
    assert "RiftOS" in plugin["Name"]
    assert "Cybersecurity Edition" in plugin["Name"]
    assert (ASSETS / "sddm" / "riftos" / "logo.png").is_file()
    assert (ASSETS / "sddm" / "riftos" / "preview.png").is_file()


def test_readme_states_required_wording_and_palette():
    text = (PKG / "README.md").read_text()
    for phrase in ("RiftOS", "Cybersecurity Edition",
                   "The cybersecurity edition of Raye Linux",
                   "rayelinixde.png", "cyan/blue palette", "ID=raye"):
        assert phrase in text, phrase


def test_no_setuid_or_setgid_files_in_package():
    for path in PKG.rglob("*"):
        if path.is_file() and not path.is_symlink() and ".git" not in path.parts:
            mode = path.stat().st_mode
            assert not mode & stat.S_ISUID, path
            assert not mode & stat.S_ISGID, path


def test_no_secrets_in_package():
    patterns = [
        re.compile(r"-----BEGIN [A-Z ]*PRIVATE KEY-----"),
        re.compile(r"\bgh[pousr]_[A-Za-z0-9]{20,}"),
        re.compile(r"\bAKIA[0-9A-Z]{16}\b"),
        re.compile(r"\bsk-[A-Za-z0-9]{20,}"),
    ]
    for path in PKG.rglob("*"):
        if not path.is_file() or path.is_symlink() or path.suffix == ".png":
            continue
        if "tests" in path.parts:
            continue
        text = path.read_text(errors="ignore")
        for pattern in patterns:
            assert not pattern.search(text), (path, pattern.pattern)


def test_no_snap_usage_in_runtime_files():
    snap = re.compile(r"\bsnap(?:d)?(?:\s+(?:install|refresh|download))?\b", re.I)
    checked = list(BRANDING.rglob("*")) + [
        DEBIAN / name for name in (
            "control", "install", "rules", "triggers",
            "raye-security-branding.preinst", "raye-security-branding.postinst",
            "raye-security-branding.prerm", "raye-security-branding.postrm",
        )
    ]
    for path in checked:
        if not path.is_file() or path.suffix == ".png":
            continue
        text = path.read_text(errors="ignore")
        assert not snap.search(text), path


def test_install_manifest_sources_exist_and_map_to_expected_paths():
    install = (DEBIAN / "install").read_text().splitlines()
    dests = {}
    for line in install:
        line = line.strip()
        if not line:
            continue
        src, dst = line.split(None, 1)
        matches = sorted(PKG.glob(src))
        assert matches, f"no source matches {src!r}"
        for match in matches:
            if match.is_dir():
                base = f"{dst.rstrip('/')}/{match.name}"
                for child in match.rglob("*"):
                    if child.is_file():
                        rel = child.relative_to(match)
                        dests[f"{base}/{rel.as_posix()}"] = child
            else:
                dests[f"{dst.rstrip('/')}/{match.name}"] = match
    expected = {
        "usr/share/plymouth/themes/riftos/riftos.plymouth",
        "usr/share/plymouth/themes/riftos/riftos.script",
        "usr/share/plymouth/themes/riftos/riftos.script.in",
        "usr/share/plymouth/themes/riftos/lockup.png",
        "usr/share/plymouth/themes/riftos/background.png",
        "usr/share/plymouth/themes/riftos/ring-64.png",
        "usr/share/plymouth/themes/riftos/strings-en",
        "usr/share/initramfs-tools/hooks/riftos-plymouth",
        "usr/share/initramfs-tools/scripts/init-premount/riftos-plymouth-tpm",
        "usr/share/initramfs-tools/scripts/init-bottom/riftos-plymouth",
        "usr/lib/systemd/system/plymouth-quit.service.d/riftos-retain-splash.conf",
        "usr/share/grub/themes/riftos/theme.txt",
        "usr/share/grub/themes/riftos/background.png",
        "usr/share/grub/themes/riftos/icons/riftos.png",
        "etc/default/grub.d/50-riftos-theme.cfg",
        "usr/share/sddm/themes/riftos/Main.qml",
        "usr/share/sddm/themes/riftos/metadata.desktop",
        "usr/share/sddm/themes/riftos/theme.conf",
        "usr/share/sddm/themes/riftos/preview.png",
        "usr/share/sddm/themes/riftos/logo.png",
        "usr/share/sddm/themes/riftos/riftos-lockup.png",
        "etc/sddm.conf.d/zz-riftos-branding.conf",
        "usr/share/icons/hicolor/16x16/apps/riftos-logo.png",
        "usr/share/icons/hicolor/512x512/apps/riftos-logo.png",
        "usr/share/pixmaps/riftos-logo.png",
        "usr/share/wallpapers/RiftOS/contents/images/1920x1080.png",
        "usr/share/wallpapers/RiftOS/metadata.json",
        "etc/apt/apt.conf.d/99raye-security-branding",
        "usr/lib/raye-security/riftos-release.py",
    }
    assert expected <= set(dests)
    # no accidental nested 'plymouth/plymouth' or 'hicolor/icons' paths
    for dest in dests:
        assert "/plymouth/plymouth/" not in dest
        assert "/hicolor/icons/" not in dest
        assert "/themes/riftos/riftos/" not in dest


def test_debian_metadata_and_scripts():
    control = (DEBIAN / "control").read_text()
    assert "Package: raye-security-branding\n" in control
    assert "Architecture: all\n" in control
    assert "Section: admin\n" in control
    assert "Rules-Requires-Root: no\n" in control
    assert "Standards-Version: 4.7.0\n" in control
    depends = re.search(r"^Depends: (.*?)(?:\n\S|\Z)", control, re.M | re.S).group(1)
    depends = " ".join(depends.replace(",\n", ",").split())
    for dep in ("fonts-inter", "grub-common", "plymouth", "plymouth-label",
                "python3", "qml6-module-qtquick", "sddm"):
        assert re.search(rf"(^|, ){re.escape(dep)}( |,|$)", depends), (dep, depends)
    assert "raye-security-defaults" not in control
    assert "snap" not in control.lower()

    changelog = (DEBIAN / "changelog").read_text()
    assert changelog.startswith("raye-security-branding (1.0) resolute; urgency=medium\n")
    assert re.search(r"^ -- .+ <.+>  \w{3}, \d{2} \w{3} \d{4} \d{2}:\d{2}:\d{2} [+-]\d{4}$",
                     changelog, re.M)

    format_file = (DEBIAN / "source" / "format").read_text().strip()
    assert format_file == "3.0 (native)"
    rules = (DEBIAN / "rules").read_text()
    assert "override_dh_auto_test" in rules and "pytest" in rules
    assert rules.startswith("#!/usr/bin/make -f\n")

    copyright_text = (DEBIAN / "copyright").read_text()
    assert "GPL-3+" in copyright_text
    assert "Raye-Linux/theme" in copyright_text or "Raye Linux's" in copyright_text
    assert "branding/rayelinixde.png" in copyright_text

    triggers = (DEBIAN / "raye-security-branding.triggers").read_text()
    assert "interest-noawait /usr/lib/raye" in triggers

    apt_hook = (BRANDING / "apt" / "99raye-security-branding").read_text()
    assert "DPkg::Post-Invoke" in apt_hook
    assert "/usr/lib/raye-security/riftos-release.py refresh --quiet || true" in apt_hook
    assert apt_hook.count("{") == apt_hook.count("}") == 1


def test_runtime_executable_modes_in_source():
    for rel, executable in (
        ("branding/riftos-release.py", True),
        ("branding/initramfs/riftos-plymouth", True),
        ("branding/initramfs/scripts/init-premount/riftos-plymouth-tpm", True),
        ("branding/initramfs/scripts/init-bottom/riftos-plymouth", True),
        ("debian/rules", True),
    ):
        mode = (PKG / rel).stat().st_mode
        assert bool(mode & stat.S_IXUSR) == executable, rel
    for path in TEST_TARGETS:
        assert path.startswith("/usr/lib/raye/")
