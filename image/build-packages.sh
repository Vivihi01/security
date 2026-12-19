#!/bin/sh
# Build the RiftOS / Raye Linux Security overlay packages from packages/.
#
# Usage: image/build-packages.sh [OUT_DIR]
#
# OUT_DIR defaults to image/out. Every source package is copied to a
# temporary build directory and built with dpkg-buildpackage -b -us -uc, so
# its tests run from debian/rules and the repository tree stays clean. The
# resulting .deb files, their SHA256SUMS and a copy of the overlay package
# list and preseed are written to OUT_DIR for the upstream Raye ISO overlay
# hook (see image/README.md). No network access, Snap, PPA or third-party
# apt repository is used.
set -eu

here=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)
repo=$(CDPATH= cd -- "$here/.." && pwd)
out=${1:-"$here/out"}
case "$out" in
/*) ;;
*) out="$PWD/$out" ;;
esac

if ! command -v dpkg-buildpackage >/dev/null 2>&1; then
    echo "build-packages: dpkg-buildpackage not found (install dpkg-dev and debhelper)" >&2
    exit 1
fi

mkdir -p "$out/debs" "$out/overlay/preseed"
work=$(mktemp -d "${TMPDIR:-/tmp}/raye-security-build.XXXXXX")
cleanup() { rm -rf "$work"; }
trap cleanup EXIT HUP INT TERM

packages="raye-security raye-security-audit raye-security-defaults raye-security-branding"
for pkg in $packages; do
    src="$repo/packages/$pkg"
    if [ ! -d "$src/debian" ]; then
        echo "build-packages: missing package source: $src" >&2
        exit 1
    fi
    build="$work/$pkg"
    mkdir -p "$build"
    cp -a "$src/." "$build/"
    rm -rf "$build/.pytest_cache" "$build/tests/__pycache__"
    echo "==> building $pkg"
    (cd "$build" && dpkg-buildpackage -b -us -uc)
    built=0
    for deb in "$work"/${pkg}_*.deb; do
        [ -f "$deb" ] || continue
        cp -f "$deb" "$out/debs/"
        built=1
    done
    if [ "$built" -ne 1 ]; then
        echo "build-packages: no .deb produced for $pkg" >&2
        exit 1
    fi
done

cp -f "$repo/config/packages/raye-security.list" "$out/overlay/packages.list"
cp -f "$repo/config/preseed/raye-security.preseed" "$out/overlay/preseed/"
if [ -f "$repo/image/overlay-hook.md" ]; then
    cp -f "$repo/image/overlay-hook.md" "$out/overlay/README.overlay.md"
fi

(
    cd "$out/debs"
    sha256sum -- *.deb | LC_ALL=C sort -k2 > "$out/SHA256SUMS"
)
echo "==> overlay packages in $out/debs"
ls -1 "$out/debs"/*.deb
echo "==> checksums in $out/SHA256SUMS"
