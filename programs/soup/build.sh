#!/bin/bash
# Build the fb1d8 soup engine (needs brotli: `brew install brotli`).
set -e
HERE="$(cd "$(dirname "$0")" && pwd)"
export PKG_CONFIG_PATH="${PKG_CONFIG_PATH:-/opt/homebrew/lib/pkgconfig}"
${CXX:-clang++} -std=c++17 -O3 -Wall -pthread \
  $(pkg-config --cflags libbrotlienc libbrotlicommon) \
  "$HERE/fb1d8_soup.cc" $(pkg-config --libs libbrotlienc libbrotlicommon) \
  -o "$HERE/fb1d8_soup"
echo "built $HERE/fb1d8_soup"
