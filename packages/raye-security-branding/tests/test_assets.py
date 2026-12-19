# SPDX-License-Identifier: GPL-3.0-or-later
"""Package contents, artwork, modes, policy and metadata checks."""
import json
import re
import stat
import struct
from pathlib import Path

import pytest

pytest.importorskip("PIL")
from PIL import Image  # noqa: E402

from conftest import ASSETS, BRANDING, DEBIAN, PKG  # noqa: E402
OLD_BRAND = "Rif" + "tOS"
OLD_SLUG = "rif" + "tos"
OLD_OS_NAME = "Raye " + "Linux Security"

EXPECTED_PNG = {
    "grub/raye-shade/background.png": (1920, 1080, "RGB"),
    "grub/raye-shade/hint.png": (240, 26, "RGBA"),
    "grub/raye-shade/icons/os.png": (32, 32, "RGBA"),
    "grub/raye-shade/icons/raye.png": (32, 32, "RGBA"),
    "grub/raye-shade/logo.png": (220, 220, "RGBA"),
    "grub/raye-shade/select_c.png": (4, 44, "RGBA"),
    "grub/raye-shade/select_e.png": (22, 44, "RGBA"),
    "grub/raye-shade/select_w.png": (22, 44, "RGBA"),
    "grub/raye-shade/timer_c.png": (2, 28, "RGBA"),
    "grub/raye-shade/timer_fill_c.png": (2, 28, "RGBA"),
    "logo/raye-shade-lockup.png": (1100, 760, "RGBA"),
    "logo/raye-shade-mark.png": (1024, 1024, "RGBA"),
    "pixmaps/raye-shade-logo.png": (256, 256, "RGBA"),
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
    "sddm/raye-shade/logo.png": (1024, 1024, "RGBA"),
    "sddm/raye-shade/preview.png": (480, 270, "RGB"),
    "wallpapers/Raye-Shade/contents/images/1920x1080.png": (1920, 1080, "RGB"),
    "wallpapers/Raye-Shade/contents/images/3840x2160.png": (3840, 2160, "RGB"),
}
for _size in (16, 22, 24, 32, 48, 64, 96, 128, 256, 512):
    EXPECTED_PNG[f"icons/{_size}x{_size}/apps/raye-shade-logo.png"] = (_size, _size, "RGBA")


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
    grub = ASSETS / "grub" / "raye-shade"
    raws = list(grub.rglob("*.png"))
    assert len(raws) == 10
    for path in raws:
        with Image.open(path) as im:
            assert im.mode in ("RGB", "RGBA"), path.name
    names = {p.name for p in grub.iterdir() if p.is_file()}
    assert {"select_c.png", "select_e.png", "select_w.png"} <= names
    assert {"timer_c.png", "timer_fill_c.png"} <= names
    assert not list(grub.rglob("*.pf2"))
    # Raye's official distributor gives the "raye" class; a screen for others.
    icons = sorted(p.name for p in (grub / "icons").iterdir() if p.is_file())
    assert icons == ["os.png", "raye.png"]
    for icon in icons:
        with Image.open(grub / "icons" / icon) as im:
            assert im.size == (32, 32)


def test_lockup_is_centred_and_has_content():
    for rel in ("logo/raye-shade-lockup.png", "plymouth/lockup.png"):
        with Image.open(ASSETS / rel) as im:
            rgba = im.convert("RGBA")
            bbox = rgba.getchannel("A").getbbox()
            assert bbox is not None
            x0, y0, x1, y1 = bbox
            assert abs((x0 + x1) / 2 - rgba.width / 2) <= 1.5, rel
            assert abs((y0 + y1) / 2 - rgba.height / 2) <= 1.5, rel
            assert (x1 - x0) > 400 and (y1 - y0) > 400, rel


def test_raye_shade_palette_is_cyan_blue():
    """The artwork keeps the Raye Shade cyan/blue palette (no hue drift)."""
    with Image.open(ASSETS / "logo" / "raye-shade-lockup.png") as im:
        rgba = im.convert("RGBA")
        opaque = [px[:3] for px in rgba.get_flattened_data() if px[3] > 200] \
            if hasattr(rgba, "get_flattened_data") else \
            [px[:3] for px in rgba.getdata() if px[3] > 200]
    assert opaque
    avg = tuple(sum(c[i] for c in opaque) / len(opaque) for i in range(3))
    assert avg[2] > avg[0] and avg[1] > avg[0], avg  # blue/cyan over red
    with Image.open(ASSETS / "plymouth" / "ring-64.png") as im:
        frame = im.convert("RGBA")
        lit = [px[:3] for px in frame.get_flattened_data() if px[3] > 200] \
            if hasattr(frame, "get_flattened_data") else \
            [px[:3] for px in frame.getdata() if px[3] > 200]
    assert lit
    avg = tuple(sum(c[i] for c in lit) / len(lit) for i in range(3))
    assert avg[2] >= avg[1] > avg[0], avg
    with Image.open(ASSETS / "plymouth" / "background.png") as im:
        bg = im.convert("RGB")
    r, g, b = bg.getpixel((240, 135))
    assert b > g > r and b < 80, (r, g, b)


