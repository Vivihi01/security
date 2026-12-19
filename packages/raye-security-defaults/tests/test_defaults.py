# SPDX-License-Identifier: GPL-3.0-or-later
"""Config contents, packaging metadata and diversion lifecycle tests."""
import os
import re
import stat
import subprocess

import pytest

from conftest import (DEBIAN, FILES, LINKS, PKG, SUFFIX, TARGETS, TIMER_CONTENT,
                      VENDOR_CONTENT, clear_log, diversions, full_install,
                      make_root, read_log, remove_package_files, run_script,
                      unpack_package_files, write)

OLD_BRAND = "Rif" + "tOS"
OLD_SLUG = "rif" + "tos"
OLD_OS_NAME = "Raye " + "Linux Security"

SYSCTL = FILES / "sysctl" / "99-raye-security.conf"
RESOLVED = FILES / "resolved" / "99-raye-security.conf"
AUDIT = FILES / "audit" / "raye-security.rules"


# ---- configuration contents ----

def test_sysctl_profile_is_exact_and_low_impact():
    values = {}
    for raw in SYSCTL.read_text().splitlines():
        line = raw.strip()
        if not line or line.startswith("#"):
            continue
        key, value = (part.strip() for part in line.split("=", 1))
        values[key] = value
    assert values == {
        "kernel.kptr_restrict": "1",
        "kernel.dmesg_restrict": "1",
        "kernel.perf_event_paranoid": "3",
        "fs.suid_dumpable": "0",
        "fs.protected_hardlinks": "1",
        "fs.protected_symlinks": "1",
        "fs.protected_fifos": "2",
        "fs.protected_regular": "2",
    }
    text = SYSCTL.read_text()
    active = "\n".join(line.strip() for line in text.splitlines()
                       if line.strip() and not line.strip().startswith("#"))
    assert "kptr_restrict = 2" not in active and "kptr_restrict=2" not in active
    for forbidden in ("ptrace_scope", "unprivileged_userns", "unprivileged_bpf",
                      "modules_disabled", "kexec_load_disabled"):
        assert forbidden not in active
    assert "kptr_restrict=2" in text  # documented as deliberately not set
    assert text.startswith("# Raye Shade -")
    assert OLD_BRAND not in text and OLD_OS_NAME not in text


def test_resolved_dropin_is_opportunistic_without_fallback_resolvers():
    lines = [line.strip() for line in RESOLVED.read_text().splitlines()
             if line.strip() and not line.strip().startswith("#")]
    assert lines[0] == "[Resolve]"
    body = lines[1:]
    assert body == ["DNSOverTLS=opportunistic", "FallbackDNS="]
    text = RESOLVED.read_text()
    active = "\n".join(body)
    for forbidden in ("DNSOverTLS=strict", "DNSOverTLS=yes", "DNSStubListener=",
                      "Domains="):
        assert forbidden not in active
    assert not re.search(r"(?m)^DNS=", active)
    # no hard-coded public resolver addresses anywhere
    assert not re.search(r"\b\d{1,3}(?:\.\d{1,3}){3}\b", text)
    assert "1.1.1.1" not in text and "8.8.8.8" not in text


def test_audit_rules_are_conservative_watch_rules_only():
    rules = [line.strip() for line in AUDIT.read_text().splitlines()
             if line.strip() and not line.strip().startswith("#")]
    assert len(rules) == 9
    allowed_paths = {
        "/etc/passwd", "/etc/shadow", "/etc/group", "/etc/gshadow",
        "/etc/sudoers", "/etc/sudoers.d/", "/etc/pam.d/", "/etc/login.defs",
        "/etc/security/",
    }
    seen = set()
    for line in rules:
        m = re.fullmatch(r"-w (\S+) -p wa -k (raye-shade-[a-z-]+)", line)
        assert m, line
        path, key = m.groups()
        assert path in allowed_paths, path
        seen.add(path)
    assert seen == allowed_paths
    text = "\n".join(rules)
    for forbidden in ("-e 2", "-e 1", "-a always", "-a exit", "-S ", "-F ",
                      "--remote", " -l ", "log_format", "b32", "unicast"):
        assert forbidden not in text, forbidden
    # only paths present on the Raye/Ubuntu base are watched
    assert "/etc/ssh" not in text and "/etc/systemd" not in text
    assert OLD_BRAND not in AUDIT.read_text()


