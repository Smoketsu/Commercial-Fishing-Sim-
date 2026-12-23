#!/bin/bash
# check.sh [output folder]   Compiles IceArt.cs, measures it and draws it. Back faces show in magenta.
# Needs a .NET 8 or newer SDK (or DOTNET and CSC), Node, and Chrome or Chromium (CHROME). See README.md.
set -e
w() { if command -v cygpath >/dev/null; then cygpath -m "$1"; else echo "$1"; fi; }
H=$(w "$(cd "$(dirname "$0")" && pwd)"); R=$(w "$(cd "$H/../.." && pwd)"); C=$R/Assets/Minnow/Core
O=${1:-$H/out}; mkdir -p "$O"; O=$(w "$(cd "$O" && pwd)")
DOTNET=${DOTNET:-$(command -v dotnet)}; D=$(w "$(dirname "$(readlink -f "$DOTNET")")")
CSC=${CSC:-$(ls -d "$D"/sdk/*/Roslyn/bincore/csc.dll 2>/dev/null | sort -V | tail -1)}
F=$(ls -d "$D"/shared/Microsoft.NETCore.App/* | sort -V | tail -1)
[ -f "$CSC" ] || { echo "no C# compiler: install a .NET SDK or set CSC to a csc.dll"; exit 1; }
export MSYS_NO_PATHCONV=1
{ echo "-nologo -langversion:9 -optimize- -nowarn:CS1701,CS1702,CS0169,CS0649,CS0414,CS0436"
  for f in "$F"/System*.dll "$F"/netstandard.dll "$F"/mscorlib.dll; do case "$f" in *Native*) ;; *) echo "-r:\"$f\"";; esac; done; } > "$O/refs.rsp"
make() { "$DOTNET" "$CSC" -noconfig "@$O/refs.rsp" "$@"; }
run() { echo "{\"runtimeOptions\":{\"framework\":{\"name\":\"Microsoft.NETCore.App\",\"version\":\"$(basename "$F")\"}}}" > "$O/$1.runtimeconfig.json"; "$DOTNET" exec "$O/$1.dll" "$2"; }
find "$C" -name '*.cs' | sed 's/.*/"&"/' > "$O/core.rsp"
make -target:library -out:"$O/core.dll" "@$O/core.rsp"
# The gate reads IceArt.cs compiled alone, against the rest of the game.
make -target:library -out:"$O/art.dll" -r:"$O/core.dll" "$C/IceStrait/IceArt.cs"
make -target:exe -out:"$O/gate.dll" "$H/Gate.cs"; run gate "$O/art.dll"
make -target:exe -out:"$O/run.dll" -r:"$O/core.dll" "$H/Harness.cs"
code=0; run run "$O" || code=$?
node "$H/view/shot.js" "$O" "$O/pictures" "${CHROME:-C:/Program Files/Google/Chrome/Application/chrome.exe}" | tee "$O/backs.txt"
if grep -q "[1-9][0-9]* magenta" "$O/backs.txt"; then echo "BACK FACES SHOW"; code=1; fi
exit $code
