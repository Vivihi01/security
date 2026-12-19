# SPDX-License-Identifier: GPL-3.0-or-later
"""Synthetic roots and stubs for the raye-security-defaults tests."""
import os
import shutil
import subprocess
from pathlib import Path

import pytest

PKG = Path(__file__).resolve().parents[1]
DEBIAN = PKG / "debian"
FILES = PKG / "files"
STUB_DIR = PKG / "tests" / "stub"

TARGETS = [
    "/etc/cron.daily/rkhunter",
    "/etc/cron.weekly/rkhunter",
    "/etc/cron.daily/chkrootkit",
]
SUFFIX = ".raye-security-disabled"
TIMER_UNITS = [
    "/usr/lib/systemd/system/chkrootkit.timer",
    "/usr/lib/systemd/system/dailyaidecheck.timer",
]
TIMERS = {
    TIMER_UNITS[0]: "/etc/systemd/system/timers.target.wants/chkrootkit.timer",
    TIMER_UNITS[1]: "/etc/systemd/system/timers.target.wants/dailyaidecheck.timer",
}
MASKS = {
    "chkrootkit.timer": "etc/systemd/system/chkrootkit.timer",
    "dailyaidecheck.timer": "etc/systemd/system/dailyaidecheck.timer",
}
LINKS = [
    ("usr/lib/raye-security-defaults/sysctl.d/99-raye-security.conf",
     "etc/sysctl.d/99-raye-security.conf",
     "../../usr/lib/raye-security-defaults/sysctl.d/99-raye-security.conf"),
    ("usr/lib/raye-security-defaults/resolved.conf.d/99-raye-security.conf",
     "etc/systemd/resolved.conf.d/99-raye-security.conf",
     "../../../usr/lib/raye-security-defaults/resolved.conf.d/99-raye-security.conf"),
    ("usr/lib/raye-security-defaults/audit/rules.d/raye-security.rules",
     "etc/audit/rules.d/raye-security.rules",
     "../../../usr/lib/raye-security-defaults/audit/rules.d/raye-security.rules"),
]
FILE_SOURCES = {
    "usr/lib/raye-security-defaults/sysctl.d/99-raye-security.conf":
        "sysctl/99-raye-security.conf",
    "usr/lib/raye-security-defaults/resolved.conf.d/99-raye-security.conf":
        "resolved/99-raye-security.conf",
    "usr/lib/raye-security-defaults/audit/rules.d/raye-security.rules":
        "audit/raye-security.rules",
}
VENDOR_CONTENT = {
    "/etc/cron.daily/rkhunter": "#!/bin/sh\n# vendor rkhunter daily\n",
    "/etc/cron.weekly/rkhunter": "#!/bin/sh\n# vendor rkhunter weekly\n",
    "/etc/cron.daily/chkrootkit": "#!/bin/sh\n# vendor chkrootkit daily\n",
}
TIMER_CONTENT = {
    "/usr/lib/systemd/system/chkrootkit.timer":
        "[Unit]\nDescription=chkrootkit daily timer\n[Timer]\nOnCalendar=daily\n",
    "/usr/lib/systemd/system/dailyaidecheck.timer":
        "[Unit]\nDescription=Daily AIDE check\n[Timer]\nOnCalendar=*-*-* 01:50:00\n",
}


def write(root, path, content, mode=0o644):
    target = Path(root) / path.lstrip("/")
    target.parent.mkdir(parents=True, exist_ok=True)
    if isinstance(content, bytes):
        target.write_bytes(content)
    else:
        target.write_text(content)
    target.chmod(mode)
    return target


def make_root(tmp_path, name="root", vendor=True, systemd=True, tools=True):
    root = tmp_path / name
    (root / "var/lib/dpkg").mkdir(parents=True)
    (root / "var/lib/dpkg/diversions").write_text("")
    if vendor:
        for path, content in VENDOR_CONTENT.items():
            write(root, path, content, 0o755)
        for path, content in TIMER_CONTENT.items():
            write(root, path, content, 0o644)
        for timer, wants in TIMERS.items():
            link = root / wants.lstrip("/")
            link.parent.mkdir(parents=True, exist_ok=True)
            os.symlink(timer, link)
    (root / "etc/default").mkdir(parents=True, exist_ok=True)
    (root / "etc/default/rkhunter").write_text("CRON_DAILY_RUN=false\n")
    if systemd:
        (root / "run/systemd/system").mkdir(parents=True, exist_ok=True)
    if tools:
        (root / "proc/sys").mkdir(parents=True, exist_ok=True)
        write(root, "usr/sbin/sysctl", "#!/bin/sh\n", 0o755)
        write(root, "usr/sbin/augenrules", "#!/bin/sh\n", 0o755)
        write(root, "usr/bin/deb-systemd-helper", "#!/bin/sh\n", 0o755)
    return root


def unpack_package_files(root):
    """What dpkg unpacks: owned files in /usr/lib plus the /etc symlinks."""
    for src, dst, target in LINKS:
        original = FILES / FILE_SOURCES[src]
        write(root, src, original.read_bytes(), 0o644)
        link = root / dst
        link.parent.mkdir(parents=True, exist_ok=True)
        if link.is_symlink():
            link.unlink()
        os.symlink(target, link)
    # Timer masks created by debian/rules override_dh_link
    for _unit, rel in MASKS.items():
        mask = root / rel
        mask.parent.mkdir(parents=True, exist_ok=True)
        if mask.is_symlink():
            mask.unlink()
        os.symlink("/dev/null", mask)


def remove_package_files(root):
    """What dpkg removes before postrm: owned files, /etc links and masks."""
    for _src, dst, _target in LINKS:
        link = root / dst
        if link.is_symlink():
            link.unlink()
    for rel in MASKS.values():
        mask = root / rel
        if mask.is_symlink():
            mask.unlink()
    shutil.rmtree(root / "usr/lib/raye-security-defaults", ignore_errors=True)


def run_script(name, action, root, extra_env=None, check=True):
    env = {
        "PATH": str(STUB_DIR) + ":/usr/sbin:/usr/bin:/sbin:/bin",
        "DPKG_ROOT": str(root),
        "PKG_LOG": str(root / "stub.log"),
        "LANG": "C",
    }
    if extra_env:
        env.update(extra_env)
    result = subprocess.run(
        ["sh", str(DEBIAN / ("raye-security-defaults." + name)), action],
        env=env, capture_output=True, text=True)
    if check and result.returncode != 0:
        raise AssertionError(
            f"{name} {action} failed ({result.returncode}):\n"
            f"stdout: {result.stdout}\nstderr: {result.stderr}")
    return result


def diversions(root):
    out = subprocess.run(
        ["dpkg-divert", "--root", str(root), "--list"],
        capture_output=True, text=True, check=True).stdout
    return [line for line in out.splitlines() if line.strip()]


def read_log(root):
    log = Path(root) / "stub.log"
    return log.read_text().splitlines() if log.exists() else []


def clear_log(root):
    log = Path(root) / "stub.log"
    if log.exists():
        log.unlink()


def full_install(root):
    run_script("preinst", "install", root)
    unpack_package_files(root)
    run_script("postinst", "configure", root)
