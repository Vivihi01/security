# raye-security-defaults

Reversible system defaults for **Raye Shade**, the **Cybersecurity Edition
of Raye Linux**, built as an add-on on top of the official Raye Linux 3.0
base. Installed by the Raye Shade add-on set/image and optional on a normal
Raye Linux 3.0 installation. It only adds its own drop-ins,
diversions and timer masks; it never edits a Raye base file (including
`raye-release`'s identity files), firewall setting, Wi-Fi privacy, Secure
Boot, the kernel, LUKS/TPM, Snapper or Raye Update.

## What it changes

| File (symlink in `/etc`) | Real file in `/usr/lib/raye-security-defaults/` | Effect |
|---|---|---|
| `/etc/sysctl.d/99-raye-security.conf` | `sysctl.d/99-raye-security.conf` | `kernel.kptr_restrict=1`, `kernel.dmesg_restrict=1`, `kernel.perf_event_paranoid=3`, `fs.suid_dumpable=0`, `fs.protected_hardlinks=1`, `fs.protected_symlinks=1`, `fs.protected_fifos=2`, `fs.protected_regular=2`. Never `kptr_restrict=2`, never a higher `ptrace_scope`, never disabling user namespaces or BPF. Does not overlap Raye's `/usr/lib/sysctl.d/90-raye-network.conf`. |
| `/etc/systemd/resolved.conf.d/99-raye-security.conf` | `resolved.conf.d/99-raye-security.conf` | `DNSOverTLS=opportunistic` and an empty `FallbackDNS=` (no hard-coded public resolvers, no strict mode, DHCP/local names/captive portals/VPN DNS stay in control). |
| `/etc/audit/rules.d/raye-security.rules` | `audit/rules.d/raye-security.rules` | Local `-w ... -p wa -k raye-shade-*` watches on account, sudo, PAM and login configuration that exists on the Raye/Ubuntu 26.04 base. No syscall rules, no `-e 2`, no remote plugin. |

The drop-ins are non-conffile symlinks to owned files, so `apt remove`
deletes them (and `apt purge` has nothing left behind). Users who want to
customise behaviour can add their own higher-priority drop-in or replace a
symlink; removing the package never touches such user files.

### Automatic rkhunter, chkrootkit and AIDE schedules

Ubuntu 26.04 ships the cron jobs `/etc/cron.daily/rkhunter`,
`/etc/cron.weekly/rkhunter` and `/etc/cron.daily/chkrootkit`, and the
systemd timers `chkrootkit.timer` and `dailyaidecheck.timer`. In `preinst`,
`raye-security-defaults` registers owner-filtered `dpkg-divert` entries
moving the three cron files to `<path>.raye-security-disabled` in the same
directory: `run-parts` ignores names with a dot, and vendor package upgrades
keep unpacking into the backup, so upgrades cannot silently re-enable the
cron jobs. The two systemd timers are masked the Debian way with package
symlinks `/etc/systemd/system/chkrootkit.timer -> /dev/null` and
`/etc/systemd/system/dailyaidecheck.timer -> /dev/null`; no systemd unit is
diverted, vendor `deb-systemd-helper unmask` leaves masks without its own
state file alone, and dpkg removes the masks on package removal. AIDE gets
no baseline database. `raye-security-audit` runs these tools on demand.

### Image preseed values

The Security image feeds `config/preseed/raye-security.preseed` to
`debconf-set-selections` before `apt`:

```
wireshark-common wireshark-common/install-setuid boolean false
rkhunter rkhunter/cron_daily_run boolean false
rkhunter rkhunter/cron_db_update boolean false
rkhunter rkhunter/apt_autogen boolean false
aide-common aide/aideinit boolean false
```

So non-superuser packet capture stays off (no user is added to the
`wireshark` group), rkhunter's daily/weekly jobs and APT auto-update stay off
even if a job is later re-enabled by the user, and aide-common asks nothing
and creates no baseline.

## Removal and reversibility

```sh
sudo apt remove raye-security-defaults
```

`postrm` restores every file diverted by this package (owner-filtered; other
packages' diversions are untouched), removes the drop-in symlinks, owned
files and timer masks (dpkg), reloads `sysctl --system`, `augenrules --load`
when auditd is present, reloads systemd and re-enables the restored Ubuntu
timers with `deb-systemd-helper enable` when systemd is running. Services
that are stopped or absent never make installation or removal fail.

## Updates and base compatibility

`raye-security-defaults` has its own `debian/changelog`, is versioned
independently from the other Raye Shade packages and depends only on an
unversioned `raye-release`: official Raye Linux 3.0 stable updates (such as
3.0.1, 3.0.2 and later) and Ubuntu security updates arrive normally through
Raye Update without pinning a base package version. No ISO reinstall is
needed for routine updates; when published in the official Raye archive,
only the changed package is offered by Raye Update.

## Build and tests

```sh
dpkg-buildpackage -b -us -uc
```

`tests/` checks the drop-in contents and policy limits, metadata, symlink
layout, and the full diversion/mask lifecycle (install, vendor upgrade,
removal, purge, abort, foreign-owner guard, lost diversion database) on
synthetic roots with real `dpkg-divert` and stubbed `chroot`/system tools.
