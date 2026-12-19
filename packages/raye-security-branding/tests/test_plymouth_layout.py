# SPDX-License-Identifier: GPL-3.0-or-later
"""Layout regression tests for the RiftOS Plymouth script.

Adapted from Raye Linux's GPL-3.0-or-later theme test suite: the script is
run by plyscript.py, which lays screens out the way plymouth's script
plugin does, and checks that the RiftOS lockup, ring and words sit as one
block in the middle of every screen in the boot states.
"""
import subprocess
from pathlib import Path

import pytest

pytest.importorskip("PIL")
from conftest import PKG, runtime_theme  # noqa: E402
from plyscript import Plymouth  # noqa: E402

HOOK = PKG / "branding" / "initramfs" / "riftos-plymouth"
TOLERANCE = 2
FPS = 60
SETTLE = FPS  # longer than any glide
LANGS = ["en", "fr", "es", "de", "pt", "it"]
SCREENS = {
    "1080p": [(1920, 1080)],
    "laptop+monitor": [(1366, 768), (1920, 1080)],
    "portrait+landscape": [(1080, 1920), (1920, 1080)],
}


@pytest.fixture(scope="module", params=LANGS)
def rendered(request, tmp_path_factory):
    root = tmp_path_factory.mktemp("root-" + request.param)
    themes = root / "usr/share/plymouth/themes"
    themes.mkdir(parents=True)
    theme = runtime_theme(themes / "riftos")
    result = subprocess.run(
        ["sh", str(HOOK), "render", request.param, ""],
        env={"PATH": "/usr/bin:/bin", "RIFTOS_PLYMOUTH_ROOT": str(root)},
        capture_output=True, text=True, check=True)
    return result.stdout, theme


def boot(script, theme, screens, mode="boot", tpm=False):
    files = {"tpm.png": "tpm-marker.png"} if tpm else {}
    p = Plymouth(script, theme, screens, mode=mode, files=files)
    p.frames(3)
    return p


def password(p):
    p.callback("DisplayPassword", "Please unlock disk sda3_crypt:", 0.0)
    p.frames(2)
    p.callback("DisplayPassword", "Please unlock disk sda3_crypt:", 5.0)


def wrong_password(p):
    password(p)
    p.callback("DisplayNormal")
    p.frames(20)
    p.callback("DisplayPassword", "Please unlock disk sda3_crypt:", 0.0)


def tpm_changed(p):
    p.callback("DisplayPassword", "Please unlock disk sda3_crypt:", 0.0)
    p.frames(5)
    p.message("raye:tpm-failed")


def updates(p, n="37"):
    p.message("raye:mode:updates")
    p.callback("SystemUpdate", n)


def updates_done(p):
    updates(p, "90")
    p.frames(SETTLE)
    p.message("raye:mode:boot")


STATES = {
    "boot": ("boot", None),
    "prepare": ("reboot", lambda p: p.message("raye:mode:prepare")),
    "updates": ("boot", updates),
    "firmware": ("boot", lambda p: p.message("raye:mode:firmware-upgrade")),
    "password": ("boot", password),
    "wrong-password": ("boot", wrong_password),
    "question": ("boot", lambda p: p.callback("DisplayQuestion", "Name:", "abc")),
    "handoff": ("boot", lambda p: p.message("raye:handoff")),
}


def off_centre(p):
    """(screen size, dx, dy) of the block on every screen."""
    out = []
    for (sx, sy, sw, sh), box in p.ink_boxes():
        assert box is not None, f"nothing drawn on the {sw}x{sh} screen"
        x0, y0, x1, y1 = box
        assert x0 > 0 and y0 > 0 and x1 < sw and y1 < sh, f"block cut on {sw}x{sh}: {box}"
        out.append(((sw, sh), (x0 + x1) / 2 - sw / 2, (y0 + y1) / 2 - sh / 2))
    return out


def assert_centred(p, what, moving=True):
    for size, dx, dy in off_centre(p):
        tol = TOLERANCE + (0.02 * min(size) if moving else 0)
        assert abs(dx) <= tol and abs(dy) <= tol, \
            f"{what}: block {dx:+.1f},{dy:+.1f} px off the middle of the {size[0]}x{size[1]} screen"


@pytest.mark.parametrize("state", STATES)
@pytest.mark.parametrize("screens", SCREENS)
def test_block_in_the_middle(rendered, screens, state):
    script, theme = rendered
    mode, act = STATES[state]
    p = boot(script, theme, SCREENS[screens], mode)
    if act:
        act(p)
    p.frames(SETTLE)
    assert_centred(p, f"{state} on {screens}", moving=state != "handoff")


def test_tpm_changed_in_the_middle(rendered):
    script, theme = rendered
    p = boot(script, theme, SCREENS["laptop+monitor"], tpm=True)
    tpm_changed(p)
    p.frames(SETTLE)
    assert_centred(p, "tpm")


def test_quit_leaves_the_block_in_the_middle(rendered):
    script, theme = rendered
    p = boot(script, theme, SCREENS["laptop+monitor"])
    updates_done(p)
    p.frames(SETTLE)
    p.callback("Quit")
    assert_centred(p, "quit")


@pytest.mark.parametrize("state", ["boot", "updates", "password"])
def test_monitor_plugged_in_later(rendered, state):
    script, theme = rendered
    mode, act = STATES[state]
    p = boot(script, theme, [(1366, 768)], mode)
    if act:
        act(p)
    p.frames(10)
    p.set_screens([(1366, 768), (1920, 1080)])
    p.frames(SETTLE)
    assert_centred(p, f"{state}, monitor plugged in")
    p.set_screens([(1920, 1080), (2560, 1440)])
    p.frames(SETTLE)
    assert_centred(p, f"{state}, new sizes")


def test_same_place_on_both_screens(rendered):
    script, theme = rendered
    p = boot(script, theme, SCREENS["laptop+monitor"])
    updates(p, "90")
    p.frames(SETTLE)
    (a, adx, ady), (b, bdx, bdy) = off_centre(p)
    assert abs(adx - bdx) <= 1 and abs(ady - bdy) <= 1


def test_block_glides_when_words_come(rendered):
    script, theme = rendered
    p = boot(script, theme, SCREENS["1080p"])
    p.frames(SETTLE)
    before = p.globals["block_top"]
    updates(p)
    p.frames(1)
    step = p.globals["block_top"]
    p.frames(SETTLE)
    after = p.globals["block_top"]
    assert after < before
    assert after < step < before
