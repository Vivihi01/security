# Overlay hook contract for `Raye-Linux/iso`

Raye Shade is the Cybersecurity Edition of Raye Linux, delivered as
independent add-on packages on top of the official Raye Linux 3.0 base.
This repository does not fork `Raye-Linux/iso` and does not copy its build
scripts. `docs/UPSTREAM.md` has the full upstream requirement list; this
file describes the overlay leaf used when building a **new installation
image** (routine package updates do not use it).

## Overlay directory

`image/build-packages.sh` writes this layout under `OUT_DIR/overlay/`
(alongside `OUT_DIR/debs/` and `OUT_DIR/SHA256SUMS`):

```
overlay/
  packages.list              # config/packages/raye-security.list
  preseed/*.preseed          # config/preseed/raye-security.preseed
  README.overlay.md          # this contract
```

## Proposed generic hook in `Raye-Linux/iso`

Passed as `RAYE_OVERLAY=/path/to/overlay` (name is the ISO maintainers'
choice). Inside the existing build flow, for a new image only:

1. Validate `overlay/packages.list` (one package name per line, `#`
   comments and blank lines ignored).
2. Run `debconf-set-selections` on every `overlay/preseed/*.preseed` file
   inside the image before `install_system()` runs `apt-get install`, with
   `DEBIAN_FRONTEND=noninteractive`.
3. Add the package names from `overlay/packages.list` to the existing
   `apt-get install` transaction (from the official signed Raye archive
   after publication, or from local `overlay/debs/*.deb` through a
   temporary local apt repository that is removed before `clean_image`).
   Never add a persistent PPA, Snap or third-party apt source.
4. The installed packages are automatically recorded in
   `casper/filesystem.manifest` by `dpkg-query`.
5. Keep the base kernel, boot-chain logic, installer, desktop, Raye
   Update, snapshots, recovery, signing and release process unchanged.

The hook must not download prebuilt binaries, run vendor install scripts,
edit base files in place or copy base ISO scripts into this repository.

## Incremental add-on updates are separate

Routine Raye Shade package updates do not rebuild an ISO. They are published
to the official Raye archive (`Origin: Raye`) with the maintainers' signing
key and mirrors, and Raye Update treats them as normal system updates. A
merge/add mode in `Raye-Linux/iso/tools/publish-repo` is required to add a
single changed add-on `.deb` to the existing suite without replacing the
base package set; see `docs/UPSTREAM.md`.

## What Raye Shade packages rely on

- All archive tools in `raye-security` exist in Ubuntu 26.04 (`resolute`);
  no package version is pinned.
- `raye-security-branding`, `raye-security-defaults` and
  `raye-security-audit` use unversioned base dependencies where the Raye
  base is required (`raye-release`), and do not touch `raye-release`
  identity files (`os-release`, `lsb-release`, `issue`, `issue.net`,
  `motd/10-help-text`).
- `raye-security-branding` matches `raye-theme 1.0.30`: unique
  `raye-shade` Plymouth/GRUB/SDDM paths, `70-raye-shade-theme.cfg` loaded
  after Raye's GRUB drop-ins, `zz-raye-shade-branding.conf` loaded after
  `sddm-theme-raye.conf`, and no override of `GRUB_DISTRIBUTOR`.
- `raye-security-defaults` tolerates auditd, systemd-resolved, systemd or
  scanner packages being absent or stopped.
- Preseed answers debconf so image builds and offline updates never prompt.

## Status

- Add-on packages build and test with `dpkg-buildpackage` on Ubuntu 26.04;
  compatibility with the actual Raye Linux 3.0 archive is verified in the
  package tests and validation scripts.
- The generic overlay hook and incremental `publish-repo` merge mode are
  **not yet in `Raye-Linux/iso`**; new Raye Shade installation images and
  official add-on publication wait for maintainer approval/implementation.
- Signing key, R2 mirror and release destination are maintainer-controlled;
  this repository publishes nothing.
