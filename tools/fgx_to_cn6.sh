#!/bin/bash
# Linux: read .fgx files into CN6 text through CivNexus6 under Proton's Wine. Originals are only copied.
# usage: tools/fgx_to_cn6.sh <CivNexus6 bin/Release folder> <output folder> <file.fgx>...
set -euo pipefail
[ $# -ge 3 ] || { sed -n '2,3p' "$0" >&2; exit 2; }
build=$(realpath "$1")
out=$(realpath -m "$2")
shift 2
wine="${PROTON_WINE:-$HOME/.steam/debian-installation/steamapps/common/Proton - Experimental/files/bin/wine}"
[ -x "$wine" ] || { echo "no wine at $wine (set PROTON_WINE)" >&2; exit 1; }
[ -f "$build/CivNexus6.exe" ] || { echo "no CivNexus6.exe in $build" >&2; exit 1; }

# Outside the repository: a Wine prefix links z: to /, which a recursive copy of the mod folder could follow.
reader="${XDG_CACHE_HOME:-$HOME/.cache}/fgx_to_cn6"
mkdir -p "$reader/bin" "$out"
cp "$build"/*.exe "$build"/*.dll "$reader/bin/"
cp "$(dirname "$(realpath "$0")")/fgx_to_cn6.cs" "$reader/bin/"
# A private prefix, so the game's Proton prefix is never touched.
export WINEPREFIX="$reader/prefix" WINEDEBUG=-all
winpath() { printf 'Z:%s' "${1//\//\\}"; }

inputs=()
for fgx in "$@"; do
    cp "$fgx" "$out/"
    inputs+=("$(winpath "$out/$(basename "$fgx")")")
done

cd "$reader/bin"
"$wine" wineboot -i >/dev/null 2>&1 || true
"$wine" 'C:\windows\Microsoft.NET\Framework64\v4.0.30319\csc.exe' /nologo /platform:x64 /out:fgx_to_cn6.exe \
    /r:Firaxis.Granny.dll /r:Firaxis.Utility.dll /r:Firaxis.IO.dll fgx_to_cn6.cs
"$wine" fgx_to_cn6.exe "${inputs[@]}"
for fgx in "$@"; do
    cn6="$out/$(basename "${fgx%.fgx}").cn6"
    [ -s "$cn6" ] || { echo "no output for $fgx" >&2; exit 1; }
done
