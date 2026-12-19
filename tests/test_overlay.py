# SPDX-License-Identifier: GPL-3.0-or-later
"""Checks for the image overlay config, recipe and documentation."""
import re
import stat
import subprocess
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[1]
PKG_NAMES = ["raye-security", "raye-security-audit",
             "raye-security-defaults", "raye-security-branding"]


def test_overlay_package_list_matches_built_packages():
    lines = [line.strip() for line in
             (REPO / "config/packages/raye-security.list").read_text().splitlines()
             if line.strip() and not line.strip().startswith("#")]
    assert lines == ["raye-security", "raye-security-defaults",
                     "raye-security-branding"]
    # raye-security-audit is pulled in by the metapackage Dependency
    metapackage = REPO / "packages/raye-security/debian/control"
    if metapackage.is_file():
        text = metapackage.read_text()
        assert "raye-security-audit," in text
        assert "raye-security-defaults" not in re.search(
            r"^Depends: (.*?)(?:\n\S|\Z)", text, re.M | re.S).group(1)
    script = (REPO / "image/build-packages.sh").read_text()
    for pkg in PKG_NAMES:
        assert pkg in script, pkg
        # Package directories live in their own PRs/commits; when present,
        # each must be a complete Debian source package.
        pkg_dir = REPO / "packages" / pkg
        if pkg_dir.exists():
            assert (pkg_dir / "debian" / "changelog").is_file(), pkg
            assert (pkg_dir / "debian" / "control").is_file(), pkg


def test_preseed_values_are_complete_and_noninteractive():
    lines = [line.strip() for line in
             (REPO / "config/preseed/raye-security.preseed").read_text().splitlines()
             if line.strip() and not line.strip().startswith("#")]
    assert lines == [
        "wireshark-common wireshark-common/install-setuid boolean false",
        "rkhunter rkhunter/cron_daily_run boolean false",
        "rkhunter rkhunter/cron_db_update boolean false",
        "rkhunter rkhunter/apt_autogen boolean false",
        "aide-common aide/aideinit boolean false",
    ]
    for line in lines:
        owner, key, kind, value = line.split()
        assert kind == "boolean" and value == "false"
        assert key.split("/", 1)[0] in (owner, "aide")
    # defaults README (in the defaults package PR) documents the same answers
    defaults_readme = REPO / "packages/raye-security-defaults/README.md"
    if defaults_readme.is_file():
        defaults_preseed = defaults_readme.read_text().split("## Removal")[0]
        for line in lines:
            assert line in defaults_preseed, line


def test_image_recipe_is_syntax_clean_and_honest_about_hook_blocker():
    script = REPO / "image/build-packages.sh"
    assert script.stat().st_mode & stat.S_IXUSR
    result = subprocess.run(["sh", "-n", str(script)], capture_output=True, text=True)
    assert result.returncode == 0, result.stderr
    text = script.read_text()
    assert text.startswith("#!/bin/sh\n")
    assert "set -eu" in text
    assert "dpkg-buildpackage -b -us -uc" in text
    assert "config/packages/raye-security.list" in text
    assert "config/preseed/raye-security.preseed" in text
    assert "sha256sum" in text
    for forbidden in ("snap install", "add-apt-repository", "curl ", "wget ",
                      "http://", "https://"):
        assert forbidden not in text, forbidden
    hook = (REPO / "image/overlay-hook.md").read_text()
    assert "not yet in `Raye-Linux/iso`" in hook
    assert "debconf-set-selections" in hook
    assert "does not fork" in hook
    image_readme = " ".join((REPO / "image/README.md").read_text().split())
    assert "Current blocker" in image_readme
    assert "generic overlay hook" in image_readme
    for phrase in ("RiftOS", "Cybersecurity Edition",
                   "The cybersecurity edition of Raye Linux",
                   "raye-security-branding", "preseed"):
        assert phrase in image_readme, phrase


def test_branding_master_and_generator_are_present():
    master = REPO / "branding" / "rayelinixde.png"
    generator = REPO / "branding" / "generate.py"
    if not (master.is_file() and generator.is_file()):
        pytest.skip("branding generator inputs land in the branding package PR")
    gen = generator.read_text()
    for phrase in ("RiftOS", "Cybersecurity Edition",
                   "The cybersecurity edition of Raye Linux"):
        assert phrase in gen, phrase
    # the generator uses the supplied no-background logo as its only source
    assert "rayelinixde.png" in gen
    assert "CYAN" in gen and "BLUE" in gen or "cyan" in gen.lower()


def test_plan_reflects_approved_riftos_identity_and_overlay_hook():
    plan = " ".join((REPO / "docs" / "PLAN.md").read_text().split())
    for heading in ("## 7. Branding: RiftOS", "## 8. Security image build",
                    "## 10. Updates and boot safety", "## 13. Decisions and open items"):
        assert heading in plan, heading
    for phrase in (
        "rayelinixde.png", "RiftOS", "Cybersecurity Edition",
        "The cybersecurity edition of Raye Linux", "cyan/blue palette",
        "ID=raye", "raye-security-branding", "raye-release",
        "generic overlay hook", "debconf-set-selections",
        "priority 300", "branding-only boot presentation",
    ):
        assert phrase in plan, phrase
    # stale Raye-only branding requirements are gone from the active plan
    assert "No new logo replaces the Raye eye" not in plan
    assert "It is not a separate brand" not in plan
    assert "Raye Linux Security keeps the Raye identity" not in plan
    assert "proposal for review" not in plan


def test_top_level_readme_uses_riftos_identity():
    text = " ".join((REPO / "README.md").read_text().split())
    for phrase in (
        "RiftOS", "Cybersecurity Edition",
        "The cybersecurity edition of Raye Linux",
        "cyan/blue palette", "ID=raye", "raye-*", "raye:*",
        "raye-security-branding", "raye-security-defaults",
        "raye-security-audit", "image/build-packages.sh",
    ):
        assert phrase in text, phrase
    assert "Work in progress" not in text


def test_no_secrets_or_private_keys_in_overlay_docs():
    patterns = [re.compile(r"-----BEGIN [A-Z ]*PRIVATE KEY-----"),
                re.compile(r"\bgh[pousr]_[A-Za-z0-9]{20,}"),
                re.compile(r"\bAKIA[0-9A-Z]{16}\b")]
    for path in list((REPO / "config").rglob("*")) + list((REPO / "image").rglob("*")) + \
            [REPO / "README.md", REPO / "docs" / "PLAN.md"]:
        if path.is_file() and path.suffix != ".png":
            text = path.read_text(errors="ignore")
            for pattern in patterns:
                assert not pattern.search(text), path
