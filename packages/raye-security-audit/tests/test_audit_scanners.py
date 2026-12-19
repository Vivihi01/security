# SPDX-License-Identifier: GPL-3.0-or-later
"""Secret redaction and on-demand scanner behaviour."""
import json
import stat
from pathlib import Path

import pytest

from conftest import SCRIPT, make_sysroot, shell_quote, stub, stub_say, write

# Synthetic, non-functional tokens built at run time: no real or
# token-shaped literal secret is stored in the repository.
AWS_KEY = "AKIA" + "ABCDEFGHIJKLMNOP"
GITHUB_TOKEN = "ghp_" + "ABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789"
SK_KEY = "sk-" + "abcdefghijklmnopqrstuvwx"
PRIVATE_BEGIN = "-----BEGIN " + "OPENSSH PRIVATE KEY-----"
PRIVATE_END = "-----END " + "OPENSSH PRIVATE KEY-----"
RSA_BEGIN = "-----BEGIN " + "PRIVATE KEY-----"
RSA_END = "-----END " + "PRIVATE KEY-----"

SECRETS = [
    "password=hunter2pass",
    "Authorization: Bearer eyJhbGciOiJIUzI1NiJ9.eyJzdWIiOiIxMjM0NTY3ODkwIn0.abcdefghijklmnop",
    "https://alice:s3cr3tpass@example.org/repo",
    AWS_KEY,
    GITHUB_TOKEN,
    "token=supersecrettoken",
    "api_key=verysecretkey123",
    SK_KEY,
]


def test_redact_strips_secret_values(audit):
    text = "\n".join(SECRETS)
    text += ("\n" + PRIVATE_BEGIN + "\n"
             "b3BlbnNzaC1rZXktdjEAAAAABG5vbmUAAAAEbm9uZQAAAAAAAAAB\n"
             + PRIVATE_END + "\n")
    out = audit.redact(text)
    for raw in ("hunter2pass", "s3cr3tpass", AWS_KEY, GITHUB_TOKEN,
                "supersecrettoken", "verysecretkey123", SK_KEY,
                "b3BlbnNzaC1rZXktdjEAAAAABG5vbmUAAAAEbm9uZQAAAAAAAAAB",
                "eyJhbGciOiJIUzI1NiJ9"):
        assert raw not in out, raw
    assert "[REDACTED" in out
    assert "password=[REDACTED]" in out
    assert "Authorization: [REDACTED]" in out
    assert "Bearer" not in out and "eyJ" not in out
    assert "https://alice:[REDACTED]@example.org/repo" in out


def test_redact_keeps_ordinary_report_text(audit):
    text = "Raye Linux 3.0 (ID=raye; Raye Shade, Cybersecurity Edition of Raye Linux)\nStatus: active\nSummary: 3 ok"
    assert audit.redact(text) == text


def test_redact_handles_bytes_and_none(audit):
    assert audit.redact(None) == ""
    assert audit.redact(b"token=abc123") == "token=[REDACTED]"


def scanner_ctx(audit, root, env, **kwargs):
    return audit.Context(str(root), env=env, **kwargs)


def test_rkhunter_false_positive_and_secrets_are_redacted(audit, tmp_path):
    root, bindir, env = make_sysroot(tmp_path)
    body = (
        "printf '%s\\n' 'Warning: Hidden file found: /usr/lib/libfoo.so' "
        "'Warning: false positive in test' "
        "'password=hunter2pass' "
        "'https://bob:s3cr3tpass@example.org/x' "
        + shell_quote(RSA_BEGIN) + " 'MIIEvQIBADANBg' " + shell_quote(RSA_END) + "\n"
        "exit 1\n"
    )
    stub(bindir, "rkhunter", body)
    ctx = scanner_ctx(audit, root, env)
    entry = audit.run_scanner(ctx, "rkhunter")
    assert entry["status"] == "completed"
    assert entry["exit_code"] == 1
    assert "Warning: Hidden file found" in entry["stdout"]
    assert "hunter2pass" not in entry["stdout"]
    assert "s3cr3tpass" not in entry["stdout"]
    assert "MIIEvQIBADANBg" not in entry["stdout"]
    assert "password=[REDACTED]" in entry["stdout"]
    assert "false positives" in entry["reason"]
    assert entry["command"][:3] == ["rkhunter", "--check", "--sk"]
    log = (tmp_path / "root-stub.log").read_text()
    assert "rkhunter --check --sk --nocolors --report-warnings-only" in log