def test_wallpaper_metadata_and_raye_shade_identity():
    meta = json.loads((ASSETS / "wallpapers" / "Raye-Shade" / "metadata.json").read_text())
    plugin = meta["KPlugin"]
    assert plugin["Id"] == "Raye-Shade"
    assert plugin["License"] == "GPL-3.0-or-later"
    assert plugin["Name"] == "Raye Shade"
    assert plugin["Description"] == "Cybersecurity Edition of Raye Linux"
    assert "Raye Shade" in plugin["Authors"][0]["Name"]
    assert (ASSETS / "sddm" / "raye-shade" / "logo.png").is_file()
    assert (ASSETS / "sddm" / "raye-shade" / "preview.png").is_file()


def test_readme_states_official_raye_shade_identity():
    text = " ".join((PKG / "README.md").read_text().split())
    for phrase in (
        "Raye Shade", "Cybersecurity Edition of Raye Linux",
        "The cybersecurity edition of Raye Linux", "Raye Linux 3.0",
        "rayelinixde.png", "cyan/blue palette", "raye-release",
        "does **not** ship, modify or divert", "/usr/lib/raye/os-release",
        "raye-theme 1.0.30", "raye-shade-",
    ):
        assert phrase in text, phrase
    assert OLD_BRAND not in text and OLD_SLUG not in text.lower()
    assert OLD_OS_NAME not in text


def test_no_setuid_or_setgid_files_in_package():
    for path in PKG.rglob("*"):
        if path.is_file() and not path.is_symlink() and ".git" not in path.parts:
            mode = path.stat().st_mode
            assert not mode & stat.S_ISUID, path
            assert not mode & stat.S_ISGID, path


