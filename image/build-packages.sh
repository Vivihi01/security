#!/bin/sh
# Build selected Raye Shade add-on packages from packages/.
#
# Usage:
#   image/build-packages.sh [OPTIONS] PACKAGE...
#   image/build-packages.sh all
#
#   PACKAGE   raye-security, raye-security-audit, raye-security-defaults or
#             raye-security-branding; "all" builds every add-on package.
#   --out DIR     output directory (default: $OUT_DIR or image/out)
#   --cache DIR   build cache directory (default: $CACHE_DIR or OUT_DIR/cache)
#   --force       rebuild selected packages even when the cache is current
#   --list        list the add-on package names and exit
#
# Only the named packages are built. Each source package is copied to a
# temporary build directory and built with dpkg-buildpackage -b -us -uc, so
# its own tests run from debian/rules. Unchanged packages (same source tree
# fingerprint and builder script) are reused from the cache without running
# dpkg-buildpackage again. Only the selected packages' .deb files are
# written to OUT_DIR/debs and hashed in OUT_DIR/SHA256SUMS.
#
# This script never builds or forks the Raye Linux base OS or an ISO. The
# official Raye Linux 3.0 base updates through its own archive; Raye Shade
# packages have independent versions and are published separately (see
# docs/UPSTREAM.md). No network access, Snap, PPA or third-party apt
# repository is used.
set -eu

here=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)
repo=$(CDPATH= cd -- "$here/.." && pwd)
packages="raye-security raye-security-audit raye-security-defaults raye-security-branding"

out=${OUT_DIR:-"$here/out"}
cache=${CACHE_DIR:-}
force=0
list_only=0
selected=""

usage() {
    sed -n '2,26p' "$0" | sed 's/^# \{0,1\}//'
}

add_selected() {
    name=$1
    case " $packages " in
    *" $name "*) ;;
    *)
        echo "build-packages: unknown package: $name (known: $packages, all)" >&2
        exit 2
        ;;
    esac
    case " $selected " in
    *" $name "*) ;;
    *) selected="$selected $name" ;;
    esac
}

while [ $# -gt 0 ]; do
    case "$1" in
    --out)
        [ $# -ge 2 ] || { echo "build-packages: --out needs a directory" >&2; exit 2; }
        out=$2; shift 2 ;;
    --cache)
        [ $# -ge 2 ] || { echo "build-packages: --cache needs a directory" >&2; exit 2; }
        cache=$2; shift 2 ;;
    --force)
        force=1; shift ;;
    --list)
        list_only=1; shift ;;
    -h|--help)
        usage; exit 0 ;;
    --)
        shift
        while [ $# -gt 0 ]; do
            if [ "$1" = all ]; then
                for p in $packages; do add_selected "$p"; done
            else
                add_selected "$1"
            fi
            shift
        done
        break ;;
    -*) echo "build-packages: unknown option: $1" >&2; exit 2 ;;
    all)
        for p in $packages; do add_selected "$p"; done
        shift ;;
    *)
        add_selected "$1"; shift ;;
    esac
done

if [ "$list_only" = 1 ]; then
    for p in $packages; do echo "$p"; done
    exit 0
fi

if [ -z "$selected" ]; then
    echo "build-packages: choose at least one package (or 'all'): $packages" >&2
    exit 2
fi

