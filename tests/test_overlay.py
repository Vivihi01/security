# SPDX-License-Identifier: GPL-3.0-or-later
"""Checks for the Raye Shade overlay config, incremental build and docs."""
import os
import re
import shutil
import stat
import subprocess
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[1]
PKG_NAMES = ["raye-security", "raye-security-audit",
             "raye-security-defaults", "raye-security-branding"]
OLD_BRAND = "Rif" + "tOS"
OLD_SLUG = "rif" + "tos"
OLD_OS_NAME = "Raye " + "Linux Security"


def flat(path):
    return " ".join(path.read_text().split())


def test_overlay_package_list_matches_add_on_packages():
    lines = [line.strip() for line in
             (REPO / "config/packages/raye-security.list").read_text().splitlines()
             if line.strip() and not line.strip().startswith("#")]
    assert lines == ["raye-security", "raye-security-defaults",
                     "raye-security-branding"]
    metapackage = REPO / "packages/raye-security/debian/control"
    if metapackage.is_file():
        text = metapackage.read_text()
        assert "raye-security-audit," in text
        assert "raye-release," in text
        depends = re.search(r"^Depends: (.*?)(?:\n\S|\Z)", text, re.M | re.S).group(1)
        assert "raye-security-defaults" not in depends
        assert not re.search(r"raye-(?:release|base)\s*[\(=<>]", depends)
    script = (REPO / "image/build-packages.sh").read_text()
    for pkg in PKG_NAMES:
        assert pkg in script, pkg
        pkg_dir = REPO / "packages" / pkg
        if pkg_dir.exists():
            assert (pkg_dir / "debian" / "changelog").is_file(), pkg
            assert (pkg_dir / "debian" / "control").is_file(), pkg
            control = (pkg_dir / "debian" / "control").read_text()
            assert not re.search(r"raye-(?:release|base)\s*[\(=<>]", control), pkg
            assert "Breaks:" not in control and "Conflicts:" not in control, pkg
            if pkg != "raye-security-audit":
                deps = re.search(r"^Depends: (.*?)(?:\n\S|\Z)",
                                 control, re.M | re.S).group(1)
                assert re.search(r"(^|,|\s)raye-release(\s*,|\s|$)", deps), pkg
                assert "raye-release (" not in deps, pkg
            changelog = (pkg_dir / "debian" / "changelog").read_text()
            assert changelog.startswith(f"{pkg} (1.0) resolute; urgency=medium\n")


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
    defaults_readme = REPO / "packages/raye-security-defaults/README.md"
    if defaults_readme.is_file():
        defaults_preseed = defaults_readme.read_text().split("## Removal")[0]
        for line in lines:
            assert line in defaults_preseed, line


def test_image_script_is_syntax_clean_and_lists_packages():
    script = REPO / "image/build-packages.sh"
    assert script.stat().st_mode & stat.S_IXUSR
    result = subprocess.run(["sh", "-n", str(script)], capture_output=True, text=True)
    assert result.returncode == 0, result.stderr
    text = script.read_text()
    assert text.startswith("#!/bin/sh\n")
    assert "set -eu" in text
    assert "dpkg-buildpackage -b -us -uc" in text
    assert "source_hash" in text and "cache_valid" in text
    assert "--out" in text and "--cache" in text and "--force" in text
    assert "config/packages/raye-security.list" in text
    assert "config/preseed/raye-security.preseed" in text
    assert "sha256sum" in text
    out = subprocess.run(["sh", str(script), "--list"], capture_output=True,
                         text=True, check=True).stdout.split()
    assert out == PKG_NAMES
    noargs = subprocess.run(["sh", str(script)], capture_output=True, text=True)
    assert noargs.returncode == 2
    assert "choose at least one package" in noargs.stderr
    for forbidden in ("snap install", "add-apt-repository", "curl ", "wget ",
                      "http://", "https://"):
        assert forbidden not in text, forbidden


def make_fake_repo(tmp_path):
    repo = tmp_path / "repo"
    (repo / "image").mkdir(parents=True)
    (repo / "config/packages").mkdir(parents=True)
    (repo / "config/preseed").mkdir(parents=True)
    shutil.copy2(REPO / "image/build-packages.sh", repo / "image" / "build-packages.sh")
    shutil.copy2(REPO / "config/packages/raye-security.list",
                 repo / "config/packages/raye-security.list")
    shutil.copy2(REPO / "config/preseed/raye-security.preseed",
                 repo / "config/preseed/raye-security.preseed")
    shutil.copy2(REPO / "image/overlay-hook.md", repo / "image" / "overlay-hook.md")
    for pkg in PKG_NAMES:
        d = repo / "packages" / pkg / "debian"
        d.mkdir(parents=True)
        (d / "control").write_text(f"Source: {pkg}\nPackage: {pkg}\n")
        (d / "changelog").write_text(f"{pkg} (1.0) resolute; urgency=medium\n")
        (repo / "packages" / pkg / "source.txt").write_text("v1\n")
    bindir = tmp_path / "bin"
    bindir.mkdir()
    log = tmp_path / "fake-dpkg.log"
    stub = bindir / "dpkg-buildpackage"
    stub.write_text(
        "#!/bin/sh\n"
        "pkg=$(basename \"$PWD\")\n"
        "printf '%s %s\\n' \"$pkg\" \"$*\" >> \"$FAKE_DPKG_LOG\"\n"
        "printf 'fake-deb-%s\\n' \"$pkg\" > \"../${pkg}_1.0_all.deb\"\n"
    )
    stub.chmod(0o755)
    return repo, bindir, log