def test_dropin_names_do_not_collide_with_actual_raye_base_and_keys_are_unique():
    # Actual Raye 3.0 ships /usr/lib/sysctl.d/90-raye-network.conf; a
    # /etc/sysctl.d/99-raye-security.conf is read after it and touches none
    # of its network keys.
    assert "99-raye-security.conf" > "90-raye-network.conf"
    raye_network_keys = {
        "net.ipv4.conf.all.accept_redirects", "net.ipv4.conf.default.accept_redirects",
        "net.ipv4.conf.all.secure_redirects", "net.ipv4.conf.default.secure_redirects",
        "net.ipv6.conf.all.accept_redirects", "net.ipv6.conf.default.accept_redirects",
        "net.ipv4.conf.all.send_redirects", "net.ipv4.conf.default.send_redirects",
        "net.ipv4.conf.all.accept_source_route", "net.ipv4.conf.default.accept_source_route",
        "net.ipv6.conf.all.accept_source_route", "net.ipv6.conf.default.accept_source_route",
        "net.ipv4.tcp_rfc1337",
    }
    our_keys = set()
    for raw in SYSCTL.read_text().splitlines():
        line = raw.strip()
        if line and not line.startswith("#"):
            our_keys.add(line.split("=", 1)[0].strip())
    assert not (our_keys & raye_network_keys)
    # Raye has no existing resolved drop-in with our name; ours sorts late.
    assert "99-raye-security.conf" > "10-raye.conf"
    # audit keys are in the add-on's own raye-shade-* namespace.
    for raw in AUDIT.read_text().splitlines():
        line = raw.strip()
        if line and not line.startswith("#"):
            assert " -k raye-shade-" in line


def test_debian_links_ship_dropins_outside_etc_as_non_conffiles():
    links = []
    for raw in (DEBIAN / "links").read_text().splitlines():
        line = raw.strip()
        if line:
            source, dest = line.split()
            links.append((source, dest))
    assert {dest for _src, dest in links} == {
        "etc/sysctl.d/99-raye-security.conf",
        "etc/systemd/resolved.conf.d/99-raye-security.conf",
        "etc/audit/rules.d/raye-security.rules",
    }
    install_dests = set()
    for raw in (DEBIAN / "install").read_text().splitlines():
        if raw.strip():
            _source, dest = raw.split(None, 1)
            install_dests.add(dest.strip())
    for source, dest in links:
        assert source.startswith("usr/lib/raye-security-defaults/"), source
        assert dest.startswith("etc/") and not dest.startswith("etc/sysctl.d/99-raye-security.conf."), dest
        # the referenced owned file is installed by debian/install
        parent = source.rsplit("/", 1)[0]
        assert parent in install_dests or any(
            parent.startswith(item) for item in install_dests), (source, install_dests)
    for source in LINKS:
        assert source[0].split("usr/lib/raye-security-defaults/", 1)[1] in {
            "sysctl.d/99-raye-security.conf",
            "resolved.conf.d/99-raye-security.conf",
            "audit/rules.d/raye-security.rules",
        }
    # no real files are shipped directly under /etc by debian/install
    for dest in install_dests:
        assert not dest.startswith("etc/"), dest
    assert not list(DEBIAN.glob("*.conffiles"))


def test_metadata_and_policy():
    control = (DEBIAN / "control").read_text()
    assert "Source: raye-security-defaults\n" in control
    assert "Package: raye-security-defaults\n" in control
    assert "Architecture: all\n" in control
    assert "Section: admin\n" in control
    assert "Rules-Requires-Root: no\n" in control
    assert "Standards-Version: 4.7.0\n" in control
    depends = " ".join(re.search(r"^Depends: (.*?)(?:\n\S|\Z)", control, re.M | re.S).group(1).split())
    assert depends == "raye-release, ${misc:Depends}"
    assert not re.search(r"raye-release\s*[\(=<>]", control)
    flat = " ".join(control.split())
    assert "Raye Shade" in flat
    assert "Cybersecurity Edition of Raye Linux" in flat
    assert OLD_BRAND not in flat and OLD_OS_NAME not in flat
    assert not re.search(r"\bsnap(?:d)?\b", control, re.I)
    changelog = (DEBIAN / "changelog").read_text()
    assert changelog.startswith("raye-security-defaults (1.0) resolute; urgency=medium\n")
    assert re.search(r"^ -- .+ <.+>  \w{3}, \d{2} \w{3} \d{4} \d{2}:\d{2}:\d{2} [+-]\d{4}$",
                     changelog, re.M)
    assert (DEBIAN / "source" / "format").read_text().strip() == "3.0 (native)"
    rules = (DEBIAN / "rules").read_text()
    assert rules.startswith("#!/usr/bin/make -f\n")
    assert "override_dh_auto_test" in rules and "pytest" in rules
    assert "GPL-3+" in (DEBIAN / "copyright").read_text()
    assert not list(DEBIAN.glob("*.service")) and not list(DEBIAN.glob("*.timer"))
    assert not list(DEBIAN.glob("*.triggers"))


