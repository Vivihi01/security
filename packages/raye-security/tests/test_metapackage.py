# SPDX-License-Identifier: GPL-3.0-or-later
"""The metapackage pulls in exactly the default tool set, nothing else."""
import re
from pathlib import Path

PKG = Path(__file__).resolve().parents[1]
DEBIAN = PKG / "debian"

DEFAULT_TOOLS = [
    "nmap", "ncat", "tcpdump", "wireshark", "tshark", "bind9-dnsutils",
    "whois", "traceroute", "netcat-openbsd", "socat", "arping", "arp-scan",
    "aircrack-ng", "wireguard-tools", "openvpn", "sqlmap", "gobuster", "ffuf",
    "whatweb", "hashcat", "pocl-opencl-icd", "john", "hydra", "keepassxc",
    "sleuthkit", "testdisk", "gddrescue", "dcfldd", "hashdeep", "ewf-tools",
    "afflib-tools", "foremost", "libimage-exiftool-perl", "binwalk", "yara",
    "radare2", "gdb", "mat2", "lynis", "rkhunter", "chkrootkit", "aide",
    "debsums", "apparmor-utils", "auditd", "clamav", "clamav-freshclam",
]
OPTIONAL_TOOLS = {
    "guymager", "clamtk", "wapiti", "yubikey-manager", "yubikey-personalization",
    "libpam-u2f", "pcsc-tools", "opensnitch", "apparmor-profiles-extra",
}


def parse_control():
    text = (DEBIAN / "control").read_text()
    fields = {}
    current = None
    for line in text.splitlines():
        if line.startswith((" ", "\t")) and current:
            fields[current] += " " + line.strip()
            continue
        if ":" in line:
            key, value = line.split(":", 1)
            current = key.strip()
            fields[current] = value.strip()
        else:
            current = None
    return fields


def depends_set(fields):
    deps = []
    for item in fields["Depends"].split(","):
        item = item.strip()
        if not item:
            continue
        name = re.split(r"[\s(:]", item, maxsplit=1)[0]
        deps.append(name)
    return deps


def test_depends_is_exact_default_set_plus_audit():
    fields = parse_control()
    deps = depends_set(fields)
    plain = [d for d in deps if not d.startswith("${")]
    assert plain == DEFAULT_TOOLS + ["raye-security-audit"]
    assert len(plain) == len(set(plain)) == 48
    assert sorted(plain) == sorted(set(DEFAULT_TOOLS) | {"raye-security-audit"})


def test_no_defaults_dependency_no_recommends_no_optional_tools():
    fields = parse_control()
    text = (DEBIAN / "control").read_text()
    assert "raye-security-defaults" not in fields["Depends"]
    assert "raye-security-defaults" not in fields
    assert "Recommends" not in fields
    assert "Suggests" not in fields
    assert "Enhances" not in fields
    assert "Breaks" not in fields and "Conflicts" not in fields
    deps = set(depends_set(fields))
    assert not (deps & OPTIONAL_TOOLS)
    assert "clamd" not in deps and "clamav-daemon" not in deps
    assert "snapd" not in deps and "snap" not in deps
    # no service is enabled by a metapackage: no maintainer scripts
    for name in ("preinst", "postinst", "prerm", "postrm", "triggers", "install"):
        assert not (DEBIAN / f"raye-security.{name}").exists(), name


def test_metadata_and_policy():
    fields = parse_control()
    assert fields["Source"] == "raye-security"
    assert fields["Package"] == "raye-security"
    assert fields["Architecture"] == "all"
    assert fields["Section"] == "metapackages"
    assert fields["Rules-Requires-Root"] == "no"
    assert fields["Standards-Version"] == "4.7.0"
    assert "debian/changelog" not in fields  # sanity: parser reads fields only
    changelog = (DEBIAN / "changelog").read_text()
    assert changelog.startswith("raye-security (1.0) resolute; urgency=medium\n")
    assert re.search(r"^ -- .+ <.+>  \w{3}, \d{2} \w{3} \d{4} \d{2}:\d{2}:\d{2} [+-]\d{4}$",
                     changelog, re.M)
    assert (DEBIAN / "source" / "format").read_text().strip() == "3.0 (native)"
    rules = (DEBIAN / "rules").read_text()
    assert rules.startswith("#!/usr/bin/make -f\n")
    assert "override_dh_auto_test" in rules and "pytest" in rules
    copyright_text = (DEBIAN / "copyright").read_text()
    assert "GPL-3+" in copyright_text and "Raye Linux Security contributors" in copyright_text


def test_readme_documents_exact_tool_set_and_defaults_split():
    text = (PKG / "README.md").read_text()
    for tool in DEFAULT_TOOLS + ["raye-security-audit"]:
        assert f"`{tool}`" in text, tool
    assert "does **not**" in text and "raye-security-defaults" in text
    assert "Snap" in text and "without" in text.lower() or "No optional tool" in text


def test_no_files_installed_by_the_metapackage():
    installs = [p for p in DEBIAN.iterdir() if p.name in ("install", "links", "dirs")]
    assert installs == []
