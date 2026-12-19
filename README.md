# Raye Shade

**Raye Shade** is the **Cybersecurity Edition of Raye Linux**, built as
independent add-on packages on top of the official **Raye Linux 3.0** base.
Raye Linux remains the only underlying OS.

Raye Shade does not fork Raye, rebuild its kernel or replace its boot chain.
The official Raye Linux base keeps its identity files (`os-release`,
`lsb-release`, `issue`, `issue.net`, `motd/10-help-text` and their symlinks)
untouched, and base updates continue to arrive through Raye Update. Raye
Shade only adds its own tools, defaults, branding, themes, icons, wallpapers
and metadata under unique `raye-shade-*` names, with independent package
versions.

## Packages

| Package | What it does |
|---|---|
| `raye-security` | Metapackage depending on the exact default security tool set from `docs/PLAN.md` §2, `raye-security-audit` and an unversioned `raye-release`. Changes no system settings and does not depend on `raye-security-defaults`. |
| `raye-security-audit` | Python 3 standard-library, read-only local security report (text/JSON, atomic mode-0600 `--output`, secret redaction, optional on-demand rkhunter/chkrootkit/lynis/clamscan/debsums/aide runners). No daemon, no auto-fix, no telemetry. |
| `raye-security-defaults` | Reversible owned drop-ins: low-impact sysctl hardening, opportunistic DoT with an empty `FallbackDNS=`, conservative local auditd watch rules using `raye-shade-*` keys, and Ubuntu's automatic rkhunter/chkrootkit/AIDE schedules disabled via owner-filtered cron diversions and `/dev/null` timer masks. Firewall, Wi-Fi privacy, Secure Boot, LUKS/TPM, Snapper, Raye base files and Raye Update are never changed. |
| `raye-security-branding` | Raye Shade branding add-on: add-on identity metadata at `/usr/lib/raye-shade/raye-shade-release`, Plymouth boot screen (supplied no-background logo, **Raye Shade**, **Cybersecurity Edition of Raye Linux** directly underneath, tagline **The cybersecurity edition of Raye Linux**), GRUB theme selected by `/etc/default/grub.d/70-raye-shade-theme.cfg` (no `GRUB_DISTRIBUTOR` override), SDDM sign-in theme selected by `/etc/sddm.conf.d/zz-raye-shade-branding.conf`, icons and wallpapers, adapted to `raye-theme 1.0.30` with unique `raye-shade-*` paths. It never ships, modifies or diverts any `raye-release` file and is removable. |

Every package is a Debian source package with its own `debian/changelog`,
independent version and tests run by `debian/rules`. No package pins the
Raye base to 3.0.0 or to a specific `raye-base`/`raye-release` version.

## How it is built and updated

- `packages/` — the four Debian packages, self-contained with tests.
- `branding/` — the supplied master logo (`branding/rayelinixde.png`) and
  `branding/generate.py`, which generates every Raye Shade image asset with
  the Raye Shade cyan/blue palette and Inter (SIL OFL) text; generated assets
  live in `packages/raye-security-branding/assets/`.
- `config/` — the image-time overlay inputs: package list
  (`config/packages/raye-security.list`) and debconf preseed
  (`config/preseed/raye-security.preseed`).
- `image/` — `image/build-packages.sh` builds only selected add-on
  packages, runs their tests, reuses cached `.deb` results for unchanged
  sources and emits only their `.deb`s and checksums. `image/README.md` and
  `image/overlay-hook.md` describe the image hook for **new installation
  images only**.
- `docs/UPSTREAM.md` — exact upstream changes needed in `Raye-Linux/iso`,
  `Raye-Linux/update`, `Raye-Linux/theme` and `Raye-Linux/packages`, and
  which decisions belong to the Raye maintainers.
- `docs/PLAN.md` — the tool list, hardening choices, branding, update
  architecture and release gates.

### Normal updates, no ISO reinstall

- **Raye Linux base updates** (3.0.1, 3.0.2 and later stable releases plus
  Ubuntu security updates) come from the official Raye archive and Ubuntu
  sources through Raye Update. Raye Shade add-ons do not block them.
- **Raye Shade package updates** are published as normal packages in the
  official Raye archive (`Origin: Raye`, same suites/channels and signing
  key), subject to maintainer approval. Current Raye Update (`3.0.0~alpha4`)
  treats packages from that archive as system updates (never Store apps),
  so only the affected Raye Shade package is offered and installed at
  restart, with no base rebuild and no ISO reinstall.
- `Raye-Linux/update` needs **no mandatory code change** for this design.
  The one required upstream publishing extension is an incremental merge
  mode in `Raye-Linux/iso/tools/publish-repo` (or a maintainer-run
  equivalent), plus a generic overlay hook in `Raye-Linux/iso` for new
  installation images. No upstream repository has been modified here.

## Requirements

- Official Raye Linux 3.0 base (Ubuntu 26.04 `resolute` archive packages
  only); no Snap, PPA, vendor apt source or install script; no
  code/config/branding copied from other distributions. Boot themes adapted
  from Raye's own GPL-3.0-or-later `raye-theme 1.0.30` keep the `raye:*`
  protocol and carry attribution in `debian/copyright`.
- No secrets, tokens, private keys or test secrets in the repository,
  packages or reports.

## Contributing

Work happens on the `dev` branch. Open pull requests against
`Raye-Linux/security:dev`, one topic per pull request, with tests where it
makes sense. See the Raye handbook:
https://github.com/Raye-Linux/handbook

## License

GPL-3.0-or-later, like the rest of Raye Linux.
