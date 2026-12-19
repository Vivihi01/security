# SPDX-License-Identifier: GPL-3.0-or-later
"""Report structure, output safety and CLI behaviour."""
import json
import os
import stat
from pathlib import Path

import pytest

from conftest import SCRIPT, check_by_id, make_sysroot, write

ENTITY_IDS = [
    "os-identity", "secure-boot", "tpm", "disk-encryption", "firewall",
    "listening-sockets", "apparmor", "updates", "auto-scans", "tools",
]


def build_json(audit, env, root, *extra):
    out = root.parent / "report.json"
    if out.exists():
        out.unlink()
    rc = audit.main(["--json", "--root", str(root), "--quiet",
                     "--output", str(out), *extra], env=env)
    assert rc == 0
    return json.loads(out.read_text())


def test_full_report_schema_and_checks(audit, tmp_path):
    root, bindir, env = make_sysroot(tmp_path, full_tools=True)
    report = build_json(audit, env, root)
    assert report["schema"] == 1
    assert report["edition"] == "Raye Shade - Cybersecurity Edition of Raye Linux"
    assert report["read_only"] is True
    assert report["generated_at"].endswith("Z")
    assert report["host"] == {"hostname": "raye-shade-test", "kernel": "7.0.0-raye-shade-test"}
    assert [check["id"] for check in report["checks"]] == ENTITY_IDS
    for check in report["checks"]:
        assert check["status"] in ("ok", "attention", "info", "unknown")
        assert check["title"] and check["summary"]
        assert isinstance(check["details"], dict)
    assert check_by_id(report, "os-identity")["status"] == "ok"
    assert check_by_id(report, "secure-boot")["status"] == "ok"
    assert check_by_id(report, "tpm")["status"] == "ok"
    assert check_by_id(report, "disk-encryption")["status"] == "ok"
    assert check_by_id(report, "firewall")["status"] == "ok"
    assert check_by_id(report, "listening-sockets")["status"] == "ok"
    assert check_by_id(report, "apparmor")["status"] == "ok"
    assert check_by_id(report, "updates")["status"] == "ok"
    assert check_by_id(report, "auto-scans")["status"] == "ok"
    assert check_by_id(report, "tools")["status"] == "ok"
    assert report["overall"] == "ok"
    assert report["summary"] == {"ok": 10, "attention": 0, "info": 0, "unknown": 0}
    assert report["scanners"] == []


def test_report_overall_attention_when_any_check_needs_attention(audit, tmp_path):
    root, bindir, env = make_sysroot(tmp_path, full_tools=True)
    write(root, "proc/mounts", "/dev/sda2 / ext4 rw 0 0\n")
    write(root, "etc/crypttab", "")
    report = build_json(audit, env, root)
    assert check_by_id(report, "disk-encryption")["status"] == "attention"
    assert report["overall"] == "attention"
    assert report["summary"]["attention"] == 1
    assert report["summary"]["ok"] == 9


def test_human_report_lists_checks_and_summary(audit, tmp_path, capsys):
    root, bindir, env = make_sysroot(tmp_path, full_tools=True)
    rc = audit.main(["--root", str(root)], env=env)
    assert rc == 0
    text = capsys.readouterr().out
    assert "Raye Shade - Cybersecurity Edition of Raye Linux - read-only security report" in text
    assert "Nothing was changed. No report data was sent anywhere." in text
    assert "[OK] Operating system identity" in text
    assert "Summary: 10 ok, 0 attention, 0 info, 0 unknown" in text
    assert "raye-shade-test" in text and "7.0.0-raye-shade-test" in text


def test_json_stdout_and_quiet(audit, tmp_path, capsys):
    root, bindir, env = make_sysroot(tmp_path, full_tools=True)
    assert audit.main(["--json", "--root", str(root)], env=env) == 0
    report = json.loads(capsys.readouterr().out)
    assert report["schema"] == 1
    assert audit.main(["--json", "--root", str(root), "--quiet"], env=env) == 0
    assert capsys.readouterr().out == ""


def test_output_is_created_atomically_with_0600(audit, tmp_path, capsys):
    root, bindir, env = make_sysroot(tmp_path, full_tools=True)
    out_dir = tmp_path / "reports"
    out_dir.mkdir()
    out = out_dir / "report.txt"
    rc = audit.main(["--root", str(root), "--quiet", "--output", str(out)], env=env)
    assert rc == 0
    assert capsys.readouterr().out == ""
    assert stat.S_IMODE(out.stat().st_mode) == 0o600
    assert "[OK] Operating system identity" in out.read_text()
    # atomic: no leftover temporary files
    assert list(out_dir.iterdir()) == [out]
    # overwrite keeps the restrictive mode and leaves valid content
    write(out_dir, "report.txt", "old content\n", 0o644)
    out.chmod(0o644)
    rc = audit.main(["--json", "--root", str(root), "--quiet", "--output", str(out)], env=env)
    assert rc == 0
    assert stat.S_IMODE(out.stat().st_mode) == 0o600
    assert json.loads(out.read_text())["schema"] == 1
    assert list(out_dir.iterdir()) == [out]


def test_output_refuses_symlinks_and_non_regular_targets(audit, tmp_path, capsys):
    root, bindir, env = make_sysroot(tmp_path, full_tools=True)
    real = tmp_path / "real.txt"
    real.write_text("do not replace\n")
    link = tmp_path / "link.txt"
    os.symlink(real, link)
    rc = audit.main(["--root", str(root), "--quiet", "--output", str(link)], env=env)
    assert rc == 1
    assert "symlink" in capsys.readouterr().err
    assert real.read_text() == "do not replace\n"
    assert link.is_symlink()
    directory = tmp_path / "adir"
    directory.mkdir()
    rc = audit.main(["--root", str(root), "--quiet", "--output", str(directory)], env=env)
    assert rc == 1
    assert "not a regular file" in capsys.readouterr().err
    missing = tmp_path / "no-such-dir" / "report.txt"
    rc = audit.main(["--root", str(root), "--quiet", "--output", str(missing)], env=env)
    assert rc == 1
    assert "output directory does not exist" in capsys.readouterr().err
    assert not missing.exists()


