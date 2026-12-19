# SPDX-License-Identifier: GPL-3.0-or-later
"""RiftOS identity generation, diversion ownership and restore behaviour."""
import os
import stat
import subprocess

import pytest

from conftest import TEST_TARGETS, diversions, make_root, write_root

BASE_OS = """\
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
BASE_LSB = """\
DISTRIB_ID=Raye
DISTRIB_RELEASE=3.0
DISTRIB_CODENAME=resolute
DISTRIB_DESCRIPTION="Raye Linux 3.0"
"""
BASE_ISSUE = "Raye Linux 3.0 \\n \\l\n"
BASE_ISSUE_NET = "Raye Linux 3.0\n"
BASE_MOTD = (
    "#!/bin/sh\n"
    "printf '\\n * Help / Aide : https://github.com/Raye-Linux/handbook\\n'\n"
)
BASE_FILES = {
    "/usr/lib/raye/os-release": BASE_OS,
    "/usr/lib/raye/lsb-release": BASE_LSB,
    "/usr/lib/raye/issue": BASE_ISSUE,
    "/usr/lib/raye/issue.net": BASE_ISSUE_NET,
    "/usr/lib/raye/motd/10-help-text": BASE_MOTD,
}


def base_root(tmp_path, name="root", files=None):
    root = make_root(tmp_path, name)
    for path, content in (files or BASE_FILES).items():
        write_root(root, path, content, 0o755 if path.endswith("10-help-text") else 0o644)
    return root


def divert_list(root):
    return diversions(root)


# ---- renderers ----

def test_fallback_os_release_is_riftos_with_raye_identity(helper):
    text = helper.render_os_release(None)
    values = helper.parse_kv(text)
    assert values["NAME"] == "RiftOS"
    assert values["PRETTY_NAME"] == "RiftOS 3.0 (Cybersecurity Edition)"
    assert values["VERSION"] == "3.0 (Cybersecurity Edition)"
    assert values["VERSION_ID"] == "3.0"
    assert values["VERSION_CODENAME"] == "resolute"
    assert values["UBUNTU_CODENAME"] == "resolute"
    assert values["VARIANT"] == "Cybersecurity Edition"
    assert values["VARIANT_ID"] == "security"
    assert values["LOGO"] == "riftos-logo"
    # technical identity stays Raye's
    assert values["ID"] == "raye"
    assert values["ID_LIKE"] == "ubuntu debian"
    assert "ID=raye\n" in text
    assert "ID_LIKE=\"ubuntu debian\"\n" in text
    assert values["HOME_URL"] == "https://github.com/Raye-Linux"
    assert values["SUPPORT_URL"] == "https://github.com/Raye-Linux/handbook"
    assert values["BUG_REPORT_URL"] == "https://github.com/Raye-Linux/releases/issues"
    assert "raye-eye" not in text


def test_os_release_follows_base_version_and_keeps_extra_keys(helper):
    base = BASE_OS.replace("3.0", "3.1").replace("resolute", "questing")
    base = base.replace('LOGO=raye-eye', 'LOGO=raye-eye\nDOCUMENTATION_URL="https://github.com/Raye-Linux/handbook"\n')
    text = helper.render_os_release(base)
    values = helper.parse_kv(text)
    assert values["PRETTY_NAME"] == "RiftOS 3.1 (Cybersecurity Edition)"
    assert values["VERSION"] == "3.1 (Cybersecurity Edition)"
    assert values["VERSION_ID"] == "3.1"
    assert values["VERSION_CODENAME"] == "questing"
    assert values["UBUNTU_CODENAME"] == "questing"
    assert values["ID"] == "raye"
    assert values["DOCUMENTATION_URL"] == "https://github.com/Raye-Linux/handbook"


def test_lsb_release_and_issue_files(helper):
    rendered = helper.render_all(None)
    lsb = rendered["/usr/lib/raye/lsb-release"][0].decode()
    assert "DISTRIB_ID=RiftOS\n" in lsb
    assert "DISTRIB_RELEASE=3.0\n" in lsb
    assert "DISTRIB_CODENAME=resolute\n" in lsb
    assert 'DISTRIB_DESCRIPTION="RiftOS 3.0 (Cybersecurity Edition)"\n' in lsb
    assert "Raye" not in lsb

    issue = rendered["/usr/lib/raye/issue"][0].decode()
    assert issue == "RiftOS 3.0 (Cybersecurity Edition) \\n \\l\n"
    assert rendered["/usr/lib/raye/issue.net"][0].decode() == \
        "RiftOS 3.0 (Cybersecurity Edition)\n"
    # modes
    assert rendered["/usr/lib/raye/os-release"][1] == 0o644
    assert rendered["/usr/lib/raye/motd/10-help-text"][1] == 0o755
    assert rendered["/usr/lib/raye/motd/10-help-text"][0].decode().startswith("#!/bin/sh\n")


def test_issue_follows_base_version(helper):
    base = BASE_OS.replace("3.0", "3.1").replace("resolute", "questing")
    assert helper.render_issue(BASE_ISSUE, base) == \
        "RiftOS 3.1 (Cybersecurity Edition) \\n \\l\n"
    assert helper.render_issue_net(BASE_ISSUE_NET, base) == \
        "RiftOS 3.1 (Cybersecurity Edition)\n"
    lsb = helper.render_lsb_release(BASE_LSB.replace("3.0", "3.1"), base)
    assert "DISTRIB_RELEASE=3.1\n" in lsb
    assert "DISTRIB_CODENAME=resolute\n" in lsb
    assert 'DISTRIB_DESCRIPTION="RiftOS 3.1 (Cybersecurity Edition)"\n' in lsb


def test_motd_keeps_base_handbook_url_and_runs(helper, tmp_path):
    rendered = helper.render_all(None)["/usr/lib/raye/motd/10-help-text"][0].decode()
    script = tmp_path / "motd"
    script.write_text(rendered)
    out = subprocess.run(["sh", str(script)], capture_output=True, text=True, check=True).stdout
    assert "RiftOS - Help / Aide : https://github.com/Raye-Linux/handbook" in out

    other = "#!/bin/sh\nprintf ' * Help : https://example.org/docs\\n'\n"
    out2 = helper.render_motd(other, None)
    assert "https://example.org/docs" in out2
    assert "Raye" not in out2
    # no URL in the base: deterministic Raye handbook fallback
    assert helper.render_motd("#!/bin/sh\necho hi\n", None) == helper.render_motd(None, None)


# ---- writing defaults, diversion lifecycle ----

def test_write_defaults_creates_exact_files_modes(helper, tmp_path):
    root = tmp_path / "staging"
    changed = helper.write_defaults(str(root))
    assert sorted(changed) == sorted(TEST_TARGETS)
    for path, (content, mode) in helper.render_all(None).items():
        target = root / path.lstrip("/")
        assert target.read_bytes() == content
        assert stat.S_IMODE(target.stat().st_mode) == mode


def test_refresh_diverts_base_files_and_is_idempotent(helper, tmp_path):
    root = base_root(tmp_path)
    changed = helper.refresh(str(root), quiet=True)
    assert sorted(changed) == sorted(TEST_TARGETS)

    lines = divert_list(root)
    assert len(lines) == len(TEST_TARGETS)
    for path in TEST_TARGETS:
        assert any(line == f"diversion of {path} to {path}.raye by raye-security-branding"
                   for line in lines), lines
        # original kept in .raye, generated RiftOS file visible at target
        backup = root / (path + ".raye").lstrip("/")
        target = root / path.lstrip("/")
        assert backup.read_text() == BASE_FILES[path]
        assert "RiftOS" in target.read_text()
        if path.endswith(("os-release", "lsb-release")):
            assert "DISTRIB_ID=Raye" not in target.read_text()
            assert "Raye Linux" not in target.read_text()
    motd = root / "usr/lib/raye/motd/10-help-text"
    assert stat.S_IMODE(motd.stat().st_mode) == 0o755
    assert not list((root / "usr/lib/raye").glob(".riftos-release.*"))

    # second run: nothing rewritten, mtime unchanged
    before = {p: (root / p.lstrip("/")).stat().st_mtime_ns for p in TEST_TARGETS}
    assert helper.refresh(str(root), quiet=True) == []
    after = {p: (root / p.lstrip("/")).stat().st_mtime_ns for p in TEST_TARGETS}
    assert before == after
    assert len(divert_list(root)) == len(TEST_TARGETS)


def test_refresh_keeps_raye_release_symlinks_untouched(helper, tmp_path):
    root = base_root(tmp_path)
    links = {
        "/usr/lib/os-release": "raye/os-release",
        "/etc/lsb-release": "../usr/lib/raye/lsb-release",
        "/etc/issue": "../usr/lib/raye/issue",
        "/etc/issue.net": "../usr/lib/raye/issue.net",
        "/etc/update-motd.d/10-help-text": "../../usr/lib/raye/motd/10-help-text",
    }
    for path, target in links.items():
        link = root / path.lstrip("/")
        link.parent.mkdir(parents=True, exist_ok=True)
        os.symlink(target, link)
    helper.refresh(str(root), quiet=True)
    for path, target in links.items():
        link = root / path.lstrip("/")
        assert link.is_symlink() and os.readlink(link) == target
        resolved = (link.parent / target).resolve()
        assert str(resolved).startswith(str(root.resolve()))
        assert resolved.read_text().startswith(("PRETTY_NAME=\"RiftOS", "DISTRIB_ID=RiftOS",
                                                "RiftOS", "#!/bin/sh"))
    assert not any(path in divert_list(root) for path in links)


def test_refresh_regenerates_when_raye_base_drifts(helper, tmp_path):
    root = base_root(tmp_path)
    helper.refresh(str(root), quiet=True)
    new_os = BASE_OS.replace("3.0", "3.1").replace("resolute", "questing")
    new_lsb = BASE_LSB.replace("3.0", "3.1").replace("resolute", "questing")
    new_issue = "Raye Linux 3.1 \\n \\l\n"
    new_issue_net = "Raye Linux 3.1\n"
    write_root(root, "/usr/lib/raye/os-release.raye", new_os)
    write_root(root, "/usr/lib/raye/lsb-release.raye", new_lsb)
    write_root(root, "/usr/lib/raye/issue.raye", new_issue)
    write_root(root, "/usr/lib/raye/issue.net.raye", new_issue_net)

    changed = helper.refresh(str(root), quiet=True)
    assert sorted(changed) == sorted(p for p in TEST_TARGETS if not p.endswith("10-help-text"))
    values = helper.parse_kv((root / "usr/lib/raye/os-release").read_text())
    assert values["PRETTY_NAME"] == "RiftOS 3.1 (Cybersecurity Edition)"
    assert values["ID"] == "raye"
    assert values["VERSION_CODENAME"] == "questing"
    assert (root / "usr/lib/raye/os-release.raye").read_text() == new_os
    assert "RiftOS 3.1" in (root / "usr/lib/raye/issue").read_text()
    assert "RiftOS 3.1 (Cybersecurity Edition)" in \
        (root / "usr/lib/raye/lsb-release").read_text()
    # motd did not drift: untouched
    assert "RiftOS - Help" in (root / "usr/lib/raye/motd/10-help-text").read_text()


def test_cleanup_obsolete_only_touches_our_old_entries(helper, tmp_path):
    root = base_root(tmp_path)
    helper.refresh(str(root), quiet=True)
    subprocess.run(["dpkg-divert", "--root", str(root), "--package", "other-pkg",
                    "--add", "--divert", "/usr/lib/raye/foreign.raye",
                    "/usr/lib/raye/foreign"], check=True, capture_output=True)
    obsolete = "/usr/lib/raye/old-name"
    write_root(root, obsolete + ".raye", "current base original\n", 0o644)
    write_root(root, obsolete, "old generated\n", 0o644)
    subprocess.run(["dpkg-divert", "--root", str(root), "--package",
                    "raye-security-branding", "--add", "--divert", obsolete + ".raye",
                    obsolete], check=True, capture_output=True)

    changed = helper.refresh(str(root), quiet=True)
    assert changed == []
    target = root / obsolete.lstrip("/")
    restored = root / (obsolete + ".raye").lstrip("/")
    # --rename moved the backup back to the target; either way it is back
    assert target.read_text() == "current base original\n"
    assert not restored.exists()
    lines = divert_list(root)
    assert f"diversion of {obsolete} to {obsolete}.raye by raye-security-branding" not in lines
    assert any("other-pkg" in line and "/usr/lib/raye/foreign" in line for line in lines)


def test_restore_puts_originals_back_and_keeps_foreign_diversions(helper, tmp_path):
    root = base_root(tmp_path)
    helper.refresh(str(root), quiet=True)
    subprocess.run(["dpkg-divert", "--root", str(root), "--package", "other-pkg",
                    "--add", "--divert", "/usr/lib/raye/foreign.raye",
                    "/usr/lib/raye/foreign"], check=True, capture_output=True)
    restored = helper.restore_all(str(root))
    assert sorted(restored) == sorted(TEST_TARGETS)
    for path, original in BASE_FILES.items():
        target = root / path.lstrip("/")
        assert target.read_text() == original
        assert not (root / (path + ".raye").lstrip("/")).exists()
    lines = divert_list(root)
    assert all("raye-security-branding" not in line for line in lines)
    assert any("other-pkg" in line for line in lines)


def test_restore_without_backup_uses_no_rename_fallback(helper, tmp_path):
    root = make_root(tmp_path)
    for path in TEST_TARGETS:
        subprocess.run(["dpkg-divert", "--root", str(root), "--package",
                        "raye-security-branding", "--add", "--rename",
                        "--divert", path + ".raye", path],
                       check=True, capture_output=True)
        # create the generated replacement that remove must clean up
        write_root(root, path, "diversion of RiftOS\n")
    restored = helper.restore_all(str(root))
    assert sorted(restored) == sorted(TEST_TARGETS)
    assert divert_list(root) == []
    for path in TEST_TARGETS:
        assert not (root / path.lstrip("/")).exists()


def test_foreign_diversion_on_our_path_is_an_error(helper, tmp_path):
    root = base_root(tmp_path)
    subprocess.run(["dpkg-divert", "--root", str(root), "--package", "other-pkg",
                    "--add", "--rename", "--divert", "/usr/lib/raye/os-release.raye",
                    "/usr/lib/raye/os-release"], check=True, capture_output=True)
    with pytest.raises(helper.ReleaseError, match="already diverted"):
        helper.ensure_all(str(root))
    assert any("other-pkg" in line for line in divert_list(root))
    assert "PRETTY_NAME=\"Raye" in (root / "usr/lib/raye/os-release.raye").read_text()


def test_ensure_diversions_with_leftover_backup_preserves_it(helper, tmp_path):
    root = make_root(tmp_path)
    # lost diversion database: base backup exists, generated file at target
    write_root(root, "/usr/lib/raye/os-release.raye", "OLD BASE\n")
    write_root(root, "/usr/lib/raye/os-release", "RiftOS generated\n")
    helper.ensure_one(str(root), "/usr/lib/raye/os-release")
    assert (root / "usr/lib/raye/os-release.raye").read_text() == "OLD BASE\n"
    assert (root / "usr/lib/raye/os-release").read_text() == "RiftOS generated\n"
    assert any("diversion of /usr/lib/raye/os-release to /usr/lib/raye/os-release.raye"
               in line for line in divert_list(root))


def test_write_if_changed_rejects_directory(helper, tmp_path):
    root = tmp_path / "root"
    (root / "usr/lib/raye/os-release").mkdir(parents=True)
    with pytest.raises(helper.ReleaseError, match="is a directory"):
        helper.write_if_changed(str(root), "/usr/lib/raye/os-release", b"x", 0o644)


def test_cli_and_env_root(helper, tmp_path, capsys):
    root = base_root(tmp_path)
    assert helper.main(["refresh", "--root", str(root), "--quiet"], env={}) == 0
    assert capsys.readouterr().out == ""
    assert helper.main(["refresh", "--root", str(root), "--quiet"], env={}) == 0
    assert capsys.readouterr().out == ""
    assert helper.main(["ensure-diversions", "--quiet"], env={"DPKG_ROOT": str(root)}) == 0
    assert capsys.readouterr().out == ""
    assert helper.main(["restore", "--root", str(root)], env={}) == 0
    assert "restored /usr/lib/raye/os-release" in capsys.readouterr().out
    assert divert_list(root) == []
