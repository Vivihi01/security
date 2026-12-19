# SPDX-License-Identifier: GPL-3.0-or-later
"""Individual read-only checks against synthetic roots and stub commands."""
import os
import time

import pytest

from conftest import (DISABLED_PATHS, RAYE_BASE_OS, UBUNTU_OS, check_by_id,
                      make_sysroot, stub_say, write)


def ctx(audit, root, env, **kwargs):
    return audit.Context(str(root), env=env, **kwargs)


def run_check(audit, func, root, env, **kwargs):
    return func(ctx(audit, root, env, **kwargs))


# ---- os identity ----

def test_os_identity_raye_shade_keeps_official_base_identity(audit, tmp_path):
    root, bindir, env = make_sysroot(tmp_path)
    check = run_check(audit, audit.check_os_identity, root, env)
    assert check["status"] == "ok"
    assert "Raye Linux 3.0" in check["summary"]
    assert "ID=raye" in check["summary"]
    assert "Raye Shade" in check["summary"]
    assert "Cybersecurity Edition of Raye Linux" in check["summary"]
    assert check["details"]["id"] == "raye"
    assert check["details"]["name"] == "Raye Linux"
    assert check["details"]["pretty_name"] == "Raye Linux 3.0"
    assert check["details"]["logo"] == "raye-eye"
    assert check["details"]["shade_name"] == "Raye Shade"
    assert check["details"]["shade_edition"] == "Cybersecurity Edition of Raye Linux"


def test_os_identity_without_raye_shade_marker_reports_base_only(audit, tmp_path):
    root, bindir, env = make_sysroot(tmp_path)
    (root / "usr/lib/raye-shade/raye-shade-release").unlink()
    check = run_check(audit, audit.check_os_identity, root, env)
    assert check["status"] == "ok"
    assert "official Raye Linux base identity" in check["summary"]
    assert check["details"]["shade_name"] == ""


def test_os_identity_plain_ubuntu_is_informational(audit, tmp_path):
    root, bindir, env = make_sysroot(tmp_path, disabled=False)
    write(root, "etc/os-release", UBUNTU_OS)
    check = run_check(audit, audit.check_os_identity, root, env)
    assert check["status"] == "info"
    assert check["details"]["id"] == "ubuntu"
    assert "not detected" in check["summary"]


def test_os_identity_missing_is_unknown(audit, tmp_path):
    root, bindir, env = make_sysroot(tmp_path, disabled=False)
    (root / "etc/os-release").unlink()
    check = run_check(audit, audit.check_os_identity, root, env)
    assert check["status"] == "unknown"


# ---- secure boot ----

def test_secure_boot_enabled(audit, tmp_path):
    root, bindir, env = make_sysroot(tmp_path, disabled=False)
    check = run_check(audit, audit.check_secure_boot, root, env)
    assert check["status"] == "ok"
    assert check["details"]["value"] == 1


def test_secure_boot_disabled(audit, tmp_path):
    root, bindir, env = make_sysroot(tmp_path, disabled=False)
    write(root, "sys/firmware/efi/efivars/"
                "SecureBoot-12345678-1234-1234-1234-123456789abc",
          b"\x06\x00\x00\x00\x00")
    check = run_check(audit, audit.check_secure_boot, root, env)
    assert check["status"] == "attention"
    assert check["details"]["value"] == 0


def test_secure_boot_legacy_bios_is_info(audit, tmp_path):
    root, bindir, env = make_sysroot(tmp_path, disabled=False)
    import shutil
    shutil.rmtree(root / "sys/firmware")
    check = run_check(audit, audit.check_secure_boot, root, env)
    assert check["status"] == "info"
    assert check["details"]["efi"] is False


def test_secure_boot_missing_variable_is_unknown(audit, tmp_path):
    root, bindir, env = make_sysroot(tmp_path, disabled=False)
    for entry in (root / "sys/firmware/efi/efivars").iterdir():
        entry.unlink()
    check = run_check(audit, audit.check_secure_boot, root, env)
    assert check["status"] == "unknown"


# ---- TPM ----

