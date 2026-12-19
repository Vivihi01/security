#!/usr/bin/python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""Keep RiftOS's visible identity in step with the Raye base beneath it.

Raye's ``raye-release`` package owns the real identity files under
/usr/lib/raye/ and points /usr/lib/os-release, /etc/lsb-release, /etc/issue,
/etc/issue.net and /etc/update-motd.d/10-help-text at them.  RiftOS must
show its own edition name there without breaking that layout, so
``raye-security-branding`` diverts the five real files under /usr/lib/raye
to ``<file>.raye`` and installs generated RiftOS files in their place:

    /usr/lib/raye/os-release          <- generated, seen through the symlinks
    /usr/lib/raye/os-release.raye     <- raye-release's current original

The technical identity stays Raye's: ``ID=raye``, ``ID_LIKE="ubuntu debian"``,
``VERSION_ID``, ``VERSION_CODENAME``, ``UBUNTU_CODENAME`` and the support
URLs are read from the original and preserved.  When raye-release upgrades
(its new file lands at the diverted ``.raye`` path and the package's file
trigger fires) or after an unattended apt run, ``refresh`` regenerates the
visible files from those originals.  Removing this package restores every
``.raye`` original to its place; the symlinks owned by raye-release are
never touched.

Commands:

    riftos-release.py refresh [--root ROOT] [--quiet]
    riftos-release.py ensure-diversions [--root ROOT]
    riftos-release.py restore [--root ROOT]
