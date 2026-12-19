# SPDX-License-Identifier: GPL-3.0-or-later
"""Maintainer scripts: diversion lifecycle, boot theme, DPKG_ROOT safety.

Every test works on a synthetic root under tmp_path with real dpkg-divert
and stub update-alternatives/update-initramfs/update-grub/chroot on PATH,
so nothing on the build host is touched.
"""
import os
import shutil
import stat
import subprocess

import pytest

from conftest import (BRANDING, DEBIAN, TEST_TARGETS, diversions, make_root,
                      run_script, write_root)

BASE_OS = """\
PRETTY_NAME="Raye Linux 3.0"
NAME="Raye Linux"
VERSION_ID="3.0"
VERSION="3.0"
VERSION_CODENAME=resolute
ID=raye
ID_LIKE="ubuntu debian"
HOME_URL="https://github.com/Raye-Linux"
SUPPORT_URL="https://github.com/Raye-Linux/handbook"
BUG_REPORT_URL="https://github.com/Raye-Linux/releases/issues"
LOGO=raye-eye
UBUNTU_CODENAME=resolute
"""
BASE_FILES = {
    "/usr/lib/raye/os-release": BASE_OS,
    "/usr/lib/raye/lsb-release": "DISTRIB_ID=Raye\nDISTRIB_RELEASE=3.0\n"
                                 "DISTRIB_CODENAME=resolute\n"
                                 "DISTRIB_DESCRIPTION=\"Raye Linux 3.0\"\n",
    "/usr/lib/raye/issue": "Raye Linux 3.0 \\n \\l\n",
    "/usr/lib/raye/issue.net": "Raye Linux 3.0\n",
    "/usr/lib/raye/motd/10-help-text":
        "#!/bin/sh\nprintf '\\n * Help / Aide : https://github.com/Raye-Linux/handbook\\n'\n",
}
SYMLINKS = {
    "/usr/lib/os-release": "raye/os-release",
    "/etc/lsb-release": "../usr/lib/raye/lsb-release",
    "/etc/issue": "../usr/lib/raye/issue",
    "/etc/issue.net": "../usr/lib/raye/issue.net",
    "/etc/update-motd.d/10-help-text": "../../usr/lib/raye/motd/10-help-text",
}


def seed_base(root):
    (root / "var/lib/dpkg").mkdir(parents=True, exist_ok=True)
    (root / "var/lib/dpkg/diversions").write_text("")
    for path, content in BASE_FILES.items():
        write_root(root, path, content, 0o755 if path.endswith("10-help-text") else 0o644)
    for path, target in SYMLINKS.items():
        link = root / path.lstrip("/")
        link.parent.mkdir(parents=True, exist_ok=True)
        os.symlink(target, link)


def read_log(root):
    log = root / "stub.log"
    return log.read_text().splitlines() if log.exists() else []


def unpack_package_files(root, helper):
    """What dpkg does after preinst: the package's files land in the root."""
    for path, (content, mode) in helper.render_all(None).items():
        write_root(root, path, content.decode(), mode)
    helper_dst = root / "usr/lib/raye-security/riftos-release.py"
    helper_dst.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy2(BRANDING / "riftos-release.py", helper_dst)
    helper_dst.chmod(0o755)
    theme = root / "usr/share/grub/themes/riftos"
    theme.mkdir(parents=True, exist_ok=True)
    (theme / "theme.txt").write_text("title-text: \"\"\n")
    (theme / "background.png").write_bytes(b"png")


def remove_package_files(root):
    """What dpkg removes before postrm: package-owned files, not /boot."""
    shutil.rmtree(root / "usr/lib/raye-security", ignore_errors=True)
    for path in TEST_TARGETS:
        target = root / path.lstrip("/")
        if target.is_file():
            target.unlink()
    shutil.rmtree(root / "usr/share/grub/themes/riftos", ignore_errors=True)


def add_boot_markers(root):
    (root / "usr/sbin").mkdir(parents=True, exist_ok=True)
    (root / "usr/sbin/update-initramfs").write_text("#!/bin/sh\n")
    (root / "usr/sbin/update-initramfs").chmod(0o755)
    write_root(root, "/boot/initrd.img-7.0.0-14-generic", "initrd")
    write_root(root, "/boot/grub/grub.cfg", "grub")
    write_root(root, "/boot/grub/themes/raye/theme.txt", "raye theme\n")


