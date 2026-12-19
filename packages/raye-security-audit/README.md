# raye-security-audit

Read-only local security report for **Raye Shade**, the Cybersecurity
Edition of Raye Linux, written with the Python 3 standard library only. No
daemon, no automatic run, no auto-fix, no telemetry. It complements the
official Raye Linux 3.0 base without changing any system setting.

```sh
raye-security-audit                  # human-readable report on stdout
raye-security-audit --json           # machine-readable JSON
raye-security-audit --output report.txt   # atomic write, mode 0600
raye-security-audit --run rkhunter --run debsums
raye-security-audit --run clamscan --target /home/user/Downloads
```

## What it checks (read-only)

- operating system identity from `os-release` (confirms the official
  `ID=raye` base identity and reports the optional Raye Shade add-on
  metadata at `/usr/lib/raye-shade/raye-shade-release`);
- Secure Boot EFI variable (`enabled`, `disabled`, `unavailable`);
- TPM presence (`/sys/class/tpm`, `/dev/tpm0`);
- disk encryption from `/proc/mounts` and `/etc/crypttab`;
- ufw state (`ufw status`, read-only);
- listening TCP/UDP sockets (`ss -lntup`, parsed into loopback vs exposed);
- AppArmor (`aa-status`, or the kernel parameter under the inspected root);
- package list freshness (newest APT stamp under the inspected root);
- automatic rkhunter/chkrootkit/AIDE schedules that are still active vs
  disabled by `raye-security-defaults`;
- which of the 47 default security tool packages are detectable.

Missing tools and optional features are reported as information, never as
a crash. Nothing is changed, deleted, quarantined or enabled.

## On-demand scanners

`rkhunter`, `chkrootkit`, `lynis`, `clamscan`, `debsums` and `aide` only run
when requested with `--run NAME` (repeatable). `clamscan` needs a `--target
PATH`; `aide` is skipped until a baseline database exists at
`/var/lib/aide/aide.db` (initialize deliberately with `aideinit`). Scanner
output is bounded (`--max-output`, default 64 KiB), timed out
(`--timeout`, default 600 s), and captured without a shell. A non-zero
scanner exit code is reported with its output and the helper still exits 0
(false positives are expected). Scanner output can contain secrets, so
passwords, tokens, keys, URL credentials and private-key blocks are redacted
before anything is stored or printed.

## Privacy and output safety

- No network access at all; no telemetry.
- The only file the helper writes is the optional `--output FILE`, written
  atomically via a same-directory temporary file and `os.replace`, with
  permissions `0600`. Symlink output paths and non-regular output targets
  are refused.
- Human-readable messages use the standard `gettext` lookup so translations
  can be added without changing the report structure.
- `--root DIR` inspects files under another root (used by the tests with
  synthetic fixtures); external commands come from `PATH`, so tests stub
  `ufw`, `ss`, `aa-status`, `sysctl` and the scanners.

## Tests

`debian/rules` runs the pytest suite in `tests/` with synthetic sysroots
and stubbed commands only; no host state is read or written.