def test_readme_documents_each_change_removal_and_preseed():
    text = " ".join((PKG / "README.md").read_text().split())
    for phrase in (
        "Raye Shade", "Cybersecurity Edition of Raye Linux",
        "Raye Linux 3.0", "official Raye Linux 3.0 base",
        "/etc/sysctl.d/99-raye-security.conf",
        "/etc/systemd/resolved.conf.d/99-raye-security.conf",
        "/etc/audit/rules.d/raye-security.rules",
        "DNSOverTLS=opportunistic", "FallbackDNS=",
        "kernel.kptr_restrict=1", "kernel.perf_event_paranoid=3",
        "wireshark-common wireshark-common/install-setuid boolean false",
        "rkhunter rkhunter/cron_daily_run boolean false",
        "rkhunter rkhunter/cron_db_update boolean false",
        "rkhunter rkhunter/apt_autogen boolean false",
        "aide-common aide/aideinit boolean false",
        "chkrootkit.timer", "dailyaidecheck.timer",
        "/etc/systemd/system/chkrootkit.timer -> /dev/null",
        "/etc/systemd/system/dailyaidecheck.timer -> /dev/null",
        "sudo apt remove raye-security-defaults",
        "never edits a Raye base file",
        "Raye Update", "No ISO reinstall is needed",
    ):
        assert phrase in text, phrase
    assert OLD_BRAND not in text and OLD_OS_NAME not in text


def test_no_firewall_boot_or_snap_commands_in_package():
    scripts = list(DEBIAN.glob("raye-security-defaults.*"))
    texts = {str(path): path.read_text() for path in scripts}
    for path, text in texts.items():
        # strip comments for command scanning
        code = "\n".join(line for line in text.splitlines()
                         if not line.lstrip().startswith("#"))
        for forbidden in ("ufw", "iptables", "nft ", "nmcli", "snapper", "snap ",
                          "update-grub", "update-initramfs", "mokutil",
                          "cryptsetup", "firewall-cmd", "resolvectl"):
            assert forbidden not in code, (path, forbidden)
        assert "/etc/ufw" not in code and "/etc/default/grub" not in code
        assert "/boot" not in code and "initramfs" not in code and "fstab" not in code
        assert "crypttab" not in code and "MOK" not in code
    # the only files changed via dpkg are the five schedule files
    preinst = texts[str(DEBIAN / "raye-security-defaults.preinst")]
    for target in TARGETS:
        assert target in preinst
    assert "snap" not in (FILES / "audit" / "raye-security.rules").read_text().lower()


def test_systemd_timers_are_masked_not_diverted():
    preinst = (DEBIAN / "raye-security-defaults.preinst").read_text()
    code = "\n".join(line for line in preinst.splitlines()
                     if not line.lstrip().startswith("#"))
    assert "/usr/lib/systemd/system" not in code
    assert "chkrootkit.timer" not in code and "dailyaidecheck.timer" not in code
    rules = (DEBIAN / "rules").read_text()
    assert "override_dh_link:" in rules
    for unit in ("chkrootkit.timer", "dailyaidecheck.timer"):
        assert (f"ln -sfn /dev/null debian/raye-security-defaults/"
                f"etc/systemd/system/{unit}") in rules, unit
    postinst = (DEBIAN / "raye-security-defaults.postinst").read_text()
    assert "systemctl stop chkrootkit.timer dailyaidecheck.timer" in postinst
    postrm = (DEBIAN / "raye-security-defaults.postrm").read_text()
    assert "deb-systemd-helper enable chkrootkit.timer" in postrm
    assert "deb-systemd-helper enable dailyaidecheck.timer" in postrm
    # the only diverted files are the three cron jobs, never systemd units
    assert set(TARGETS) == {
        "/etc/cron.daily/rkhunter", "/etc/cron.weekly/rkhunter",
        "/etc/cron.daily/chkrootkit",
    }