def test_tpm_present_and_missing(audit, tmp_path):
    root, bindir, env = make_sysroot(tmp_path, disabled=False)
    check = run_check(audit, audit.check_tpm, root, env)
    assert check["status"] == "ok" and check["details"]["present"] is True
    import shutil
    shutil.rmtree(root / "sys/class/tpm")
    check = run_check(audit, audit.check_tpm, root, env)
    assert check["status"] == "info" and check["details"]["present"] is False
    assert "No TPM" in check["summary"]


# ---- disk encryption ----

def test_disk_encryption_mapper_root(audit, tmp_path):
    root, bindir, env = make_sysroot(tmp_path, disabled=False)
    check = run_check(audit, audit.check_disk_encryption, root, env)
    assert check["status"] == "ok"
    assert check["details"]["root_on_mapper"] is True
    assert check["details"]["crypttab_entries"] == ["root_crypt"]


def test_disk_encryption_crypttab_only(audit, tmp_path):
    root, bindir, env = make_sysroot(tmp_path, disabled=False)
    write(root, "proc/mounts", "UUID=1234 / ext4 rw 0 0\n")
    check = run_check(audit, audit.check_disk_encryption, root, env)
    assert check["status"] == "ok"
    assert check["details"]["crypttab_count"] == 1


def test_disk_encryption_unencrypted_is_attention(audit, tmp_path):
    root, bindir, env = make_sysroot(tmp_path, disabled=False)
    write(root, "proc/mounts", "/dev/sda2 / ext4 rw,relatime 0 0\n")
    write(root, "etc/crypttab", "# empty\n")
    check = run_check(audit, audit.check_disk_encryption, root, env)
    assert check["status"] == "attention"
    assert check["details"]["root_source"] == "/dev/sda2"


def test_disk_encryption_without_mount_table_is_unknown(audit, tmp_path):
    root, bindir, env = make_sysroot(tmp_path, disabled=False)
    (root / "proc/mounts").unlink()
    write(root, "etc/crypttab", "")
    check = run_check(audit, audit.check_disk_encryption, root, env)
    assert check["status"] == "unknown"


# ---- firewall ----

def test_firewall_active_and_inactive(audit, tmp_path):
    root, bindir, env = make_sysroot(tmp_path, disabled=False)
    check = run_check(audit, audit.check_firewall, root, env)
    assert check["status"] == "ok"
    assert check["details"]["status_line"] == "Status: active"
    assert "status" in (tmp_path / "root-stub.log").read_text()
    stub_say(bindir, "ufw", ["Status: inactive"])
    check = run_check(audit, audit.check_firewall, root, env)
    assert check["status"] == "attention"
    assert "inactive" in check["summary"]


def test_firewall_missing_is_info(audit, tmp_path):
    root, bindir, env = make_sysroot(tmp_path, disabled=False)
    (bindir / "ufw").unlink()
    check = run_check(audit, audit.check_firewall, root, env)
    assert check["status"] == "info"
    assert check["details"]["installed"] is False


def test_firewall_failure_is_unknown_and_redacted(audit, tmp_path):
    root, bindir, env = make_sysroot(tmp_path, disabled=False)
    stub_say(bindir, "ufw", ["password=supersecret", "boom"], exit_code=1)
    check = run_check(audit, audit.check_firewall, root, env)
    assert check["status"] == "unknown"
    assert check["details"]["exit_code"] == 1
    assert "supersecret" not in str(check)


def test_firewall_timeout_is_unknown(audit, tmp_path):
    root, bindir, env = make_sysroot(tmp_path, disabled=False)
    from conftest import stub
    stub(bindir, "ufw", "exec /bin/sleep 5\n")
    check = run_check(audit, audit.check_firewall, root, env, timeout=0.2)
    assert check["status"] == "unknown"
    assert "timed out" in check["summary"].lower()


# ---- listening sockets ----

def test_sockets_loopback_is_ok(audit, tmp_path):
    root, bindir, env = make_sysroot(tmp_path, disabled=False)
    check = run_check(audit, audit.check_sockets, root, env)
    assert check["status"] == "ok"
    assert check["details"]["count"] == 2
    assert check["details"]["exposed_count"] == 0
    log = (tmp_path / "root-stub.log").read_text()
    assert "ss -lntup" in log