def full_install(tmp_path, helper, name="root", boot_markers=True, extra_env=None):
    root = make_root(tmp_path, name)
    seed_base(root)
    if boot_markers:
        add_boot_markers(root)
    write_root(root, "/boot/grub/themes/raye/theme.txt", "raye theme\n")
    run_script("preinst", "install", root, extra_env)
    unpack_package_files(root, helper)
    run_script("postinst", "configure", root, extra_env)
    return root


# ---- preinst ----

def test_preinst_install_diverts_only_the_five_real_files(tmp_path):
    root = make_root(tmp_path)
    seed_base(root)
    result = run_script("preinst", "install", root)
    assert result.returncode == 0
    lines = diversions(root)
    assert sorted(lines) == sorted(
        f"diversion of {p} to {p}.raye by raye-security-branding" for p in TEST_TARGETS)
    for path, content in BASE_FILES.items():
        backup = root / (path + ".raye").lstrip("/")
        assert backup.read_text() == content
        # renamed away until postinst generates the replacement
        assert not (root / path.lstrip("/")).exists()
    for path, target in SYMLINKS.items():
        link = root / path.lstrip("/")
        assert link.is_symlink() and os.readlink(link) == target
    assert not any(path in " ".join(lines) for path in SYMLINKS)


def test_preinst_upgrade_keeps_existing_diversion_and_backup(tmp_path):
    root = make_root(tmp_path)
    seed_base(root)
    run_script("preinst", "install", root)
    backup = root / "usr/lib/raye/os-release.raye"
    backup.write_text("drifted original\n")
    write_root(root, "/usr/lib/raye/os-release", "generated RiftOS\n")
    result = run_script("preinst", "upgrade", root)
    assert result.returncode == 0
    assert backup.read_text() == "drifted original\n"
    assert (root / "usr/lib/raye/os-release").read_text() == "generated RiftOS\n"
    assert len(diversions(root)) == len(TEST_TARGETS)


def test_preinst_refuses_path_diverted_by_another_package(tmp_path):
    root = make_root(tmp_path)
    seed_base(root)
    subprocess.run(
        ["dpkg-divert", "--root", str(root), "--package", "other-pkg", "--add",
         "--rename", "--divert", "/usr/lib/raye/os-release.raye",
         "/usr/lib/raye/os-release"], check=True, capture_output=True)
    result = run_script("preinst", "install", root, check=False)
    assert result.returncode != 0
    assert "already diverted by other-pkg" in result.stderr
    lines = diversions(root)
    assert len(lines) == 1 and "other-pkg" in lines[0]
    assert (root / "usr/lib/raye/os-release.raye").read_text() == BASE_OS
    assert not (root / "usr/lib/raye/lsb-release.raye").exists()


def test_preinst_keeps_leftover_backup_when_diversion_db_was_lost(tmp_path):
    root = make_root(tmp_path)
    seed_base(root)
    os.unlink(root / "usr/lib/raye/os-release")
    write_root(root, "/usr/lib/raye/os-release.raye", "precious original\n")
    write_root(root, "/usr/lib/raye/os-release", "generated RiftOS\n", 0o644)
    # lsb-release etc. still exist normally; only os-release simulates the loss
    result = run_script("preinst", "install", root)
    assert result.returncode == 0
    assert (root / "usr/lib/raye/os-release.raye").read_text() == "precious original\n"
    assert (root / "usr/lib/raye/os-release").read_text() == "generated RiftOS\n"
    assert any("diversion of /usr/lib/raye/os-release to /usr/lib/raye/os-release.raye"
               in line for line in diversions(root))


# ---- postinst ----