def test_output_failure_leaves_existing_file_and_no_temp(audit, tmp_path):
    root, bindir, env = make_sysroot(tmp_path, full_tools=True)
    out = tmp_path / "report.txt"
    out.write_text("previous report\n")
    # provoke a failure inside the atomic replace path: make the parent
    # directory read-only is unreliable as root, so call write_report with
    # an object whose encode fails instead
    class Bad:
        def encode(self, *_args):
            raise UnicodeError("simulated failure")
    with pytest.raises(UnicodeError):
        audit.write_report(str(out), Bad())
    assert out.read_text() == "previous report\n"
    assert [p.name for p in tmp_path.iterdir() if p.name.startswith(".raye-security-audit.")] == []


def test_root_must_be_directory(audit, tmp_path, capsys):
    root, bindir, env = make_sysroot(tmp_path, full_tools=True)
    out = tmp_path / "out.txt"
    rc = audit.main(["--root", str(tmp_path / "missing"), "--output", str(out)], env=env)
    assert rc == 1
    assert "inspection root is not a directory" in capsys.readouterr().err
    assert not out.exists()


def test_root_can_come_from_environment(audit, tmp_path, capsys):
    root, bindir, env = make_sysroot(tmp_path, full_tools=True)
    env = dict(env, RAYE_SECURITY_AUDIT_ROOT=str(root))
    rc = audit.main(["--json", "--quiet", "--output", str(tmp_path / "r.json")], env=env)
    assert rc == 0
    data = json.loads((tmp_path / "r.json").read_text())
    assert data["host"]["hostname"] == "raye-shade-test"


def test_missing_tools_and_features_never_crash_full_report(audit, tmp_path):
    root, bindir, env = make_sysroot(tmp_path)
    env = dict(env, PATH="/nonexistent")
    report = build_json(audit, env, root)
    ids = [check["id"] for check in report["checks"]]
    assert ids == ENTITY_IDS
    assert check_by_id(report, "firewall")["status"] == "info"
    assert check_by_id(report, "listening-sockets")["status"] == "info"
    assert check_by_id(report, "tools")["status"] == "info"
    # full report still valid and complete
    assert report["summary"]["unknown"] + report["summary"]["info"] + \
        report["summary"]["ok"] + report["summary"]["attention"] == 10


def test_source_is_stdlib_only_read_only_and_never_uses_a_shell():
    source = SCRIPT.read_text()
    assert source.startswith("#!/usr/bin/python3\n")
    for forbidden in ("urllib", "http.client", "requests", "socket.socket",
                      "socket.create_connection", "os.system", "os.popen",
                      "shell=True", "subprocess.getoutput", "eval(", "exec("):
        assert forbidden not in source, forbidden
    assert "shell=False" in source
    assert "os.fchmod(fd, 0o600)" in source
    assert "os.replace(temporary, target)" in source
    assert "read_only\": True" in source
    # imports only the standard library
    imports = []
    for line in source.splitlines():
        if line.startswith("import "):
            imports.extend(part.strip().split(" as ")[0] for part in line[7:].split(","))
        elif line.startswith("from "):
            imports.append(line.split()[1].split(".")[0])
    allowed = {"argparse", "datetime", "gettext", "json", "os", "pathlib",
               "platform", "re", "shutil", "socket", "subprocess", "sys",
               "tempfile", "time", "__future__"}
    assert set(imports) <= allowed, set(imports) - allowed


def test_package_metadata_and_install_layout():
    pkg = SCRIPT.parent
    debian = pkg / "debian"
    control = (debian / "control").read_text()
    assert "Source: raye-security-audit\n" in control
    assert "Package: raye-security-audit\n" in control
    assert "Architecture: all\n" in control
    assert "Rules-Requires-Root: no\n" in control
    assert "Depends: python3,\n" in control
    assert "raye-security-defaults" not in control
    assert "snap" not in control.lower()
    assert (debian / "install").read_text().strip() == "raye-security-audit usr/bin"
    assert (debian / "raye-security-audit.manpages").read_text().strip() == \
        "docs/raye-security-audit.1"
    manpage = (pkg / "docs" / "raye-security-audit.1").read_text()
    assert ".TH RAYE-SECURITY-AUDIT 1" in manpage
    assert "\\-\\-output" in manpage and "\\-\\-run" in manpage
    assert (debian / "source" / "format").read_text().strip() == "3.0 (native)"
    changelog = (debian / "changelog").read_text()
    assert changelog.startswith("raye-security-audit (1.0) resolute; urgency=medium\n")
    rules = (debian / "rules").read_text()
    assert "override_dh_auto_test" in rules and "pytest" in rules
    assert SCRIPT.stat().st_mode & stat.S_IXUSR
    assert "python3" in SCRIPT.read_text().splitlines()[0]
    assert not (debian / "raye-security-audit.service").exists()
    assert not list(debian.glob("*.timer")) and not list(debian.glob("*.service"))
    assert "GPL-3+" in (debian / "copyright").read_text()
    readme = (pkg / "README.md").read_text()
    for phrase in ("read-only", "No network access", "0600", "--run",
                   "gettext", "false positives"):
        assert phrase in readme, phrase