def test_sockets_exposed_is_attention(audit, tmp_path):
    root, bindir, env = make_sysroot(tmp_path, disabled=False)
    stub_say(bindir, "ss", [
        "Netid State Recv-Q Send-Q Local Address:Port Peer Address:Port Process",
        "tcp LISTEN 0 128 0.0.0.0:22 0.0.0.0:* users:((\"sshd\",pid=10,fd=3))",
        "tcp LISTEN 0 128 [::]:631 [::]:*",
        "tcp LISTEN 0 128 127.0.0.1:8080 0.0.0.0:*",
    ])
    check = run_check(audit, audit.check_sockets, root, env)
    assert check["status"] == "attention"
    assert check["details"]["exposed_count"] == 2
    local = [item["local"] for item in check["details"]["listeners"]]
    assert "0.0.0.0:22" in local and "[::]:631" in local


def test_sockets_no_listeners_is_ok(audit, tmp_path):
    root, bindir, env = make_sysroot(tmp_path, disabled=False)
    stub_say(bindir, "ss", ["Netid State Recv-Q Send-Q Local Address:Port Peer Address:Port"])
    check = run_check(audit, audit.check_sockets, root, env)
    assert check["status"] == "ok"
    assert check["details"]["count"] == 0


def test_sockets_missing_ss_is_info(audit, tmp_path):
    root, bindir, env = make_sysroot(tmp_path, disabled=False)
    (bindir / "ss").unlink()
    check = run_check(audit, audit.check_sockets, root, env)
    assert check["status"] == "info"
    assert check["details"]["ss"] is False


def test_split_endpoint_helpers(audit):
    assert audit.split_endpoint("127.0.0.53%lo:53") == ("127.0.0.53%lo", "53")
    assert audit.split_endpoint("[::]:631") == ("::", "631")
    assert audit.split_endpoint("*:631") == ("*", "631")
    assert audit.is_loopback("127.0.0.1") and audit.is_loopback("::1")
    assert audit.is_loopback("localhost")
    assert not audit.is_loopback("0.0.0.0") and not audit.is_loopback("*")


# ---- AppArmor ----

def test_apparmor_sysfs_and_aa_status(audit, tmp_path):
    root, bindir, env = make_sysroot(tmp_path, disabled=False)
    check = run_check(audit, audit.check_apparmor, root, env)
    assert check["status"] == "ok"
    assert check["details"]["source"] == "sysfs"
    # aa-status wins when available
    stub_say(bindir, "aa-status", [
        "apparmor module is loaded.",
        "42 profiles are loaded.",
        "40 profiles are in enforce mode.",
        "2 profiles are in complain mode.",
    ])
    check = run_check(audit, audit.check_apparmor, root, env)
    assert check["status"] == "ok"
    assert check["details"]["enforce"] == 40
    assert check["details"]["complain"] == 2
    stub_say(bindir, "aa-status", ["apparmor module is not loaded."], exit_code=1)
    check = run_check(audit, audit.check_apparmor, root, env)
    assert check["status"] == "attention"


def test_apparmor_unavailable_is_info(audit, tmp_path):
    root, bindir, env = make_sysroot(tmp_path, disabled=False)
    write(root, "sys/module/apparmor/parameters/enabled", "N\n")
    check = run_check(audit, audit.check_apparmor, root, env)
    assert check["status"] == "info"
    assert check["details"]["source"] is None


# ---- package lists / offline update state ----

def test_updates_fresh_is_ok(audit, tmp_path):
    root, bindir, env = make_sysroot(tmp_path, disabled=False)
    check = run_check(audit, audit.check_updates, root, env)
    assert check["status"] == "ok"
    assert check["details"]["state"] == "present"


def test_updates_old_is_attention(audit, tmp_path):
    root, bindir, env = make_sysroot(tmp_path, disabled=False)
    stale = root / "var/lib/apt/lists/archive.ubuntu.com_ubuntu_dists_resolute_InRelease"
    old = time.time() - 30 * 86400
    os.utime(stale, (old, old))
    check = run_check(audit, audit.check_updates, root, env)
    assert check["status"] == "attention"
    assert check["details"]["age_days"] >= 29


