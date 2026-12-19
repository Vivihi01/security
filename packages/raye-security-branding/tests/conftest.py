# SPDX-License-Identifier: GPL-3.0-or-later
"""Shared helpers for the raye-security-branding tests."""
import importlib.util
import shutil
import subprocess
from pathlib import Path

import pytest

PKG = Path(__file__).resolve().parents[1]
DEBIAN = PKG / "debian"
BRANDING = PKG / "branding"
ASSETS = PKG / "assets"
TEST_TARGETS = (
    "/usr/lib/raye/os-release",
    "/usr/lib/raye/lsb-release",
    "/usr/lib/raye/issue",
    "/usr/lib/raye/issue.net",
    "/usr/lib/raye/motd/10-help-text",
)


@pytest.fixture(scope="session")
def helper():
    spec = importlib.util.spec_from_file_location(
        "riftos_release", BRANDING / "riftos-release.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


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


def diversions(root):
    out = subprocess.run(
        ["dpkg-divert", "--root", str(root), "--list"],
        capture_output=True, text=True, check=True).stdout
    return [line for line in out.splitlines() if line.strip()]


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
    theme = runtime_theme(themes / "riftos")
    result = subprocess.run(
        ["sh", str(BRANDING / "initramfs" / "riftos-plymouth"),
         "render", lang, kb],
        env={"PATH": "/usr/bin:/bin", "RIFTOS_PLYMOUTH_ROOT": str(root)},
        capture_output=True, text=True)
    return result, theme
