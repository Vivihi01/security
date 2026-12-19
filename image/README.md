# RiftOS / Raye Linux Security image recipe

RiftOS is the cybersecurity edition of Raye Linux. The image is built from
the official Raye Linux image produced by
[`Raye-Linux/iso`](https://github.com/Raye-Linux/iso) plus the packages and
overlay in this repository. It does not fork Raye, rebuild its kernel,
replace its boot chain or vendor base ISO scripts.

## Steps

1. **Build the overlay packages** (tests run from each `debian/rules`):

   ```sh
   image/build-packages.sh [OUT_DIR]
   ```

   This builds `raye-security`, `raye-security-audit`,
   `raye-security-defaults` and `raye-security-branding` on the Ubuntu 26.04
   (`resolute`) toolchain and writes `OUT_DIR/debs/*.deb`, `SHA256SUMS` and
   `OUT_DIR/overlay/{packages.list,preseed/}`.

2. **Apply the overlay with the upstream Raye ISO build** using the generic
   overlay hook described in [`overlay-hook.md`](overlay-hook.md):

   - `overlay/preseed/raye-security.preseed` is loaded with
     `debconf-set-selections` before package installation;
   - local `overlay/debs/*.deb` are installed first without adding any apt
     source;
   - `overlay/packages.list` (`raye-security`,
     `raye-security-defaults`, `raye-security-branding`) is added to the
     base package list and manifest allowlist.

3. **Publish** the resulting edition image through the maintainers'
   existing signing and release process after the tests in `docs/PLAN.md`
   §11 pass. The archive key/mirror path and release destination are still
   open maintainer decisions.

## Current blocker

`Raye-Linux/iso` does not yet expose a generic overlay hook. Per
`docs/PLAN.md` §8 the change belongs upstream in `Raye-Linux/iso` first; this
repository deliberately does not patch around it by copying or forking the
ISO build script. Local package builds and tests are unblocked and run with
`image/build-packages.sh`.

## What the image adds

- **Tools** (`raye-security`): the exact default Ubuntu-archive tool set
  from `docs/PLAN.md` §2 plus `raye-security-audit`. No Snap, no PPA, no
  third-party apt repository, no optional tools, no `clamd`/on-access
  scanner.
- **Defaults** (`raye-security-defaults`): reversible sysctl hardening,
  opportunistic DNS-over-TLS with an empty `FallbackDNS=`, conservative
  local auditd watch rules, and the Ubuntu rkhunter/chkrootkit/AIDE
  automatic schedules disabled through owner-filtered diversions. The
  preseed also answers Wireshark's packet-capture question and rkhunter/AIDE
  debconf questions non-interactively.
- **RiftOS identity** (`raye-security-branding`): the supplied
  no-background logo as Plymouth boot screen showing **RiftOS**,
  **Cybersecurity Edition** directly underneath and the tagline **The
  cybersecurity edition of Raye Linux**; RiftOS cyan/blue palette kept
  unchanged across artwork and script; GRUB, SDDM, icons, wallpapers and
  edition wording with `ID=raye` and `raye-*` conventions preserved.

## Not changed

Kernel, boot chain logic, installer, desktop stack, firewall state and
zones, LUKS/TPM, Secure Boot/MOK, Snapper, Raye Update, Snap-free policy,
Wi-Fi privacy, user files and existing privacy choices. See
`docs/PLAN.md` §4–§6 and §10.
