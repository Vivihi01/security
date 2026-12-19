# raye-security-branding

The RiftOS identity for **Raye Linux Security**, the cybersecurity edition of
[Raye Linux](https://github.com/Raye-Linux). It is a thin, removable edition
layer on top of Raye: Raye keeps its kernel, boot chain, installer, desktop,
firewall, encryption, snapshots and Raye Update; RiftOS supplies the visible
edition branding and keeps the technical identity `ID=raye` and the `raye-*`
package conventions so Raye tooling keeps working.

## What the package installs

- **Plymouth boot screen** only from RiftOS's own artwork: the supplied
  no-background master logo (`branding/rayelinixde.png` in the repository), the
  **RiftOS** lockup, **Cybersecurity Edition** directly underneath, and the
  tagline **The cybersecurity edition of Raye Linux**. The script keeps the
  Raye boot protocol (`raye:*` keys) so Raye Update, TPM unlock, recovery
  prompts, offline updates and the sign-in handoff keep working. Ring frames
  and text use the RiftOS cyan/blue palette.
- **GRUB boot menu** theme in `/usr/share/grub/themes/riftos` (copied to
  `/boot/grub/themes/riftos`) and `/etc/default/grub.d/50-riftos-theme.cfg`
  naming the distributor `RiftOS`. Raye's `/boot/grub/themes/raye` is never
  touched.
- **SDDM sign-in theme** `riftos` with `/etc/sddm.conf.d/zz-riftos-branding.conf`
  selecting it after `sddm-raye.conf`.
- **Desktop assets**: hicolor icons (`riftos-logo`), pixmap, RiftOS wallpapers
  in 1080p and 4K, SDDM preview and logo.
- **Edition wording** in the five real identity files under `/usr/lib/raye`
  (`os-release`, `lsb-release`, `issue`, `issue.net`, `motd/10-help-text`).
  `raye-release` owns those files and the symlinks that expose them
  (`/usr/lib/os-release`, `/etc/lsb-release`, `/etc/issue`, `/etc/issue.net`,
  `/etc/update-motd.d/10-help-text`); this package diverts only the real files
  to `<file>.raye` and writes generated RiftOS replacements in their place.
  - `NAME="RiftOS"`,
    `PRETTY_NAME="RiftOS <version> (Cybersecurity Edition)"`,
    `VARIANT="Cybersecurity Edition"`, `VARIANT_ID=security`,
    `LOGO=riftos-logo`.
  - Technical identity preserved: `ID=raye`, `ID_LIKE="ubuntu debian"`,
    `VERSION_ID`, `VERSION_CODENAME`, `UBUNTU_CODENAME` and the Raye URLs.
  - `lsb-release` reports `DISTRIB_ID=RiftOS`; `issue`/`issue.net` show
    `RiftOS <version> (Cybersecurity Edition)`; the motd script prints the
    Raye handbook help URL with RiftOS wording.
  - `/usr/lib/raye-security/riftos-release.py` regenerates the files from
    the `.raye` originals on package configure, on the `/usr/lib/raye` file
    trigger, and after apt runs (`99raye-security-branding`). Missing base
    files fall back deterministically to the built-in Raye 3.0 baseline.
  - Removal restores every `.raye` original and leaves other packages'
    diversions and all `raye-release` symlinks untouched.

## Building and testing

The package is a native Debian source package (`3.0 (native)`). Tests run
from `debian/rules` and use synthetic roots plus stubbed system tools; they do
not touch the build host:

```sh
dpkg-buildpackage -b -us -uc
```

The Plymouth layout tests adapt the official GPL-3.0-or-later Raye theme test
interpreter (`tests/plyscript.py`) to `riftos.script`. Artwork is generated
from the supplied no-background logo with the RiftOS palette preserved; see
`debian/copyright` for attribution.

## Removal

`apt remove raye-security-branding` removes the RiftOS theme, sign-in screen,
icons, wallpapers and wording and restores Raye's original identity files and
boot theme. Raye itself is not modified by this package.
