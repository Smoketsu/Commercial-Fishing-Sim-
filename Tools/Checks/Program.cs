using System;
using Minnow;
if(args.Length==2 && args[0]=="engineering-capture"){EngineeringCapture.Export(args[1]);return;}
if(args.Length==1 && args[0]=="engineering"){EngineeringBench.Run();return;}
if(args.Length==1 && args[0]=="playback"){PlaybackBench.Run();return;}
if(args.Length==1 && args[0]=="ground-profile"){GroundBench.Profile();GroundBench.Endurance();return;}
if(args.Length==1 && args[0]=="ground-link"){GroundLink.Run();return;}
if(args.Length==2 && args[0]=="chart"){GroundCapture.Render(args[1]);return;}
if(args.Length==2 && args[0]=="grounds"){GroundBench.Sweep(args[1]);return;}
if(Array.IndexOf(args,"--link")>=0)
{
    foreach(int size in new[]{2,6}) {AnglingBench.Run(size);PumpLinkBench.Run(size);}
    return;
}
if(Array.IndexOf(args,"--voice")>=0) {VoiceBench.Run();return;}
if(Array.IndexOf(args,"--pulse")>=0) {PulseBench.Run();return;}
if(args.Length>0 && args[0]=="grip"){InteractionBench.GripBench();return;}
if(args.Length==1 && args[0]=="storm-wave"){OceanSpectrum.Run();StrikeWaveBench.Run();StrikeWaveBench.Return();return;}
if(args.Length==4 && args[0]=="rescue-foam"){StrikeWaveBench.ExportReturn(args[1],Enum.Parse<ReturnKind>(args[2]),float.Parse(args[3]));return;}
if(args.Length==3 && args[0]=="storm-wave"){StrikeWaveBench.Export(args[1],float.Parse(args[2]));return;}
if(args.Length==2 && args[0]=="slip-capture"){InteractionBench.SlipCapture(args[1]);return;}
if(args.Length>0 && args[0]=="pass-stress"){InteractionBench.Stress();return;}
if(args.Length==2 && args[0]=="capture"){InteractionBench.Capture(args[1]);return;}
if(args.Length>0 && args[0]=="passes"){InteractionBench.Run();return;}
if(args.Length==1 && args[0]=="sounds"){SoundCheck.Run();return;}
if(args.Length==1 && args[0]=="anchored"){OceanBench.Anchored();return;}
// "only Heron" runs just the scenarios whose name starts with Heron.
string only=args.Length>=2 && args[0]=="only" ? args[1] : "";
// Every case runs here. "only Launch --sample" runs the few that Unity's Edit Mode does.
Scenarios.Full=Array.IndexOf(args,"--sample")<0;
bool benches=args.Length==1 && args[0]=="benches"; // Just what comes after the scenarios, so that both halves can run side by side.
foreach (var scenario in Array.FindAll(Scenarios.All,s=>!benches && s.Method.Name.StartsWith(only)))
{
    scenario();
    Console.WriteLine("PASS  " + scenario.Method.Name);
}
if(only!="") return;
SoundCheck.Run();
NetworkModel.Run();
PlaybackBench.Run();
ProbeBench.Run();
MovementBench.Run();
ToteBench.Run();
ClaimBench.Run(2);
ClaimBench.Run(6);
CrewBench.Race(2);
CrewBench.Race(6);
CrewBench.Throws();

AnglingBench.Run(2);
AnglingBench.Run(6);
PumpLinkBench.Run(2);
PumpLinkBench.Run(6);
FightBench.Run();
PulseBench.Run();
FeedingBench.Run();
LandingBench.Run();
InteractionBench.Run();
PaydayBench.Run();

DangerBench.Run(2);
DangerBench.Run(6);
RecoveryBench.Run();
LoopBench.Run();
StabilityBench.Run();
foreach(int size in new[]{2,4,6}) RescueLinkBench.Run(size);
OceanBench.Run();
foreach(int size in new[]{2,4,6})
{
    RescueLinkBench.Run(size,true);
    LadderLinkBench.Run(size);
}
OceanSpectrum.Run();
StrikeWaveBench.Run();
StrikeWaveBench.Return();
DeckBench.Run();
PresentationBench.Run();
