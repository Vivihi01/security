# Raye Shade add-on image recipe

Raye Shade is the **Cybersecurity Edition of Raye Linux**, built as
independent add-on packages on top of the official **Raye Linux 3.0** base.
Raye Linux remains the only underlying OS. The base is not forked,
rebuilt or duplicated for Raye Shade.

## Incremental package builds

`image/build-packages.sh` builds only the packages named on its command
line, runs each package's own tests through `dpkg-buildpackage`, caches
the resulting `.deb` by deterministic source-tree fingerprint (an
unchanged package is reused without running `dpkg-buildpackage` again),
and writes only the selected `.deb` files plus `SHA256SUMS`:

```sh
image/build-packages.sh raye-security-branding
image/build-packages.sh raye-security-audit
image/build-packages.sh raye-security-defaults
image/build-packages.sh raye-security
image/build-packages.sh all
```

Options: `--out DIR` (default `image/out` or `$OUT_DIR`), `--cache DIR`
(default `OUT_DIR/cache`), `--force`, `--list`, `--help`.

A change to one add-on never rebuilds the base OS, an ISO or the other
add-ons. The script produces `OUT_DIR/debs/*.deb`, `OUT_DIR/SHA256SUMS` and
`OUT_DIR/overlay/{packages.list,preseed/,README.overlay.md}` for the
maintainers' publish/image workflow.

## Update architecture (no ISO reinstall for routine updates)

- **Official Raye Linux base updates** (3.0.1, 3.0.2 and later stable
  releases, plus Ubuntu security updates) arrive through the normal
  official Raye archive and Ubuntu sources using Raye Update. Raye Shade
  packages have no version pin on `raye-release`/`raye-base` and never
  modify `raye-release` identity files.
- **Raye Shade add-on updates** use the same official Raye archive and
  Raye Update mechanism, subject to maintainer approval: each package is
  versioned independently and, once its changed `.deb` is published into
  the official archive (`Origin: Raye`, same suites/channels and signing
  key), Raye Update treats it as a normal system update. Only the affected
  package changes. The audit against `raye-update 3.0.0~alpha4` confirmed
  that packages from the Raye archive are system updates (not Store apps)
  and install at restart.
- **Full ISO builds are only for new installation images**, using the
  overlay package list and preseed through an upstream `Raye-Linux/iso`
  hook. See `overlay-hook.md` and `docs/UPSTREAM.md`.

## What the add-on set adds

- **Tools** (`raye-security`): the exact default Ubuntu 26.04 archive tool
  set plus `raye-security-audit` and an unversioned `raye-release`
  dependency. No Snap, PPA, third-party apt source, optional tools,
  `clamd`/on-access scanner or system setting changes.
- **Audit helper** (`raye-security-audit`): read-only local report, JSON or
  text, atomic mode-0600 output, secret redaction, optional on-demand
  scanners.
- **Defaults** (`raye-security-defaults`): reversible sysctl hardening,
  opportunistic DoT with empty `FallbackDNS=`, conservative local auditd
  rules with `raye-shade-*` keys, automatic rkhunter/chkrootkit cron
  diversions and chkrootkit/AIDE timer masks. No firewall, Wi-Fi, boot
  logic, Secure Boot/MOK, LUKS/TPM, Snapper or Raye Update changes.
- **Branding** (`raye-security-branding`): Raye Shade identity metadata,
  Plymouth boot screen and initramfs hook adapted from `raye-theme 1.0.30`,
  GRUB theme/drop-in, SDDM theme/config, icons and wallpapers with unique
  `raye-shade-*` paths. It does not touch any `raye-release` file.

## Current upstream blockers

New-image overlay support and incremental add-on publishing in
`Raye-Linux/iso`, official archive publication by the maintainers, and
the archive signing key/mirror/release-destination decisions are still
required; they are listed with exact proposals in `docs/UPSTREAM.md`.
