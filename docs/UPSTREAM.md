# Raye Shade upstream requirements

Raye Shade is the **Cybersecurity Edition of Raye Linux**, implemented as
independent add-on packages for the official **Raye Linux 3.0** base. This
file separates what is already complete inside `Raye-Linux/security`, what
requires Raye maintainers / upstream repositories, and what is optional.

No upstream repository has been modified by this work.

## Completed inside `Raye-Linux/security`

- Four separate Debian source packages with independent versions and
  tests: `raye-security`, `raye-security-audit`, `raye-security-defaults`,
  `raye-security-branding`.
- `raye-security-branding` matches the actual `raye-theme 1.0.30`
  architecture: Plymouth hook/protocol/strings, GRUB theme/classes and
  drop-in ordering, SDDM theme/config ordering, unique `raye-shade-*`
  paths, and **no** modification or diversion of `raye-release` files.
- `raye-security-defaults` owns only its own drop-ins/symlinks, cron
  diversions and `/dev/null` timer masks; it does not touch base files or
  pin base package versions.
- `image/build-packages.sh` builds selected packages only, runs their own
  tests, reuses cached `.deb` outputs for unchanged source trees and emits
  only the selected packages' `.deb` files and checksums.
- `config/` package list and debconf preseed; this documentation; tests
  and validation scripts.

## Required from Raye maintainers (needed for publication / new images)

### `Raye-Linux/packages` (published archive — maintainer action)

The official Raye archive already provides the update mechanism: its
`dists/{resolute,resolute-public-beta,resolute-beta,resolute-dev}` suites
are signed by the Raye archive key, `Origin: Raye`, and read by every Raye
Linux 3.0 system through `/etc/apt/sources.list.d/raye.sources`.

- **Required action:** publish Raye Shade `.deb` files into that archive
  (same `Origin: Raye`, `Components: main`, existing four suites/channels
  and signing key), using the maintainers' signing key, R2 mirror and
  GitHub Pages mirror. The Security repository has no signing key or
  mirror credentials and does not publish anything.
- **No source change** to `Raye-Linux/packages` is needed; it is the
  published mirror updated by the maintainers' publish tools.

### `Raye-Linux/iso` (small upstream changes, maintainer review)

1. **Incremental add-on publishing in `tools/publish-repo`.**
   Today `publish-repo --debs DIR` replaces the whole suite package set and
   `--from-suite` promotes a whole suite. Publishing only a changed Raye
   Shade package without rebuilding the base requires a merge/add mode, for
   example `publish-repo --add-debs DIR --suite resolute-dev`:
   - start from every package currently named by the suite's `Packages`
     index (preserving all base packages and their exact files);
   - merge in the given new/rebuilt add-on `.deb`s, rejecting a version
     already published with different contents (same rule as today);
   - keep existing retired-version grace, channel carry-over, signing and
     audit rules;
   - document the add-on release flow in `tools/publishing.md`: add-on
     update → Dev suite (`--add-debs`) → existing `--from-suite`
     promotion Dev → Beta → Public Beta → Stable → `publish-mirrors`.
   - The same publish tools must then update `Raye-Linux/packages` and the
     R2 mirror, as for base packages.
2. **Overlay/edition hook for new installation images in `build.sh`.**
   Needed only when building a **new Raye Shade installation image**, never
   for routine package updates:
   - accept an overlay directory (e.g. `RAYE_OVERLAY=DIR`);
   - load `overlay/preseed/*.preseed` with `debconf-set-selections` inside
     the image before `install_system()` runs `apt-get install`;
   - append the package names from `overlay/packages.list` to the install
     transaction (from the official signed archive, or from local
     `overlay/debs/*.deb` via a temporary local repo — never as a
     persistent extra apt source), so `dpkg-query` writes them into
     `casper/filesystem.manifest`;
   - keep kernel, boot chain logic, installer, desktop, Raye Update,
     Snapper and release signing untouched.
   Our `config/` directory is already shaped as that overlay directory
   (`packages/raye-security.list`, `preseed/raye-security.preseed`), and
   `image/build-packages.sh` produces `debs/`, `SHA256SUMS` and an
   `overlay/` copy of it.

### `Raye-Linux/update` (no mandatory change)

Verified against `origin/dev` `raye-update 3.0.0~alpha4`, which the current
Raye Linux 3.0 stable archive ships:

- `classify()` maps origins whose first component is `Raye` to the system
  kind (never `app`), so `is_store_app()` does not hand Raye Shade packages
  to the Store.
- `offline_names()` with `RAYE_IS_SYSTEM = True` adds every pending update
  from a `Raye:` origin to the restart-installed system update set. Raye
  Shade packages published in the official Raye archive therefore update
  through the normal Raye Update check/download/restart flow, alongside
  official Raye base updates, with no Raye Update modification.
- The `Raye-Linux` Insider channel mechanism reads the same archive's four
  suites, so add-on packages inherit the user's channel automatically.

Optional maintainer decision (not required): `RAYE_IS_SYSTEM` currently
marks *all* packages from the Raye archive as restart-installed. If
maintainers want specific non-boot add-ons (for example
`raye-security-audit` or `raye-security-defaults`) to install in use while
`raye-security-branding` waits for restart, that would need an explicit
upstream allowlist/policy change in `Raye-Linux/update`, with tests. No
such change is proposed here.

### `Raye-Linux/theme` (no mandatory change)

`raye-security-branding` is adapted to the actual `raye-theme 1.0.30`
sources (merged as `49f5542`): identical boot protocol keys (15),
translation keys (45), strings key sets (39 per language), initramfs hook
layout, Plymouth alternative priority 300 above Raye's 200, GRUB classes
(`raye`/`os`), SDDM config ordering after `sddm-theme-raye.conf`, and
unique `raye-shade` paths. It does not modify any Raye theme file.

Optional (not required): a generic edition/theme extension hook in
`Raye-Linux/theme` could let an add-on override only the boot lockup
instead of carrying its own adapted theme script. Until then the Raye Shade
package tracks `raye-theme` releases inside `Raye-Linux/security`.

## Optional future upstream items

- `Raye-Linux/iso` `packages/raye-base/release/grub/05_raye_boot_picture`
  hardcodes `/usr/share/plymouth/themes/raye/background.png` for the early
  GRUB background, and `11_raye_safe_graphics` hardcodes the title
  `"Raye Linux (safe graphics)"`. Raye Shade intentionally keeps
  `GRUB_DISTRIBUTOR="Raye Linux"` and does not override Raye's GRUB
  wording, so these stay official Raye labels. A generic upstream hook
  could make them follow the active theme/distributor if maintainers later
  want the early picture/safe-graphics entry to show Raye Shade branding.
- `Raye-Linux/settings` / `raye-release` could display the add-on identity
  from `/usr/lib/raye-shade/raye-shade-release` in About/version pages.
  Not required for Raye Shade to function; base `os-release` stays
  untouched.

## Decisions for Raye maintainers

1. Approve add-on publishing into the official Raye archive and the
   incremental `publish-repo` merge mode (or an equivalent maintainer-run
   publish path).
2. Approve the generic overlay/edition hook in `Raye-Linux/iso` for new
   installation images.
3. Confirm Raye Shade packages follow all four Insider suites with
   independent versions.
4. Confirm the restart-install policy for Raye-origin packages is
   acceptable for all Raye Shade add-ons (default) or define an upstream
   exception list.
5. Confirm whether future early-GRUB/safe-graphics/About labels need the
   optional upstream hooks above.