def test_scripts_are_well_formed_and_owner_filtered():
    for name in ("preinst", "postinst", "postrm"):
        path = DEBIAN / f"raye-security-defaults.{name}"
        text = path.read_text()
        assert text.startswith("#!/bin/sh\nset -e\n"), name
        assert path.stat().st_mode & stat.S_IXUSR, name
        result = subprocess.run(["sh", "-n", str(path)], capture_output=True, text=True)
        assert result.returncode == 0, f"{name}: {result.stderr}"
    postrm = (DEBIAN / "raye-security-defaults.postrm").read_text()
    assert "python3" not in postrm
    assert OLD_SLUG not in postrm.lower() and OLD_OS_NAME not in postrm
    assert '[ "$kind" = diversion ] && [ "$owner" = "$OWNER" ] || continue' in postrm
    assert "--package \"$OWNER\" --remove" in postrm
    preinst = (DEBIAN / "raye-security-defaults.preinst").read_text()
    assert "already diverted by $owner" in preinst
    assert "--package \"$OWNER\" --add" in preinst


def test_no_setuid_files_in_package():
    for path in PKG.rglob("*"):
        if path.is_file() and not path.is_symlink():
            mode = path.stat().st_mode
            assert not mode & stat.S_ISUID, path
            assert not mode & stat.S_ISGID, path


# ---- maintainer scripts: diversion lifecycle ----

def test_preinst_diverts_automatic_schedule_files(tmp_path):
    root = make_root(tmp_path)
    result = run_script("preinst", "install", root)
    assert result.returncode == 0
    lines = diversions(root)
    assert sorted(lines) == sorted(
        f"diversion of {p} to {p}{SUFFIX} by raye-security-defaults" for p in TARGETS)
    for path, content in VENDOR_CONTENT.items():
        backup = root / (path + SUFFIX).lstrip("/")
        assert backup.read_text() == content
        assert stat.S_IMODE(backup.stat().st_mode) == 0o755
        assert not (root / path.lstrip("/")).exists()
        assert not any("/usr/lib/systemd/system" in line for line in lines)
    for path, content in TIMER_CONTENT.items():
        assert (root / path.lstrip("/")).read_text() == content
    # unrelated vendor config is untouched
    assert (root / "etc/default/rkhunter").read_text() == "CRON_DAILY_RUN=false\n"


def test_full_install_reloads_without_touching_vendor_run_paths(tmp_path):
    root = make_root(tmp_path)
    full_install(root)
    log = read_log(root)
    head = f"chroot [{root}]"
    assert f"{head} [/usr/sbin/sysctl] [--system]" in log
    assert f"{head} [systemctl] [daemon-reload]" in log
    assert f"{head} [systemctl] [stop] [chkrootkit.timer] [dailyaidecheck.timer]" in log
    assert f"{head} [systemctl] [try-reload-or-restart] [systemd-resolved]" in log
    assert f"{head} [/usr/sbin/augenrules] [--load]" in log
    # cron schedule files stay absent; timers stay installed but masked
    for path in TARGETS:
        assert not (root / path.lstrip("/")).exists()
    for unit in ("chkrootkit.timer", "dailyaidecheck.timer"):
        mask = root / "etc/systemd/system" / unit
        assert mask.is_symlink() and os.readlink(mask) == "/dev/null"
    for path, content in TIMER_CONTENT.items():
        assert (root / path.lstrip("/")).read_text() == content
    for _src, dst, _target in LINKS:
        link = root / dst
        assert link.is_symlink() and link.resolve().is_file()
        assert link.resolve().read_text() == (FILES / {
            "etc/sysctl.d/99-raye-security.conf": "sysctl/99-raye-security.conf",
            "etc/systemd/resolved.conf.d/99-raye-security.conf": "resolved/99-raye-security.conf",
            "etc/audit/rules.d/raye-security.rules": "audit/raye-security.rules",
        }[dst]).read_text()


