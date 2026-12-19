# SPDX-License-Identifier: GPL-3.0-or-later
"""Maintainer scripts: add-on boot themes, DPKG_ROOT safety and base identity.

Every test works on a synthetic root under tmp_path with stub
update-alternatives/update-initramfs/update-grub/chroot on PATH, so nothing
on the build host is touched. The official raye-release files are seeded in
the root and checked byte-for-byte after every operation: this add-on must
never modify or divert them.
"""
import os
import re
import shutil
import stat
import subprocess

import pytest

from conftest import (BRANDING, DEBIAN, PKG, RAYE_RELEASE_CONTENT,
                      RAYE_RELEASE_SYMLINKS, make_root, run_script,
                      seed_raye_release, write_root)

OLD_BRAND = "Rif" + "tOS"
OLD_SLUG = "rif" + "tos"
OLD_OS_NAME = "Raye " + "Linux Security"


def read_log(root):
    log = root / "stub.log"
    return log.read_text().splitlines() if log.exists() else []


def clear_log(root):
    log = root / "stub.log"
    if log.exists():
        log.unlink()


def add_boot_markers(root):
    (root / "usr/sbin").mkdir(parents=True, exist_ok=True)
    (root / "usr/sbin/update-initramfs").write_text("#!/bin/sh\n")
    (root / "usr/sbin/update-initramfs").chmod(0o755)
    write_root(root, "/boot/initrd.img-7.0.0-14-generic", "initrd")
    write_root(root, "/boot/grub/grub.cfg", "grub")
    write_root(root, "/boot/grub/themes/raye/theme.txt", "raye theme\n")


def unpack_package_files(root):
    """The files dpkg unpacks: add-on themes and the identity marker."""
    theme = root / "usr/share/grub/themes/raye-shade"
    theme.mkdir(parents=True, exist_ok=True)
    (theme / "theme.txt").write_text("title-text: \"\"\n")
    (theme / "background.png").write_bytes(b"png")
    marker = root / "usr/lib/raye-shade/raye-shade-release"
    marker.parent.mkdir(parents=True, exist_ok=True)
    marker.write_text("NAME=\"Raye Shade\"\n")


def remove_package_files(root):
    """What dpkg removes before postrm: package-owned files, not /boot."""
    shutil.rmtree(root / "usr/share/grub/themes/raye-shade", ignore_errors=True)
    shutil.rmtree(root / "usr/lib/raye-shade", ignore_errors=True)


def full_install(tmp_path, name="root", boot_markers=True, extra_env=None):
    root = make_root(tmp_path, name)
    seed_raye_release(root)
    if boot_markers:
        add_boot_markers(root)
    else:
        write_root(root, "/boot/grub/themes/raye/theme.txt", "raye theme\n")
    unpack_package_files(root)
    run_script("postinst", "configure", root, extra_env)
    return root


def snapshot_base(root):
    snap = {}
    for path, content in RAYE_RELEASE_CONTENT.items():
        p = root / path.lstrip("/")
        snap[path] = (p.read_bytes(), stat.S_IMODE(p.stat().st_mode))
        assert p.read_text() == content
    for path in RAYE_RELEASE_SYMLINKS:
        link = root / path.lstrip("/")
        assert link.is_symlink()
        snap[path] = os.readlink(link)
    return snap


def assert_base_untouched(root, snap):
    for path in RAYE_RELEASE_CONTENT:
        p = root / path.lstrip("/")
        assert p.read_bytes() == snap[path][0]
        assert stat.S_IMODE(p.stat().st_mode) == snap[path][1]
    for path in RAYE_RELEASE_SYMLINKS:
        link = root / path.lstrip("/")
        assert link.is_symlink() and os.readlink(link) == snap[path]


def diversions(root):
    out = subprocess.run(
        ["dpkg-divert", "--root", str(root), "--list"],
        capture_output=True, text=True, check=True).stdout
    return [line for line in out.splitlines() if line.strip()]


