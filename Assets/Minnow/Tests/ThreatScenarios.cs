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
            int iced=b.Kit.Herring+b.Kit.Big; // Fish that reached the ice.
            Check(b.W.Threat.Stage==ThreatStage.Over && iced>=3 && iced<=b.W.Grounds.Captured && iced+b.W.Threat.Losses>=b.W.Grounds.Captured,
                $"iced {iced}, lost {b.W.Threat.Losses}, caught {b.W.Grounds.Captured}");
            Console.WriteLine($"      Sharks: {iced} iced, {b.W.Threat.Losses} lost of {b.W.Grounds.Captured} caught");
        }

        // Three hits end the visit. Until then the harpoon keeps its owner from the fish, and fewer sharks bite less often.
        static void SharksHarpooned()
        {
            var b=SharkBoat();b.W.Threat.Interest=1<<20;b.Ring();b.Haul();b.Order(NetOrder.Release);
            void AtRack(){b.W.Crew[1].Board(SharkHarpoon.RackFeet);b.W.Crew[1].Yaw=320;b.W.Crew[1].Pitch=5;}
            bool Ask(HarpoonAct act,int shark=-1)=>b.Kit.Harpoon(2,act,shark);
            AtRack();
            Check(SharkHarpoon.AtRack(b.W.Crew[1]) && !Ask(HarpoonAct.Take),"nothing to throw at yet");
            b.W.Threat.Interest=0;b.Step(2);Check(b.W.Threat.Stage==ThreatStage.Warning,"warned");
            AtRack();
            Check(SharkHarpoon.Find(b.W.Crew[1],default,b.W.Threat,1,true,out var use)=="E  Take the harpoon" && use==HarpoonAct.Take,"prompt at the rack");
            Check(SharkHarpoon.Find(b.W.Crew[1],default,b.W.Threat,1,false,out use)==null,"not with full hands");
            Check(!Ask(HarpoonAct.Throw,0) && Ask(HarpoonAct.Take) && !Ask(HarpoonAct.Take),"taken once");
            b.W.Crew[1].Board(WellFeet);
            Check(!b.Kit.Request(2,HaulAct.Scoop),"both hands are on the harpoon");
            b.Until(()=>b.W.Threat.Stage==ThreatStage.Attack,Threat.Warning+5,"attack follows");
            Check(Ask(HarpoonAct.Throw) && b.W.Threat.Struck==0 && b.W.Threat.Sharks==3,"a miss drives nobody off");
            Check(!Ask(HarpoonAct.Throw,0),"one throw at a time");
            b.Step(SharkHarpoon.Retrieve-1);Check(!Ask(HarpoonAct.Throw,0),"still on its way back");
            b.Step();Check(Ask(HarpoonAct.Throw,1) && b.W.Threat.Struck==2 && b.W.Threat.Sharks==2 && b.W.Threat.Driven(1),"a hit drives one off");
            Check(b.W.Threat.Hit==1,"that one");
            b.Step(SharkHarpoon.Retrieve);Check(Ask(HarpoonAct.Throw,SharkHarpoon.Blocked) && b.W.Threat.Struck==SharkHarpoon.OnBoat && b.W.Threat.Hit==-1 && b.W.Threat.Sharks==2,"a throw into the boat is a miss that every screen knows");
            b.Step(SharkHarpoon.Retrieve);Check(Ask(HarpoonAct.Throw,1) && b.W.Threat.Struck==0 && b.W.Threat.Hit==-1 && b.W.Threat.Sharks==2,"the same shark is not there twice");
            int lost=b.W.Threat.Losses;
            b.Until(()=>b.W.Threat.Losses>lost,Threat.SharkBite*3,"a bite");
            Check(b.W.Threat.Next==Threat.SharkBite*3/2,"two sharks bite less often, "+b.W.Threat.Next);
            Check(Ask(HarpoonAct.Hang) && b.W.Threat.Harpooner==0 && b.Kit.Request(2,HaulAct.Scoop),"hung up, hands free again");
            b.Until(()=>b.W.Threat.Flight==0,SharkHarpoon.Retrieve,"back on the boat");AtRack();Check(Ask(HarpoonAct.Take),"taken again");
            Check(Ask(HarpoonAct.Throw,0),"second hit");b.Step(SharkHarpoon.Retrieve);lost=b.W.Threat.Losses;
            Check(b.W.Threat.About && Ask(HarpoonAct.Throw,2) && b.W.Threat.Stage==ThreatStage.Over && b.W.Threat.Sharks==0,"the last one ends the visit");
            b.Step(SharkHarpoon.Retrieve+1);Check(b.W.Threat.Harpooner==0,"back on its rack");
            b.Step(3000);Check(b.W.Threat.Losses==lost,"no more bites today");

            // Whoever falls, leaves or carries fish has no harpoon.
            b.W.Threat=new Threat{Kind=ThreatKind.Sharks,Stage=ThreatStage.Warning,Left=Threat.Warning};
            AtRack();b.Kit.All[0].At=Berth.Held;b.Kit.All[0].Seat=1;Check(!Ask(HarpoonAct.Take),"not with fish in the arms");
            b.Kit.SetDown(1);Check(Ask(HarpoonAct.Take),"taken");
            b.W.Crew[1].Mode=Mode.Swim;b.W.StepThreat(b.Hull,1,true,Threat.SharkBite);
            Check(b.W.Threat.Harpooner==0,"dropped on falling in");
            // The jigging gear has the same harpoon.
            var s=new SquidBoat(2);s.W.Threat=new Threat{Kind=ThreatKind.Sharks,Stage=ThreatStage.Warning,Left=Threat.Warning};
            s.W.Crew[1].Board(SharkHarpoon.RackFeet);s.W.Crew[1].Yaw=320;s.W.Crew[1].Pitch=5;
            Check(s.Rig.Harpoon(2,HarpoonAct.Take,-1) && !s.Rig.Request(2,SquidAct.Line,1) && s.Rig.Harpoon(2,HarpoonAct.Throw,2) && s.W.Threat.Sharks==2,"squid trip");
        }
        // Sharks are at the gear, and crew slot holder has the harpoon.
        static Threat Biting(int holder)=>new Threat{Kind=ThreatKind.Sharks,Stage=ThreatStage.Attack,Left=Threat.Longest,Next=Threat.SharkBite,Harpooner=(byte)(holder+1)};
        // A hit also puts off the bite that is already due.
        static void HarpoonBuysTime()
        {
            foreach(int every in new[]{Threat.SharkBite,500}) // Ticks between bites at the net, and at the squid lines.
            {
                var w=new Watch();w.Join(1);w.Threat=Biting(0);w.Threat.Next=every;
                void Wait(int ticks){while(ticks-->0)Check(!w.StepThreat(Level,1,true,every),"no bite yet");}
                Wait(100);
                Check(w.Harpoon(1,HarpoonAct.Throw,0) && w.Threat.Next==(every-100)*3/2,"two sharks take half as long again "+w.Threat.Next);
                Wait(SharkHarpoon.Retrieve);int next=w.Threat.Next;
                Check(w.Harpoon(1,HarpoonAct.Throw,-1) && w.Threat.Next==next,"a miss changes nothing");
                Wait(SharkHarpoon.Retrieve);next=w.Threat.Next;
                Check(w.Harpoon(1,HarpoonAct.Throw,1) && w.Threat.Next==next*2,"one shark takes twice as long as two");
                Wait(next*2-1);Check(w.StepThreat(Level,1,true,every) && w.Threat.Next==every*3,"then it bites");
                // A thrown fish keeps them away longer than that, and a hit doesn't add to it.
                w.Threat=Biting(0);Wait(1);w.Threat.Distract(Threat.SharkMeal);
                Check(w.Harpoon(1,HarpoonAct.Throw,0) && w.Threat.Next==Threat.SharkMeal,"the meal still counts "+w.Threat.Next);
            }
        }
        // The click that throws the harpoon must not haul the life ring away from a swimmer.
        static void HarpoonAndRing()
        {
            var w=new Watch();w.Join(1);w.Join(2);var keys=new Command[6];var f=Alongside(V.Zero,.8f);
            foreach(int i in new[]{0,1}){w.Crew[i].Board(Deck.Rack-V.UnitY*1.08f);w.Crew[i].Yaw=180;}
            w.Act(0,ActionKey.Use,f);w.Act(0,ActionKey.Throw,f);
            void Run(int ticks,Buttons held){while(ticks-->0){keys[0]=new Command{Seq=1,Yaw=180};keys[1]=new Command{Seq=1,Yaw=180,Keys=held};w.Tick(keys,f,f,sea);}}
            Run(150,0);Check(w.Line.State==RingMode.Floating,"ring in the water");
            w.Threat=Biting(1);Run(20,Buttons.Reel);
            Check(w.Line.State==RingMode.Floating,"the harpooner's click leaves the ring");
            w.Threat.Harpooner=0;Run(20,Buttons.Reel);
            Check(w.Line.State==RingMode.Floating,"nor does the same click once the harpoon is gone");
            keys[1]=default;w.Tick(keys,f,f,sea);Run(5,Buttons.Reel);
            Check(w.Line.State==RingMode.Floating,"a lost packet isn't letting go");
            Run(1,0);Run(1,Buttons.Reel);
            Check(w.Line.State==RingMode.Returning,"a new press with free hands hauls it");
            // Whoever takes over the place, or starts over, can haul with their first press.
            foreach(bool reset in new[]{false,true})
            {
                w.Threat=Biting(1);Run(1,Buttons.Reel);
                if(reset)w.Reset();else {w.Leave(2);w.Join(3);}
                foreach(int i in new[]{0,1}){w.Crew[i].Board(Deck.Rack-V.UnitY*1.08f);w.Crew[i].Yaw=180;}
                w.Line=new Ring{State=RingMode.Floating,Point=f.World(new V(0,-.8f,-20))};Run(1,Buttons.Reel);
                Check(w.Line.State==RingMode.Returning,"hauls at once, reset "+reset);
            }
        }
        // Nobody works the winch with the harpoon in their hands, but anybody can stop it.
        static void HarpoonAndWinch()
        {
            var b=new NetBoat();
            Check(b.Order(NetOrder.Claim),"take winch");b.Pull=true;
            b.Until(()=>b.Rig.Drive==NetDrive.Paying && b.Rig.Count>0,500,"net runs out");
            b.W.Act(0,ActionKey.Use,b.Hull);b.Stand(0,NetDrill.Feet); // Off the wheel and beside the winch.
            b.W.Threat=Biting(0);
            bool Ask(NetOrder order)=>b.W.NetRequest(1,order,b.Rig.Revision);
            Check(Ask(NetOrder.Stop) && b.Rig.Drive==NetDrive.Stopped && b.W.Threat.Harpooner==1,"emergency stop with the harpoon in hand");
            Check(!Ask(NetOrder.ResetStop) && !Ask(NetOrder.Cut),"no other order for the winch");
            b.W.Threat.Harpooner=0;Check(Ask(NetOrder.ResetStop) && Ask(NetOrder.Release),"free hands reset it");
            b.W.Threat.Harpooner=1;Check(!Ask(NetOrder.Claim),"nor taken");
            b.W.Threat.Harpooner=0;Check(Ask(NetOrder.Claim),"free hands take it");
            b.Stand(0,SharkHarpoon.RackFeet);b.W.Crew[0].Yaw=320;b.W.Crew[0].Pitch=5;
            Check(!b.Kit.Harpoon(1,HarpoonAct.Take,-1),"no harpoon with the winch in hand");

            b=new NetBoat();Check(b.Order(NetOrder.Claim),"take winch");b.Pull=true;
            b.Until(()=>b.Rig.MarkerReady,5000,"back to the marker");
            Check(b.Order(NetOrder.Release),"leave winch");
            b.W.Threat=Biting(1);Check(!b.Order(NetOrder.Hook),"no hooking with the harpoon in hand");
            b.W.Threat.Harpooner=0;Check(b.Order(NetOrder.Hook),"free hands hook it");
        }
        // Whoever takes over a place in the crew has to fetch the harpoon themselves.
        static void HarpoonNotInherited()
        {
            var w=new Watch();w.Join(1);w.Join(2);w.Threat=Biting(1);
            Check(w.Harpoon(2,HarpoonAct.Throw,0),"thrown");
            w.Leave(2);Check(w.Threat.Harpooner==0 && w.Threat.Flight==SharkHarpoon.Retrieve,"let go, still in the air");
            Check(w.Join(3)==1,"same place");w.Crew[1].Board(SharkHarpoon.RackFeet);w.Crew[1].Yaw=320;w.Crew[1].Pitch=5;
            Check(!w.Harpoon(3,HarpoonAct.Throw,1) && !w.Harpoon(3,HarpoonAct.Take,-1),"not theirs, and not back yet");
            for(int i=0;i<SharkHarpoon.Retrieve;i++)w.StepThreat(Level,1,true,Threat.SharkBite);
            Check(w.Harpoon(3,HarpoonAct.Take,-1),"taken from the rack");
            w.Leave(1);Check(w.Threat.Harpooner==2,"someone else leaving changes nothing");
            w.Act(1,ActionKey.Respawn,Level);Check(w.Threat.Harpooner==0,"nor after starting over");
        }
        // The harpoon fills both hands, for everything but a rescue.
        static void HarpoonFillsHands()
        {
            var w=new Watch();w.Join(1);w.Join(2);w.HatchOpen=true;
            var keys=new Command[6];int seq=0;
            w.Crew[0].Board(new V(0,0,-1));w.Crew[1].Board(new V(0,0,0));w.Crew[1].Yaw=180;
            bool Raise()=>w.HandRequest(2,HandAction.Raise,++seq,w.Crew[1].Revision,-1,0,0,Level);
            w.Threat=Biting(1);
            Check(!Raise() && w.Crew[1].Hands==HandPose.Idle,"no hands up for a catch");
            w.StepThreat(Level,1,true,Threat.SharkBite);Check(w.Threat.Harpooner==2,"and the harpoon stays");
            Check(!w.Drink(2) && !w.Light(2),"no beer, no cigarette");
            Check(!w.AskSlap(2,1) && !w.AskSlap(1,2),"no game");
            w.Threat.Harpooner=0;
            Check(Raise(),"hands up when free");Check(w.HandRequest(2,HandAction.Cancel,++seq,w.Crew[1].Revision,-1,0,0,Level),"and down");
            Check(w.Drink(2) && w.Light(2) && w.AskSlap(2,1),"all of it with free hands");
            // Tuning the engine, at the open hatch.
            w.Crew[1].Board(Deck.Hatch+new V(.6f,0,0));keys[1]=new Command{Seq=1,Pitch=40,Panel=Tuning.Panel};
            w.Threat.Harpooner=2;w.Tick(keys,OpenSea,OpenSea,sea);Check(w.Valves.First==0,"no engine work");
            w.Threat.Harpooner=0;w.Tick(keys,OpenSea,OpenSea,sea);Check(w.Valves.First==2,"engine work with free hands");

            // A crewmate in trouble comes first, at the rack and with the harpoon in hand.
            w=new Watch();w.Join(1);w.Join(2);
            w.Crew[0].Board(SharkHarpoon.RackFeet);w.Crew[0].Yaw=320;w.Crew[0].Pitch=5;
            w.Crew[1].Board(w.Crew[0].Pos+Motor.Wish(new Command{Yaw=320,Z=1})*.8f);
            w.Threat=Biting(-1);var act=HarpoonAct.None;
            string Words()=>SharkHarpoon.Find(w.Crew[0],w.Crew[1],w.Threat,0,true,out act);
            Check(Words()!=null && act==HarpoonAct.Take,"a crewmate who is well is no reason to wait");
            w.Crew[1].Mode=Mode.Stagger;
            Check(Words()==null && act==HarpoonAct.None,"E is for the rescue at the rack");
            w.Threat.Harpooner=1;Check(Words()==null && act==HarpoonAct.None,"and with the harpoon");
            w.Crew[0].Board(new V(0,0,0));w.Crew[0].Yaw=180;w.Crew[1].Board(new V(0,0,-1));w.Crew[1].Mode=Mode.Stagger;
            Check(!Do(w,CrewAction.Shove) && w.Threat.Harpooner==1,"no shoving with it");
            Check(Do(w,CrewAction.Grab),"the harpooner catches them");
            w.StepThreat(Level,1,true,Threat.SharkBite);Check(w.Threat.Harpooner==0,"and the harpoon hangs again");
            // Nobody grabs or shoves a crewmate who is well.
            foreach(var prank in new[]{CrewAction.Grab,CrewAction.Shove})
            {
                w=new Watch();w.Join(1);w.Join(2);
                w.Crew[0].Board(new V(0,0,0));w.Crew[0].Yaw=180;w.Crew[1].Board(new V(0,0,-1));
                w.Threat=Biting(0);Check(!Do(w,prank) && w.Crew[1].Mode==Mode.Deck,"no "+prank+" with the harpoon");
                w.Threat.Harpooner=0;Check(Do(w,prank),prank+" with free hands");
            }
        }
        // What every screen draws: a stopped throw lies on the boat, and one that clears her flies over her.
        static void HarpoonFlight()
        {
            // A throw that the boat stopped comes to rest on it on every screen, whichever way that one draws the pole.
            foreach(var from in new[]{new V(1.75f,1.4f,2.5f),new V(-1.6f,.9f,-2),new V(0,1.2f,-4),new V(1.8f,1.5f,4.7f)})
                for(int yaw=0;yaw<360;yaw+=15)for(int pitch=-60;pitch<=85;pitch+=5)
                {
                    float turn=yaw*MathF.PI/180,tip=pitch*MathF.PI/180;V way=new V(MathF.Sin(turn)*MathF.Cos(tip),-MathF.Sin(tip),MathF.Cos(turn)*MathF.Cos(tip)),first=way;
                    V at=SharkHarpoon.Contact(from,ref way);
                    Check(MathF.Abs(at.X)<2.36f && at.Y>-.01f && at.Y<2.6f && at.Z>-5.51f && at.Z<7.21f && MathF.Abs(way.Length()-1)<.001f,$"at {at} from {from}, {yaw} round and {pitch} down");
                    Check(way.Y<=first.Y+.001f || pitch>80,"it only tips down");
                }
            // Off the deck and pointing past her there is no boat to find, so it goes to the nearest planks.
            V off=new V(.299f,-.953f,.057f),lost=SharkHarpoon.Contact(new V(-.205f,1.574f,-5.737f),ref off);
            Check(lost==new V(-.205f,0,-5.2f) && off==-V.UnitY,$"a pole over the stern ends at {lost}");
            // Throws from all over the deck, with the pole as a crewmate's screen draws it, see TunaView.Hold.
            int clear=0,through=0;             // Throws that clear the boat, and those still drawn through her.
            int stopped=0,walled=0;            // Throws that the boat stopped, and those whose pole then touches the wheelhouse.
            // The whole pole of a stopped throw. feet, tall: its thrower. at: its point. pole: the way it points. words: for a failure.
            void Lies(V feet,float tall,V at,V pole,string words)
            {
                bool wall=false;               // Some of it is in the wheelhouse.
                for(float back=0;back<=1.9f;back+=.05f) // Metres from its point.
                {
                    V part=at-pole*back,gap=part-feet;gap.Y=0;
                    Check(part.Y<0 || part.Y>tall || gap.Length()>.15f,"a pole through its thrower: "+words);
                    wall|=!Entered(at,pole) && MathF.Abs(part.X)<1.4f && part.Z>.86f && part.Z<4.54f && part.Y>0 && part.Y<2.56f;
                }
                stopped++;if(wall)walled++;
            }
            // It went in at the open door. at: its point, in the wheelhouse. pole: the way it points.
            bool Entered(V at,V pole)
            {
                V door=at-pole*((at.Z-.84f)/pole.Z); // Where it crosses the after wall.
                return pole.Z>0 && MathF.Abs(door.X)<=Deck.DoorHalf+.01f && door.Y<=2.21f;
            }
            // Where a pole lies on a crewmate's screen. yaw, pitch: degrees round and down. eyes, way: the throw itself. pole, middle: of the drawn pole.
            void Hold(V feet,float tall,int yaw,int pitch,out V eyes,out V way,out V pole,out V middle)
            {
                float turn=yaw*MathF.PI/180,tip=pitch*MathF.PI/180;
                way=new V(MathF.Sin(turn)*MathF.Cos(tip),-MathF.Sin(tip),MathF.Cos(turn)*MathF.Cos(tip));V right=new V(MathF.Cos(turn),0,-MathF.Sin(turn));
                eyes=feet+V.UnitY*(tall-.15f);V chest=feet+V.UnitY*(1.077f*tall/1.78f),to=chest+way*5; // A middle body's hands, and what the pole points at.
                V side=chest+right*.3f;pole=TunaRig.Shallow(ref side,V.Normalize(to-side),2,tall<1.5f?1:0);middle=side+pole*1.05f; // The right hand is .3 m along it, with .2 m of the pole behind.
                Check(side.Y+pole.Y*2>0,$"the pole is in the deck, held at {feet}, {yaw} round and {pitch} down");
            }
            // Where its point comes to rest, as HarpoonView.Show has it.
            V Land(V feet,float tall,V middle,ref V pole)=>SharkHarpoon.Contact(SharkHarpoon.Beside(feet+V.UnitY*(.62f*tall),middle-pole*1.05f,pole),ref pole);
            // Right beside the wheelhouse, facing it, and crouched there with the back to it.
            foreach(var (yaw,pitch,tall) in new[]{(270,0,1.78f),(90,65,1.16f)})
            {
                V feet=new V(1.75f,0,2.5f);
                Hold(feet,tall,yaw,pitch,out _,out _,out V pole,out V middle);
                V at=Land(feet,tall,middle,ref pole);Lies(feet,tall,at,pole,$"beside the wheelhouse, {yaw} round");
            }
            foreach(float tall in new[]{1.78f,1.16f}) // Standing and crouched.
                for(float x=-1.9f;x<=1.91f;x+=.38f)for(float z=-5.45f;z<=5.2f;z+=.71f)
                {
                    V feet=new V(x,0,z);
                    if(Danger.InCabin(feet) || Deck.Blocks.Any(b=>b.Contains(feet,Deck.Radius-.01f,tall)))continue;
                    for(int yaw=0;yaw<360;yaw+=20)for(int pitch=0;pitch<=75;pitch+=5)
                    {
                        Hold(feet,tall,yaw,pitch,out V eyes,out V way,out V pole,out V middle);
                        if(SharkHarpoon.Clear(eyes,way*SharkHarpoon.Reach)<1)
                        {
                            V at=Land(feet,tall,middle,ref pole);
                            Lies(feet,tall,at,pole,$"from {feet}, {yaw} round and {pitch} down");
                            Check(MathF.Abs(at.X)<2.36f && at.Y>-.01f && at.Y<2.6f && MathF.Abs(at.Z)<7.21f && at.Z>-5.51f,$"lies at {at}, thrown from {feet}, {yaw} round and {pitch} down");
                            Check(z>.84f && MathF.Abs(x)<1.42f || MathF.Abs(at.X)>1.41f || at.Z<.85f || at.Z>4.55f || at.Y>2.57f || Entered(at,pole), // From its doorway it may, or in at the door.
                                $"not inside the wheelhouse: {at}, thrown from {feet}, {yaw} round and {pitch} down");
                            continue;
                        }
                        float far=pole.Y<-.05f?Math.Clamp((-.7f-middle.Y)/pole.Y,2,SharkHarpoon.Reach):SharkHarpoon.Reach; // Metres to the water, .7 m below the deck.
                        V end=middle+pole*far,last=middle;end.Y=-.7f;float rise=SharkHarpoon.Arc(middle,end);
                        bool open=true;
                        for(int i=1;i<=40;i++){V next=SharkHarpoon.Along(middle,end,i/40f,rise);open&=SharkHarpoon.Clear(last,next-last)>=1;last=next;}
                        clear++;if(!open)through++;
                    }
                }
            Console.WriteLine($"      {through} of {clear} clear throws are drawn through the boat, {walled} of {stopped} stopped ones touch the wheelhouse");
            Check(walled*20<stopped,$"{walled} of {stopped} stopped poles touch the wheelhouse");
            Check(clear>1000 && through*33<clear,$"{through} of {clear} clear throws are drawn through the boat");
        }
        // A crewmate turns all the way round with a harpoon, all over the deck: hands stay low, and nothing jumps.
        static void HarpoonTurn()
        {
            // The pole of somebody at x metres to starboard and z forward, looking yaw degrees round and pitch down, low from 0 to 1 in a crouch. high: their hands when
            // they stand. side: beside their shoulder. Returns the way it points, as TunaView.Hold has it.
            V Pose(float high,float low,float x,float z,int yaw,int pitch,out V side)
            {
                float turn=yaw*MathF.PI/180,tip=pitch*MathF.PI/180,chest=high*(1+(1.16f/1.78f-1)*low);
                V way=new V(MathF.Sin(turn)*MathF.Cos(tip),-MathF.Sin(tip),MathF.Cos(turn)*MathF.Cos(tip));side=new V(x+.3f*MathF.Cos(turn),chest,z-.3f*MathF.Sin(turn));
                return TunaRig.Shallow(ref side,V.Normalize(new V(x,chest,z)+way*5-side),2,low);
            }
            // Down into a crouch in a sixth of a second, at 60 frames a second.
            foreach(float high in new[]{1.02f,1.077f,1.22f})for(float x=-1.92f;x<=1.93f;x+=.16f)for(int yaw=0;yaw<360;yaw+=15)foreach(int pitch in new[]{0,35,60})
            {
                V hand=default,point=default;                  // The right hand and the point a frame ago.
                for(int i=0;i<=10;i++)
                {
                    V aim=Pose(high,i/10f,x,-2,yaw,pitch,out V side),a=side+aim*.3f,b=side+aim*2;
                    if(i>0)Check((a-hand).Length()<.08f && (b-point).Length()<.25f,$"crouching jumps {(a-hand).Length():F2} and {(b-point).Length():F2} m: {high} m, {x:F2} m out, {yaw} round, {pitch} down");
                    hand=a;point=b;
                }
            }
            foreach(float high in new[]{1.02f,1.077f,1.22f})   // Hands of the shortest, a middle and the tallest body, standing, metres.
                foreach(bool low in new[]{false,true})foreach(float z in new[]{-2f,3.5f}) // low: crouched. z: abeam of the hatch, and beside the wheelhouse, where the side is higher.
                    for(float x=-1.92f;x<=1.93f;x+=.16f)foreach(int pitch in new[]{-20,0,20,35,60,75})
                    {
                        float chest=low?high*1.16f/1.78f:high;V hand=default,point=default; // The right hand and the point a degree ago.
                        float cap=low?.63f+.39f*Math.Clamp((z-1.2f)/6.32f,0,1):1.07f; // What the pole must clear, metres.
                        for(int yaw=0;yaw<=360;yaw++)
                        {
                            V aim=Pose(high,low?1:0,x,z,yaw,pitch,out V side);
                            V a=side+aim*.3f,b=side+aim*2;     // The right hand and the point now.
                            string words=$"hands at {chest:F2}, {x:F2} m out, {z:F1} m forward, {pitch} down, {yaw} round"; // For a failure.
                            Check(side.Y<=MathF.Max(chest+.061f,low?.781f:0) && (pitch<0 || a.Y<=MathF.Max(chest,1.08f)+.001f),"hands too high: "+words);
                            Check(b.Y>.02f,"in the deck: "+words);
                            if(yaw>0)Check((a-hand).Length()<.03f && (b-point).Length()<.16f,$"jumps {(a-hand).Length():F2} and {(b-point).Length():F2} m: {words}");
                            hand=a;point=b;
                            float gap=2.25f-side.X*MathF.Sign(b.X),along=aim.X*MathF.Sign(b.X); // Metres out to the rail, and how much of that a metre of pole covers.
                            if(gap<.05f || along*2<gap)continue;
                            float over=side.Y+aim.Y*gap/along; // Height of the pole at the rail.
                            Check(over>cap,$"through the side at {over:F2} m: {words}");
                        }
                    }
        }
        // What a throw hits, in deck metres.
        static void HarpoonAim()
        {
            V eye=new V(-1.6f,1.65f,-2),fin=new V(-7,-.7f,-3),look=V.Normalize(fin-eye);
            Check(SharkHarpoon.Hits(fin,eye,look),"straight at the fin");
            Check(SharkHarpoon.Hits(fin+new V(0,0,.5f),eye,look) && !SharkHarpoon.Hits(fin+new V(0,0,.8f),eye,look),"near is enough, but not farther");
            Check(!SharkHarpoon.Hits(fin,eye,-look),"not behind");
            var far=eye+look*(SharkHarpoon.Reach+.5f);Check(!SharkHarpoon.Hits(far,eye,look),"out of reach");
            // From the right side over the wheelhouse to the left, and from inside it.
            foreach(var from in new[]{new V(1.8f,1.65f,2.5f),new V(0,1.65f,2.5f)})
            {
                var past=new V(-6,-.7f,2.5f);
                Check(!SharkHarpoon.Hits(past,from,V.Normalize(past-from)),"the wheelhouse is in the way");
            }
            // The rest of the boat stops a throw too. Between the posts of the rail it goes through.
            bool Over(float x,float eyes,V to)
            {
                V hand=new V(x,eyes,-2);
                bool hit=SharkHarpoon.Hits(to,hand,V.Normalize(to-hand));
                Check(hit==SharkHarpoon.Clear(hand,to-hand)>=1,"the label shows only what a throw can reach");
                return hit;
            }
            foreach(float side in new[]{-1f,1f})foreach(int preset in new[]{0,1,2})
            {
                float eyes=Deck.Eye(preset);
                Check(Over(side*1.9f,eyes,new V(side*4,-.7f,-3)) && Over(side*1.6f,eyes,new V(side*9,-.7f,-6)),"over the near side");
                Check(!Over(-side*1.6f,eyes,new V(side*4,-.7f,-3)),"not through the deck");
                Check(!Over(side*.6f,eyes,new V(side*4,-.7f,-3)),"not through the side");
                Check(Over(side*1.9f,1.01f,new V(side*5,-.7f,-3)) && !Over(side*1.2f,1.01f,new V(side*5,-.7f,-3)),"from a crouch only close to the side"); // 1.01: a crouched eye, metres.
                V fore=new V(side*1.8f,eyes,4.7f),bow=new V(-side*2,-.7f,10.3f);
                Check(!SharkHarpoon.Hits(bow,fore,V.Normalize(bow-fore)),"not through the foredeck");
                Check(Over(0,eyes,new V(0,-.7f,-10)) && !Over(side*1.2f,eyes,new V(side*1.2f,-.7f,-7.5f)),"astern through the gap at the ladder, not through the stern");
            }
            // In at the open wheelhouse door it flies on to the wall or the floor behind. Beside the door and over it the wall stops it.
            V deck=new V(0,1.4f,-2),corner=new V(-1.5f,1.4f,-1); // Eyes behind the door, and off to its left.
            float Ends(V from,V to)=>(from+(to-from)*SharkHarpoon.Clear(from,to-from)).Z; // How far forward a throw at that place ends, metres.
            Check(MathF.Abs(Ends(deck,new V(0,1.4f,9))-4.437f)<.01f,"through the door to the windscreen");
            Check(MathF.Abs(Ends(deck,new V(0,1.9f,4.576f))-4.576f)<.05f,"higher up it is farther forward");
            Check(MathF.Abs(Ends(deck,new V(0,.8f,4.26f+.4f))-4.26f)<.01f,"through the door to the wall under it");
            V last=new V(0,1.049f,4.7f)-deck,sill=deck+last*SharkHarpoon.Clear(deck,last);
            Check(MathF.Abs(sill.Y-1.07f)<.002f && MathF.Abs(sill.Z-4.299f)<.01f,$"or to its sill: {sill}");
            Check(Ends(deck,new V(0,-1,4))>1.4f && Ends(deck,new V(0,-1,4))<4,"through the door to the floor");
            Check(MathF.Abs(Ends(corner,new V(4.5f,1.4f,5))-1.885f)<.01f,"through the door to the wall on the right");
            Check(MathF.Abs(Ends(deck,new V(1.6f,1.4f,1.6f))-.84f)<.01f && MathF.Abs(Ends(deck,new V(0,2.7f,1.6f))-.84f)<.01f,"not beside or over the door");
            // A pole aimed at the plates stops on them.
            V down=new V(3,-3,0);float open=SharkHarpoon.Clear(new V(0,1.5f,-2),down);
            Check(MathF.Abs(1.5f+down.Y*open)<.01f,"it stops on the deck");
            Check(SharkHarpoon.Clear(new V(0,1.65f,2.5f),new V(-9,-1.5f,0))>=1,"the skipper sees out of the wheelhouse");
        }
    }
}