"""
from __future__ import annotations

import argparse
import os
import pathlib
import re
import stat
import subprocess
import sys
import tempfile

PACKAGE = "raye-security-branding"
BACKUP_SUFFIX = ".raye"

# (path in the system, mode, renderer name)
TARGETS = (
    ("/usr/lib/raye/os-release", 0o644, "os-release"),
    ("/usr/lib/raye/lsb-release", 0o644, "lsb-release"),
    ("/usr/lib/raye/issue", 0o644, "issue"),
    ("/usr/lib/raye/issue.net", 0o644, "issue.net"),
    ("/usr/lib/raye/motd/10-help-text", 0o755, "motd"),
)
TARGET_PATHS = tuple(path for path, _, _ in TARGETS)

FALLBACK_OS_RELEASE = """\
PRETTY_NAME="Raye Linux 3.0"
NAME="Raye Linux"
VERSION_ID="3.0"
VERSION="3.0"
VERSION_CODENAME=resolute
ID=raye
ID_LIKE="ubuntu debian"
HOME_URL="https://github.com/Raye-Linux"
SUPPORT_URL="https://github.com/Raye-Linux/handbook"
BUG_REPORT_URL="https://github.com/Raye-Linux/releases/issues"
LOGO=raye-eye
UBUNTU_CODENAME=resolute
"""
FALLBACK_LSB_RELEASE = """\
DISTRIB_ID=Raye
DISTRIB_RELEASE=3.0
DISTRIB_CODENAME=resolute
DISTRIB_DESCRIPTION="Raye Linux 3.0"
"""
FALLBACK_ISSUE = "Raye Linux 3.0 \\n \\l\n"
FALLBACK_ISSUE_NET = "Raye Linux 3.0\n"
FALLBACK_MOTD = (
    "#!/bin/sh\n"
    "printf '\\n * Help / Aide : https://github.com/Raye-Linux/handbook\\n'\n"
)

FALLBACK_HOME_URL = "https://github.com/Raye-Linux"
FALLBACK_SUPPORT_URL = "https://github.com/Raye-Linux/handbook"
FALLBACK_BUG_REPORT_URL = "https://github.com/Raye-Linux/releases/issues"
FALLBACK_HELP_URL = "https://github.com/Raye-Linux/handbook"

VARIANT = "Cybersecurity Edition"
OS_RELEASE_KEYS = (
    "PRETTY_NAME", "NAME", "VERSION_ID", "VERSION", "VERSION_CODENAME",
    "ID", "ID_LIKE", "HOME_URL", "SUPPORT_URL", "BUG_REPORT_URL",
    "VARIANT", "VARIANT_ID", "LOGO", "UBUNTU_CODENAME",
)
FALLBACK_VALUES = {
    "VERSION_ID": "3.0",
    "VERSION_CODENAME": "resolute",
    "UBUNTU_CODENAME": "resolute",
    "HOME_URL": FALLBACK_HOME_URL,
    "SUPPORT_URL": FALLBACK_SUPPORT_URL,
    "BUG_REPORT_URL": FALLBACK_BUG_REPORT_URL,
}
SAFE_TOKEN = re.compile(r"[^A-Za-z0-9._-]+")
URL_RE = re.compile(r"https?://[^\s'\"<>\\]+")
KV_KEY = re.compile(r"[A-Za-z_][A-Za-z0-9_]*")


class ReleaseError(Exception):
    pass


# ---- paths and dpkg-divert ----

def normalized_root(root: str | None) -> str:
    if not root or root == "/":
        return ""
    return str(pathlib.Path(root))


def root_path(root: str | None, path: str) -> pathlib.Path:
    root = normalized_root(root)
    if not root:
        return pathlib.Path(path)
    return pathlib.Path(root) / path.lstrip("/")


def _divert(root: str | None, *args: str) -> str:
    command = ["dpkg-divert"]
    root = normalized_root(root)
    if root:
        command.extend(["--root", root])
    command.extend(args)
    try:
        result = subprocess.run(command, capture_output=True, text=True)
    except OSError as exc:
        raise ReleaseError(f"cannot run dpkg-divert: {exc}") from exc
    if result.returncode != 0:
        message = (result.stderr or result.stdout or "").strip()
        raise ReleaseError("dpkg-divert " + " ".join(args) + f": {message}")
    return result.stdout


def list_diversions(root: str | None) -> list[tuple[str, str, str]]:
    """(file, diverted-to, owner) lines from dpkg-divert --list."""
    result = []
    for line in _divert(root, "--list").splitlines():
        match = re.match(r"^diversion of (.+?) to (.+?) by (.+)$", line.strip())
        if match:
            result.append((match.group(1), match.group(2), match.group(3)))
    return result


def _same_layout(diversion: tuple[str, str, str], path: str) -> bool:
    file, to, owner = diversion
    return owner == PACKAGE and file == path and to == path + BACKUP_SUFFIX


def ensure_one(root: str | None, path: str) -> bool:
    """Make sure PACKAGE diverts path to path.raye without losing a backup."""
    backup = path + BACKUP_SUFFIX
    for diversion in list_diversions(root):
        if diversion[0] != path:
            continue
        if _same_layout(diversion, path):
            return False
        raise ReleaseError(
            f"{path} is already diverted to {diversion[1]} by {diversion[2]}")
    target = root_path(root, path)
    aside = root_path(root, backup)
    args = ["--package", PACKAGE, "--add", "--divert", backup]
    # If a previous run or an interrupted upgrade already left the real
    # original beside the target, never rename our replacement over it:
    # register the diversion in place and keep the backup untouched.
    if not os.path.lexists(aside) and os.path.lexists(target):
        args.append("--rename")
    else:
        args.append("--no-rename")
    _divert(root, *args, path)
    return True


def ensure_all(root: str | None) -> list[str]:
    added = []
    for path in TARGET_PATHS:
        if ensure_one(root, path):
            added.append(path)
    return added


def remove_file(path: pathlib.Path) -> None:
    if os.path.lexists(path) and not (path.is_dir() and not path.is_symlink()):
        path.unlink()


def restore_one(root: str | None, path: str, to: str) -> None:
    """Drop PACKAGE's diversion and put the .raye original back in place."""
    target = root_path(root, path)
    aside = root_path(root, to)
    if os.path.lexists(aside):
        # dpkg-divert --rename refuses to overwrite an existing target, so
        # remove our generated replacement first; the backup is then moved
        # back atomically by dpkg-divert.
        remove_file(target)
        _divert(root, "--package", PACKAGE, "--remove", "--rename",
                "--divert", to, path)
    else:
        _divert(root, "--package", PACKAGE, "--remove", "--no-rename",
                "--divert", to, path)
        remove_file(target)


def restore_all(root: str | None) -> list[str]:
    restored = []
    for file, to, owner in list_diversions(root):
        if owner != PACKAGE:
            continue
        restore_one(root, file, to)
        restored.append(file)
    return restored


def cleanup_obsolete(root: str | None) -> list[str]:
    """Restore files a previous version diverted but this one no longer owns."""
    restored = []
    for file, to, owner in list_diversions(root):
        if owner != PACKAGE or file in TARGET_PATHS:
            continue
        restore_one(root, file, to)
        restored.append(file)
    return restored


# ---- reading the Raye originals ----

def read_base(root: str | None, path: str) -> str | None:
    backup = root_path(root, path + BACKUP_SUFFIX)
    try:
        if backup.is_file() and not backup.is_symlink():
            return backup.read_text(encoding="utf-8", errors="replace")
    except OSError:
        return None
    return None