def test_scanner_commands_are_fixed_and_never_shell(audit, tmp_path):
    root, bindir, env = make_sysroot(tmp_path)
    for name in ("chkrootkit", "lynis", "debsums"):
        stub_say(bindir, name, [f"{name} ran ok"])
    ctx = scanner_ctx(audit, root, env)
    expected = {
        "chkrootkit": "chkrootkit -q",
        "lynis": "lynis audit system --quick --quiet --no-colors",
        "debsums": "debsums -s",
    }
    for name in expected:
        entry = audit.run_scanner(ctx, name)
        assert entry["status"] == "completed"
        assert entry["exit_code"] == 0
        log = (tmp_path / "root-stub.log").read_text()
        assert expected[name] in log
    # command is an argv list, not a shell string
    assert all(isinstance(part, str) for part in entry["command"])


def test_scanner_unavailable_is_reported_not_fatal(audit, tmp_path):
    root, bindir, env = make_sysroot(tmp_path)
    ctx = scanner_ctx(audit, root, env)
    entry = audit.run_scanner(ctx, "rkhunter")
    assert entry["status"] == "unavailable"
    assert "command not found" in entry["reason"]
    assert entry["command"][0] == "rkhunter"


def test_clamscan_requires_existing_target_and_never_removes_it(audit, tmp_path):
    root, bindir, env = make_sysroot(tmp_path)
    stub_say(bindir, "clamscan", ["/tmp/sample.txt: Eicar-Test-Signature FOUND"], exit_code=1)
    ctx = scanner_ctx(audit, root, env)
    entry = audit.run_scanner(ctx, "clamscan")
    assert entry["status"] == "skipped" and "--target" in entry["reason"]
    entry = audit.run_scanner(ctx, "clamscan", target=str(tmp_path / "missing"))
    assert entry["status"] == "skipped" and "does not exist" in entry["reason"]
    sample = tmp_path / "sample.txt"
    sample.write_text("harmless sample\n")  # no real malware, only a stub
    entry = audit.run_scanner(ctx, "clamscan", target=str(sample))
    assert entry["status"] == "completed"
    assert entry["exit_code"] == 1
    assert "--recursive" in entry["command"] and "--no-summary" in entry["command"]
    assert "--" in entry["command"]
    assert entry["command"][-1] == str(sample.resolve())
    # the alleged infected file is untouched: no auto-delete or quarantine
    assert sample.read_text() == "harmless sample\n"
    log = (tmp_path / "root-stub.log").read_text()
    assert f"clamscan --recursive --no-summary -- {sample.resolve()}" in log


def test_aide_skipped_without_baseline_then_runs_with_it(audit, tmp_path):
    root, bindir, env = make_sysroot(tmp_path)
    stub_say(bindir, "aide", ["AIDE found differences in /etc/hostname"], exit_code=1)
    ctx = scanner_ctx(audit, root, env)
    entry = audit.run_scanner(ctx, "aide")
    assert entry["status"] == "skipped"
    assert "aideinit" in entry["reason"]
    write(root, "var/lib/aide/aide.db", "baseline placeholder\n")
    entry = audit.run_scanner(ctx, "aide")
    assert entry["status"] == "completed"
    assert entry["command"][:3] == ["aide", "--config", "/etc/aide/aide.conf"]
    assert "--check" in entry["command"]