case "$out" in
/*) ;;
*) out="$PWD/$out" ;;
esac
[ -n "$cache" ] || cache="$out/cache"
case "$cache" in
/*) ;;
*) cache="$PWD/$cache" ;;
esac

mkdir -p "$out/debs" "$out/overlay/preseed" "$cache"
work=""
cleanup() { if [ -n "$work" ]; then rm -rf "$work"; fi; }
trap cleanup EXIT HUP INT TERM

builder_hash=$(sha256sum "$0" | awk '{print $1}')

# Fingerprint the package source without build artifacts/caches. The tar
# stream is deterministic (sorted names, fixed mtime/owner), so an unchanged
# tree reuses the cached .deb and a change to any file triggers a rebuild.
source_hash() {
    (
        cd "$1"
        tar --sort=name --mtime='@0' --owner=0 --group=0 --numeric-owner \
            --exclude='./.pytest_cache' --exclude='./tests/__pycache__' \
            --exclude='./__pycache__' --exclude='*/__pycache__' \
            --exclude='./debian/.debhelper' --exclude='./debian/files' \
            --exclude='./debian/*.substvars' --exclude='./debian/*.debhelper*' \
            --exclude='./debian/tmp' --exclude='*.pyc' -cf - . |
            sha256sum | awk '{print $1}'
    )
}

cache_valid() {
    entry=$1
    [ -d "$entry" ] || return 1
    [ -f "$entry/SHA256SUMS" ] || return 1
    ls "$entry"/*.deb >/dev/null 2>&1 || return 1
    (cd "$entry" && sha256sum --quiet -c SHA256SUMS >/dev/null 2>&1)
}

copy_overlay() {
    cp -f "$repo/config/packages/raye-security.list" "$out/overlay/packages.list"
    cp -f "$repo/config/preseed/raye-security.preseed" "$out/overlay/preseed/"
    if [ -f "$repo/image/overlay-hook.md" ]; then
        cp -f "$repo/image/overlay-hook.md" "$out/overlay/README.overlay.md"
    fi
}

for pkg in $selected; do
    src="$repo/packages/$pkg"
    if [ ! -d "$src/debian" ] || [ ! -f "$src/debian/control" ] ||
            [ ! -f "$src/debian/changelog" ]; then
        echo "build-packages: missing package source: $src" >&2
        exit 1
    fi
    key_tmp=$(source_hash "$src")
    key=$(printf '%s\n%s\n%s\n' "$pkg" "$key_tmp" "$builder_hash" | sha256sum | awk '{print $1}')
    entry="$cache/$pkg/$key"

    if [ "$force" != 1 ] && cache_valid "$entry"; then
        echo "==> $pkg: unchanged (cached $key)"
        rm -f "$out"/debs/"${pkg}"_*.deb
        cp -f "$entry"/*.deb "$out/debs/"
        continue
    fi

    if ! command -v dpkg-buildpackage >/dev/null 2>&1; then
        echo "build-packages: dpkg-buildpackage not found (install dpkg-dev and debhelper)" >&2
        exit 1
    fi
    echo "==> building $pkg ($key)"
    if [ -z "$work" ]; then
        work=$(mktemp -d "${TMPDIR:-/tmp}/raye-shade-build.XXXXXX")
    fi
    rm -rf "$work/$pkg"
    mkdir -p "$work/$pkg"
    cp -a "$src/." "$work/$pkg/"
    rm -rf "$work/$pkg/.pytest_cache" "$work/$pkg/tests/__pycache__" \
        "$work/$pkg/__pycache__" "$work/$pkg/debian/.debhelper" \
        "$work/$pkg/debian/files"
    (cd "$work/$pkg" && dpkg-buildpackage -b -us -uc)

    found=0
    rm -f "$out"/debs/"${pkg}"_*.deb
    mkdir -p "$entry.new"
    rm -f "$entry.new"/*
    for deb in "$work"/"${pkg}"_*.deb; do
        [ -f "$deb" ] || continue
        cp -f "$deb" "$entry.new/"
        cp -f "$deb" "$out/debs/"
        found=$((found + 1))
    done
    if [ "$found" -eq 0 ]; then
        rm -rf "$entry.new"
        echo "build-packages: no .deb produced for $pkg" >&2
        exit 1
    fi
    (cd "$entry.new" && sha256sum -- *.deb | LC_ALL=C sort -k2 > SHA256SUMS)
    rm -rf "$entry"
    mkdir -p "$(dirname "$entry")"
    mv "$entry.new" "$entry"
done

copy_overlay
(
    cd "$out/debs"
    if ls ./*.deb >/dev/null 2>&1; then
        sha256sum -- *.deb | LC_ALL=C sort -k2 > "$out/SHA256SUMS"
    else
        : > "$out/SHA256SUMS"
    fi
)
echo "==> built: $selected"
ls -1 "$out/debs"/*.deb 2>/dev/null || true
echo "==> checksums in $out/SHA256SUMS"
