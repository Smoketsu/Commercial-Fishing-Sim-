using System;
using Minnow;
foreach (var scenario in Scenarios.All)
{
    scenario();
    Console.WriteLine("PASS  " + scenario.Method.Name);
}
NetworkModel.Run();
ProbeBench.Run();
ToteBench.Run();
ClaimBench.Run(2);
ClaimBench.Run(6);
CrewBench.Race(2);
CrewBench.Race(6);
CrewBench.Throws();

AnglingBench.Run(2);
AnglingBench.Run(6);
FightBench.Run();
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
