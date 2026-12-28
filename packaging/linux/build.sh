#!/bin/bash
# Run inside a disposable Debian or Arch container only.
set -euo pipefail
test -f /.dockerenv
export LANG=C.UTF-8
if [[ $1 == debian ]]; then
    export DEBIAN_FRONTEND=noninteractive
    apt-get update -qq
    apt-get install -y --no-install-recommends python3 python3-pil python3-tk xdg-utils ca-certificates build-essential desktop-file-utils
else
    pacman -Syu --noprogressbar --noconfirm --needed rust python python-pillow tk xdg-utils desktop-file-utils
fi
useradd -m builder
cd /home/builder
mkdir source
tar -xf /input/studio.tar -C source
chown -R builder:builder source
if [[ $1 == debian ]]; then
    cd source
    export PATH="$(rustc --print sysroot)/bin:$PATH"
    export CARGO_HOME=/home/builder/.cargo
    runuser -u builder -- env PATH="$PATH" cargo build --locked --release --manifest-path architecture-core/Cargo.toml
    runuser -u builder -- bash packaging/linux/stage.sh "$PWD/pkg"
    install -Dm644 packaging/linux/control pkg/DEBIAN/control
    dpkg-deb --root-owner-group --build pkg /output/frontier-studio_0.4.1-1_amd64.deb
    dpkg -i /output/*.deb
else
    cp source/packaging/linux/PKGBUILD .
    cp /input/studio.tar .
    sed -i "s/SKIP/$(sha256sum studio.tar | cut -d' ' -f1)/" PKGBUILD
    runuser -u builder -- makepkg --clean --noconfirm
    pacman -U --noconfirm ./*.pkg.tar.zst
    cp ./*.pkg.tar.zst /output/
    cd source
fi
desktop-file-validate /usr/share/applications/frontier-studio.desktop
runuser -u builder -- python3 -B packaging/linux/smoke_linux.py
runuser -u builder -- python3 -B start_studio.py --init-only
runuser -u builder -- python3 -B -m unittest discover
if [[ $1 == debian ]]; then dpkg -r frontier-studio; else pacman -R --noconfirm frontier-studio; fi
test ! -e /usr/bin/frontier-studio
test -s /home/builder/.local/share/frontier-studio/workbench.sqlite3