def test_postinst_configure_full_install(tmp_path, helper):
    root = make_root(tmp_path)
    seed_base(root)
    add_boot_markers(root)
    run_script("preinst", "install", root)
    unpack_package_files(root, helper)
    result = run_script("postinst", "configure", root)
    assert result.returncode == 0

    # RiftOS wording generated from the .raye originals
    osr = helper.parse_kv((root / "usr/lib/raye/os-release").read_text())
    assert osr["NAME"] == "RiftOS"
    assert osr["ID"] == "raye"
    assert (root / "usr/lib/raye/os-release.raye").read_text() == BASE_OS
    assert (root / "usr/lib/raye/motd/10-help-text").stat().st_mode & 0o777 == 0o755
    for path, target in SYMLINKS.items():
        link = root / path.lstrip("/")
        assert link.is_symlink() and os.readlink(link) == target

    # Plymouth alternative installed at priority 300
    log = read_log(root)
    alt = [line for line in log if line.startswith("update-alternatives ")]
    assert len(alt) == 1
    assert f"[--root] [{root}]" in alt[0]
    assert "[--install]" in alt[0]
    assert "[/usr/share/plymouth/themes/riftos/riftos.plymouth] [300]" in alt[0]
    assert "[/usr/share/plymouth/themes/default.plymouth] [default.plymouth]" in alt[0]

    # initramfs and GRUB updated in the target root
    chroot = [line for line in log if line.startswith("chroot ")]
    assert any(f"[{root}] [/usr/sbin/update-initramfs] [-u]" in line for line in chroot)
    assert any(f"[{root}] [update-grub]" in line for line in chroot)

    # GRUB theme copied to /boot; Raye's theme untouched
    boot_theme = root / "boot/grub/themes/riftos"
    assert (boot_theme / "theme.txt").is_file()
    assert (boot_theme / "background.png").read_bytes() == b"png"
    assert (root / "boot/grub/themes/raye/theme.txt").read_text() == "raye theme\n"


def test_postinst_skips_boot_updates_without_boot_markers(tmp_path, helper):
    root = make_root(tmp_path)
    seed_base(root)
    run_script("preinst", "install", root)
    unpack_package_files(root, helper)
    result = run_script("postinst", "configure", root)
    assert result.returncode == 0
    log = read_log(root)
    assert any(line.startswith("update-alternatives ") for line in log)
    assert not any("update-initramfs" in line or "update-grub" in line for line in log)
    assert not (root / "boot/grub/themes/riftos").exists()


def test_postinst_tolerates_failing_update_tools(tmp_path, helper):
    root = make_root(tmp_path)
    seed_base(root)
    add_boot_markers(root)
    run_script("preinst", "install", root)
    unpack_package_files(root, helper)
    result = run_script(
        "postinst", "configure", root,
        extra_env={"PKG_STUB_FAIL": "update-initramfs update-grub"})
    assert result.returncode == 0
    assert helper.parse_kv((root / "usr/lib/raye/os-release").read_text())["NAME"] == "RiftOS"


def test_postinst_triggered_only_refreshes_identity(tmp_path, helper):
    root = full_install(tmp_path, helper, boot_markers=False)
    # raye-release upgrade lands a new original in .raye
    new_os = BASE_OS.replace("3.0", "3.1").replace("resolute", "questing")
    write_root(root, "/usr/lib/raye/os-release.raye", new_os)
    log_before = read_log(root)
    result = run_script("postinst", "triggered", root)
    assert result.returncode == 0
    assert read_log(root) == log_before  # no update-* or alternatives calls
    values = helper.parse_kv((root / "usr/lib/raye/os-release").read_text())
    assert values["PRETTY_NAME"] == "RiftOS 3.1 (Cybersecurity Edition)"
    assert values["ID"] == "raye"
    assert (root / "usr/lib/raye/os-release.raye").read_text() == new_os


def test_postinst_uses_chroot_for_dpkg_root_boot_updates(tmp_path, helper):
    root = make_root(tmp_path)
    seed_base(root)
    add_boot_markers(root)
    run_script("preinst", "install", root)
    unpack_package_files(root, helper)
    run_script("postinst", "configure", root)
    lines = read_log(root)
    assert any(line.startswith("chroot ") and "/usr/sbin/update-initramfs" in line
               for line in lines)
    assert any(line.startswith("chroot ") and "update-grub" in line for line in lines)


# ---- prerm ----

def test_prerm_remove_drops_alternative_and_rebuilds_initramfs(tmp_path, helper):
    root = full_install(tmp_path, helper)
    (root / "stub.log").unlink()
    result = run_script("prerm", "remove", root)
    assert result.returncode == 0
    log = read_log(root)
    alt = [line for line in log if line.startswith("update-alternatives ")]
    assert len(alt) == 1
    assert "[--root] [" + str(root) + "] [--remove] [default.plymouth]" in alt[0]
    assert "[/usr/share/plymouth/themes/riftos/riftos.plymouth]" in alt[0]
    chroot = [line for line in log if line.startswith("chroot ")]
    assert any("/usr/sbin/update-initramfs" in line for line in chroot)
    # diversions stay until postrm
    assert len(diversions(root)) == len(TEST_TARGETS)


