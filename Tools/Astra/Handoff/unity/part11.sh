#!/bin/bash
# Ninth Unity turn, on the commit prep8.sh put in place: Sea Trial, net and line tests, lever pictures.
Q="SCRATCHPAD"; U=/e/MinnowAstra/ut; O=/e/MinnowAstra/out; C=${1:-315cdc4}
if powershell.exe -NoProfile -Command "exit [int]@(Get-CimInstance Win32_Process -Filter \"Name='Unity.exe'\" | ? {\$_.CommandLine -like '*MinnowAstra*'}).Count"; then :; else echo "my project is already open in Unity"; exit 7; fi
touch $O/running; powershell.exe -NoProfile -File "$(cygpath -w "$Q/unity/watch.ps1")" &
trap "rm -f $O/running" EXIT
mkdir -p $O/turn9; echo "START $(date +%T) $(cat $O/on-commit)"
R="$Q/unity/run2.sh"
go(){ [ -f $O/running ] || { echo "stopped: low memory"; exit 9; }; bash $R "$@"; }
go turn9 Turn.Go || exit 1
go edit9 "edit:Minnow.Longline.Tests.LonglineTests"
go smoke9 "play:Minnow.ProcessingSmoke;Minnow.LineKitSmoke"
go pics9 "play:Minnow.TurnPictures" | grep -v "TRAY picture"
grep -hnE "ProcessingDeck|ProcessingBuilder|LonglineBuilder|LineKitView|NetRigView|AstraModels" $O/turn9.log $O/smoke9.log $O/pics9.log | grep -iE "exception|error" | head
# keep the identity files Unity made for the new hand-made models
W="$Q/wt"; for n in LandingWell FishBox LineWeight LineTub HaulerStand HaulerSheave DeckPusher FishHatch LooseMackerel; do D=Assets/Minnow/Art/Astra; [ -d $U/$D/$n ] && cp $U/$D/$n.meta "$W/$D/" && cp $U/$D/$n/*.meta "$W/$D/$n/" && echo "meta $n"; done
rm -f $O/running; wait; echo "END $(date +%T)"; ls $O/turn9
