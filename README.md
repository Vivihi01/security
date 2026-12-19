# RiftOS / Raye Linux Security

**RiftOS** is the cybersecurity edition of [Raye Linux](https://github.com/Raye-Linux).
Built on Raye Linux (Ubuntu 26.04 LTS, no Snap), it adds what a security
workstation needs: a curated tool set, a local read-only audit helper,
reversible hardening defaults, and RiftOS edition branding — while Raye keeps
its kernel, boot chain, installer, desktop, firewall, encryption, snapshots
and Raye Update.

RiftOS is a thin edition layer, not a new distribution. Technical identity
stays Raye's (`ID=raye`, `raye-*` package names, update paths, `raye:*` boot
protocol) so every Raye tool keeps working; the visible edition identity is
RiftOS, shown with the supplied no-background logo and the RiftOS cyan/blue
palette across boot, sign-in, desktop and edition wording.

## Packages

| Package | What it does |
|---|---|
| `raye-security` | Metapackage depending on the exact default tool set from `docs/PLAN.md` §2 plus `raye-security-audit`. Changes no system settings and does not depend on `raye-security-defaults`. |
| `raye-security-audit` | Python 3 standard-library, read-only local security report (text/JSON, atomic mode-0600 `--output`, secret redaction, optional on-demand rkhunter/chkrootkit/lynis/clamscan/debsums/aide runners). No daemon, no auto-fix, no telemetry. |
| `raye-security-defaults` | Reversible owned drop-ins: low-impact sysctl hardening, opportunistic DoT with an empty `FallbackDNS=`, conservative local auditd watch rules, and Ubuntu's automatic rkhunter/chkrootkit/AIDE schedules disabled via owner-filtered diversions. Firewall, Wi-Fi privacy, Secure Boot, LUKS/TPM, Snapper and Raye Update are never changed. |
| `raye-security-branding` | RiftOS identity: Plymouth boot screen (supplied no-background logo, **RiftOS**, **Cybersecurity Edition**, tagline **The cybersecurity edition of Raye Linux**), GRUB theme, SDDM sign-in theme, icons, wallpapers and `os-release`/`lsb-release`/`issue`/motd wording generated from `raye-release`'s originals while preserving `ID=raye`. Removable, restoring Raye's files and boot screen. |

Every package is a Debian source package with `debian/changelog` and tests
run by `debian/rules`. Optional/Store tools are not part of the default set.

## How it is built

- `packages/` — the Debian packages above, self-contained with tests.
- `branding/` — the supplied master logo (`branding/rayelinixde.png`) and
  `branding/generate.py`, which generates every RiftOS image asset from it
  with the RiftOS palette and Inter (SIL OFL) text; generated assets live in
  `packages/raye-security-branding/assets/`.
- `config/` — the `Raye-Linux/iso` overlay: package list
  (`config/packages/raye-security.list`) and debconf preseed
  (`config/preseed/raye-security.preseed`).
- `image/` — `image/build-packages.sh`, which builds and tests the overlay `.deb`s,
  plus `overlay-hook.md` / `README.md` describing the small generic overlay
  hook needed upstream in [`Raye-Linux/iso`](https://github.com/Raye-Linux/iso).
  The image recipe does not fork or vendor the base ISO build; image
  publication is blocked until that hook lands or maintainers approve an
  equivalent.
- `docs/` — `PLAN.md` with the tool list, hardening choices, branding and
  release gates.

## Requirements

- Ubuntu 26.04 (`resolute`) archive packages only; no Snap, PPA, vendor apt
  source or install script; no code/config/branding copied from other
  distributions. Boot themes adapted from Raye's own GPL-3.0-or-later theme
  keep the `raye:*` protocol and carry attribution.
- No secrets, tokens, private keys or test secrets in the repository, packages
  or reports.
- Updates reach users through the same Raye Update channels: Dev, Beta,
  Public Beta, Stable.

## Contributing

Work happens on the `dev` branch. Open pull requests against
`Raye-Linux/security:dev`, one topic per pull request, with tests where it
makes sense. See the Raye handbook:
https://github.com/Raye-Linux/handbook

## License

GPL-3.0-or-later, like the rest of Raye Linux.
