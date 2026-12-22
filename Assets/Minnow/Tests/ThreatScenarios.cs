using System;
using System.Linq;
using V=System.Numerics.Vector3;

namespace Minnow
{
    // Warning and pacing shared by all threats, and the sharks that trail Tin Minnow's net.
    public static partial class Scenarios
    {
        // The warning always comes first, there is one attack at most, and nothing comes near another danger.
        static void ThreatPacing()
        {
            var none=Threat.Start(ThreatKind.None,3);
            for(int i=0;i<60000;i++)Check(!none.Step(false,true,3,true,400) && none.Stage==ThreatStage.Quiet,"no threat today");
            foreach(int seed in new[]{0,-1,59,int.MinValue})
                Check(Threat.Start(ThreatKind.Sharks,seed).Interest is >=4500 and <7500,"time to notice");

            var t=Threat.Start(ThreatKind.Sharks,0);int warned=0,attacked=0,strikes=0; // Ticks in each stage, and strikes.
            for(int i=0;i<63000;i++) // A whole day with the bait out.
            {
                bool hit=t.Step(false,true,1,true,Threat.SharkBite);
                if(t.Stage==ThreatStage.Warning)warned++;
                if(t.Stage==ThreatStage.Attack)attacked++;
                if(hit){strikes++;Check(t.Stage==ThreatStage.Attack && warned>=Threat.Warning,"no strike without a warning");}
            }
            Check(t.Stage==ThreatStage.Over && attacked<=Threat.Longest && strikes==7,$"one attack a day, {strikes} strikes");

            t=Threat.Start(ThreatKind.Sharks,0);t.Interest=0;
            for(int i=0;i<10000;i++)t.Step(false,true,1,false,400);
            Check(t.Stage==ThreatStage.Warning && t.Left==0,"only trails while there is nothing to take");
            t.Step(false,true,1,true,400);Check(t.Stage==ThreatStage.Attack,"bait");
            t.Distract(800);int wait=0;while(!t.Step(false,true,1,true,400))wait++;
            Check(wait==799,"distracted for 16 seconds, "+wait);
            t.Step(true,true,1,true,400);Check(t.Stage==ThreatStage.Over,"breaks off for another danger");

            t=Threat.Start(ThreatKind.Sharks,0);t.Interest=0;t.Step(true,true,1,true,400);
            for(int i=1;i<Threat.Calm;i++){t.Step(false,true,1,true,400);Check(t.Stage==ThreatStage.Quiet,"calm after another danger");}
            t.Step(false,true,1,true,400);Check(t.Stage==ThreatStage.Warning,"then it may come");
        }

        // A waiting warning turns into an attack only while the attack and the calm after it still fit before a squall.
        static void ThreatWaitsForSquall()
        {
            foreach(int spare in new[]{-10,10}) // Ticks left over between that calm and the squall.
            {
                var w=new Watch();w.Threat=new Threat{Kind=ThreatKind.Sharks,Stage=ThreatStage.Warning};
                w.Risk.Enabled=1;w.Risk.Until=Threat.Longest+Threat.Calm+spare;
                w.StepThreat(new Frame(V.Zero,System.Numerics.Quaternion.Identity,V.Zero,V.Zero,V.Zero),1,true,Threat.SharkBite);
                Check(w.Threat.Stage==(spare>0?ThreatStage.Attack:ThreatStage.Warning),"attack with "+spare+" ticks to spare");
            }
        }

        // Every scheduled squall leaves room for the whole visit and the calm after it, or the visit does not begin.
        static void ThreatAndSquall()
        {
            int visits=0,storms=0;
            foreach(int late in new[]{0,1}) // 1: fish enter the net only after a long wait, a different one for each seed.
            foreach(int seed in Enumerable.Range(1,40))
            {
                var w=new Watch();w.Join(1);w.StartTrip(seed);
                w.Threat=Threat.Start(ThreatKind.Sharks,seed);
                var hull=new Frame(new V(150,.8f,-20),System.Numerics.Quaternion.Identity,V.Zero,V.Zero,new V(150,.8f,-20));
                int fish=late*1500*seed; // Tick at which there is something to attack.
                int over=-1; // Tick at which the visit ended.
                for(int i=0;i<63000;i++)
                {
                    w.Risk.Advance(seed,hull);
                    if(w.Risk.Alert || w.Risk.Storm)
                    {
                        if(w.Risk.Alert)storms++;
                        Check(w.Threat.Stage!=ThreatStage.Attack || !w.Risk.Alert,"attack during a squall warning, seed "+seed);
                        Check(over<0 || !w.Risk.HitNow || i-over>=Threat.Calm,"squall too soon after, seed "+seed);
                    }
                    var before=w.Threat.Stage;
                    w.StepThreat(hull,1,i>=fish,Threat.SharkBite);
                    if(before==ThreatStage.Attack && w.Threat.Stage==ThreatStage.Over){over=i;visits++;}
                }
            }
            Check(visits>=50 && storms>0,$"visits {visits}, storm ticks {storms}");
        }