def test_postinst_installs_theme_priority_300_and_grub_copy_without_touching_raye(tmp_path):
    root = make_root(tmp_path)
    seed_raye_release(root)
    add_boot_markers(root)
    snap = snapshot_base(root)
    unpack_package_files(root)
    result = run_script("postinst", "configure", root)
    assert result.returncode == 0

    log = read_log(root)
    alt = [line for line in log if line.startswith("update-alternatives ")]
    assert len(alt) == 1
    assert f"[--root] [{root}]" in alt[0]
    assert "[--install]" in alt[0]
    assert "[/usr/share/plymouth/themes/raye-shade/raye-shade.plymouth] [300]" in alt[0]
    assert "[/usr/share/plymouth/themes/default.plymouth] [default.plymouth]" in alt[0]
    chroot = [line for line in log if line.startswith("chroot ")]
    assert any(f"[{root}] [/usr/sbin/update-initramfs] [-u]" in line for line in chroot)
    assert any(f"[{root}] [update-grub]" in line for line in chroot)

    boot_theme = root / "boot/grub/themes/raye-shade"
    assert (boot_theme / "theme.txt").is_file()
    assert (boot_theme / "background.png").read_bytes() == b"png"
    assert (root / "boot/grub/themes/raye/theme.txt").read_text() == "raye theme\n"
    assert_base_untouched(root, snap)
    assert diversions(root) == []


def test_postinst_skips_boot_updates_without_boot_markers(tmp_path):
    root = make_root(tmp_path)
    seed_raye_release(root)
    snap = snapshot_base(root)
    unpack_package_files(root)
    result = run_script("postinst", "configure", root)
    assert result.returncode == 0
    log = read_log(root)
    assert any(line.startswith("update-alternatives ") for line in log)
    assert not any("update-initramfs" in line or "update-grub" in line for line in log)
    assert not (root / "boot/grub/themes/raye-shade").exists()
    assert_base_untouched(root, snap)


def test_postinst_tolerates_failing_update_tools(tmp_path):
    root = make_root(tmp_path)
    seed_raye_release(root)
    add_boot_markers(root)
    snap = snapshot_base(root)
    unpack_package_files(root)
    result = run_script(
        "postinst", "configure", root,
        extra_env={"PKG_STUB_FAIL": "update-initramfs update-grub"})
    assert result.returncode == 0
    assert (root / "boot/grub/themes/raye-shade/theme.txt").is_file()
    assert_base_untouched(root, snap)


def test_upgrade_configure_refreshes_boot_theme_copy_and_keeps_raye_theme(tmp_path):
    root = full_install(tmp_path)
    snap = snapshot_base(root)
    # a stale file in our /boot copy must disappear on reconfigure
    write_root(root, "/boot/grub/themes/raye-shade/stale.txt", "stale")
    write_root(root, "/usr/share/grub/themes/raye-shade/theme.txt", "fresh theme\n")
    clear_log(root)
    assert run_script("postinst", "configure", root).returncode == 0
    assert not (root / "boot/grub/themes/raye-shade/stale.txt").exists()
    assert (root / "boot/grub/themes/raye-shade/theme.txt").read_text() == "fresh theme\n"
    assert (root / "boot/grub/themes/raye/theme.txt").read_text() == "raye theme\n"
    assert_base_untouched(root, snap)
    assert diversions(root) == []


def test_prerm_remove_drops_alternative_and_rebuilds_initramfs(tmp_path):
    root = full_install(tmp_path)
    snap = snapshot_base(root)
    clear_log(root)
    result = run_script("prerm", "remove", root)
    assert result.returncode == 0
    log = read_log(root)
    alt = [line for line in log if line.startswith("update-alternatives ")]
    assert len(alt) == 1
    assert "[--root] [" + str(root) + "] [--remove] [default.plymouth]" in alt[0]
    assert "[/usr/share/plymouth/themes/raye-shade/raye-shade.plymouth]" in alt[0]
    chroot = [line for line in log if line.startswith("chroot ")]
    assert any("/usr/sbin/update-initramfs" in line for line in chroot)
    assert_base_untouched(root, snap)


def test_prerm_upgrade_does_not_remove_alternative(tmp_path):
    root = full_install(tmp_path)
    clear_log(root)
    result = run_script("prerm", "upgrade", root)
    assert result.returncode == 0
    assert read_log(root) == []


