# SPDX-License-Identifier: GPL-3.0-or-later
"""Shared helpers for the raye-security-branding tests."""
import shutil
import subprocess
from pathlib import Path

import pytest

PKG = Path(__file__).resolve().parents[1]
DEBIAN = PKG / "debian"
BRANDING = PKG / "branding"
ASSETS = PKG / "assets"

# Files owned by raye-release, which this add-on must never ship or touch.
RAYE_RELEASE_PATHS = (
    "/usr/lib/raye/os-release",
    "/usr/lib/raye/lsb-release",
    "/usr/lib/raye/issue",
    "/usr/lib/raye/issue.net",
    "/usr/lib/raye/motd/10-help-text",
)
RAYE_RELEASE_SYMLINKS = (
    "/usr/lib/os-release",
    "/etc/lsb-release",
    "/etc/issue",
    "/etc/issue.net",
    "/etc/update-motd.d/10-help-text",
)
RAYE_RELEASE_CONTENT = {
    "/usr/lib/raye/os-release": """\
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
""",
    "/usr/lib/raye/lsb-release": """\
DISTRIB_ID=Raye
DISTRIB_RELEASE=3.0
DISTRIB_CODENAME=resolute
DISTRIB_DESCRIPTION="Raye Linux 3.0"
""",
    "/usr/lib/raye/issue": "Raye Linux 3.0 \\n \\l\n\n",
    "/usr/lib/raye/issue.net": "Raye Linux 3.0\n",
    "/usr/lib/raye/motd/10-help-text":
        "#!/bin/sh\nprintf '\\n * Help / Aide : https://github.com/Raye-Linux/handbook\\n'\n",
}


def run_script(name, action, root, extra_env=None, check=True):
    env = {
        "PATH": str(PKG / "tests" / "stub") + ":" + "/usr/sbin:/usr/bin:/sbin:/bin",
        "DPKG_ROOT": str(root),
        "PKG_LOG": str(Path(root) / "stub.log"),
        "PKG_STUB": str(PKG / "tests" / "stub"),
    }
    if extra_env:
        env.update(extra_env)
    env.setdefault("LANG", "C")
    result = subprocess.run(
        ["sh", str(DEBIAN / ("raye-security-branding." + name)), action],
        env=env, capture_output=True, text=True)
    if check and result.returncode != 0:
        raise AssertionError(
            f"{name} {action} failed ({result.returncode}):\n"
            f"stdout: {result.stdout}\nstderr: {result.stderr}")
    return result


def make_root(tmp_path, name="root"):
    root = tmp_path / name
    (root / "var/lib/dpkg").mkdir(parents=True)
    (root / "var/lib/dpkg/diversions").write_text("")
    return root


def write_root(root, path, content, mode=0o644):
    target = Path(root) / path.lstrip("/")
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(content)
    target.chmod(mode)
    return target


def seed_raye_release(root):
    """Real raye-release files and symlinks as the official base ships them."""
    for path, content in RAYE_RELEASE_CONTENT.items():
        write_root(root, path, content, 0o755 if path.endswith("10-help-text") else 0o644)
    links = {
        "/usr/lib/os-release": "raye/os-release",
        "/etc/lsb-release": "../usr/lib/raye/lsb-release",
        "/etc/issue": "../usr/lib/raye/issue",
        "/etc/issue.net": "../usr/lib/raye/issue.net",
        "/etc/update-motd.d/10-help-text": "../../usr/lib/raye/motd/10-help-text",
    }
    for path, target in links.items():
        link = Path(root) / path.lstrip("/")
        link.parent.mkdir(parents=True, exist_ok=True)
        link.symlink_to(target)


def runtime_theme(dest):
    """A merged runtime copy of the Plymouth theme (branding/ + assets/)."""
    dest = Path(dest)
    dest.mkdir(parents=True, exist_ok=True)
    for src in (BRANDING / "plymouth", ASSETS / "plymouth"):
        for item in src.iterdir():
            if item.is_file():
                shutil.copy2(item, dest / item.name)
    return dest


def render_script(tmp_path, lang, kb=""):
    root = tmp_path / f"render-{lang}-{kb or 'none'}"
    themes = root / "usr/share/plymouth/themes"
    themes.mkdir(parents=True, exist_ok=True)
    theme = runtime_theme(themes / "raye-shade")
    result = subprocess.run(
        ["sh", str(BRANDING / "initramfs" / "raye-shade-plymouth"),
         "render", lang, kb],
        env={"PATH": "/usr/bin:/bin", "RAYE_SHADE_PLYMOUTH_ROOT": str(root)},
        capture_output=True, text=True)
    return result, theme