def test_fresh_install_without_vendor_packages(tmp_path):
    root = make_root(tmp_path, vendor=False)
    run_script("preinst", "install", root)
    lines = diversions(root)
    assert len(lines) == len(TARGETS)
    for path in TARGETS:
        assert not (root / (path + SUFFIX).lstrip("/")).exists()
    # dpkg later unpacks the vendor packages: cron files land in the
    # diverted backup, the timer units land at their normal path
    write(root, "/usr/lib/systemd/system/chkrootkit.timer",
          "[Timer]\nOnCalendar=daily\n")
    write(root, "/usr/lib/systemd/system/dailyaidecheck.timer",
          "[Timer]\nOnCalendar=daily\n")
    write(root, "/etc/cron.daily/chkrootkit" + SUFFIX, "#!/bin/sh\n", 0o755)
    unpack_package_files(root)
    run_script("postinst", "configure", root)
    for path in TARGETS:
        assert not (root / path.lstrip("/")).exists()
    for unit in ("chkrootkit.timer", "dailyaidecheck.timer"):
        assert os.readlink(root / "etc/systemd/system" / unit) == "/dev/null"
    clear_log(root)
    remove_package_files(root)
    run_script("postrm", "remove", root)
    assert (root / "usr/lib/systemd/system/chkrootkit.timer").read_text() == \
        "[Timer]\nOnCalendar=daily\n"
    assert stat.S_IMODE((root / "etc/cron.daily/chkrootkit").stat().st_mode) == 0o755
    assert not (root / "etc/cron.daily/rkhunter").exists()
    assert all("raye-security-defaults" not in line for line in diversions(root))
    for unit in ("chkrootkit.timer", "dailyaidecheck.timer"):
        assert not (root / "etc/systemd/system" / unit).exists()
    log = read_log(root)
    head = f"chroot [{root}]"
    assert f"{head} [deb-systemd-helper] [enable] [chkrootkit.timer]" in log
    assert f"{head} [deb-systemd-helper] [enable] [dailyaidecheck.timer]" in log


def test_postinst_skips_optional_tools_when_absent_or_fail(tmp_path):
    root = make_root(tmp_path, systemd=False, tools=False)
    run_script("preinst", "install", root)
    unpack_package_files(root)
    result = run_script("postinst", "configure", root)
    assert result.returncode == 0
    assert read_log(root) == []

    root2 = make_root(tmp_path, name="root2")
    run_script("preinst", "install", root2)
    unpack_package_files(root2)
    result = run_script("postinst", "configure", root2,
                        extra_env={"PKG_STUB_FAIL": "1"})
    assert result.returncode == 0
    assert len(read_log(root2)) >= 5


def test_upgrade_preserves_new_vendor_backup_and_restore_uses_it(tmp_path):
    root = make_root(tmp_path)
    full_install(root)
    new_timer = "[Timer]\nOnCalendar=weekly\n"
    new_cron = "#!/bin/sh\n# upgraded vendor cron\n"
    write(root, "/usr/lib/systemd/system/chkrootkit.timer", new_timer)
    write(root, "/etc/cron.daily/rkhunter" + SUFFIX, new_cron, 0o755)
    clear_log(root)
    result = run_script("preinst", "upgrade", root)
    assert result.returncode == 0
    assert read_log(root) == []
    assert (root / "usr/lib/systemd/system/chkrootkit.timer").read_text() == new_timer
    assert (root / ("/etc/cron.daily/rkhunter" + SUFFIX).lstrip("/")).read_text() == new_cron
    # a vendor upgrade also unpacks a new timer unit over the existing one
    write(root, "/usr/lib/systemd/system/dailyaidecheck.timer", "[Timer]\nOnCalendar=weekly\n")
    unpack_package_files(root)
    run_script("postinst", "configure", root)
    clear_log(root)
    remove_package_files(root)
    run_script("postrm", "purge", root)
    assert (root / "usr/lib/systemd/system/chkrootkit.timer").read_text() == new_timer
    assert (root / "etc/cron.daily/rkhunter").read_text() == new_cron
    assert all("raye-security-defaults" not in line for line in diversions(root))


def test_preinst_refuses_foreign_diversion(tmp_path):
    root = make_root(tmp_path)
    subprocess.run(
        ["dpkg-divert", "--root", str(root), "--package", "other-pkg", "--add",
         "--rename", "--divert", "/etc/cron.daily/rkhunter.other",
         "/etc/cron.daily/rkhunter"], check=True, capture_output=True)
    result = run_script("preinst", "install", root, check=False)
    assert result.returncode != 0
    assert "already diverted by other-pkg" in result.stderr
    lines = diversions(root)
    assert len(lines) == 1 and "other-pkg" in lines[0]
    assert (root / "etc/cron.daily/rkhunter.other").read_text() == \
        VENDOR_CONTENT["/etc/cron.daily/rkhunter"]
    assert not (root / ("/etc/cron.daily/rkhunter" + SUFFIX).lstrip("/")).exists()
    assert not (root / ("/etc/cron.weekly/rkhunter" + SUFFIX).lstrip("/")).exists()