def run_build(repo, bindir, log, *args, check=True):
    env = {"PATH": str(bindir) + ":/usr/sbin:/usr/bin:/sbin:/bin",
           "FAKE_DPKG_LOG": str(log), "LANG": "C", "TMPDIR": str(log.parent)}
    result = subprocess.run(["sh", str(repo / "image" / "build-packages.sh"), *args],
                            env=env, capture_output=True, text=True)
    if check and result.returncode != 0:
        raise AssertionError(f"build failed ({result.returncode}):\n{result.stdout}\n{result.stderr}")
    return result


def test_incremental_build_only_selected_package_and_cache_reuse(tmp_path):
    repo, bindir, log = make_fake_repo(tmp_path)
    out = tmp_path / "out"
    r1 = run_build(repo, bindir, log, "--out", str(out), "raye-security-branding")
    assert "building raye-security-branding" in r1.stdout
    assert sorted(p.name for p in (out / "debs").iterdir()) == [
        "raye-security-branding_1.0_all.deb"]
    assert log.read_text().splitlines() == ["raye-security-branding -b -us -uc"]
    # only selected package built; overlay and checksum generated
    assert (out / "SHA256SUMS").read_text().strip().endswith(
        "  raye-security-branding_1.0_all.deb")
    assert (out / "overlay/packages.list").is_file()
    assert (out / "overlay/preseed/raye-security.preseed").is_file()
    assert (out / "overlay/README.overlay.md").is_file()
    assert not list((repo / "packages").rglob("*.deb"))  # repo tree stays clean

    # unchanged source: cached .deb reused, dpkg-buildpackage not invoked
    r2 = run_build(repo, bindir, log, "--out", str(out), "raye-security-branding")
    assert "unchanged (cached" in r2.stdout
    assert "building" not in r2.stdout
    assert log.read_text().splitlines() == ["raye-security-branding -b -us -uc"]
    assert sorted(p.name for p in (out / "debs").iterdir()) == [
        "raye-security-branding_1.0_all.deb"]

    # build a second package: does not rebuild the first
    run_build(repo, bindir, log, "--out", str(out), "raye-security-audit")
    assert log.read_text().splitlines() == [
        "raye-security-branding -b -us -uc", "raye-security-audit -b -us -uc"]
    assert sorted(p.name for p in (out / "debs").iterdir()) == [
        "raye-security-audit_1.0_all.deb", "raye-security-branding_1.0_all.deb"]
    sums = (out / "SHA256SUMS").read_text()
    assert "raye-security-audit_1.0_all.deb" in sums
    assert "raye-security-branding_1.0_all.deb" in sums

    # change only branding: only branding rebuilds; audit stays cached
    (repo / "packages/raye-security-branding/source.txt").write_text("v2\n")
    r3 = run_build(repo, bindir, log, "--out", str(out), "raye-security-branding")
    assert "building raye-security-branding" in r3.stdout
    assert log.read_text().splitlines()[-1] == "raye-security-branding -b -us -uc"
    assert len(log.read_text().splitlines()) == 3
    r4 = run_build(repo, bindir, log, "--out", str(out), "raye-security-audit")
    assert "unchanged (cached" in r4.stdout
    assert len(log.read_text().splitlines()) == 3

    # --force rebuilds even when cached
    r5 = run_build(repo, bindir, log, "--out", str(out), "--force",
                   "raye-security-audit")
    assert "building raye-security-audit" in r5.stdout
    assert len(log.read_text().splitlines()) == 4


def test_incremental_build_all_and_separate_cache_dir(tmp_path):
    repo, bindir, log = make_fake_repo(tmp_path)
    out = tmp_path / "out"
    cache = tmp_path / "cache"
    run_build(repo, bindir, log, "--out", str(out), "--cache", str(cache), "all")
    assert [line.split()[0] for line in log.read_text().splitlines()] == PKG_NAMES
    assert sorted(p.name for p in (out / "debs").iterdir()) == sorted(
        f"{pkg}_1.0_all.deb" for pkg in PKG_NAMES)
    assert (tmp_path / "cache").is_dir()
    # cache dir can serve a fresh output dir without rebuilding
    out2 = tmp_path / "out2"
    r = run_build(repo, bindir, log, "--out", str(out2), "--cache", str(cache),
                  "raye-security-defaults")
    assert "unchanged (cached" in r.stdout
    assert sorted(p.name for p in (out2 / "debs").iterdir()) == [
        "raye-security-defaults_1.0_all.deb"]


