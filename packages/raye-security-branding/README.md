# raye-security-branding

The **Raye Shade** branding add-on for **Raye Linux 3.0**, the official Raye
Linux base. Raye Shade is the **Cybersecurity Edition of Raye Linux**: Raye
Linux remains the only underlying OS, its official identity stays intact and
this package can be installed, upgraded and removed independently.

## What the package installs

- **Raye Shade identity metadata** in `/usr/lib/raye-shade/raye-shade-release`
  (`NAME="Raye Shade"`, `EDITION="Cybersecurity Edition of Raye Linux"`,
  `BASED_ON="Raye Linux"`). The master artwork is the supplied
  no-background `branding/rayelinixde.png`. It does not pin a base package version and it
  does **not** ship, modify or divert any `raye-release` file:
  `/usr/lib/raye/os-release`, `/usr/lib/raye/lsb-release`,
  `/usr/lib/raye/issue`, `/usr/lib/raye/issue.net` and
  `/usr/lib/raye/motd/10-help-text` stay exactly as Raye Linux provides
  them, along with their symlinks.
- **Plymouth boot screen** adapted from Raye's GPL-3.0-or-later boot theme
  (`raye-theme 1.0.30`) into the `raye-shade` theme. It shows the Raye Shade
  lockup generated from the supplied no-background logo — **Raye Shade**,
  **Cybersecurity Edition of Raye Linux** directly underneath and the
  tagline **The cybersecurity edition of Raye Linux** — with the Raye Shade
  cyan/blue palette preserved. Every `raye:*` protocol key, TPM unlock,
  offline-update, recovery and handoff flow is kept. The add-on's
  `raye-shade-plymouth` initramfs hook and boot scripts use the same layout
  with `raye-shade-*` names and are installed at Plymouth alternative
  priority 300 above Raye's own 200.
- **GRUB boot menu** theme in `/usr/share/grub/themes/raye-shade`, copied to
  `/boot/grub/themes/raye-shade`, and
  `/etc/default/grub.d/70-raye-shade-theme.cfg`, which sets only
  `GRUB_THEME=/boot/grub/themes/raye-shade/theme.txt` and
  `GRUB_GFXMODE=auto`. It sorts after Raye's `50-raye.cfg`,
  `50-raye-theme.cfg`, `62-raye-eac.cfg` and `63-raye-amdfix.cfg`, does not
  override `GRUB_DISTRIBUTOR`, kernel command line or boot logic, and never
  touches `/boot/grub/themes/raye`. The theme supplies `icons/raye.png`
  (the class GRUB derives from Raye's `GRUB_DISTRIBUTOR="Raye Linux"`) and
  `icons/os.png`, names Inter with GRUB's built-in Unifont fallback and
  ships no `.pf2` font.
- **SDDM sign-in theme** `raye-shade` in
  `/usr/share/sddm/themes/raye-shade` with wallpaper, lockup, account and
  password fields, session label, sign-in, restart and shut-down controls.
  `/etc/sddm.conf.d/zz-raye-shade-branding.conf` selects it after Raye's
  `sddm-raye.conf` and `sddm-theme-raye.conf`.
- **Desktop assets**: hicolor icons `raye-shade-logo`, pixmap, Raye Shade
  wallpapers in `/usr/share/wallpapers/Raye-Shade` (1080p and 4K) and the
  SDDM preview.

All add-on paths and identifiers use the unique `raye-shade-*` namespace;
nothing collides with Raye theme files (`raye`, `grub-theme-raye`,
`plymouth-theme-raye`, `sddm-theme-raye`). The package has an unversioned
`Depends: raye-release` and no version pin, so official Raye base updates
continue through Raye Update.

## Building and testing

Native Debian source package (`3.0 (native)`). Tests run from
`debian/rules` using synthetic roots and stubbed system tools; they never
touch the build host:

```sh
dpkg-buildpackage -b -us -uc
```

The suite checks the asset set and palette, lockup centring, the official
Raye 3.0 theme/protocol constraints (adapted official `plyscript.py` and
layout tests), GRUB/SDDM configuration and ordering, the absence of any
`raye-release` file ownership, diversion or modification, maintainer-script
DPKG_ROOT behaviour and removal. Artwork is generated from the supplied
no-background logo with `branding/generate.py`; see `debian/copyright` for
attribution.

## Removal

`apt remove raye-security-branding` removes the Raye Shade boot theme,
sign-in theme, icons, wallpapers, GRUB theme copy and metadata, drops the
Plymouth alternative and returns to Raye Linux's own theme. Raye base files
and user settings are never touched.