        // Skipper and deckhand with a ring closed round fish and hungry sharks nearby.
        static NetBoat SharkBoat()
        {
            var b=new NetBoat();b.W.IceOpen=true;b.W.Threat=Threat.Start(ThreatKind.Sharks,0);
            return b;
        }
        static void SharksAtTheNet()
        {
            var b=SharkBoat();b.W.Threat.Interest=1<<20;b.Ring();b.Haul(); // Far away until the pocket is alongside.
            b.W.Threat.Interest=0;
            int start=b.Kit.Count(Berth.Pocket);
            b.Step(2);Check(b.W.Threat.Stage==ThreatStage.Warning,"warned");
            b.Order(NetOrder.Release);b.ScoopOne();
            Check(b.Kit.Request(2,HaulAct.Take) && !b.Kit.Request(2,HaulAct.Feed),"no throwing before they come");
            b.Until(()=>b.W.Threat.Stage==ThreatStage.Attack,Threat.Warning+5,"attack follows");
            Check(b.W.Threat.Losses==0 && b.Kit.Count(Berth.Pocket)+b.Kit.Count(Berth.Well)+b.Kit.Held(1)+b.Kit.Count(Berth.Deck)==start,"the warning costs nothing");
            var self=b.W.Crew[1];
            string words=HaulGuide.Find(self,HaulState.From(b.Kit,1,0),1,0,true,out _,out _,out var drop,true);
            Check(drop==HaulAct.Feed && words.Contains("sharks"),"prompt: "+words);
            HaulGuide.Find(self,HaulState.From(b.Kit,1,0),1,0,true,out _,out _,out drop);
            Check(drop==HaulAct.Drop,"ordinary prompt");
            int held=b.Kit.Held(1);
            Check(b.Kit.Request(2,HaulAct.Feed) && b.Kit.Held(1)==held-1,"one fish thrown");
            Check(!b.W.Threat.Hungry && !b.Kit.Request(2,HaulAct.Feed) && b.Kit.Held(1)==held-1,"no second fish while they eat");
            b.Step(Threat.SharkMeal-5);Check(b.W.Threat.Losses==0,"the meal keeps them off the net");
            b.Step(10);Check(b.W.Threat.Losses==1,"then they are back");
            b.Same(2); // One thrown and one bitten.
            int safe=b.Kit.Held(1)+b.Kit.Count(Berth.Well)+b.Kit.Count(Berth.Deck); // Fish aboard.
            b.Until(()=>b.W.Threat.Stage==ThreatStage.Over,Threat.Longest,"they leave by themselves");
            Check(b.Kit.Held(1)+b.Kit.Count(Berth.Well)+b.Kit.Count(Berth.Deck)==safe,"fish aboard are safe");
            b.Same(b.W.Threat.Losses+1);
            b.Step(5000);Check(b.W.Threat.Stage==ThreatStage.Over,"once a day");

            // Every fish is out of the net. One in hand buys nothing.
            b=SharkBoat();b.W.Threat.Interest=1<<20;b.Ring();b.Haul();b.Order(NetOrder.Release);
            b.ScoopOne();Check(b.Kit.Request(2,HaulAct.Take),"fish in hand");
            foreach(var f in b.Kit.All)if(f.At==Berth.Pocket)f.At=Berth.Deck;
            b.W.Threat.Stage=ThreatStage.Attack;b.W.Threat.Left=Threat.Longest;b.W.Threat.Next=Threat.SharkBite;b.W.Threat.Bait=true;
            held=b.Kit.Held(1);
            Check(held>0 && !b.Kit.Request(2,HaulAct.Feed) && b.Kit.Held(1)==held,"nothing thrown for an empty net");
            b.Step();Check(!b.W.Threat.Hungry,"and no prompt for it");

            // The bite that takes the last fish also ends the prompt.
            foreach(var f in b.Kit.All)if(f.At==Berth.Deck){f.At=Berth.Pocket;break;}
            b.W.Threat=new Threat{Kind=ThreatKind.Sharks,Stage=ThreatStage.Attack,Left=Threat.Longest,Next=2};b.Step();Check(b.W.Threat.Hungry && b.W.Threat.Losses==0,"one fish left");
            b.Step();Check(b.W.Threat.Losses==1 && !b.W.Threat.Bait && !b.W.Threat.Hungry,"last fish bitten");
            // Too late for another bite, so a throw would be wasted.
            var late=new Threat{Kind=ThreatKind.Sharks,Stage=ThreatStage.Attack,Bait=true,Next=200,Left=201};
            Check(late.Hungry,"one more bite");late.Left=200;Check(!late.Hungry,"they leave first");
            while(late.Stage==ThreatStage.Attack)Check(!late.Step(false,true,3,true,Threat.SharkBite),"no bite at the end");
        }

