#!/bin/bash
set -euo pipefail
dest=$1
app=$dest/usr/lib/frontier-studio
install -d "$app"
for f in *.py *.json *.tsv *.js *.html *.css craft.txt mark.svg; do
    case "$f" in test_*.py|owner_test.py|production-metadata.json) continue;; esac
    install -m644 "$f" "$app/"
done
install -Dm755 architecture-core/target/release/studio-architecture "$app/architecture-core/target/release/studio-architecture"
install -Dm755 packaging/linux/frontier-studio "$dest/usr/bin/frontier-studio"
install -Dm644 packaging/linux/frontier-studio.desktop "$dest/usr/share/applications/frontier-studio.desktop"
install -Dm644 mark.svg "$dest/usr/share/icons/hicolor/scalable/apps/frontier-studio.svg"
install -Dm644 packaging/linux/README.md "$dest/usr/share/doc/frontier-studio/README.md"
install -Dm644 WORKFLOWS.md "$dest/usr/share/doc/frontier-studio/WORKFLOWS.md"
for license in "${CARGO_HOME:-$HOME/.cargo}"/registry/src/*/*/LICENSE*; do
    [ -f "$license" ] || continue
    install -Dm644 "$license" "$dest/usr/share/licenses/frontier-studio/$(basename "$(dirname "$license")")/$(basename "$license")"
done
