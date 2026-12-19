# SPDX-License-Identifier: GPL-3.0-or-later
"""Synthetic sysroot and stub-command helpers for raye-security-audit."""
import importlib.util
import os
import stat
from pathlib import Path

import pytest

PKG = Path(__file__).resolve().parents[1]
SCRIPT = PKG / "raye-security-audit"

RAYE_BASE_OS = """\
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
SHADE_RELEASE = """\
NAME="Raye Shade"
EDITION="Cybersecurity Edition of Raye Linux"
DESCRIPTION="Raye Shade, the Cybersecurity Edition of Raye Linux"
BASED_ON="Raye Linux"
"""
UBUNTU_OS = """\
PRETTY_NAME="Ubuntu 26.04 LTS"
NAME="Ubuntu"
VERSION_ID="26.04"
ID=ubuntu
ID_LIKE=debian
"""
DISABLED_PATHS = (
    "etc/cron.daily/rkhunter",
    "etc/cron.weekly/rkhunter",
    "etc/cron.daily/chkrootkit",
)
TIMER_UNITS = ("chkrootkit.timer", "dailyaidecheck.timer")


@pytest.fixture(scope="session")
def audit():
    from importlib.machinery import SourceFileLoader
    loader = SourceFileLoader("raye_security_audit", str(SCRIPT))
    spec = importlib.util.spec_from_loader(loader.name, loader)
    module = importlib.util.module_from_spec(spec)
    loader.exec_module(module)
    return module


def write(root, path, content, mode=0o644):
    target = Path(root) / path.lstrip("/")
    target.parent.mkdir(parents=True, exist_ok=True)
    if isinstance(content, bytes):
        target.write_bytes(content)
    else:
        target.write_text(content)
    target.chmod(mode)
    return target


def stub(bindir, name, body="", log=True):
    """Create a #!/bin/sh stub using only shell builtins."""
    bindir = Path(bindir)
    bindir.mkdir(parents=True, exist_ok=True)
    text = "#!/bin/sh\n"
    if log:
        text += 'printf \'%s %s\\n\' "${0##*/}" "$*" >> "$AUDIT_STUB_LOG"\n'
    text += body
    if body and not body.endswith("\n"):
        text += "\n"
    target = bindir / name
    target.write_text(text)
    target.chmod(0o755)
    return target


def stub_say(bindir, name, lines, exit_code=0, log=True):
    body = ""
    for line in lines:
        body += "printf '%s\\n' " + shell_quote(line) + "\n"
    body += f"exit {exit_code}\n"
    return stub(bindir, name, body, log=log)


def shell_quote(text):
    return "'" + str(text).replace("'", "'\"'\"'") + "'"


def make_env(bindir, log_path, **extra):
    env = {"PATH": str(bindir), "HOME": str(Path(log_path).parent),
           "AUDIT_STUB_LOG": str(log_path)}
    env.update(extra)
    return env


def make_sysroot(tmp_path, name="root", full_tools=False, disabled=True):
    root = tmp_path / name
    bindir = tmp_path / (name + "-bin")
    bindir.mkdir(parents=True, exist_ok=True)
    log = tmp_path / (name + "-stub.log")
    write(root, "etc/os-release", RAYE_BASE_OS)
    write(root, "usr/lib/raye-shade/raye-shade-release", SHADE_RELEASE)
    write(root, "etc/hostname", "raye-shade-test\n")
    write(root, "proc/sys/kernel/osrelease", "7.0.0-raye-shade-test\n")
    write(root, "sys/firmware/efi/efivars/"
                "SecureBoot-12345678-1234-1234-1234-123456789abc",
          b"\x06\x00\x00\x00\x01")
    (root / "sys/class/tpm/tpm0").mkdir(parents=True, exist_ok=True)
    write(root, "proc/mounts", "/dev/mapper/root_crypt / btrfs rw,relatime 0 0\n")
    write(root, "etc/crypttab",
          "# comment\nroot_crypt UUID=1111-2222 none luks,discard,tpm2-device=auto\n")
    write(root, "sys/module/apparmor/parameters/enabled", "Y\n")
    write(root, "var/lib/apt/lists/archive.ubuntu.com_ubuntu_dists_resolute_InRelease",
          "Origin: Ubuntu\n")
    if disabled:
        for path in DISABLED_PATHS:
            write(root, path + ".raye-security-disabled", "disabled by defaults\n")
        for unit in TIMER_UNITS:
            write(root, "usr/lib/systemd/system/" + unit,
                  "[Timer]\nOnCalendar=daily\n")
            wants = root / "etc/systemd/system/timers.target.wants" / unit
            wants.parent.mkdir(parents=True, exist_ok=True)
            os.symlink("/usr/lib/systemd/system/" + unit, wants)
            os.symlink("/dev/null", root / "etc/systemd/system" / unit)
    stub_say(bindir, "ufw", ["Status: active"])
    stub_say(bindir, "ss", [
        "Netid State Recv-Q Send-Q Local Address:Port Peer Address:Port Process",
        "tcp LISTEN 0 4096 127.0.0.53%lo:53 0.0.0.0:* users:((\"systemd-resolve\",pid=1,fd=1))",
        "udp UNCONN 0 0 127.0.0.1:53 0.0.0.0:*",
    ])
    if full_tools:
        # every command from DEFAULT_TOOLS, picked up from the module later
        for cmd, path in ALL_TOOL_ENTRIES:
            if cmd and not (bindir / cmd).exists():
                stub(bindir, cmd, "exit 0\n", log=False)
            if path:
                write(root, path, "pocl\n")
    env = make_env(bindir, log)
    return root, bindir, env


ALL_TOOL_ENTRIES = [
    # (command stub to create, root-relative path to create); extended below
    ("nmap", None), ("ncat", None), ("tcpdump", None), ("wireshark", None),
    ("tshark", None), ("dig", None), ("whois", None), ("traceroute", None),
    ("nc", None), ("socat", None), ("arping", None), ("arp-scan", None),
    ("aircrack-ng", None), ("wg", None), ("openvpn", None), ("sqlmap", None),
    ("gobuster", None), ("ffuf", None), ("whatweb", None), ("hashcat", None),
    (None, "etc/OpenCL/vendors/pocl.icd"), ("john", None), ("hydra", None),
    ("keepassxc", None), ("fls", None), ("testdisk", None), ("ddrescue", None),
    ("dcfldd", None), ("hashdeep", None), ("ewfinfo", None), ("affinfo", None),
    ("foremost", None), ("exiftool", None), ("binwalk", None), ("yara", None),
    ("radare2", None), ("gdb", None), ("mat2", None), ("lynis", None),
    ("rkhunter", None), ("chkrootkit", None), ("aide", None), ("debsums", None),
    ("aa-status", None), ("auditctl", None), ("clamscan", None),
    ("freshclam", None),
]


def check_by_id(report, check_id):
    for check in report["checks"]:
        if check["id"] == check_id:
            return check
    raise AssertionError(f"no check {check_id}")
