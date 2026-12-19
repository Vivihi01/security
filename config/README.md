# Raye Shade image overlay configuration
#
# Raye Shade is the Cybersecurity Edition of Raye Linux, built as add-on
# packages on top of the official Raye Linux 3.0 base. This directory holds
# the image-time inputs; it never forks or copies the base OS build.

- `packages/raye-security.list` — add-on packages added on top of the
  official Raye Linux 3.0 image: `raye-security` (default tool set +
  `raye-security-audit`), `raye-security-defaults` and
  `raye-security-branding`. Their local `.deb` files are built
  independently by `image/build-packages.sh PACKAGE...` (for example
  `image/build-packages.sh raye-security-branding`) and handed to the
  maintainers' approved publish path.
- `preseed/raye-security.preseed` — debconf answers loaded with
  `debconf-set-selections` before `apt` runs: non-superuser packet capture
  off, rkhunter automatic runs and APT auto-update off, no AIDE baseline.

## Updates and ownership

- **Base updates:** official Raye Linux 3.0 stable updates (3.0.1, 3.0.2,
  later) and Ubuntu security updates arrive through the normal Raye archive
  and Ubuntu sources using Raye Update. No Raye Shade package pins the
  `raye-release`/`raye-base` version or replaces `raye-release` identity
  files.
- **Add-on updates:** Raye Shade packages are versioned independently. Once
  the maintainers publish the changed package `.deb` into the official Raye
  archive (`Origin: Raye`, same suites/channels and signing key), Raye
  Update treats it as a normal system update. Only the affected package
  changes; no base rebuild and no ISO reinstall are needed.
- **New installation images only:** the overlay package list and preseed are
  used when building a new Raye Shade installation image through an
  upstream `Raye-Linux/iso` hook (see `image/overlay-hook.md` and
  `docs/UPSTREAM.md`). Routine updates do not touch the ISO build.

`config/` is only for image-time additions. Anything that must update on an
installed system lives in a Debian package under `packages/` and updates
through Raye Update.

No Snap, PPA, third-party apt repository, vendor install script or external
installer hook is part of this overlay.
