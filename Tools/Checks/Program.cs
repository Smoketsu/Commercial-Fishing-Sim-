using System;
using Minnow;
if(Array.IndexOf(args,"--link")>=0)
{
    foreach(int size in new[]{2,6}) {AnglingBench.Run(size);PumpLinkBench.Run(size);}
    return;
}
if(Array.IndexOf(args,"--pulse")>=0) {PulseBench.Run();return;}
foreach (var scenario in Scenarios.All)
{
    scenario();
    Console.WriteLine("PASS  " + scenario.Method.Name);
}
NetworkModel.Run();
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
DeckBench.Run();
