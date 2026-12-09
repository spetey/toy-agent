#!/bin/bash
# Build the authors' cubff (CPU, no CUDA) with the fb1d8 language file
# from this directory copied in.  cubff is expected at external/cubff
# (downloaded from github.com/paradigms-of-intelligence/cubff; it is
# git-ignored).  Apple clang has no OpenMP runtime unless libomp is
# installed, so this build ignores the `omp parallel for` pragma and
# bin/main runs single-threaded; run seeds in parallel instead.
#
#   programs/soup/build_cubff.sh            # build external/cubff/bin/main
set -e
HERE="$(cd "$(dirname "$0")" && pwd)"
ROOT="$(cd "$HERE/../.." && pwd)"
CUBFF="${CUBFF:-$ROOT/external/cubff}"
export PKG_CONFIG_PATH="${PKG_CONFIG_PATH:-/opt/homebrew/lib/pkgconfig}"
CF="-std=c++17 -O3 -g -Wall -Wno-unknown-pragmas -fPIC $(pkg-config --cflags libbrotlienc libbrotlicommon)"
LF="$(pkg-config --libs libbrotlienc libbrotlicommon)"
ls "$HERE"/cubff/*.cu >/dev/null 2>&1 && cp "$HERE"/cubff/*.cu "$CUBFF"/
cd "$CUBFF"
mkdir -p build bin
for f in *.cu; do
  o="build/${f%.cu}.o"
  if [ ! -f "$o" ] || [ "$f" -nt "$o" ] || [ bff.inc.h -nt "$o" ] || [ common_language.h -nt "$o" ]; then
    echo "  $f"; ${CXX:-clang++} -c $CF -xc++ "$f" -o "$o"
  fi
done
for f in main.cc common.cc; do
  o="build/${f%.cc}.o"
  if [ ! -f "$o" ] || [ "$f" -nt "$o" ] || [ common_language.h -nt "$o" ]; then
    echo "  $f"; ${CXX:-clang++} -c $CF "$f" -o "$o"
  fi
done
${CXX:-clang++} build/*.o $LF -o bin/main
echo "built $CUBFF/bin/main"