def test_scanner_timeout_is_reported(audit, tmp_path):
    root, bindir, env = make_sysroot(tmp_path)
    stub(bindir, "lynis", "exec /bin/sleep 5\n")
    ctx = scanner_ctx(audit, root, env, timeout=0.2)
    entry = audit.run_scanner(ctx, "lynis")
    assert entry["status"] == "timeout"
    assert "timed out" in entry["reason"]
    assert entry["exit_code"] is None


def test_scanner_output_is_truncated(audit, tmp_path):
    root, bindir, env = make_sysroot(tmp_path)
    stub(bindir, "debsums",
         "for i in 001 002 003 004 005 006 007 008 009 010; do "
         "printf 'line %s abcdefghijklmnopqrstuvwxyz\\n' \"$i\"; done\n")
    ctx = scanner_ctx(audit, root, env, max_output=200)
    entry = audit.run_scanner(ctx, "debsums")
    assert entry["status"] == "completed"
    assert entry["truncated"] is True
    assert entry["stdout"].endswith("[output truncated]\n")
    assert len(entry["stdout"]) < 400


def test_cli_run_scanner_redacts_everything_written(audit, tmp_path, capsys):
    root, bindir, env = make_sysroot(tmp_path)
    lines = ["Warning: test warning", "password=hunter2pass", AWS_KEY,
             "https://alice:s3cr3tpass@example.org"]
    body = "printf '%s\\n' " + " ".join(shell_quote(line) for line in lines) + "\n"
    body += "printf '%s\\n' 'stderr token=supersecrettoken' >&2\n"
    body += "exit 1\n"
    stub(bindir, "rkhunter", body)
    out = tmp_path / "report.json"
    rc = audit.main(["--json", "--root", str(root), "--run", "rkhunter",
                     "--quiet", "--output", str(out)], env=env)
    assert rc == 0
    assert capsys.readouterr().out == ""
    raw = out.read_text()
    for secret in ("hunter2pass", AWS_KEY, "s3cr3tpass", "supersecrettoken"):
        assert secret not in raw, secret
    report = json.loads(raw)
    entry = report["scanners"][0]
    assert entry["tool"] == "rkhunter"
    assert entry["status"] == "completed"
    assert "Warning: test warning" in entry["stdout"]
    assert "token=[REDACTED]" in entry["stderr"]
    # human output redacts the same text
    rc = audit.main(["--root", str(root), "--run", "rkhunter"], env=env)
    assert rc == 0
    text = capsys.readouterr().out
    assert "hunter2pass" not in text and "Warning: test warning" in text
    assert "ON-DEMAND SCANNERS" in text or "On-demand scanners" in text


def test_cli_multiple_scanners_and_choices(audit, tmp_path, capsys):
    root, bindir, env = make_sysroot(tmp_path)
    stub_say(bindir, "debsums", ["debsums clean"])
    stub_say(bindir, "chkrootkit", ["chkrootkit clean"])
    rc = audit.main(["--json", "--root", str(root), "--run", "debsums",
                     "--run", "chkrootkit", "--run", "debsums"], env=env)
    assert rc == 0
    report = json.loads(capsys.readouterr().out)
    assert [entry["tool"] for entry in report["scanners"]] == ["debsums", "chkrootkit"]
    assert all(entry["status"] == "completed" for entry in report["scanners"])


def test_bad_scanner_or_timeout_arguments_are_usage_errors(audit, tmp_path):
    root, bindir, env = make_sysroot(tmp_path)
    with pytest.raises(SystemExit) as exc:
        audit.main(["--root", str(root), "--run", "not-a-scanner"], env=env)
    assert exc.value.code == 2
    with pytest.raises(SystemExit) as exc:
        audit.main(["--root", str(root), "--timeout", "0"], env=env)
    assert exc.value.code == 2
    with pytest.raises(SystemExit) as exc:
        audit.main(["--root", str(root), "--max-output", "-1"], env=env)
    assert exc.value.code == 2