def parse_kv(text: str | None) -> dict[str, str]:
    values: dict[str, str] = {}
    for raw in (text or "").splitlines():
        line = raw.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        key = key.strip()
        if not KV_KEY.fullmatch(key):
            continue
        value = value.strip()
        if len(value) >= 2 and value[0] == value[-1] and value[0] in "\"'":
            quote = value[0]
            value = value[1:-1]
            if quote == '"':
                value = value.replace('\\"', '"').replace("\\\\", "\\")
        values[key] = value
    return values


def _token(value: str | None, fallback: str) -> str:
    cleaned = SAFE_TOKEN.sub("", (value or "").strip())
    return cleaned or fallback


def _quoted(value: str) -> str:
    value = value.replace("\\", "\\\\").replace('"', '\\"')
    return f'"{value}"'


# ---- renderers ----

def render_os_release(base: str | None) -> str:
    base = base if base is not None else FALLBACK_OS_RELEASE
    values = parse_kv(base)
    version = _token(values.get("VERSION_ID") or FALLBACK_VALUES["VERSION_ID"], "3.0")
    codename = _token(
        values.get("VERSION_CODENAME") or values.get("UBUNTU_CODENAME")
        or FALLBACK_VALUES["VERSION_CODENAME"], "resolute")
    ubuntu = _token(values.get("UBUNTU_CODENAME") or codename, "resolute")
    home = values.get("HOME_URL") or FALLBACK_VALUES["HOME_URL"]
    support = values.get("SUPPORT_URL") or FALLBACK_VALUES["SUPPORT_URL"]
    bug = values.get("BUG_REPORT_URL") or FALLBACK_VALUES["BUG_REPORT_URL"]

    canonical = {
        "PRETTY_NAME": f'PRETTY_NAME="RiftOS {version} ({VARIANT})"',
        "NAME": 'NAME="RiftOS"',
        "VERSION_ID": f'VERSION_ID="{version}"',
        "VERSION": f'VERSION="{version} ({VARIANT})"',
        "VERSION_CODENAME": f"VERSION_CODENAME={codename}",
        "ID": "ID=raye",
        "ID_LIKE": 'ID_LIKE="ubuntu debian"',
        "HOME_URL": f"HOME_URL={_quoted(home)}",
        "SUPPORT_URL": f"SUPPORT_URL={_quoted(support)}",
        "BUG_REPORT_URL": f"BUG_REPORT_URL={_quoted(bug)}",
        "VARIANT": f"VARIANT={_quoted(VARIANT)}",
        "VARIANT_ID": "VARIANT_ID=security",
        "LOGO": "LOGO=riftos-logo",
        "UBUNTU_CODENAME": f"UBUNTU_CODENAME={ubuntu}",
    }
    lines = [canonical[key] for key in OS_RELEASE_KEYS]
    # Keep any extra field the base adds (for example DOCUMENTATION_URL)
    # verbatim, so a base upgrade that adds one is not lost.
    for raw in base.splitlines():
        line = raw.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key = line.split("=", 1)[0].strip()
        if key in canonical or not KV_KEY.fullmatch(key):
            continue
        lines.append(line)
    return "\n".join(lines) + "\n"


def render_lsb_release(base_lsb: str | None, base_os: str | None) -> str:
    values = parse_kv(base_lsb if base_lsb is not None else FALLBACK_LSB_RELEASE)
    os_values = parse_kv(base_os if base_os is not None else FALLBACK_OS_RELEASE)
    release = _token(
        values.get("DISTRIB_RELEASE") or os_values.get("VERSION_ID")
        or FALLBACK_VALUES["VERSION_ID"], "3.0")
    codename = _token(
        values.get("DISTRIB_CODENAME") or os_values.get("VERSION_CODENAME")
        or os_values.get("UBUNTU_CODENAME") or FALLBACK_VALUES["VERSION_CODENAME"],
        "resolute")
    return (
        "DISTRIB_ID=RiftOS\n"
        f"DISTRIB_RELEASE={release}\n"
        f"DISTRIB_CODENAME={codename}\n"
        f'DISTRIB_DESCRIPTION="RiftOS {release} ({VARIANT})"\n'
    )


def _base_version(base_os: str | None) -> str:
    values = parse_kv(base_os if base_os is not None else FALLBACK_OS_RELEASE)
    return _token(values.get("VERSION_ID") or FALLBACK_VALUES["VERSION_ID"], "3.0")


def render_issue(base: str | None, base_os: str | None = None) -> str:
    version = _base_version(base_os)
    # Keep the agetty escapes (\n, \l) Raye's issue file uses; only the
    # visible system name changes and follows the base version.
    return f"RiftOS {version} ({VARIANT}) \\n \\l\n"