def test_docs_describe_raye_shade_update_architecture_and_upstream():
    upstream = flat(REPO / "docs/UPSTREAM.md")
    for phrase in (
        "Raye Shade", "Cybersecurity Edition of Raye Linux",
        "official", "Raye Linux 3.0", "Raye-Linux/iso", "Raye-Linux/update",
        "Raye-Linux/theme", "Raye-Linux/packages", "publish-repo",
        "--add-debs", "overlay", "debconf-set-selections", "Origin: Raye",
        "RAYE_IS_SYSTEM", "raye-update 3.0.0~alpha4", "raye-theme 1.0.30",
        "Required from Raye maintainers", "Optional",
        "no mandatory change", "No upstream repository has been modified",
    ):
        assert phrase in upstream, phrase
    image_readme = flat(REPO / "image/README.md")
    for phrase in (
        "Raye Shade", "Cybersecurity Edition of Raye Linux", "Raye Linux 3.0",
        "image/build-packages.sh raye-security-branding",
        "image/build-packages.sh raye-security-audit",
        "image/build-packages.sh raye-security-defaults",
        "image/build-packages.sh raye-security",
        "cache", "Raye Update",
        "Origin: Raye", "no ISO reinstall", "docs/UPSTREAM.md",
    ):
        assert phrase in image_readme, phrase
    hook = flat(REPO / "image/overlay-hook.md")
    for phrase in ("RAYE_OVERLAY", "debconf-set-selections", "packages.list",
                   "preseed", "not yet in `Raye-Linux/iso`",
                   "incremental", "Origin: Raye"):
        assert phrase in hook, phrase
    config_readme = flat(REPO / "config/README.md")
    for phrase in ("Raye Shade", "Raye Linux 3.0", "Origin: Raye",
                   "Raye Update", "image/build-packages.sh",
                   "raye-release"):
        assert phrase in config_readme, phrase


def test_branding_master_and_generator_use_raye_shade_identity():
    master = REPO / "branding" / "rayelinixde.png"
    generator = REPO / "branding" / "generate.py"
    if not (master.is_file() and generator.is_file()):
        pytest.skip("branding generator inputs live in the branding package PR")
    gen = generator.read_text()
    for phrase in ("Raye Shade", "Cybersecurity Edition of Raye Linux",
                   "The cybersecurity edition of Raye Linux", "rayelinixde.png"):
        assert phrase in gen, phrase
    assert OLD_BRAND not in gen and OLD_SLUG not in gen.lower()
    assert "Raye Shade palette" in gen or "Raye Shade cyan/blue palette" in gen


def test_plan_and_readme_describe_raye_shade_on_raye_linux_3_0():
    for rel in ("README.md", "docs/PLAN.md"):
        text = flat(REPO / rel)
        for phrase in (
            "Raye Shade", "Cybersecurity Edition of Raye Linux",
            "Raye Linux 3.0", "official", "raye-release",
            "Origin: Raye", "Raye Update", "raye-theme 1.0.30",
            "raye-shade", "incremental", "UPSTREAM.md",
            "70-raye-shade-theme.cfg", "zz-raye-shade-branding.conf",
        ):
            assert phrase in text, (rel, phrase)
        assert OLD_BRAND not in text, rel
        assert OLD_OS_NAME not in text, rel
        assert "proposal for review" not in text
    plan = flat(REPO / "docs/PLAN.md")
    for phrase in (
        "raye-release` files", "never modified or diverted",
        "No base package version is pinned", "raye-shade-release",
        "no ISO reinstall", "publish-repo", "overlay hook",
        "Raye-Linux/iso", "Raye-Linux/update", "Raye-Linux/theme",
        "Raye-Linux/packages", "Decisions and open items",
    ):
        assert phrase in plan, phrase


def test_repository_has_no_old_branding_or_secrets():
    patterns = [re.compile(r"-----BEGIN [A-Z ]*PRIVATE KEY-----"),
                re.compile(r"\bgh[pousr]_[A-Za-z0-9]{20,}"),
                re.compile(r"\bAKIA[0-9A-Z]{16}\b"),
                re.compile(r"\bsk-[A-Za-z0-9]{20,}")]
    scanned = 0
    for path in REPO.rglob("*"):
        if not path.is_file() or ".git" in path.parts or path.suffix == ".png":
            continue
        if "__pycache__" in path.parts or path.suffix == ".pyc":
            continue
        if path.name == "test_overlay.py":
            continue  # holds only concatenated self-checks, no literal brand
        text = path.read_text(errors="ignore")
        assert OLD_BRAND not in text, path
        assert OLD_SLUG not in text.lower(), path
        assert OLD_OS_NAME not in text, path
        for pattern in patterns:
            assert not pattern.search(text), (path, pattern.pattern)
        scanned += 1
    if (REPO / "packages/raye-security-branding").is_dir():
        assert scanned > 50
    else:
        assert scanned > 5  # standalone overlay/docs branch before package PRs merge
