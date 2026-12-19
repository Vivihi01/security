# Raye Shade — Plan

Status: **implemented in this repository** (`packages/`, `branding/`,
`config/`, `image/`, `docs/`) as Raye Shade, the Cybersecurity Edition of
Raye Linux on the official Raye Linux 3.0 base. New-image overlay support and
incremental add-on publishing/archive publication need Raye maintainer
approval as listed in section 13 and `docs/UPSTREAM.md`.

## 1. Direction

Raye Shade is the **Cybersecurity Edition of Raye Linux**, delivered as
independent add-on packages on top of the official **Raye Linux 3.0** base.
Raye Linux remains the only underlying OS: Raye Shade is not a new
distribution, does not replace the base identity and does not fork or rebuild
the base. Its identity is: name **Raye Shade**, edition **Cybersecurity
Edition of Raye Linux**. Technical identity stays Raye's (`ID=raye`, `raye-*`
package names, update paths and `raye:*` boot protocol), and the official
`raye-release` files (`os-release`, `lsb-release`, `issue`, `issue.net`,
`motd/10-help-text`) are never modified or diverted.

The add-on set starts from the official Raye Linux 3.0 image built by
[`Raye-Linux/iso`](https://github.com/Raye-Linux/iso) and keeps the Raye
desktop, kernel, boot-chain logic, installer, Snap-free package policy and
Raye Update. Official Raye base updates (3.0.1, 3.0.2 and later stable
releases) and Ubuntu updates arrive normally through Raye Update; Raye Shade
packages are versioned and updated independently, with no ISO reinstall for
routine updates.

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
| `raye-security` | Metapackage. Depends on the exact default tool set, `raye-security-audit` and an unversioned `raye-release`. Changes no system settings, does not depend on `raye-security-defaults`, and pins no base version. |
| `raye-security-defaults` | Reversible owned hardening defaults beyond Raye, with documented removal instructions (unversioned `raye-release` dependency). Installed by the Raye Shade add-on set/image; optional on a normal Raye Linux install. |
| `raye-security-audit` | Small Python 3 (standard-library) read-only local security report for Raye Shade, with text/JSON output, secret redaction and optional on-demand scanners. No daemon, no auto-fix, no telemetry. |
| `raye-security-branding` | Raye Shade add-on identity and branding: `/usr/lib/raye-shade/raye-shade-release` metadata, Plymouth/GRUB/SDDM themes, icons and wallpapers under unique `raye-shade-*` paths, adapted to `raye-theme 1.0.30` from the supplied no-background logo with the Raye Shade cyan/blue palette. Never touches `raye-release` files or Raye theme paths; removable, restoring Raye's own themes. |

Each source package gets its own `debian/changelog`, independent version,
tests and incremental build (`image/build-packages.sh PACKAGE...`). A new
Raye Shade installation image adds `raye-security`,
`raye-security-defaults` and `raye-security-branding` on top of the official
Raye Linux 3.0 image; an existing Raye user can install any add-on separately.
No package pins `raye-base`/`raye-release` to 3.0.0 or any base package
version. The layout is one package per directory under `packages/`; the rule
is one topic per package and per pull request.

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
  The only initramfs and GRUB additions are the Raye Shade add-on presentation
  files of `raye-security-branding` (section 7): its own `raye-shade`
  Plymouth theme, hook/scripts and alternative, and its own `raye-shade` GRUB
  theme/copy selected by `70-raye-shade-theme.cfg`. Boot logic, kernel
  selection, `GRUB_DISTRIBUTOR`, kernel command line, Secure Boot/MOK,
  TPM/LUKS and the `raye:*` protocol stay Raye's, and no `raye-release`
  identity file is modified or diverted.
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

## 7. Branding: Raye Shade, the Cybersecurity Edition of Raye Linux

The product identity is **Raye Shade**, the **Cybersecurity Edition of Raye
Linux**, built on the official **Raye Linux 3.0** base. Raye Shade is exposed
only through add-on-specific files, themes and branding; the official Raye
Linux base identity stays fully intact.

- **Base identity untouched.** `raye-release` keeps ownership of
  `/usr/lib/raye/os-release`, `/usr/lib/raye/lsb-release`,
  `/usr/lib/raye/issue`, `/usr/lib/raye/issue.net` and
  `/usr/lib/raye/motd/10-help-text` and their symlinks (`/usr/lib/os-release`,
  `/etc/lsb-release`, `/etc/issue`, `/etc/issue.net`,
  `/etc/update-motd.d/10-help-text`). `raye-security-branding` ships no file
  under `/usr/lib/raye/`, runs no `dpkg-divert`, has no identity-refresh
  helper/trigger/apt hook, and never changes `NAME`, `PRETTY_NAME`,
  `VERSION_ID`, `LOGO` or the Raye URLs. Base updates therefore stay normal.
- **Add-on identity metadata.** The package installs
  `/usr/lib/raye-shade/raye-shade-release` (`NAME="Raye Shade"`,
  `EDITION="Cybersecurity Edition of Raye Linux"`,
  `DESCRIPTION="Raye Shade, the Cybersecurity Edition of Raye Linux"`,
  `BASED_ON="Raye Linux"`). It contains no base version or package pin; the
  base version comes from official Raye `os-release` at runtime.
- **Logo and palette.** The supplied no-background master logo
  (`branding/rayelinixde.png`) is used everywhere and the Raye Shade
  cyan/blue palette is preserved unchanged across generated artwork and the
  boot script. `branding/generate.py` produces the lockup, Plymouth, GRUB,
  SDDM, hicolor icon, pixmap and wallpaper assets under
  `packages/raye-security-branding/assets/`. The lockup shows **Raye Shade**,
  **Cybersecurity Edition of Raye Linux** directly underneath and the tagline
  **The cybersecurity edition of Raye Linux**. Text uses Inter (SIL OFL 1.1;
  no font file is redistributed); no artwork or code is copied from another
  distribution.
- **Plymouth, matching `raye-theme 1.0.30`.** The boot script is adapted from
  the actual Raye 3.0 theme (`raye-theme 1.0.30`, merged at `49f5542`): the
  same 15 `raye:*` protocol keys, 45 translation keys, 39 strings keys per
  language (en, fr, es, de, pt, it), block layout, ring, password field,
  update/firmware/recovery/TPM flows and handoff are kept, with the upstream
  animated-logo block replaced by the Raye Shade lockup and the ring kept on
  as the loading indicator. The add-on's `raye-shade-plymouth` hook and boot
  scripts use `raye-shade-*` names and `/usr/share/plymouth/themes/raye-shade`
  (initramfs scripts `raye-shade-plymouth-tpm` and `raye-shade-plymouth`,
  drop-in `raye-shade-retain-splash.conf`, `/run/plymouth/themes/raye-shade`).
  The theme is installed at Plymouth alternative priority 300, above Raye's
  200; `raye-release`/theme files are untouched.
- **GRUB, no base identity override.** The theme lives in
  `/usr/share/grub/themes/raye-shade` and is copied to
  `/boot/grub/themes/raye-shade`. Its drop-in
  `/etc/default/grub.d/70-raye-shade-theme.cfg` sets only
  `GRUB_THEME=/boot/grub/themes/raye-shade/theme.txt` and
  `GRUB_GFXMODE=auto`; it sorts after Raye's `50-raye.cfg`,
  `50-raye-theme.cfg`, `62-raye-eac.cfg` and `63-raye-amdfix.cfg`, never
  overrides `GRUB_DISTRIBUTOR` (which remains Raye's `"Raye Linux"`), kernel
  command line, timeout or boot logic, and never touches Raye theme paths.
  Menu icons are `icons/raye.png` (Raye's GRUB class) and `icons/os.png`; no
  `.pf2` font is shipped (Inter named, GNU Unifont fallback).
- **SDDM.** An original QtQuick (Qt 6, `QtQuick` only) greeter theme in
  `/usr/share/sddm/themes/raye-shade` (Metadata `Theme-Id=raye-shade`) with
  wallpaper `/usr/share/wallpapers/Raye-Shade/...`, Raye Shade lockup,
  account/password fields, session label, sign-in, restart and shut-down
  controls. `/etc/sddm.conf.d/zz-raye-shade-branding.conf` selects
  `Current=raye-shade` after Raye's `sddm-raye.conf` and
  `sddm-theme-raye.conf` without editing them.
- **Desktop assets.** Unique `raye-shade-logo` hicolor icons (16–512 px),
  `/usr/share/pixmaps/raye-shade-logo.png`, wallpapers in
  `/usr/share/wallpapers/Raye-Shade` (1080p and 4K, KPlugin `Id=Raye-Shade`)
  and SDDM logo/preview. No collisions with `raye-icon-theme` or
  `/usr/share/wallpapers/Raye*`.
- **Dependencies and removal.** `raye-security-branding` depends on an
  unversioned `raye-release` plus the archive theme dependencies
  (`fonts-inter`, `grub-common`, `plymouth`, `plymouth-label`,
  `qml6-module-qtquick`, `sddm`). Removing it removes its own theme files and
  `/boot/grub/themes/raye-shade` copy, drops the priority-300 alternative and
  returns to Raye's own boot/sign-in themes. Raye's files y releases are
  never touched, and other packages' files/diversions are never affected.
- **Attribution.** Adapted Raye theme files and the adapted
  `tests/plyscript.py` test interpreter carry GPL-3.0-or-later attribution in
  `debian/copyright` (`techoraye` and Raye Shade contributors).

## 8. Build, image overlay and update architecture

Raye Shade is built as separate add-on packages, not as a fork or full copy
of the Raye OS. `docs/UPSTREAM.md` records the exact upstream requirements.

### Incremental package builds

`image/build-packages.sh` accepts selected package names or `all`, e.g.
`image/build-packages.sh raye-security-branding` or
`image/build-packages.sh raye-security-audit`. It copies only the selected
source package(s) to temporary build directories, runs
`dpkg-buildpackage -b -us -uc` so each package's own tests run from its
`debian/rules`, fingerprints the source tree deterministically and caches the
resulting `.deb` files so an unchanged package is reused without running
`dpkg-buildpackage` again. It writes only the selected `.deb`s,
`SHA256SUMS` and the `overlay/` inputs (package list and preseed). Changing
one add-on never rebuilds the base OS, an ISO or the other add-on packages.
No network access, Snap, PPA or third-party apt source is used.

### Base updates and Raye Shade add-on updates

- **Official Raye Linux 3.0 base updates** (including future stable updates
  such as 3.0.1/3.0.2 and Ubuntu security updates) are delivered as normal
  archive package updates through `raye.sources`, Ubuntu sources and Raye
  Update. Raye Shade add-ons do not pin `raye-base`/`raye-release` versions
  and do not overwrite base identity/theme files, so base updates keep
  flowing independently.
- **Raye Shade add-on updates** use the same official Raye archive and Raye
  Update mechanism, subject to maintainer approval: each source package has
  an independent version/changelog; only the changed package is built,
  version-bumped and handed to the maintainers for publication in the
  official `Origin: Raye` suites/channels and mirrors. In the current Raye
  Linux 3.0 update code (`raye-update 3.0.0~alpha4`), packages from that
  archive are classified as system updates (never Store apps) and installed
  at restart by Raye Update, so no Raye Update modification is required and
  no ISO reinstall is needed. Only the affected add-on package is offered.
- **Archive publication prerequisites:** `Raye-Linux/iso/tools/publish-repo`
  currently replaces a whole suite per `--debs` run; an incremental merge/add
  mode (preserving every base package already indexed in the suite and adding
  only the changed add-on `.deb`, then using the existing `--from-suite`
  channel promotions) must be approved/implemented upstream, or an equivalent
  maintainer-run publish path used. Signing key, mirrors, R2 and GitHub Pages
  publication remain with Raye maintainers; this repository publishes nothing.
- **Upstream summary (`docs/UPSTREAM.md`):** `Raye-Linux/iso` needs the
  incremental merge mode in `tools/publish-repo` and the generic overlay hook
  for new images; `Raye-Linux/packages` is updated by the maintainers'
  publish pipeline; `Raye-Linux/update` needs no mandatory change because
  `Origin: Raye` packages are already system updates; `Raye-Linux/theme`
  needs no mandatory change because the branding package matches
  `raye-theme 1.0.30` and uses its own paths.

### New installation images only

A new Raye Shade installation image starts from the official Raye Linux 3.0
image built by `Raye-Linux/iso` plus the `config/` overlay: package list
`config/packages/raye-security.list` (`raye-security`,
`raye-security-defaults`, `raye-security-branding`) and preseed
`config/preseed/raye-security.preseed` (loaded with `debconf-set-selections`
before apt so builds never prompt). `image/build-packages.sh` stages the
overlay inputs alongside the `.deb`s. `Raye-Linux/iso` has no generic overlay
hook yet; `image/overlay-hook.md` and `docs/UPSTREAM.md` specify the small
upstream hook (overlay directory, preseed loading before `install_system()`,
package list added to the apt transaction and manifest). Full ISO builds are
needed only for new installation images, never for routine package updates
or base stable updates.

`config/` remains reserved for image-time additions; everything that updates
on an installed system lives in a Debian package under `packages/`.

## 9. Compatibility

- **Base:** official Raye Linux 3.0 stable base (`VERSION` series 3.0,
  Ubuntu 26.04 LTS `resolute`, amd64 as built by `Raye-Linux/iso`), tracking
  official Raye stable updates through Raye Update. No Security package pins
  Raye Linux 3.0.0 or a specific base package version; the only base
  dependency is an unversioned `raye-release` where the add-on needs Raye.
- **Base identity and storage/boot:** UEFI with Secure Boot on/off, legacy
  BIOS, LUKS2 with TPM2, Btrfs + Snapper, unencrypted installs. No Security
  package changes boot logic, kernel command line, `GRUB_DISTRIBUTOR`,
  Secure Boot/MOK, TPM/LUKS, `raye-release` identity files or Raye theme
  files; `raye-security-branding` only adds its own presentation themes,
  metadata and assets as described in section 7.
- **Desktop:** Plasma Wayland and Hyprland; branding QML uses QtQuick only
  and SDDM config is ordered after Raye's files; no global shortcut,
  compositor setting, autostart entry or browser change is added.
- **Raye features:** printer/scanner discovery, Bluetooth, phone sharing, LAN
  file sharing, dual-boot Windows restart, Steam/Proton/Wine,
  GameMode/Gamescope, MangoHud, accessibility/Orca, keyd, Flatpak/Raye Store,
  Raye Update, Snapshots/Recovery and TPM rebinding keep working. No package
  conflicts with or replaces a Raye package.
- **Package safety:** verify against the actual Raye Linux 3.0 archive
  metadata and package file lists (no path collisions with base packages, no
  package removals, no Snap, metapackage installable with
  `--no-install-recommends`), and verify `raye-update 3.0.0~alpha4` classifies
  `raye-security-*` from `Origin: Raye` as system updates. Every candidate
  that pulls in Snap, removes a base package or blocks base updates is
  rejected.
- **Size/performance:** no security daemon runs in the foreground by default,
  no full-disk scan runs automatically, no background indexer is added;
  ClamAV signature data is fetched by freshclam when online.
- **Offline and languages:** the live/installer flow works without network;
  ClamAV's first update and optional tools degrade gracefully offline;
  boot-screen strings have six languages and the audit helper uses
  gettext-ready messages.

## 10. Updates and boot safety

- **Official base updates stay normal.** Raye Linux base and Ubuntu updates
  arrive through the official sources and Raye Update as on stock Raye
  Linux 3.0. Raye Shade packages use unversioned `raye-release` dependencies,
  never modify or divert `raye-release` files and never replace base theme
  paths, so base 3.0.1/3.0.2+ updates do not conflict with the add-ons.
- **Add-on updates use the normal archive/update path.** Raye Shade packages
  are independent packages with their own versions; once published in the
  official Raye archive (`Origin: Raye`, signed with the Raye key, same
  suites/channels), Raye Update sees only the changed package as a normal
  system update and installs it at restart. No Raye Update code change is
  required, no ISO reinstall is needed and no base OS rebuild is triggered.
- **No boot-logic edits; add-on presentation only.** Security packages do not
  write `/etc/default/grub`, kernel parameters, `/etc/crypttab`, `/etc/fstab`,
  MOK lists, TPM bindings, kernel packages or Snapper configuration.
  `raye-security-branding` only adds its own `raye-shade` Plymouth theme/hook
  (alternative priority 300), its own `raye-shade` GRUB theme copy selected by
  `70-raye-shade-theme.cfg` (after Raye's drop-ins, without overriding
  `GRUB_DISTRIBUTOR` or kernel command line) and its own SDDM theme/config.
  It preserves every `raye:*` protocol key and never touches
  `/boot/grub/themes/raye`, Raye's theme paths or `raye-release` files.
  `raye-security-defaults` makes no boot-path edits.
- **No early-boot dependency.** No Security unit is wanted before
  `network-online`, `graphical.target` or Raye's update/encryption services;
  `auditd` and `freshclam` are the only added services with possible boot
  activity and both tolerate offline boot and failures. The Raye Shade hook
  runs inside initramfs-tools' existing plymouth hook order for presentation
  only. Test `systemd-analyze verify` and a VM boot without failed units.
- **Boring, idempotent scripts.** Owned drop-in symlinks, owner-filtered
  diversions (cron files only), Debian-style `/dev/null` timer masks
  (`chkrootkit.timer`, `dailyaidecheck.timer`), no `raye-release` diversions
  and no systemd unit diversions. Maintainer scripts tolerate stopped or
  absent optional tools and never overwrite user-edited conffiles or base
  files. Preseed answers debconf so builds/updates never wait for input.
- **Raye Update stays in charge.** No Security package creates its own
  updater, apt timer or reboot request. `unattended-upgrades` and Raye Update
  keep installing updates; packages do not appear in `OFFLINE_PACKAGES` and
  do not require an ISO reinstall.
- **Rollback is real.** Removing `raye-security-defaults` removes its
  drop-in symlinks/owned files and timer masks, restores diverted cron files
  and re-enables restored Ubuntu timers, and reloads sysctl/resolved/audit/
  systemd. Removing `raye-security-branding` removes its own themes, `/boot`
  copy and metadata, drops the alternative and returns to Raye's own theme
  without touching base files. Tool packages leave user files/settings
  alone; Snapper restore points continue protecting package updates.
- **Archive prerequisite.** Raye Shade add-ons can be built and tested locally
  now. Publication/update delivery needs the maintainers' official Raye
  archive approval, signing key and publish path (plus the incremental
  `publish-repo` merge mode or an equivalent), as recorded in
  `docs/UPSTREAM.md`. No third-party apt source is added as a workaround.
- **No secrets in packages or logs.** No keys, tokens, personal addresses or
  test secrets are committed. `raye-security-audit` redacts secrets from
  captured scanner output and writes reports locally only (optional `--output`
  file atomically, mode 0600).

## 11. Tests and release gates

Every package and default has tests that run before publication; a failing
test blocks the package PR.

### Per package and repository

- Build each package independently with `dpkg-buildpackage`; tests run from
  `debian/rules` and fail the build on error. Build selected packages with
  `image/build-packages.sh` and verify unchanged packages come from cache.
- Unit-test `raye-security-audit` with synthetic fixtures and stubbed system
  commands: missing tools, no TPM, unencrypted disk, firewall off, offline
  update, false-positive scanners, secret redaction and official Raye 3.0
  base identity plus Raye Shade add-on metadata.
- Test package contents: no setuid helper, correct ownership/modes, no
  secrets, no unexpected services, no Snap or third-party apt source.
- `raye-security-branding` tests cover assets/palette/lockup, the actual
  `raye-theme 1.0.30` protocol/strings/hook/layout constraints (adapted
  official `plyscript.py` and layout tests), GRUB/SDDM configuration and
  ordering, unique `raye-shade-*` paths, no `raye-release` file ownership,
  diversion or modification, and maintainer-script DPKG_ROOT/removal
  behaviour. Package/repo tests reject old branding identifiers.
- `raye-security-defaults` tests cover drop-in policy limits, audit keys in
  the `raye-shade-*` namespace, no overlap with Raye's base sysctl config,
  metadata/metadata policy, symlink layout, and full cron-diversion/timer-mask
  lifecycle on synthetic roots with real `dpkg-divert` and stubbed
  chroot/system tools.
- `image/build-packages.sh` tests verify only selected packages are built,
  cached packages are reused, source changes trigger only the changed
  package, and only selected `.deb`s/checksums are emitted.
- Test the update architecture against the actual Raye archive metadata and
  `raye-update 3.0.0~alpha4` source: `Origin: Raye` packages including
  `raye-security-*` classify as system updates (not Store apps, restart
  install path), base update metadata has no file/dependency conflicts with
  add-ons, and installing/upgrading/removing add-ons leaves base files
  unchanged.
- In a clean Raye Linux 3.0 chroot/VM, install, upgrade, remove and purge
  each package; confirm no existing package is removed, no prompt hangs, no
  base conffile/identity file is overwritten, and user firewall/settings
  survive.

### Defaults and security behaviour (VM checks)

- Verify sysctl/DNS/audit values, revert after removal, connectivity via DHCP
  DNS, DoT fallback, captive portal, VPN, local names and offline boot.
- Verify no automatic rkhunter/chkrootkit/AIDE cron or timer scan runs after
  install or package upgrade; freshclam failure is non-fatal.
- Confirm private/public network profile behaviour, user ufw rules and a
  user-disabled firewall survive; no listening services are added, no Wi-Fi
  MAC/powersave settings overwritten, no telemetry added.

### Boot, upgrade and regression matrix

- UEFI Secure Boot on/off, legacy BIOS; encrypted TPM2/recovery key,
  unencrypted, Btrfs + Snapper, ext4; Plasma Wayland and Hyprland; offline
  install then first online boot.
- Upgrade official Raye Linux 3.0 base to future 3.0.x updates with Raye
  Shade add-ons installed; update only one Raye Shade add-on package through
  Raye Update and verify only that package is installed; no base rebuild and
  no ISO reinstall.
- Steam/Proton/Wine/GameMode, printing/scanning, Bluetooth/phone,
  Flatpak/Store, accessibility, Raye Settings pages, boot timing, failed
  systemd units, image size delta, no package removals and manifest check.

### Before every publish

1. All package tests and applicable VM matrix checks pass on the exact commit.
2. Manifest contains no `snapd`, reporters, unexpected third-party apt
   source or unexpected setuid files; Raye base identity files are intact.
3. No secrets/private data in repo, packages, logs or test artifacts.
4. Image builds from official Raye base plus this repo's overlay/packages;
   signing/release follow maintainers' process.
5. Maintainer reviews diff, test evidence and compatibility notes.
   Publication follows Dev -> Beta -> Public Beta -> Stable; no automatic
   merge or publish.

## 12. Development priorities

1. **Plan review and compatibility audit:** agreed scope, package split,
   Raye Shade identity, base-identity boundary, update architecture and
   remaining open questions.
2. **Metapackage and tool set:** `raye-security` with exact archive tools,
   `raye-security-audit` and unversioned `raye-release`; tests and conflict/
   removal checks.
3. **Audit helper:** `raye-security-audit` read-only checks, local reports,
   redaction and on-demand scanners.
4. **Defaults package:** `raye-security-defaults` sysctl/DNS/audit rules and
   disabled auto-scans; reversibility and compatibility checks.
5. **Raye Shade branding and incremental build:** `raye-security-branding`
   adapted to `raye-theme 1.0.30` with no base identity overrides;
   `image/build-packages.sh` selected-package builds/cache; overlay inputs.
6. **Upstream and release work:** maintainer-approved incremental add-on
   publishing into the official Raye archive, generic overlay hook in
   `Raye-Linux/iso` for new images, optional Store/Settings/installer
   follow-ups, handbook/README/translations. Each upstream change is separate
   and approved by its maintainers.

Priority order when trade-offs conflict: boot/update safety and compatibility
first; official base updates and independent add-on updates second; a small,
reliable default tool set third; reversible privacy/hardening defaults fourth;
optional GUI/Store/branding refinements last.

## 13. Decisions and open items

### Approved and implemented

- **Official product identity:** **Raye Shade**, the **Cybersecurity Edition
  of Raye Linux**, on the official **Raye Linux 3.0** base. Raye Linux is the
  only underlying OS; Raye Shade is add-on packages, not a separate OS or
  forked distribution. Old placeholder branding is fully removed.
- **Official Raye base identity preserved:** `raye-release` files
  (`os-release`, `lsb-release`, `issue`, `issue.net`, `motd/10-help-text`)
  and their symlinks are never modified or diverted. Raye Shade identity is
  exposed only through `/usr/lib/raye-shade/raye-shade-release`, its themes,
  and its own assets.
- **Separate independent packages and versions:** `raye-security`,
  `raye-security-audit`, `raye-security-defaults`,
  `raye-security-branding`. `raye-security` depends on the exact default tool
  set, `raye-security-audit` and unversioned `raye-release`; it does not depend
  on `raye-security-defaults`. No base package version is pinned.
- **Defaults direction:** listed low-impact sysctl values, opportunistic DoT
  with empty `FallbackDNS=`, conservative local auditd watches with
  `raye-shade-*` keys, automatic rkhunter/chkrootkit/AIDE schedules disabled
  via cron diversions and `/dev/null` timer masks, Wireshark non-superuser
  capture off and no AIDE baseline via preseed.
- **Update architecture:** official Raye base updates arrive normally through
  Raye Update; Raye Shade packages are published independently into the
  official Raye archive (`Origin: Raye`, same suites/channels/signing key,
  subject to maintainer approval), where `raye-update 3.0.0~alpha4` treats
  them as system updates. Routine add-on updates only rebuild/publish the
  affected package; no ISO reinstall, no full ISO rebuild, no Raye Update
  modification.
- **Incremental build workflow:** `image/build-packages.sh PACKAGE...`
  builds/tests only selected packages, reuses cached unchanged results and
  emits only their `.deb`s/checksums.

### Still open — requires Raye maintainer approval

- Approve official archive publication of Raye Shade packages into
  `Raye-Linux/packages` (all four suites/channels, existing signing key,
  R2/GitHub mirrors) and the required incremental merge/add mode in
  `Raye-Linux/iso/tools/publish-repo` (or an equivalent maintainer-run
  publish path). See `docs/UPSTREAM.md`.
- Approve the generic overlay/edition hook in `Raye-Linux/iso` for building
  **new** Raye Shade installation images (preseed loading, overlay package
  list, optional local debs). Until then the image build is blocked on
  upstream, not on package functionality.
- Confirm that all `Origin: Raye` Raye Shade add-ons should use Raye Update's
  restart-install path (current 3.0 behavior) or request an explicit
  upstream policy exception for non-boot add-ons (`raye-update` change).
- Confirm optional upstream refinements: early-GRUB background/safe-graphics
  label hooks in `Raye-Linux/iso`/`raye-base`, an edition-theme extension in
  `Raye-Linux/theme`, or About-page add-on identity display in
  `Raye-Linux/settings`.
- Optional/Store tool shortlist after image size and maintenance cost
  measurements; fresh-install privacy profile follow-up in
  `Raye-Linux/installer` and `Raye-Linux/settings`.