        // Ways out that need no fight: bring the net home, cut it, or be nowhere near ready to lose fish.
        static void SharksEvaded()
        {
            var b=SharkBoat();Check(b.W.Threat.Stage==ThreatStage.Quiet,"quiet");
            b.Step(9000);Check(b.W.Threat.Stage==ThreatStage.Quiet && b.W.Threat.Interest==4500,"no net in the water, no sharks");
            b=SharkBoat();b.W.Threat.Interest=0;
            Check(b.Order(NetOrder.Claim),"winch");b.Pull=true;b.Until(()=>b.Rig.Count>3,400,"net out");b.Pull=false;b.Step();
            Check(b.W.Threat.Stage==ThreatStage.Warning,"an empty net draws them");
            Check(b.Order(NetOrder.Stop) && b.Order(NetOrder.Cut),"cut");b.Step(2);
            Check(b.W.Threat.Stage==ThreatStage.Over && b.W.Threat.Losses==0,"cutting the net loose ends it");

            b=SharkBoat();b.W.Threat.Interest=0;b.Ring();b.Pull=true;
            b.Until(()=>b.W.Threat.Stage==ThreatStage.Attack,4000,"attack on a closed ring");
            b.Until(()=>b.Kit.Phase==HaulPhase.Pocket || b.Kit.Phase==HaulPhase.Gathering,3000,"shut");
            b.W.Reset();Check(b.W.Threat.Kind==ThreatKind.None,"reset clears the threat");

            // Nobody shuts the ring, so the last fish dive out while the sharks are there. They find nothing to bite.
            b=SharkBoat();b.W.Threat.Interest=0;b.Ring();
            b.Until(()=>b.W.Threat.Stage==ThreatStage.Attack,200,"attack on an open ring");
            b.Until(()=>b.W.Threat.Stage==ThreatStage.Over,Threat.Longest,"they give up");
            Check(b.Kit.InRing==0 && b.Kit.All.Count==0 && b.W.Grounds.Captured==0 && b.W.Threat.Losses<7,"nothing caught, nothing taken from the stock");

            b=SharkBoat();int swimmer=b.W.Join(3);b.W.Crew[swimmer].Mode=Mode.Swim;b.W.Crew[swimmer].Pos=b.Hull.World(new V(6,-1.3f,-6));
            b.W.Threat.Interest=0;b.W.StepThreat(b.Hull,1,true,Threat.SharkBite);
            Check(b.W.Threat.Stage==ThreatStage.Quiet,"not while someone is overboard");
        }

        // The scripted deckhand, who never throws a fish, still brings most of a set home with sharks about.
        static void SharksScriptedSet()
        {
            var b=SharkBoat();b.Script=new NetCrew();
            b.Until(()=>b.Script.Done,15000,"whole set worked with sharks");
            int iced=b.Kit.Herring+b.Kit.Mackerel; // Fish that reached the ice.
            Check(b.W.Threat.Stage==ThreatStage.Over && iced>=3 && iced<=b.W.Grounds.Captured && iced+b.W.Threat.Losses>=b.W.Grounds.Captured,
                $"iced {iced}, lost {b.W.Threat.Losses}, caught {b.W.Grounds.Captured}");
            Console.WriteLine($"      Sharks: {iced} iced, {b.W.Threat.Losses} lost of {b.W.Grounds.Captured} caught");
        }
    }
}
