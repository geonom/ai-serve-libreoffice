#!/usr/bin/env bash
# Sets up the LibreOffice plugin, everything inside this folder:
#   .venv/           the plugin's own small environment (FastAPI, httpx)
#   vendor/lo/       LibreOffice itself (The Document Foundation's build, unpacked, not installed -- your own
#                    LibreOffice stays as it is; Linux only for now)
#   profile/         a LibreOffice profile of its own, with the Nelson extension (github.com/quazardous/nelson-mcp,
#                    MPL-2.0), listening on 127.0.0.1 with a random token
#   documents/       the folder agents work in (change it on the plugin's page)
# Every download is checked against its sha256. Re-running is fine.
set -euo pipefail
cd "$(dirname "$0")"
here="$PWD"

LO_VERSION=26.8.0.3
LO_TARBALL=LibreOffice_${LO_VERSION}_Linux_x86-64_deb.tar.gz
LO_SHA256=d0a6031a3837e48f9854e6d2da6489b9fadbd814afa4741fa32a197741663a22
LO_URL=https://downloadarchive.documentfoundation.org/libreoffice/old/$LO_VERSION/deb/x86_64/$LO_TARBALL
NELSON_VERSION=0.15.2
NELSON_SHA256=7120cb7262f669dbaa0ab57b5fa6a8dcefe63bdabacbb2f6089527eaa71d16df
NELSON_URL=https://github.com/quazardous/nelson-mcp/releases/download/v$NELSON_VERSION/nelson-$NELSON_VERSION.oxt
NELSON_PORT=${NELSON_PORT:-8114}

[ "$(uname -s)" = Linux ] && [ "$(uname -m)" = x86_64 ] || { echo "For now Linux on x86-64 only." >&2; exit 1; }

if command -v uv >/dev/null; then
    [ -x .venv/bin/python ] || uv venv -q --python 3.12 .venv
    uv pip install -q --python .venv/bin/python -r requirements.txt
else
    [ -x .venv/bin/python ] || python3 -m venv .venv
    .venv/bin/pip install -q -r requirements.txt
fi

fetch() {   # url file sha256
    if [ ! -f "vendor/$2" ] || ! echo "$3  vendor/$2" | sha256sum -c --quiet 2>/dev/null; then
        echo "downloading $2 ..."
        curl -fL --retry 3 -C - -o "vendor/$2.part" "$1"
        mv "vendor/$2.part" "vendor/$2"
    fi
    echo "$3  vendor/$2" | sha256sum -c --quiet || { echo "$2: checksum does not match" >&2; exit 1; }
}
mkdir -p vendor documents
fetch "$LO_URL" "$LO_TARBALL" "$LO_SHA256"
fetch "$NELSON_URL" "nelson-$NELSON_VERSION.oxt" "$NELSON_SHA256"

if ! ls vendor/lo/opt/libreoffice*/program/soffice >/dev/null 2>&1; then
    echo "unpacking LibreOffice $LO_VERSION ..."
    tmp=$(mktemp -d)
    tar xzf "vendor/$LO_TARBALL" -C "$tmp"
    mkdir -p vendor/lo
    for deb in "$tmp"/LibreOffice_*_deb/DEBS/*.deb; do
        case "$deb" in *kde-integration*|*gnome-integration*|*freedesktop-menus*|*onlineupdate*) continue ;; esac
        dpkg-deb -x "$deb" vendor/lo
    done
    rm -rf "$tmp"
fi
program=$(dirname "$(ls -d "$here"/vendor/lo/opt/libreoffice*/program/soffice | head -1)")

if [ ! -d profile/user/uno_packages ] || ! "$program/unopkg" list "-env:UserInstallation=file://$here/profile" 2>/dev/null \
        | grep -q "Version: $NELSON_VERSION"; then
    echo "installing Nelson $NELSON_VERSION into the plugin's own LibreOffice profile ..."
    rm -rf profile && mkdir -p profile
    "$program/unopkg" add --suppress-license "-env:UserInstallation=file://$here/profile" \
        "vendor/nelson-$NELSON_VERSION.oxt"
fi

[ -s nelson.token ] || (umask 077; .venv/bin/python -c "import secrets; print(secrets.token_urlsafe(32), end='')" > nelson.token)
.venv/bin/python -m libreoffice_plugin.profile "$here/profile" "$NELSON_PORT" "$here/nelson.token"
echo "ready -- LibreOffice $LO_VERSION with Nelson $NELSON_VERSION; agents work in $here/documents"