def render_issue_net(base: str | None, base_os: str | None = None) -> str:
    version = _base_version(base_os)
    return f"RiftOS {version} ({VARIANT})\n"


def render_motd(base: str | None, base_os: str | None = None) -> str:
    urls = URL_RE.findall(base or FALLBACK_MOTD)
    url = urls[0] if urls else FALLBACK_HELP_URL
    # Single-quote the URL for /bin/sh, keeping the base's handbook link.
    quoted = url.replace("'", "'\"'\"'")
    return (
        "#!/bin/sh\n"
        "# RiftOS help and handbook.\n"
        "printf '\\n * RiftOS - Help / Aide : %s\\n' '" + quoted + "'\n"
    )


def render_all(root: str | None) -> dict[str, tuple[bytes, int]]:
    base_os = read_base(root, "/usr/lib/raye/os-release")
    base_lsb = read_base(root, "/usr/lib/raye/lsb-release")
    base_issue = read_base(root, "/usr/lib/raye/issue")
    base_issue_net = read_base(root, "/usr/lib/raye/issue.net")
    base_motd = read_base(root, "/usr/lib/raye/motd/10-help-text")
    contents = {
        "/usr/lib/raye/os-release": render_os_release(base_os),
        "/usr/lib/raye/lsb-release": render_lsb_release(base_lsb, base_os),
        "/usr/lib/raye/issue": render_issue(base_issue, base_os),
        "/usr/lib/raye/issue.net": render_issue_net(base_issue_net, base_os),
        "/usr/lib/raye/motd/10-help-text": render_motd(base_motd, base_os),
    }
    modes = {path: mode for path, mode, _ in TARGETS}
    return {path: (contents[path].encode("utf-8"), modes[path]) for path in TARGET_PATHS}


# ---- writing ----

def write_if_changed(root: str | None, path: str, content: bytes, mode: int) -> bool:
    target = root_path(root, path)
    target.parent.mkdir(parents=True, exist_ok=True)
    if target.is_symlink() or (target.exists() and not target.is_file()):
        if target.is_dir() and not target.is_symlink():
            raise ReleaseError(f"{path} is a directory")
    if target.is_file() and not target.is_symlink():
        try:
            if target.read_bytes() == content:
                if stat.S_IMODE(target.stat().st_mode) != mode:
                    os.chmod(target, mode)
                return False
        except OSError:
            pass
    fd, temporary = tempfile.mkstemp(prefix=".riftos-release.", dir=str(target.parent))
    try:
        with os.fdopen(fd, "wb") as stream:
            stream.write(content)
            stream.flush()
            os.fsync(stream.fileno())
        os.chmod(temporary, mode)
        os.replace(temporary, target)
    finally:
        try:
            if os.path.lexists(temporary):
                os.unlink(temporary)
        except OSError:
            pass
    return True


def write_defaults(root: str | None) -> list[str]:
    """Write the built-in baseline identity files (used to stage the package).

    Unlike refresh(), this does not touch dpkg's diversion database: it
    only puts the generated files where the package build expects them.
    """
    changed = []
    for path, (content, mode) in render_all(None).items():
        if write_if_changed(root, path, content, mode):
            changed.append(path)
    return changed


def refresh(root: str | None, quiet: bool = False) -> list[str]:
    ensure_all(root)
    cleanup_obsolete(root)
    changed = []
    for path, (content, mode) in render_all(root).items():
        if write_if_changed(root, path, content, mode):
            changed.append(path)
            if not quiet:
                print(f"riftos-release: updated {path}")
    return changed


def main(argv=None, env=None) -> int:
    env = os.environ if env is None else env
    parser = argparse.ArgumentParser(prog="riftos-release.py")
    parser.add_argument("command", choices=("refresh", "ensure-diversions", "restore",
                                            "write-defaults"))
    parser.add_argument("--root", default=env.get("DPKG_ROOT", ""))
    parser.add_argument("--quiet", action="store_true")
    args = parser.parse_args(argv)
    try:
        if args.command == "refresh":
            refresh(args.root, args.quiet)
        elif args.command == "write-defaults":
            changed = write_defaults(args.root)
            if not args.quiet:
                for path in changed:
                    print(f"riftos-release: staged {path}")
        elif args.command == "ensure-diversions":
            if not args.quiet:
                for path in ensure_all(args.root):
                    print(f"riftos-release: diverted {path}")
        else:
            if not args.quiet:
                for path in restore_all(args.root):
                    print(f"riftos-release: restored {path}")
    except ReleaseError as exc:
        print(f"riftos-release: error: {exc}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