def test_preinst_keeps_leftover_backup_when_diversion_db_was_lost(tmp_path):
    root = make_root(tmp_path, vendor=False)
    target = "/etc/cron.daily/rkhunter"
    write(root, target + SUFFIX, "precious vendor backup\n", 0o755)
    write(root, target, "user managed script\n", 0o755)
    result = run_script("preinst", "install", root)
    assert result.returncode == 0
    assert (root / (target + SUFFIX).lstrip("/")).read_text() == "precious vendor backup\n"
    assert (root / target.lstrip("/")).read_text() == "user managed script\n"
    assert any(
        line == f"diversion of {target} to {target}{SUFFIX} by raye-security-defaults"
        for line in diversions(root))


def test_postrm_remove_and_purge_restore_originals_and_keep_foreign(tmp_path):
    root = make_root(tmp_path)
    full_install(root)
    subprocess.run(
        ["dpkg-divert", "--root", str(root), "--package", "other-pkg", "--add",
         "--divert", "/usr/lib/raye/foreign.raye", "/usr/lib/raye/foreign"],
        check=True, capture_output=True)
    remove_package_files(root)
    clear_log(root)
    assert run_script("postrm", "remove", root).returncode == 0
    for path, content in VENDOR_CONTENT.items():
        active = root / path.lstrip("/")
        assert active.read_text() == content
        assert stat.S_IMODE(active.stat().st_mode) == 0o755
        assert not (root / (path + SUFFIX).lstrip("/")).exists()
    for path, content in TIMER_CONTENT.items():
        assert (root / path.lstrip("/")).read_text() == content
    assert not (root / "etc/systemd/system/chkrootkit.timer").exists()
    assert not (root / "etc/systemd/system/dailyaidecheck.timer").exists()
    lines = diversions(root)
    assert all("raye-security-defaults" not in line for line in lines)
    assert any("other-pkg" in line for line in lines)
    log = read_log(root)
    head = f"chroot [{root}]"
    assert f"{head} [/usr/sbin/sysctl] [--system]" in log
    assert f"{head} [systemctl] [daemon-reload]" in log
    assert f"{head} [deb-systemd-helper] [enable] [chkrootkit.timer]" in log
    assert f"{head} [deb-systemd-helper] [enable] [dailyaidecheck.timer]" in log
    assert f"{head} [/usr/sbin/augenrules] [--load]" in log
    # idempotent: running postrm again changes nothing and still succeeds
    assert run_script("postrm", "purge", root).returncode == 0
    assert run_script("postrm", "remove", root).returncode == 0
    assert any("other-pkg" in line for line in diversions(root))
    for path, content in VENDOR_CONTENT.items():
        assert (root / path.lstrip("/")).read_text() == content


@pytest.mark.parametrize("action", ["abort-install", "disappear"])
def test_postrm_abort_restores_files_without_reloading(tmp_path, action):
    root = make_root(tmp_path, name="root-" + action)
    run_script("preinst", "install", root)
    clear_log(root)
    result = run_script("postrm", action, root)
    assert result.returncode == 0
    assert read_log(root) == []
    for path, content in VENDOR_CONTENT.items():
        assert (root / path.lstrip("/")).read_text() == content
    assert diversions(root) == []


def test_postrm_without_backup_uses_no_rename_fallback(tmp_path):
    root = make_root(tmp_path, vendor=False)
    for path in TARGETS:
        subprocess.run(
            ["dpkg-divert", "--root", str(root), "--package",
             "raye-security-defaults", "--add", "--rename", "--divert",
             path + SUFFIX, path], check=True, capture_output=True)
        write(root, path, "generated\n")
    result = run_script("postrm", "remove", root)
    assert result.returncode == 0
    assert diversions(root) == []
    for path in TARGETS:
        assert not (root / path.lstrip("/")).exists()
    log = read_log(root)
    head = f"chroot [{root}]"
    assert f"{head} [/usr/sbin/sysctl] [--system]" in log
    assert f"{head} [systemctl] [daemon-reload]" in log
    assert not any("deb-systemd-helper" in line for line in log)


def test_postrm_without_optional_tools_still_restores(tmp_path):
    root = make_root(tmp_path, systemd=False, tools=False)
    run_script("preinst", "install", root)
    remove_package_files(root)
    clear_log(root)
    result = run_script("postrm", "purge", root)
    assert result.returncode == 0
    assert read_log(root) == []
    for path, content in VENDOR_CONTENT.items():
        assert (root / path.lstrip("/")).read_text() == content
    assert diversions(root) == []
