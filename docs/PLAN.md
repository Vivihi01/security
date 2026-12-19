# Raye Linux Security — Plan

Status: **approved and implemented** in this repository (`packages/`,
`config/`, `image/`, `branding/`) except where noted: the security image build
awaits a small generic overlay hook upstream in `Raye-Linux/iso`, and
publication awaits the official Raye archive key/mirror and release
destination decisions (section 13).

## 1. Direction

Raye Linux Security is a layer on top of Raye Linux, not a new distribution.
Its visible edition identity is **RiftOS**, "Cybersecurity Edition" — "The
cybersecurity edition of Raye Linux" — while the technical identity stays
Raye's (`ID=raye`, `raye-*` package names, update paths and `raye:*` boot
protocol). It starts from the Raye image built by
[`Raye-Linux/iso`](https://github.com/Raye-Linux/iso), keeps the Raye desktop,
kernel, boot chain, installer, Snap-free package policy, and Raye Update, and
adds a curated security tool set, privacy defaults, hardening, and Security
image configuration.

The starting point is already strong: Raye has a signed kernel and Secure Boot
fallback, LUKS2 disk encryption with TPM2 support and recovery keys, a firewall
with private/public network zones, no Snap, no telemetry, privacy-focused
Firefox defaults, and Snapper-backed offline updates through Raye Update. We
must not reimplement or fight those systems. The Security edition should fill
real gaps, expose existing protections clearly, and remain removable and
reversible.

### Goals

- Give a security workstation the core tools it needs on first boot, without
  requiring Snap or third-party apt repositories.
- Keep every package Debian-packaged, versioned in `debian/changelog`, tested,
  and updated through the existing Raye Update channels.
- Improve privacy and hardening only where the benefit is clear and the change
  is reversible by the user.
- Never put boot, disk unlocking, updates, existing user files, or hardware
  support at risk.
- Keep the work modular and clean-room: no code, configuration lists, or
  branding copied from other distributions.

### Non-goals

- Replacing Raye, forking the kernel, or changing the desktop stack.
- Being an anonymity or offensive-operations distribution. Network and web
  tools are for authorized testing and defence; nothing is preconfigured with
  targets or enabled as a service.
- Automatically enabling remote administration, USB lockdown, or aggressive
  outbound blocking that can lock a user out or break updates.
- Changing user choices silently. Existing Raye settings and firewall choices
  remain the user's.

## 2. Tool set and packaging

All upstream tools proposed for the default set were checked against the Ubuntu
26.04 (`resolute`) archive on 2026-12-19. They are in Ubuntu `main` or `universe`
and are used as packaged by Ubuntu; Raye does not re-package, rebuild, or vendor
them. Updates come through the normal Ubuntu security/update sources already
configured in Raye. No Snap, PPA, vendor apt repository, or install script is
used. No package versions are pinned by the Security edition.

Raye packages only what is specific to this edition:

| Package | Purpose |
|---|---|
| `raye-security` | Metapackage. Depends on the default security tool set and `raye-security-audit`. Does not change system settings and does not depend on `raye-security-defaults`. |
| `raye-security-defaults` | System-wide defaults that go beyond Raye, with documented removal instructions. Installed by the Security image; optional on a normal Raye install. |
| `raye-security-audit` | Small Python 3 (standard library) command that reads existing Raye and system state and produces a local, read-only security report. No daemon, no auto-fix, no telemetry. |
| `raye-security-branding` | RiftOS edition identity and branding: Plymouth boot screen, GRUB and SDDM themes, icons, wallpapers and visible edition wording from the supplied no-background logo and RiftOS palette. Keeps `ID=raye`, `raye-*` conventions and the `raye:*` boot protocol; removable, restoring Raye's originals. |

Each source package gets its own `debian/changelog`, tests, and build. The
Security image installs `raye-security`, `raye-security-defaults` and
`raye-security-branding`; a normal Raye user can install `raye-security` alone
and choose the defaults and branding separately. The source-package layout is
one package per directory under `packages/`; the rule is one topic per package
and per pull request.

### Default tool set (`raye-security`)

Every package below comes from the Ubuntu 26.04 `resolute` archive (`main` or
`universe`). The tools are installed but not started automatically unless noted.

| Area | Packages | What they are for |
|---|---|---|
| Network discovery and traffic analysis | `nmap`, `ncat`, `tcpdump`, `wireshark`, `tshark`, `bind9-dnsutils`, `whois`, `traceroute`, `netcat-openbsd`, `socat`, `arping`, `arp-scan`, `aircrack-ng` | Host and service inventory, packet capture, protocol inspection, DNS/route checks, socket testing, local ARP checks, and Wi-Fi auditing with compatible hardware. `bind9-dnsutils` is the current package in resolute; `dnsutils` is gone. |
| VPN clients | `wireguard-tools`, `openvpn` | Command-line setup and diagnostics for the VPN types Raye's NetworkManager UI already supports. No VPN is configured or auto-connected. |
| Web and application assessment | `sqlmap`, `gobuster`, `ffuf`, `whatweb` | Authorized SQL-injection checks, content/DNS/virtual-host discovery, web fuzzing, and web-stack fingerprinting. |
| Credentials and offline password auditing | `hashcat`, `pocl-opencl-icd`, `john`, `hydra`, `keepassxc` | Auditing password strength and online authentication, plus a local encrypted password manager. `pocl-opencl-icd` gives hashcat a CPU OpenCL fallback when no vendor OpenCL runtime is present; it does not change graphics drivers. |
| Forensics and reverse engineering | `sleuthkit`, `testdisk`, `gddrescue`, `dcfldd`, `hashdeep`, `ewf-tools`, `afflib-tools`, `foremost`, `libimage-exiftool-perl`, `binwalk`, `yara`, `radare2`, `gdb` | Disk and file-system examination, imaging/rescue, evidence hashing, EWF/AFF image handling, file carving, metadata inspection, firmware/container analysis, YARA matching, disassembly, and debugging. |
| Privacy utilities | `mat2` (and `libimage-exiftool-perl` above) | Removing metadata from images/PDFs/office files before sharing, with exiftool available for detailed inspection. |
| Host audit and hardening checks | `lynis`, `rkhunter`, `chkrootkit`, `aide`, `debsums`, `apparmor-utils`, `auditd` | Configuration and host audits, rootkit checks, package-file verification, AppArmor inspection, and local audit logging. `auditd` gets only conservative, low-volume rules from `raye-security-defaults`; see section 6. |
| Malware and file scanning | `clamav`, `clamav-freshclam`, `yara` | On-demand ClamAV scanning with signature updates, and YARA rule matching. No always-on `clamd` and no on-access scanner by default. |
| Raye integration | `raye-security-audit` | A single read-only entry point for the checks above and for Raye's existing security state. |

Packaging notes:

- `wireshark-common`'s debconf question is answered non-interactively in the
  image, with non-superuser packet capture left off by default. Users who need
  capture can opt in through the standard Debian/Ubuntu mechanism; no user is
  added to a capture group automatically.
- `rkhunter` and `chkrootkit` ship automatic cron/timer jobs in Ubuntu. Those
  automatic scans must be disabled in the Security image/defaults so the tools
  do not scan the disk behind the user's back. `raye-security-audit` runs them
  on demand, and the user can re-enable them. `clamav-freshclam` may run its
  normal signature update, but failures and offline boots must never block
  boot, networking, or Raye Update.
- `aide` is installed without creating a baseline database or enabling a
  schedule. The user or audit helper initializes a baseline deliberately.
- `auditd` has no immutable `-e 2` flag in its default rules, no remote plugin,
  and no high-volume syscall rules. Logs stay local and under the normal
  rotation limits.
- GUI tools in the set use Qt/GTK from the archive; they do not add kernel
  modules, initramfs hooks, MOK keys, or boot parameters.
- Branding is the only package that changes boot-chain presentation
  (Plymouth/initramfs theme, GRUB theme, SDDM theme); see sections 7 and 10.
  It never changes boot logic, kernel command line, Secure Boot/MOK, TPM or
  LUKS configuration.

### Optional tools and Store/Flatpak fallback

These are worth having but are not installed by default. They remain available
from the Ubuntu archive on demand, or can be offered through Raye Store/Flatpak
after a separate review.

| Tool/packages | Source | Why not in the default set |
|---|---|---|
| `guymager` | Ubuntu universe | Useful forensic imaging GUI, but pulls a separate Qt 5 stack and smartmontools; the core set already has `dcfldd`, `gddrescue`, `ewf-tools`, and `afflib-tools`. |
| `clamtk` | Ubuntu universe | Optional GTK front end for ClamAV. Settings integration and a GUI should be reviewed separately instead of adding a desktop front end now. |
| `wapiti` | Ubuntu universe | Web vulnerability scanner that brings Playwright/mitmproxy and a large dependency footprint; keep it opt-in. |
| `yubikey-manager`, `yubikey-personalization`, `libpam-u2f`, `pcsc-tools` | Ubuntu archive | Hardware-token tools; PAM configuration is opt-in and must never be changed automatically. |
| `opensnitch` | Ubuntu universe | Interactive application egress firewall; useful, but prompts and failure modes can disrupt updates and normal desktop use. Evaluate separately before offering it. |
| `apparmor-profiles-extra` | Ubuntu universe | Extra profiles can break applications; install and enforce only deliberately. |
| `masscan`, `zmap`, `hping3`, `bettercap`, `macchanger` | Ubuntu universe | High-rate scanning, traffic manipulation, or MAC changes can disrupt networks or conflict with NetworkManager; available on demand, not by default. |
| `firejail`, `usbguard`, `fail2ban` | Ubuntu archive | Setuid/sandbox tooling, device lockdown that can lock out input, and server-oriented protection; not appropriate as a laptop default. |

No default tool needs Flathub or an AppImage. If a useful tool is absent from
the Ubuntu archive (for example a GUI web scanner or memory-forensics tool),
the fallback is an official Flatpak from Raye Store or a verified AppImage
provided through the Store as a user choice. It is never Snap, never a
third-party apt repository, and never silently downloaded by a package script.
Tools not available in the Ubuntu 26.04 archive today, including `kismet`,
`feroxbuster`, `wpscan`, `zaproxy`, `nuclei`, `commix`, `ghidra`,
`volatility3`, and `rizin`, are not in the default set. `nikto` is excluded
because its Ubuntu package is in `multiverse` and includes non-free database
files; it will not be a default dependency unless licensing is resolved.

### `raye-security-audit`

One small Raye command, rather than another dashboard, should tie the tools and
existing Raye protections together:

- It reports what Raye already knows: Secure Boot state, disk-encryption and
  TPM status, firewall and network-zone state, Raye Update state, Snapper
  restore points, AppArmor status, and the installed security tool set.
- It can run the installed scanners (`lynis`, `rkhunter`, `chkrootkit`,
  `clamscan`, `debsums`) on request and writes a local report with the findings.
- It is read-only: it never fixes a finding, changes firewall rules, edits PAM
  or SSH configuration, rotates keys, or deletes files. It does not require
  setuid; checks needing root are run by the administrator through ordinary
  `sudo`, and checks that cannot run unprivileged say so.
- It never prints passwords, recovery keys, private keys, tokens, or packet
  contents. Reports are created with restrictive permissions and stay on the
  PC; nothing is uploaded. Tests use synthetic fixtures rather than real
  secrets.
- A future Settings page (separate `Raye-Linux/settings` pull request) can show
  the same status. The command and tests should not depend on that UI work
  landing first.

## 3. Privacy features

### What Raye already does, and Security keeps

| Existing Raye behaviour | Security rule |
|---|---|
| No Snap, no apport/whoopsie/popularity-contest/Ubuntu report/Insights/Pro client | Preserve the existing purge list and image checks. Do not add any of these or an equivalent telemetry package. |
| Raye Update runs from signed repositories, reports broken sources locally, and does not upload diagnostics | Keep Raye Update unchanged. Security tools must not add a second updater that races it. |
| Firefox ships with telemetry, studies, sponsored content and sponsored suggestions off | Keep `raye-defaults.js` and the Mozilla archive/package path. Security does not replace Firefox with a Snap or bundle a browser. |
| Raye crash notice keeps a short local summary with no addresses/registers; crash reports stay local | Do not enable automatic crash uploads. `raye-security-audit` must not include crash contents. |
| Settings has diagnostics off by default, per-app permissions, activity-history controls, and file-indexing controls | Keep these controls authoritative. New defaults must be visible or documented and must not overwrite existing user choices. |
| Wi-Fi uses a stable private MAC per network; scans use random addresses; private/public network zones control discovery | Keep the existing NetworkManager configuration. See section 4. |
| Local portal authentication only accepts session peers on the PC's own networks and rate-limits failures | Keep it. No new tool may expose the portal or add a remote access service. |

### Security additions

1. **Encrypted DNS when the network supports it, without a hidden third-party
   resolver.** `raye-security-defaults` proposes a
   `systemd-resolved` drop-in with `DNSOverTLS=opportunistic` and an empty
   `FallbackDNS=`. DNS still uses the resolver supplied by the current network;
   if that resolver supports DNS-over-TLS, the connection is encrypted, and if
   it does not, queries fall back to the same resolver instead of silently
   going to a large public provider. No resolver address is hard-coded. This is
   not strict mode, so captive portals, local names, and broken public Wi-Fi
   remain usable. It can be turned off by removing the drop-in and restarting
   `systemd-resolved`. Network-manager VPN and per-link DNS remain in control.
2. **Metadata removal.** `mat2` and exiftool are installed for inspecting and
   stripping metadata before files are shared. No automatic upload or scanning
   service is added.
3. **Local secret storage.** KeePassXC gives users a local encrypted vault;
   Raye's existing recovery-key flow remains responsible for the disk recovery
   key. Nothing is stored in the repository or pre-seeded.
4. **Noisy-by-default behaviour is disabled.** Automatic rkhunter/chkrootkit
   scans, non-superuser packet capture, and any tool update check or telemetry
   that is optional are turned off by default. ClamAV signature downloads are
   the only automatic network activity added by default, and they are required
   for malware detection; they can be disabled with the package.
5. **Private-by-default user choices for fresh Security installs.** In a
   follow-up proposal to `Raye-Linux/installer` and `Raye-Linux/settings` (not a
   hidden package override), a fresh Security install should default Location
   access off, activity history off, clipboard history retention off, and
   diagnostics off. Raye Setup already asks about these choices; the Security
   edition should present privacy-preserving defaults and let the user turn
   them on. Existing accounts and their saved history are never rewritten by
   installing a package. Clipboard history, if disabled this way, can be turned
   back on in Plasma/Settings; no saved history is deleted.
6. **No Tor/global proxy/blocker default.** Privacy tools that change network
   routing or force all traffic through a proxy are opt-in, because they alter
   connectivity, VPNs, updates, and captive-portal behaviour.

## 4. Network protection

Raye already has the right architecture: `ufw` blocks inbound connections that
other computers start, and `raye-network-profile` adds a first-jump rule set
for public and private networks without removing ufw's or the user's rules. On
public networks it drops inbound ping and local discovery traffic and quietens
outbound discovery; on private networks it allows the PC's own direct
networks. Security builds on this and does not replace it.

- **Keep the firewall on and respect the user.** Security packages do not
  rewrite `/etc/ufw/ufw.conf`, delete rules, or override a user who turned the
  firewall off. Existing private/public zone behaviour and user rules stay
  intact.
- **No new listening service by default.** No SSH server, remote desktop
  daemon, web server, VPN server, or agent is installed or enabled. Tools such
  as `ncat` or `socat` only listen when the user runs them.
- **VPN clients, not a forced tunnel.** `wireguard-tools` and `openvpn` are
  installed as clients; NetworkManager remains the UI. No VPN profile, kill
  switch, or traffic redirect is enabled by default. A kill switch can be
  documented as an opt-in firewall add-on after testing, because a wrong one
  can break updates and connectivity.
- **Encrypted DNS and local resolver only.** See section 3. This adds no
  third-party DNS provider and no outbound proxy. Strict DoT, a custom resolver,
  and per-network overrides are opt-in.
- **Wi-Fi privacy stays as Raye designed it.** Stable per-network MAC
  addresses avoid breaking router reservations and hotel sign-in, and scans
  already use random addresses. Per-network random MAC remains a user choice in
  Settings/NetworkManager, not a global override.
- **No silent outbound blocking.** OpenSnitch and similar interactive egress
  controls are optional, not default. They require user decisions and can
  break Raye Update, Flatpak, VPN, and games if made mandatory.
- **Audit visibility.** `raye-security-audit` reports firewall and listening
  socket status using existing tools (`ufw`, `ss`/`ip`) so the user can see
  what is exposed without installing a new network daemon.
- **Compatibility checks.** Tests must cover private LAN sharing, printing,
  phone pairing, Steam/streaming, Bluetooth, VPNs, captive portals, and public
  Wi-Fi. The Security layer must not break Raye's discovery rules or Wi-Fi
  privacy.

## 5. Malware detection and response

Malware detection is on-demand and local, not a resident scan engine that slows
games and builds:

- **ClamAV** (`clamav`, `clamav-freshclam`) provides on-demand scanning of files
  and removable media. `clamav-freshclam` may update signatures on its normal
  schedule; the image does not ship a frozen signature database. `clamd` and
  on-access scanning are not enabled by default and remain an opt-in package
  for users who want them. Scan results stay local; no file is uploaded.
- **YARA** is installed for rule-based matching. Rules are supplied by the user
  or a future reviewed rule pack; no third-party rule feed is fetched
  automatically.
- **Rootkit and host checks:** `rkhunter`, `chkrootkit`, and `lynis` are run on
  demand by the user or through `raye-security-audit`. Automatic package cron
  and timer scans are disabled by default. Results are informational; false
  positives are expected and nothing is quarantined or deleted automatically.
- **File integrity:** AIDE is installed without an automatically created
  baseline. The user decides which paths to monitor and when to initialize and
  check the database. `debsums` gives a quick package-integrity check.
- **Audit logging:** `auditd` records a small set of write/attribute changes to
  local account, authentication, and configuration paths. It does not use
  immutable rules or remote logging by default, so an administrator can adjust
  it and disk growth stays bounded by normal rotation.
- **No auto-remediation.** No package deletes, edits, encrypts, or quarantines
  a user file based on a scan. The user reviews the local report and decides.
  Raye's existing disks, snapshots, and recovery key flow are not touched by
  scanning tools.
- **Future UI:** Raye Settings' Virus & threat protection page can later show
  scan/signature status and launch `raye-security-audit`. That is a separate
  upstream Settings change, reviewed and tested on its own; the current plan
  does not modify Settings.

## 6. OS hardening decisions

### Start from what Raye already gets right

The most important protections already exist in Raye, so reimplementing them
would add risk without benefit:

- signed kernel, Secure Boot verification, Ubuntu fallback, and MOK handling;
- LUKS2 encryption, TPM2 PCR 7 binding, recovery key, and online encrypt/decrypt
  state handling;
- `ufw` on by default with public/private network profiles;
- signed package repositories, no Snap, and Raye Update's restart-aware,
  Snapshot-backed update flow;
- AppArmor on Ubuntu's base system, local-only crash reporting, and Raye's
  existing privacy defaults.

### Proposed changes in `raye-security-defaults`

Each item is a new drop-in or explicitly owned file; no Raye base file is
overwritten. Values must be measured against the actual base image before
implementation: if Raye/Ubuntu already enforces a value, the package records
the requirement in tests rather than pretending it changed it.

| Change | Why | User control and reversal | Risk controls |
|---|---|---|---|
| `sysctl` profile: `kernel.kptr_restrict=1`, `kernel.dmesg_restrict=1`, `kernel.perf_event_paranoid=3`, `fs.suid_dumpable=0`, and `fs.protected_hardlinks=1`, `fs.protected_symlinks=1`, `fs.protected_fifos=2`, `fs.protected_regular=2` (where the base does not already set them). | Reduces kernel-pointer and kernel-log leakage to unprivileged processes, restricts unprivileged performance events, prevents setuid core dumps, and keeps hardlink/symlink/FIFO protections on. These are low-impact hardening measures for a security workstation. | Remove `/etc/sysctl.d/99-raye-security.conf` and run `sysctl --system`, or remove the package. Settings remain inspectable with `sysctl`. | Test desktop apps, Flatpak, browsers, accessibility, gaming, and developer/debugging tools. Do not set `kptr_restrict=2`, do not raise `ptrace_scope` above Raye's existing value, and do not disable user namespaces or BPF. |
| Resolver drop-in: `DNSOverTLS=opportunistic`, empty `FallbackDNS=`. | Encrypts DNS where the network resolver supports it and prevents silent fallback to hard-coded public resolvers, without hard-coding a provider. | Remove `/etc/systemd/resolved.conf.d/99-raye-security.conf` and restart `systemd-resolved`. | Test captive portals, local `.lan` names, VPNs, enterprise networks, and offline boot. Never use strict mode by default. |
| Conservative `auditd` rules: watch writes to account/authentication/config paths, no syscall rules, no `-e 2`, no remote plugin. | Gives local visibility into identity and security-configuration changes without heavy logging or a lockout risk. | Remove `/etc/audit/rules.d/raye-security.rules` and reload audit rules; or remove the package. | Rules must load successfully with `augenrules --load`; only watch paths that exist on Raye; verify rotation and boot on a clean VM. |
| Disable automatic rkhunter/chkrootkit cron and timer scans shipped by Ubuntu; keep on-demand execution through `raye-security-audit`, which the user can bypass. | Avoid surprise disk-wide scans, CPU/I/O cost, log noise, and automatic network checks. | Re-enable the distribution jobs or run the tools manually. | Verify package upgrades do not silently re-enable jobs; test on battery and while gaming/builds are active. |
| Firewall state, Wi-Fi privacy, Secure Boot, kernel choice, LUKS/TPM, AppArmor, Snapper, and Raye Update: no change. | Raye's existing defaults are already stronger and carefully tested; changing them would risk lockouts or update regressions. | Existing Raye controls remain the user's controls. | Security image tests assert these mechanisms still work and are not overwritten. |
| Fresh-install privacy profile via installer/Settings follow-up: Location off, activity history off, clipboard history retention off, diagnostics off by default. | A security-focused installation should not keep more local history or grant more location access than the user needs. | User can turn each on in the normal Settings pages; existing user settings and history are never rewritten. | Needs accepted changes in `installer`/`settings`, not a hidden packaging script. Test first-run install and upgrade paths separately. |

### Deliberately not changed

- No custom kernel, DKMS modules, initramfs logic hooks, Secure Boot keys,
  kernel command-line options, GRUB logic changes, or TPM/LUKS configuration.
  The only initramfs and GRUB additions are the RiftOS branding presentation
  files of `raye-security-branding` (section 7): its own Plymouth theme,
  hook/scripts and alternative, and its own GRUB theme/drop-in copy. Boot
  logic, kernel selection, Secure Boot/MOK, TPM/LUKS and `raye:*` protocol
  stay Raye's.
- No global `umask` change, no PAM/password-policy change, no automatic SSH
  server or SSH hardening drop-in (no SSH server is installed), no forced screen
  lock or login policy.
- No disabling of user namespaces, unprivileged BPF, IPv6, mDNS/Avahi,
  Bluetooth, printing, or NetworkManager discovery. Raye needs these for
  Flatpak/browsers, LAN sharing, and desktop features; public-network
  protection belongs in Raye's existing zone rules.
- No global outbound-deny firewall, Tor routing, USBGuard, Firejail, or
  automatic AppArmor profile enforcement. These can lock out devices, break
  updates, or break applications and remain opt-in.
- No changes to Raye Update, Snapper, `unattended-upgrades`, or the package
  purge list. Security packages must not add a second apt timer or reboot path.
- No "secure delete" defaults: on Btrfs snapshots and SSDs, overwriting files
  cannot guarantee erasure. Encryption and good key handling are the honest
  protection.

## 7. Branding: RiftOS, the cybersecurity edition of Raye Linux

The cybersecurity edition is presented as **RiftOS**, "Cybersecurity Edition",
with the tagline "The cybersecurity edition of Raye Linux". This approved
identity replaces the earlier Raye-only branding stance: RiftOS is visible
everywhere, while the technical identity stays Raye's so Raye tooling,
packages, updates and boot protocol keep working. Branding is delivered as
`raye-security-branding` in this repository; Raye's standard edition keeps
its own `raye-release` and theme untouched.

- **Logo and palette.** The supplied no-background master logo
  (`branding/rayelinixde.png`) is used everywhere. `branding/generate.py`
  generates the lockup, Plymouth/GRUB/SDDM assets, hicolor icons, pixmap and
  wallpapers from it. The RiftOS cyan/blue palette is preserved unchanged
  across generated artwork and the boot script (`#f0f6ff` primary text,
  `#a8b8d2` secondary, cyan `#22d3ee`/`#67d3ff` accents, dark blue
  `#050b16`). Text is rendered with Inter (SIL OFL 1.1; no font file is
  redistributed); no artwork, mascot, wallpaper or code is copied from
  another distribution.
- **Boot screen (Plymouth).** The official Raye Plymouth script is adapted
  under GPL-3.0-or-later into the `riftos` theme: the RiftOS lockup sits in
  the middle of every screen showing "RiftOS", "Cybersecurity Edition"
  directly underneath and the tagline; the ring keeps Raye's animation
  parameters with the RiftOS cyan/blue palette; every `raye:*` protocol key,
  TPM/offline-update/recovery flow and the sign-in handoff are preserved.
  The `riftos-plymouth` initramfs hook and boot scripts use the same layout
  with RiftOS names and are installed at Plymouth alternative priority 300
  (above Raye's 200).
- **GRUB menu.** The RiftOS theme lives in `/usr/share/grub/themes/riftos`
  and is copied to `/boot/grub/themes/riftos`;
  `/etc/default/grub.d/50-riftos-theme.cfg` sets
  `GRUB_DISTRIBUTOR="RiftOS"` (so the menu class is `riftos`, matching
  `icons/riftos.png`), `GRUB_THEME=/boot/grub/themes/riftos/theme.txt` and
  `GRUB_GFXMODE=auto`. No custom `.pf2` font is shipped; Inter is named with
  the built-in GNU Unifont fallback. Raye's `/boot/grub/themes/raye`, GRUB
  logic and kernel command line are untouched.
- **Sign-in screen (SDDM).** An original RiftOS QtQuick (Qt 6, `QtQuick`
  only) theme in `/usr/share/sddm/themes/riftos` with wallpaper, lockup,
  account/password fields, session label, sign-in, restart and shut-down
  controls. `/etc/sddm.conf.d/zz-riftos-branding.conf` selects it after
  `sddm-raye.conf`.
- **Edition wording (`os-release` and friends).** `raye-release` owns the
  real identity files under `/usr/lib/raye/` and the symlinks exposing them
  (`/usr/lib/os-release`, `/etc/lsb-release`, `/etc/issue`,
  `/etc/issue.net`, `/etc/update-motd.d/10-help-text`).
  `raye-security-branding` never touches those symlinks; it diverts only
  the five real files to `<file>.raye` with owner
  `raye-security-branding` and writes generated RiftOS files in their place:
  - `NAME="RiftOS"`,
    `PRETTY_NAME="RiftOS <version> (Cybersecurity Edition)"`,
    `VERSION="<version> (Cybersecurity Edition)"`,
    `VARIANT="Cybersecurity Edition"`, `VARIANT_ID=security`,
    `LOGO=riftos-logo`;
  - technical identity preserved: `ID=raye`, `ID_LIKE="ubuntu debian"`,
    `VERSION_ID`, `VERSION_CODENAME`, `UBUNTU_CODENAME`, the Raye URLs and
    any extra base keys;
  - `lsb-release` reports `DISTRIB_ID=RiftOS` and
    `DISTRIB_DESCRIPTION="RiftOS <release> (Cybersecurity Edition)"`;
    `issue`/`issue.net` show `RiftOS <version> (Cybersecurity Edition)`
    keeping `\n \l`; the motd keeps the base handbook URL and prints
    `* RiftOS - Help / Aide : <handbook URL>`;
  - `/usr/lib/raye-security/riftos-release.py` regenerates these files from
    the `.raye` originals on configure, on the `/usr/lib/raye` file trigger
    and after apt runs (`99raye-security-branding`), writing atomically and
    skipping identical content. When no base exists (plain Ubuntu or test
    roots) it uses the deterministic Raye 3.0/resolute built-in baseline and
    never creates `.raye`. `--root` supports alternate roots.
- **Removal.** Removing `raye-security-branding` removes the RiftOS boot,
  sign-in, icon, wallpaper and `/boot/grub/themes/riftos` files, drops the
  Plymouth alternative and restores every `.raye` original; `raye-release`
  symlinks, Raye theme files and other packages' diversions are untouched.
- **Ownership and attribution.** Branding lives in
  `packages/raye-security-branding` (generator and master logo in
  `branding/`); adapted Raye files carry GPL-3.0-or-later attribution in
  `debian/copyright`. Further RiftOS artwork or wording changes follow a
  focused PR with tests and visual review, keeping the RiftOS palette.

## 8. Security image build

The Security image is built from the Raye image produced by
[`Raye-Linux/iso`](https://github.com/Raye-Linux/iso), plus this repository's
`packages/` and `config/` overlay. It does not fork the base build, copy base
scripts or vendor Raye artifacts. The recipe in `image/` and the contract in
`image/overlay-hook.md` work as follows:

1. `image/build-packages.sh` builds `raye-security`,
   `raye-security-audit`, `raye-security-defaults` and
   `raye-security-branding` from `packages/` with `dpkg-buildpackage`; their
   tests run from each `debian/rules` and fail the build on error. Outputs are
   local `.deb` files with `SHA256SUMS`.
2. The generic overlay hook upstream in `Raye-Linux/iso` consumes an overlay
   directory containing `packages.list`
   (`config/packages/raye-security.list`: `raye-security`,
   `raye-security-defaults`, `raye-security-branding`), `preseed/*.preseed`
   (`config/preseed/raye-security.preseed`, loaded with
   `debconf-set-selections` before apt so image builds and offline updates
   never prompt) and the locally built `debs/*.deb` (installed without adding
   any apt source). The hook appends the package names to the base package
   list/manifest allowlist.
3. The base kernel, boot-chain logic, installer, desktop, theme, Raye Update,
   snapshots, recovery and signing assets are reused unchanged; RiftOS
   presentation comes from `raye-security-branding` as described in
   section 7.
4. The edition image is published through the maintainers' existing
   release/signing process after the tests in section 11 pass.

A generic overlay hook does not exist in `Raye-Linux/iso` yet; that small
upstream change is proposed and tested there first, not patched around by
copying its build script here. The Security repo owns only its packages,
`config/`, `image/` recipe/docs, tests and `branding/` generator inputs.

`config/` is reserved for image-only additions: security package list,
debconf preseed, and branding overlay notes approved by the maintainers.
Anything that should update on an installed system belongs in a Debian
package under `packages/` (including the RiftOS themes, icons, wallpapers and
`os-release` wording, which update through Raye Update).

## 9. Compatibility

- **Base:** Raye 3.0 development line, Ubuntu 26.04 LTS (`resolute`), amd64 as
  built by the current Raye ISO. Do not add CPU-specific compiler flags or
  require newer libraries than Raye's base.
- **Boot and storage:** UEFI with Secure Boot on/off, legacy BIOS, LUKS2 with
  TPM2, unencrypted installs, Btrfs with Snapper, and the filesystems Raye
  supports. No Security package changes boot logic, kernel command line,
  Secure Boot/MOK, TPM or LUKS configuration; RiftOS branding changes only
  the presentation themes and wording described in section 7.
- **Kernel:** no out-of-tree modules and no kernel switch. Tools that need
  special hardware (for example Wi-Fi monitor mode) must fail with a clear
  message, not install a driver or affect the Raye kernel.
- **Desktop:** Plasma Wayland and Hyprland. Prefer Qt 6/CLI tools; test GUI
  tools under Wayland and XWayland. No global shortcut, compositor setting,
  autostart entry, or default browser change is added.
- **Raye features:** printer/scanner discovery, Bluetooth, phone sharing, LAN
  file sharing, dual-boot Windows restart, Steam/Proton/Wine, GameMode/
  Gamescope, MangoHud, accessibility/Orca, keyd, Flatpak/Raye Store, Raye
  Update, Snapshots/Recovery, and TPM rebinding must keep working. Do not add a
  package that conflicts with a Raye package or replaces one.
- **Package safety:** every candidate is tested with `apt-get -s install` on a
  clean Raye image; any candidate that removes a package, pulls in Snap or a
  telemetry component, or blocks an update is rejected or moved to optional.
  The metapackage must work with `--no-install-recommends` as well as normal
  install.
- **Size/performance:** no security daemon runs in the foreground by default,
  no full-disk scan runs automatically, and no background indexer is added.
  Measure installed image growth, RAM, and boot time in the build report; keep
  ClamAV signature data out of the image (fetched by freshclam when online).
  Remove guidance for unused tools; do not let reports/logs grow without
  bounds.
- **Offline and languages:** the live/installer flow must work without network;
  ClamAV's first signature update and optional tools degrade gracefully
  offline. User-facing Raye strings follow the existing translation flow; new
  `raye-security-audit` messages should be ready for translation and avoid
  unclear jargon.

## 10. Updates and boot safety

- **No boot-logic edits; branding-only boot presentation.** Apart from the
  approved `raye-security-branding` package, Security packages do not write
  to `/boot`, GRUB, `/etc/default/grub`, `/etc/crypttab`, `/etc/fstab`,
  initramfs hooks, MOK lists, TPM bindings, kernel packages or Snapper
  configuration. `raye-security-branding` may change presentation only: its
  own Plymouth theme installed at alternative priority 300 with its own
  `riftos-plymouth` initramfs hook (and `riftos-retain-splash` drop-in), its
  own GRUB drop-in `/etc/default/grub.d/50-riftos-theme.cfg` and
  `/boot/grub/themes/riftos` copy, its own SDDM theme/config, and the five
  diverted real identity files under `/usr/lib/raye/`. It preserves every
  `raye:*` boot protocol key and the boot/update/TPM/recovery flows, never
  touches `/boot/grub/themes/raye`, Raye's theme files, the GRUB kernel
  command line, kernel/Secure Boot/MOK/TPM/LUKS/Snapper configuration or
  `raye-release`'s symlinks, and restores/removes all of it on package
  removal. `raye-security-defaults` makes no boot-path edits.
- **No early-boot dependency.** No Security unit is wanted before
  `network-online`, `graphical.target`, or Raye's update/encryption services.
  `auditd` and `freshclam` are the only added services with possible boot
  activity; both must tolerate offline boot, failed network updates, and
  restarts, and neither may be required by the boot transaction. The RiftOS
  Plymouth hook runs inside initramfs-tools' existing plymouth hook order for
  presentation only (no new prerequisite service, mount, key or kernel
  parameter). Test `systemd-analyze verify` and a VM boot with `systemd`
  failed-unit checks.
- **Package scripts are boring and idempotent.** Use drop-in files we own;
  never overwrite user-edited conffiles or Raye base files. Diversions are
  owner-filtered and inline in shell maintainer scripts so removal works
  after package files are gone; the branding helper regenerates files
  atomically, skips identical content, and its apt hook/trigger never fails
  an apt transaction. Preseed debconf questions so image builds and offline
  updates never wait for input. Do not fail installation because an optional
  daemon is stopped or absent.
- **User choices survive updates.** A firewall the user turned off stays off;
  existing Wi-Fi settings, per-app permissions, recovery key, TPM bindings,
  and Snapper points are untouched. New defaults apply only to their own
  files or to fresh Security installs through agreed installer/Settings
  changes. Owner-filtered diversions move Ubuntu's automatic rkhunter and
  chkrootkit cron files into disabled backups (with a dot in the name, so
  run-parts ignores them) so vendor upgrades keep landing in the backup, and
  package-owned `/etc/systemd/system/<timer> -> /dev/null` symlinks mask the
  chkrootkit and AIDE timers; upgrades do not silently re-enable the jobs and
  no systemd unit is diverted.
- **Raye Update stays in charge.** Security tools must not create their own
  system package updater, apt timer, or reboot request. `unattended-upgrades`
  and Raye Update keep installing package updates, including Ubuntu security
  updates for the tools and `raye-security*` packages. The security packages
  must not appear in `OFFLINE_PACKAGES` and must not require a restart when
  only the tools, defaults or branding change. `raye-security-audit` only
  reads update state.
- **Rollback is real.** Removing `raye-security-defaults` removes its drop-in
  symlinks/owned files, restores the diverted vendor files and re-enables the
  restored Ubuntu timers, and reloads sysctl, resolved, audit rules and
  systemd (Raye's prior sysctl/DNS/audit behaviour after reload/next boot).
  Removing `raye-security-branding` restores Raye's identity files, Plymouth
  alternative, GRUB copy and sign-in theme. Removing the tool packages leaves
  user files and Raye settings alone. Existing Snapper pre/post restore
  points continue to protect package updates.
- **Raye archive prerequisite.** Raye's own repository currently documents
  that its archive signing key and mirror addresses are not yet wired. This
  plan does not create keys or choose addresses; `raye-security*` packages
  can be built and tested locally, but publishing them for user updates
  requires the maintainers' official Raye archive path (or another explicitly
  approved signed path). Security does not add a third-party apt source as a
  workaround.
- **No secrets in packages or logs.** No keys, tokens, personal addresses, or
  test secrets are committed. `raye-security-audit` redacts secrets from
  captured scanner output and writes reports locally only (optional
  `--output` file atomically, mode 0600).

## 11. Tests and release gates

Every package and default must have tests that run before publication; a
failing test blocks the image and the PR.

### Per package

- Build the Debian package with `dpkg-buildpackage`; tests run from
  `debian/rules` and fail the build on error.
- Unit-test `raye-security-audit` with synthetic fixtures and stubbed system
  commands: missing tools, no TPM, unencrypted disk, firewall off, offline
  update, false-positive scanners, and secret-redaction cases.
- Test package contents: no setuid helper added by Raye packages, correct
  ownership/modes, no secrets, no unexpected services, no Snap or third-party
  apt source.
- `raye-security-branding` tests also cover the diversion lifecycle and base
  version drift, deterministic identity rendering, atomic/idempotent writes,
  all six Plymouth languages with no visible Raye wording outside protocol
  keys/attribution, adapted Plymouth layout tests against the official
  interpreter, GRUB/SDDM theme constraints and generation from the supplied
  logo with the RiftOS palette.
- In a clean Raye chroot/VM, install, upgrade from the previous version, remove,
  and purge. Confirm no existing package is removed, no debconf prompt hangs,
  no conffile is overwritten, and user firewall/settings survive.

### Defaults and security behaviour

- VM checks for sysctl/DNS/audit rules: verify values, revert after removal,
  connectivity through DHCP DNS, DoT fallback, captive portal, VPN, local names,
  and offline boot.
- Verify no automatic rkhunter/chkrootkit cron or timer scan runs after install
  or package upgrade; verify ClamAV freshclam failure is non-fatal.
- Confirm public-network profile drops inbound ping/discovery, private-network
  sharing still works, user-added ufw rules stay, and a user-disabled firewall
  is not re-enabled.
- Confirm no listening services are added, no Wi-Fi MAC/powersave settings are
  overwritten, and no telemetry or unexpected outbound connection is made
  (apart from a requested freshclam update).

### Boot, upgrade, and regression matrix

Run the Security image and package installation on real VMs covering:

- UEFI with Secure Boot on; legacy BIOS; Secure Boot off with Raye key path;
- encrypted with TPM2 and recovery key; unencrypted; Btrfs + Snapper; ext4;
- Plasma Wayland and Hyprland; offline install, then first online boot;
- install from the previous Raye image and upgrade to Security, and update
  `raye-security*` packages through Raye Update including an armed offline
  install/restart;
- Steam/Proton/Wine/GameMode smoke test, printing/scanning, Bluetooth/phone,
  Flatpak/Store, accessibility startup, and Raye Settings pages;
- boot/shutdown timing, failed systemd units, image size delta, and no package
  removals; inspect the image manifest allowlist against base Raye.

### Before every publish

1. All package tests and VM matrix pass on the exact commit being built.
2. The image manifest contains no `snapd`, apport/whoopsie/reporting packages,
   no unexpected third-party apt source, and no unexpected setuid files.
3. No secrets or private data are present in the repo, packages, logs, or
   test artifacts.
4. The image builds from the official Raye base plus this repo's committed
   `config/` and packages; checksums and signing follow the maintainers'
   release process.
5. A maintainer reviews the diff, test evidence, and compatibility notes.
   Publication follows Dev -> Beta -> Public Beta -> Stable, one topic per PR.

## 12. Development priorities

1. **Plan review** (this pull request): agree on scope, package split,
   defaults, branding boundaries, and open questions.
2. **Metapackage and tool set:** add `raye-security` and the core package
   lists, package tests, and conflict/removal checks; install on a clean Raye
   VM. No config changes yet.
3. **Audit helper:** add `raye-security-audit` with tests and local reports;
   integrate read-only checks with existing Raye state.
4. **Defaults package:** add `raye-security-defaults` in small, separately
   testable changes (sysctl, DNS, audit rules, disabled auto-scans); verify
   reversibility and networking/boot safety before enabling in the image.
5. **Security image and RiftOS branding:** add `config/` overlay and
   `image/` recipe on top of `Raye-Linux/iso` (pending the generic upstream
   overlay hook); run the full image/VM matrix; add the RiftOS identity via
   `raye-security-branding` with the supplied no-background logo and the
   RiftOS cyan/blue palette, keeping technical identity `ID=raye`.
6. **Optional and UI work:** Store listings for optional tools, Settings
   integration for status/scanner page, installer privacy defaults, handbook
   documentation, translations, and handbook/README updates. Each is a
   separate upstream PR.

Priority order when trade-offs conflict: boot/update safety and compatibility
first; a small, reliable default tool set second; reversible privacy/hardening
defaults third; GUI/optional tools, Store/UI integrations and further branding
refinements last.

## 13. Decisions and open items

### Approved and confirmed

- **Package split:** `raye-security` is a metapackage depending on exactly
  the default tool set and `raye-security-audit`; it does not depend on
  `raye-security-defaults` and changes no system settings. The Security image
  installs `raye-security`, `raye-security-defaults` and
  `raye-security-branding`; defaults and branding remain separately
  removable.
- **RiftOS identity and branding:** the cybersecurity edition is RiftOS,
  "Cybersecurity Edition", with the tagline "The cybersecurity edition of
  Raye Linux", using the supplied no-background logo everywhere and the
  RiftOS cyan/blue palette unchanged (Plymouth boot screen, GRUB, SDDM,
  icons, wallpapers, edition wording). Technical identity stays Raye's:
  `ID=raye`, `raye-*` package names, update paths and `raye:*` boot protocol.
  `raye-security-branding` is removable, keeps `raye-release`'s symlinks
  untouched and restores Raye's files and theme.
- **Defaults direction:** sysctl profile with `perf_event_paranoid=3` and the
  listed low-impact values, opportunistic DoT with empty `FallbackDNS=`,
  conservative local auditd watch rules (no syscall rules, no `-e 2`, no
  remote plugin), automatic rkhunter/chkrootkit/AIDE schedules disabled,
  Wireshark non-superuser capture off and no AIDE baseline via preseed.
- **Overlay build:** Raye base image plus this repository's packages and
  `config/` overlay through a small generic overlay hook upstream in
  `Raye-Linux/iso` (not yet implemented); no forked or vendored ISO build
  script. Recipe and hook contract live in `image/`.

### Still open for maintainers

- Confirm the official Raye archive signing key/mirror timing for updating
  `raye-security*` packages; publishing is blocked until an approved signed
  path exists.
- Implement and merge the generic overlay hook in `Raye-Linux/iso`; the full
  Security image build is blocked until it lands or maintainers approve an
  equivalent hook.
- Confirm the image release destination, name, versioning/release naming,
  signing owner, and whether RiftOS ships on the same Raye release train.
- Confirm the optional/Store tool shortlist after image size and maintenance
  costs are measured.
- Follow-up in `Raye-Linux/installer` and `Raye-Linux/settings`: fresh
  Security installs default Location off, activity history off, clipboard
  history retention off, and diagnostics off (existing accounts/settings are
  never rewritten by packages).