def test_prerm_upgrade_does_not_remove_alternative(tmp_path, helper):
    root = full_install(tmp_path, helper)
    (root / "stub.log").unlink()
    result = run_script("prerm", "upgrade", root)
    assert result.returncode == 0
    assert read_log(root) == []


def test_prerm_tolerates_failing_tools(tmp_path, helper):
    root = full_install(tmp_path, helper)
    result = run_script("prerm", "remove", root,
                        extra_env={"PKG_STUB_FAIL": "update-alternatives update-initramfs"})
    assert result.returncode == 0


# ---- postrm ----

@pytest.mark.parametrize("action", ["remove", "purge"])
def test_postrm_restores_originals_removes_boot_theme_and_keeps_foreign(
        tmp_path, helper, action):
    root = full_install(tmp_path, helper)
    # a foreign diversion must survive our cleanup
    subprocess.run(["dpkg-divert", "--root", str(root), "--package", "other-pkg",
                    "--add", "--divert", "/usr/lib/raye/foreign.raye",
                    "/usr/lib/raye/foreign"], check=True, capture_output=True)
    remove_package_files(root)
    (root / "stub.log").unlink()
    result = run_script("postrm", action, root)
    assert result.returncode == 0

    for path, original in BASE_FILES.items():
        target = root / path.lstrip("/")
        assert target.read_text() == original
        assert not (root / (path + ".raye").lstrip("/")).exists()
    lines = diversions(root)
    assert all("raye-security-branding" not in line for line in lines)
    assert any("other-pkg" in line for line in lines)
    for path, target in SYMLINKS.items():
        link = root / path.lstrip("/")
        assert link.is_symlink() and os.readlink(link) == target
    assert not (root / "boot/grub/themes/riftos").exists()
    assert (root / "boot/grub/themes/raye/theme.txt").read_text() == "raye theme\n"
    log = read_log(root)
    assert any(line.startswith("chroot ") and line.endswith("[update-grub]") for line in log)


def test_postrm_after_aborted_install_restores_renamed_originals(tmp_path):
    root = make_root(tmp_path)
    seed_base(root)
    run_script("preinst", "install", root)
    # installation aborted before unpack: target files are absent, .raye holds originals
    for path in TEST_TARGETS:
        assert not (root / path.lstrip("/")).exists()
    result = run_script("postrm", "abort-install", root)
    assert result.returncode == 0
    for path, original in BASE_FILES.items():
        assert (root / path.lstrip("/")).read_text() == original
    assert diversions(root) == []


def test_postrm_without_backup_falls_back_to_no_rename(tmp_path):
    root = make_root(tmp_path)
    for path in TEST_TARGETS:
        subprocess.run(["dpkg-divert", "--root", str(root), "--package",
                        "raye-security-branding", "--add", "--rename",
                        "--divert", path + ".raye", path],
                       check=True, capture_output=True)
        write_root(root, path, "generated\n")
    result = run_script("postrm", "purge", root)
    assert result.returncode == 0
    assert diversions(root) == []
    for path in TEST_TARGETS:
        assert not (root / path.lstrip("/")).exists()


def test_postrm_does_not_fail_when_update_grub_fails(tmp_path, helper):
    root = full_install(tmp_path, helper)
    remove_package_files(root)
    result = run_script("postrm", "purge", root,
                        extra_env={"PKG_STUB_FAIL": "update-grub"})
    assert result.returncode == 0
    assert diversions(root) == []


# ---- static script checks ----

def test_scripts_are_well_formed_and_idempotent_by_design():
    for name in ("preinst", "postinst", "prerm", "postrm"):
        path = DEBIAN / f"raye-security-branding.{name}"
        text = path.read_text()
        assert text.startswith("#!/bin/sh\nset -e\n"), name
        assert path.stat().st_mode & stat.S_IXUSR, name
        result = subprocess.run(["sh", "-n", str(path)], capture_output=True, text=True)
        assert result.returncode == 0, f"{name}: {result.stderr}"
        # postinst/postrm must not depend on the helper still being present
        if name == "postrm":
            assert "riftos-release.py" not in text
        # never call dpkg-divert without an owner filter when removing
        if name == "postrm":
            assert "--package \"$OWNER\" --remove" in text