def test_prerm_tolerates_failing_tools(tmp_path):
    root = full_install(tmp_path)
    result = run_script("prerm", "remove", root,
                        extra_env={"PKG_STUB_FAIL": "update-alternatives update-initramfs"})
    assert result.returncode == 0


@pytest.mark.parametrize("action", ["remove", "purge"])
def test_postrm_removes_own_boot_theme_and_keeps_everything_else(tmp_path, action):
    root = full_install(tmp_path)
    snap = snapshot_base(root)
    remove_package_files(root)
    clear_log(root)
    result = run_script("postrm", action, root)
    assert result.returncode == 0
    assert not (root / "boot/grub/themes/raye-shade").exists()
    assert (root / "boot/grub/themes/raye/theme.txt").read_text() == "raye theme\n"
    log = read_log(root)
    assert any(line.startswith("chroot ") and line.endswith("[update-grub]") for line in log)
    assert not any("update-alternatives" in line for line in log)
    assert_base_untouched(root, snap)
    assert diversions(root) == []


@pytest.mark.parametrize("action", ["abort-install", "disappear"])
def test_postrm_after_aborted_install_removes_own_boot_theme(tmp_path, action):
    root = full_install(tmp_path, name="root-" + action)
    snap = snapshot_base(root)
    clear_log(root)
    result = run_script("postrm", action, root)
    assert result.returncode == 0
    assert not (root / "boot/grub/themes/raye-shade").exists()
    assert_base_untouched(root, snap)
    assert diversions(root) == []


def test_postrm_does_not_fail_when_update_grub_fails(tmp_path):
    root = full_install(tmp_path)
    snap = snapshot_base(root)
    remove_package_files(root)
    result = run_script("postrm", "purge", root,
                        extra_env={"PKG_STUB_FAIL": "update-grub"})
    assert result.returncode == 0
    assert not (root / "boot/grub/themes/raye-shade").exists()
    assert_base_untouched(root, snap)


def test_scripts_are_addon_only_and_never_touch_raye_release(tmp_path):
    for name in ("postinst", "prerm", "postrm"):
        path = DEBIAN / f"raye-security-branding.{name}"
        text = path.read_text()
        assert text.startswith("#!/bin/sh\nset -e\n"), name
        assert path.stat().st_mode & stat.S_IXUSR, name
        result = subprocess.run(["sh", "-n", str(path)], capture_output=True, text=True)
        assert result.returncode == 0, f"{name}: {result.stderr}"
        assert "dpkg-divert" not in text
        assert "/usr/lib/raye/" not in text
        assert "/usr/lib/os-release" not in text
        assert "/etc/lsb-release" not in text
        assert "/etc/issue" not in text
        assert "/etc/update-motd.d" not in text
        code = "\n".join(line for line in text.splitlines()
                         if not line.lstrip().startswith("#"))
        assert re.search(r"themes/raye(?!-shade)", code) is None
        assert OLD_SLUG not in text.lower()
    assert not (DEBIAN / "raye-security-branding.preinst").exists()
    assert not (DEBIAN / "raye-security-branding.triggers").exists()
    # no apt hook, no release helper, no identity override shipped
    assert not (PKG / "branding" / "apt").exists()
    assert not list((PKG / "branding").glob("*release*.py"))
    for path in PKG.rglob("*"):
        if path.is_file():
            rel = path.relative_to(PKG).as_posix()
            assert not rel.startswith("assets/raye/")
            assert "/raye/" not in "/" + rel
    install = (DEBIAN / "install").read_text()
    assert "/usr/lib/raye" not in install
    assert "etc/apt" not in install
    # identity marker is add-on-local and version-free
    marker = (BRANDING / "identity" / "raye-shade-release").read_text()
    for line in ('NAME="Raye Shade"',
                 'EDITION="Cybersecurity Edition of Raye Linux"',
                 'DESCRIPTION="Raye Shade, the Cybersecurity Edition of Raye Linux"',
                 'BASED_ON="Raye Linux"'):
        assert line in marker, line
    assert "3.0" not in marker and "3.0.0" not in marker
    assert OLD_BRAND not in marker
