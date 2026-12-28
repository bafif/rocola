#!/bin/bash
# set-version.sh — writes the version number in every place that carries it.
#
#   image/set-version.sh X.Y.Z
set -euo pipefail

VERSION="${1:-}"
[[ "$VERSION" =~ ^[0-9]+\.[0-9]+\.[0-9]+$ ]] || { echo "usage: set-version.sh X.Y.Z" >&2; exit 1; }
cd "$(dirname "$0")/.."

put() { # file, start of the line
    sed -i -E "s/^($2 = \")[0-9]+\.[0-9]+\.[0-9]+\"/\1$VERSION\"/" "$1"
    grep -q "^$2 = \"$VERSION\"" "$1" || { echo "ERROR: no $2 line in $1" >&2; exit 1; }
}
put app/rocola/__init__.py __version__
put app/pyproject.toml version
put desktop/rocola_pc.py VERSION
sed -i -E "/^name = \"rocola\"/{n;s/^version = \"[^\"]*\"/version = \"$VERSION\"/;}" app/uv.lock
echo "Version $VERSION"