def test_no_secrets_or_old_brand_identifiers_in_package():
    secrets = [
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
        for pattern in secrets:
            assert not pattern.search(text), (path, pattern.pattern)
        assert OLD_SLUG not in text.lower(), path
        assert OLD_OS_NAME not in text, path


def test_no_snap_usage_in_runtime_files():
    snap = re.compile(r"\bsnap(?:d)?(?:\s+(?:install|refresh|download))?\b", re.I)
    checked = list(BRANDING.rglob("*")) + [
        DEBIAN / name for name in (
            "control", "install", "rules",
            "raye-security-branding.postinst", "raye-security-branding.prerm",
            "raye-security-branding.postrm",
        )
    ]
    for path in checked:
        if not path.is_file() or path.suffix == ".png":
            continue
        text = path.read_text(errors="ignore")
        assert not snap.search(text), path


def test_install_manifest_sources_exist_and_map_to_unique_paths():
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
        "usr/share/plymouth/themes/raye-shade/raye-shade.plymouth",
        "usr/share/plymouth/themes/raye-shade/raye-shade.script",
        "usr/share/plymouth/themes/raye-shade/raye-shade.script.in",
        "usr/share/plymouth/themes/raye-shade/lockup.png",
        "usr/share/plymouth/themes/raye-shade/background.png",
        "usr/share/plymouth/themes/raye-shade/ring-64.png",
        "usr/share/plymouth/themes/raye-shade/strings-en",
        "usr/share/initramfs-tools/hooks/raye-shade-plymouth",
        "usr/share/initramfs-tools/scripts/init-premount/raye-shade-plymouth-tpm",
        "usr/share/initramfs-tools/scripts/init-bottom/raye-shade-plymouth",
        "usr/lib/systemd/system/plymouth-quit.service.d/raye-shade-retain-splash.conf",
        "usr/share/grub/themes/raye-shade/theme.txt",
        "usr/share/grub/themes/raye-shade/background.png",
        "usr/share/grub/themes/raye-shade/icons/raye.png",
        "etc/default/grub.d/70-raye-shade-theme.cfg",
        "usr/lib/raye-shade/raye-shade-release",
        "usr/share/sddm/themes/raye-shade/Main.qml",
        "usr/share/sddm/themes/raye-shade/metadata.desktop",
        "usr/share/sddm/themes/raye-shade/theme.conf",
        "usr/share/sddm/themes/raye-shade/preview.png",
        "usr/share/sddm/themes/raye-shade/logo.png",
        "usr/share/sddm/themes/raye-shade/raye-shade-lockup.png",
        "etc/sddm.conf.d/zz-raye-shade-branding.conf",
        "usr/share/icons/hicolor/16x16/apps/raye-shade-logo.png",
        "usr/share/icons/hicolor/512x512/apps/raye-shade-logo.png",
        "usr/share/pixmaps/raye-shade-logo.png",
        "usr/share/wallpapers/Raye-Shade/contents/images/1920x1080.png",
        "usr/share/wallpapers/Raye-Shade/metadata.json",
    }
    assert expected <= set(dests)
    for dest in dests:
        # no nested mistakes and no official Raye theme / identity paths
        assert "/plymouth/plymouth/" not in dest
        assert "/hicolor/icons/" not in dest
        assert "/themes/raye-shade/raye-shade/" not in dest
        assert not dest.startswith("usr/lib/raye/")
        assert dest not in ("usr/lib/os-release", "etc/lsb-release", "etc/issue",
                            "etc/issue.net", "etc/update-motd.d/10-help-text")
        assert not dest.startswith("etc/apt/apt.conf.d/")
        assert "/themes/raye/" not in dest
        assert "/wallpapers/Raye/" not in dest
        assert not dest.startswith("etc/default/grub.d/50-raye")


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
                "qml6-module-qtquick", "sddm", "raye-release"):
        assert re.search(rf"(^|, ){re.escape(dep)}( |,|$)", depends), (dep, depends)
    # base dependency is unversioned: no pin to a Raye base package version
    assert not re.search(r"raye-release\s*\(", depends)
    assert "raye-security-defaults" not in control
    assert "Raye Shade" in control
    assert "Cybersecurity Edition of Raye Linux" in control
    assert OLD_BRAND not in control and OLD_SLUG not in control.lower()
    assert OLD_OS_NAME not in control
    assert not re.search(r"\bsnap(?:d)?\b", control, re.I)

    scripts = {p.name for p in DEBIAN.iterdir() if p.is_file()}
    # no identity-override machinery remains
    for gone in ("raye-security-branding.preinst", "raye-security-branding.triggers",
                 "lintian-overrides"):
        assert gone not in scripts, gone
    assert not (PKG / "branding" / "apt").exists()
    assert not list((PKG / "branding").glob("*release*.py"))

    changelog = (DEBIAN / "changelog").read_text()
    assert changelog.startswith("raye-security-branding (1.0) resolute; urgency=medium\n")
    assert re.search(r"^ -- .+ <.+>  \w{3}, \d{2} \w{3} \d{4} \d{2}:\d{2}:\d{2} [+-]\d{4}$",
                     changelog, re.M)
    assert OLD_BRAND not in changelog and "Raye Shade" in changelog

    format_file = (DEBIAN / "source" / "format").read_text().strip()
    assert format_file == "3.0 (native)"
    rules = (DEBIAN / "rules").read_text()
    assert "override_dh_auto_test" in rules and "pytest" in rules
    assert "write-defaults" not in rules
    assert rules.startswith("#!/usr/bin/make -f\n")

    copyright_text = (DEBIAN / "copyright").read_text()
    assert "GPL-3+" in copyright_text
    assert "Raye Shade contributors" in copyright_text
    assert "Raye-Linux/theme 1.0.30" in copyright_text
    assert "branding/rayelinixde.png" in copyright_text
    assert OLD_BRAND not in copyright_text and OLD_OS_NAME not in copyright_text


def test_runtime_executable_modes_in_source():
    for rel, executable in (
        ("branding/initramfs/raye-shade-plymouth", True),
        ("branding/initramfs/scripts/init-premount/raye-shade-plymouth-tpm", True),
        ("branding/initramfs/scripts/init-bottom/raye-shade-plymouth", True),
        ("debian/rules", True),
        ("debian/raye-security-branding.postinst", True),
        ("debian/raye-security-branding.prerm", True),
        ("debian/raye-security-branding.postrm", True),
    ):
        mode = (PKG / rel).stat().st_mode
        assert bool(mode & stat.S_IXUSR) == executable, rel
