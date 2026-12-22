#!/bin/bash
# prep8.sh COMMIT FOLDER: put my Unity test project on COMMIT without opening Unity.
Q="SCRATCHPAD"; U=/e/MinnowAstra/ut; t=$(date +%H%M%S)
mkdir -p /e/MinnowAstra/old-$t && mv $U/Assets/Minnow /e/MinnowAstra/old-$t/ && cd "$Q/wt" && git -c core.autocrlf=false archive $1 Assets/Minnow | tar -C $U -xf - || exit 1
P=$U/Assets/Minnow/PlayTests; cp "$Q/unity/${2:?folder with the throwaway scripts}/Turn.cs" $U/Assets/AstraCheck/Editor/; cp "$Q/unity/${2:?folder with the throwaway scripts}/TurnPictures.cs" $P/
sed -i 's/"Unity.RenderPipelines.HighDefinition.Runtime"\]/"Unity.RenderPipelines.HighDefinition.Runtime", "Unity.RenderPipelines.Core.Runtime"]/' $P/Minnow.PlayTests.asmdef; grep -c Core.Runtime $P/Minnow.PlayTests.asmdef
git rev-parse --short $1 > /e/MinnowAstra/out/on-commit; bad=0
for f in $(git ls-tree -r --name-only $1 Assets/Minnow | grep -E "\.(cs|fbx|meta)$" | grep -v " "); do [ -f "$U/$f" ] || { echo "missing $f"; bad=1; }; done; echo "on $(cat /e/MinnowAstra/out/on-commit), missing files: $bad"
# Join codes (main f74d943 and later) need this package, or nothing compiles.
if git merge-base --is-ancestor f74d943 $1 2>/dev/null; then grep -q services.multiplayer $U/Packages/manifest.json || sed -i 's/"dependencies": {/&\n    "com.unity.services.multiplayer": "2.1.2",/' $U/Packages/manifest.json; grep multiplayer $U/Packages/manifest.json; fi
