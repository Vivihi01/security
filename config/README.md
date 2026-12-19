# Image overlay configuration

This directory holds everything the RiftOS / Raye Linux Security image adds
on top of the official Raye Linux image built by
[`Raye-Linux/iso`](https://github.com/Raye-Linux/iso). Nothing here forks or
copies the base build.

- `packages/raye-security.list` — packages added on top of the base Raye
  package set: `raye-security` (default tool set + `raye-security-audit`),
  `raye-security-defaults` and `raye-security-branding` (RiftOS identity).
  The local `.deb` files are built from `packages/` by
  `image/build-packages.sh`.
- `preseed/raye-security.preseed` — debconf answers loaded with
  `debconf-set-selections` before `apt` runs: non-superuser packet capture
  off, rkhunter automatic runs and APT auto-update off, no AIDE baseline.

`config/` is only for image-time additions. Anything that must update on an
installed system lives in a Debian package under `packages/` and updates
through Raye Update.

No Snap, PPA, third-party apt repository, vendor install script, external
installer hook or download of a prebuilt binary is part of this overlay. The
package list contains archive packages only, plus the three locally built
`raye-security*` packages.