def test_updates_missing_is_info(audit, tmp_path):
    root, bindir, env = make_sysroot(tmp_path, disabled=False)
    import shutil
    shutil.rmtree(root / "var/lib/apt")
    check = run_check(audit, audit.check_updates, root, env)
    assert check["status"] == "info"
    assert check["details"]["state"] == "missing"


# ---- automatic scanner schedules ----

def test_auto_scans_disabled_by_defaults_is_ok(audit, tmp_path):
    root, bindir, env = make_sysroot(tmp_path)
    check = run_check(audit, audit.check_auto_scans, root, env)
    assert check["status"] == "ok"
    assert check["details"]["active"] == []
    disabled = check["details"]["disabled"]
    for path in DISABLED_PATHS:
        assert "/" + path in disabled
    for unit in ("chkrootkit.timer", "dailyaidecheck.timer"):
        assert f"timers.target.wants/{unit}" in disabled


def test_auto_scans_active_cron_is_attention(audit, tmp_path):
    root, bindir, env = make_sysroot(tmp_path, disabled=False)
    write(root, "etc/cron.daily/chkrootkit", "#!/bin/sh\n", 0o755)
    check = run_check(audit, audit.check_auto_scans, root, env)
    assert check["status"] == "attention"
    assert check["details"]["active"] == ["/etc/cron.daily/chkrootkit"]


def test_auto_scans_active_timer_with_wants_link_is_attention(audit, tmp_path):
    root, bindir, env = make_sysroot(tmp_path, disabled=False)
    write(root, "usr/lib/systemd/system/chkrootkit.timer", "[Timer]\nOnCalendar=daily\n")
    wants = root / "etc/systemd/system/timers.target.wants"
    wants.mkdir(parents=True)
    os.symlink("/usr/lib/systemd/system/chkrootkit.timer", wants / "chkrootkit.timer")
    check = run_check(audit, audit.check_auto_scans, root, env)
    assert check["status"] == "attention"
    assert "timers.target.wants/chkrootkit.timer" in check["details"]["active"]


def test_auto_scans_masked_timer_is_not_active(audit, tmp_path):
    root, bindir, env = make_sysroot(tmp_path, disabled=False)
    write(root, "usr/lib/systemd/system/dailyaidecheck.timer", "[Timer]\n")
    wants = root / "etc/systemd/system/timers.target.wants"
    wants.mkdir(parents=True)
    os.symlink("/usr/lib/systemd/system/dailyaidecheck.timer",
               wants / "dailyaidecheck.timer")
    os.symlink("/dev/null", root / "etc/systemd/system/dailyaidecheck.timer")
    check = run_check(audit, audit.check_auto_scans, root, env)
    assert check["details"]["active"] == []
    assert check["status"] == "ok"


def test_auto_scans_none_is_info(audit, tmp_path):
    root, bindir, env = make_sysroot(tmp_path, disabled=False)
    check = run_check(audit, audit.check_auto_scans, root, env)
    assert check["status"] == "info"


# ---- default tool set ----

def test_tools_all_present(audit, tmp_path):
    root, bindir, env = make_sysroot(tmp_path, full_tools=True)
    check = run_check(audit, audit.check_tools, root, env)
    assert check["status"] == "ok"
    assert check["details"]["missing"] == []
    assert check["details"]["present_count"] == check["details"]["total"] == 47


def test_tools_missing_are_reported_as_info(audit, tmp_path):
    root, bindir, env = make_sysroot(tmp_path)
    from conftest import stub
    stub(bindir, "nmap", "exit 0\n", log=False)
    check = run_check(audit, audit.check_tools, root, env)
    assert check["status"] == "info"
    assert check["details"]["present"] == ["nmap"]
    assert "nmap" not in check["details"]["missing"]
    assert "hashcat" in check["details"]["missing"]
    assert "0 of" not in check["summary"] and "1 of 47" in check["summary"]


def test_tools_none_present(audit, tmp_path):
    root, bindir, env = make_sysroot(tmp_path)
    env = dict(env, PATH="/nonexistent")
    check = run_check(audit, audit.check_tools, root, env)
    assert check["status"] == "info"
    assert check["details"]["present_count"] == 0
    assert len(check["details"]["missing"]) == 47
