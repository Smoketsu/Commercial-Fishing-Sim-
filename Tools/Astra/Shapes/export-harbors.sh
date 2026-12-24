#!/bin/sh
# export-harbors.sh <repository> <output folder>: see export-harbors.cs. Works in Git Bash on Windows too.
set -e
repo=$(cd "$1" && pwd); mkdir -p "$2"; out=$(cd "$2" && pwd); here=$(cd "$(dirname "$0")" && pwd)
work=$(mktemp -d); trap 'rm -rf "$work"' EXIT
mkdir "$work/Editor"; cp -r "$repo/Assets/Minnow/Core" "$work/Core"; cp "$repo"/Assets/Minnow/Editor/InletArt*.cs "$repo"/Assets/Minnow/Editor/Loft*.cs "$work/Editor"
cp "$here/export-harbors.cs" "$work/Program.cs"
cd "$work"
# Where each harbor adds a corner, also tell Trace.
sed -i 's/^ *\(piece\|p\|stream\|mesh\)\.Points\.Add(\(p\|a\)); *\r*$/&Minnow.Trace.Add(\2);/' Core/IceStrait/IceArt.cs Core/BellArt.cs Core/NeedleArt.cs Core/WhiteShelfArt.cs Core/SoundingArt.cs
sed -i 's/^ *list\.Add(a);list\.Add(b);list\.Add(d);/&Minnow.Trace.Add(a);Minnow.Trace.Add(b);Minnow.Trace.Add(d);/' Core/BellPort.cs
cat > Export.csproj <<'X'
<Project Sdk="Microsoft.NET.Sdk"><PropertyGroup><OutputType>Exe</OutputType><TargetFramework>net8.0</TargetFramework><LangVersion>9</LangVersion><Nullable>disable</Nullable></PropertyGroup></Project>
X
if command -v cygpath >/dev/null; then out=$(cygpath -w "$out"); fi
dotnet run -c Release -v q --property WarningLevel=0 -- "$out"
