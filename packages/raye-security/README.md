# raye-security

Metapackage for the default RiftOS / Raye Linux Security tool set.

It depends on exactly the curated default tools (all from the Ubuntu 26.04
`resolute` archive) plus `raye-security-audit`. It does not change system
settings, does not install or enable services, and deliberately does **not**
depend on `raye-security-defaults`: a normal Raye user can install
`raye-security` alone and opt into the edition defaults separately.

## Default tool set

Network discovery and traffic analysis: `nmap`, `ncat`, `tcpdump`,
`wireshark`, `tshark`, `bind9-dnsutils`, `whois`, `traceroute`,
`netcat-openbsd`, `socat`, `arping`, `arp-scan`, `aircrack-ng`.

VPN clients: `wireguard-tools`, `openvpn`.

Web and application assessment: `sqlmap`, `gobuster`, `ffuf`, `whatweb`.

Credentials and offline password auditing: `hashcat`, `pocl-opencl-icd`,
`john`, `hydra`, `keepassxc`.

Forensics and reverse engineering: `sleuthkit`, `testdisk`, `gddrescue`,
`dcfldd`, `hashdeep`, `ewf-tools`, `afflib-tools`, `foremost`,
`libimage-exiftool-perl`, `binwalk`, `yara`, `radare2`, `gdb`.

Privacy utilities: `mat2` (and `libimage-exiftool-perl` above).

Host audit and hardening checks: `lynis`, `rkhunter`, `chkrootkit`, `aide`,
`debsums`, `apparmor-utils`, `auditd`.

Malware and file scanning: `clamav`, `clamav-freshclam`, `yara`.

Raye integration: `raye-security-audit`.

No optional tool, Snap, PPA, vendor repository or install script is part of
the dependency set. The automatic background jobs shipped by some tools are
disabled by `raye-security-defaults` (installed by the Security image) and
can always be run on demand through `raye-security-audit`.

## Build and tests

```sh
dpkg-buildpackage -b -us -uc
```

`tests/test_metapackage.py` checks the exact dependency list, package
metadata, absence of defaults/optional packages and the Debian policy
constraints (no Snap, no services, no files installed).
