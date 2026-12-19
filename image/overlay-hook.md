# Overlay hook contract for `Raye-Linux/iso`

The RiftOS / Raye Linux Security image is the official Raye image plus this
repository's packages and `config/` overlay. This repository does not fork
`Raye-Linux/iso` and does not copy its build scripts. Consuming the overlay
cleanly needs one small, generic extension point upstream in
`Raye-Linux/iso`; until that hook is merged, the full image build is blocked
(see `image/README.md`).

## Proposed generic hook

An overlay directory is passed to the official ISO build, for example with
`RAYE_ISO_OVERLAY=/path/to/overlay` (the exact flag or environment variable
name is the ISO maintainers' choice). The directory has this layout:

```
overlay/
  packages.list              # package names from config/packages/raye-security.list
  preseed/*.preseed          # debconf answers from config/preseed/
  debs/*.deb                 # locally built raye-security* packages
  README.overlay.md          # this contract, for the build log
```

The generic hook in `Raye-Linux/iso` would, inside its existing build flow:

1. validate that `overlay/packages.list` has one package name per line
   (comments starting with `#` and blank lines ignored);
2. run `debconf-set-selections` on every `overlay/preseed/*.preseed` file
   before any package installation, with `DEBIAN_FRONTEND=noninteractive`;
3. make the local `overlay/debs/*.deb` files available to the package
   installer without adding an apt source, PPA or third-party repository
   (for example one `apt-get install` transaction with the local `.deb`
   paths first, then the package names from `overlay/packages.list`);
4. append the package names from `overlay/packages.list` to the base package
   list/manifest so the manifest allowlist records them;
5. keep the base kernel, boot chain, installer, desktop, Raye Update,
   snapshots, recovery, signing and release process unchanged.

The hook must not download prebuilt binaries, run vendor scripts, install
Snap, edit base files in place or copy base ISO scripts into the overlay
repository.

## What the RiftOS overlay relies on

- All archive tools in `raye-security` exist in Ubuntu 26.04 (`resolute`);
  no package version is pinned.
- `raye-security-branding` depends on packages already present on the Raye
  desktop (`fonts-inter`, `grub-common`, `plymouth`, `plymouth-label`,
  `qml6-module-qtquick`, `sddm`, `python3`). Its boot theme is installed at
  Plymouth alternative priority 300 above Raye's 200; its GRUB theme lives
  in `/usr/share/grub/themes/riftos` and `/boot/grub/themes/riftos` and never
  touches `/boot/grub/themes/raye`; its identity refresh diverts only the
  real files under `/usr/lib/raye/` and leaves `raye-release`'s symlinks
  untouched.
- `raye-security-defaults` has no dependencies beyond `${misc:Depends}` and
  tolerates auditd, systemd-resolved, systemd or the scanner packages being
  absent or stopped.
- The preseed answers debconf so no image build or offline update prompts.
- No overlay package modifies the kernel, Secure Boot/MOK, LUKS/TPM,
  Snapper, firewall state, Wi-Fi privacy or Raye Update configuration.

## Status

- `raye-security`, `raye-security-audit`, `raye-security-defaults` and
  `raye-security-branding` build and test with `dpkg-buildpackage` on the
  Ubuntu 26.04 toolchain (see `image/README.md` and package `tests/`).
- The generic overlay hook above is **not yet in `Raye-Linux/iso`**; image
  publication is blocked until it lands or maintainers approve an
  equivalent hook.
- The official Raye archive signing key/mirror path and the image release
  destination remain maintainer decisions (see `docs/PLAN.md` §13).
