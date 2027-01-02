using System;
using System.Linq;
using Minnow.Heron;
using Minnow.Pots;
using V=System.Numerics.Vector3;
using Chore=Minnow.Heron.Job;

namespace Minnow
{
    // Every tutorial in Core/Tutorial.cs, played to the end by one scripted player under the real rules. The longline's is in DeckKitScenarios.
    public static partial class Scenarios
    {
        // Follows a tutorial and holds it to what a player should see: every step once, in order, each lasting at least a tick.
        sealed class Lesson
        {
            readonly Tutorial lesson;
            readonly Func<Frame> hull;                // The boat now.
            readonly Func<string> gear;               // What the gear is doing, for a failed check.
            int at=-1,tick;                           // Step last seen, and ticks since the start.
            public string Early;                      // The one step this player does before its turn, or null. It is then passed over.
            public string Log="";                     // Each step seen, with the second it came up.
            public Lesson(Tutorial lesson,Func<Frame> hull,Func<string> gear=null){this.lesson=lesson;this.hull=hull;this.gear=gear;}
            public void Step()
            {
                lesson.Step(hull());tick++;
                if(lesson.At==at)return;
                Check(lesson.At==at+1 || lesson.At==at+2 && lesson.Steps[at+1].Goal==Early,$"{lesson.Kind} went from step {at+1} to {lesson.At+1}: {Log}");
                at=lesson.At;Log+=$"{tick/50} s {lesson.Now?.Goal??"done"}, ";
            }
            // Fails unless this is the step under way.
            public void On(string goal)=>Check(lesson.Now?.Goal==goal,$"{lesson.Kind}: wanted {goal}, was at {lesson.Now?.Goal}. {gear?.Invoke()} {Log}");
            public void Done()
            {
                Check(lesson.Finished,$"{lesson.Kind} stops at {lesson.Now?.Goal}. {gear?.Invoke()} {Log}");
                Console.WriteLine("      "+lesson.Kind+": "+Log);
            }
        }

        // Short enough to read at a glance, and never a full stop.
        static void TutorialWords()
        {
            int Words(string text)=>text.Split(' ').Length;
            void Read(Tutorial t)
            {
                Check(Words(t.End)<=9,t.Kind+" ends in too many words: "+t.End);
                foreach(var s in t.Steps)
                {
                    Check(Words(s.Goal)<=5,"goal too long: "+s.Goal);
                    Check(s.Fact==null || Words(s.Fact)<=8,"fact too long: "+s.Fact);
                }
            }
            var w=new Watch();w.FitNet(true,true);w.EnableGrounds(83);
            Read(Tutorial.Rods(w));Read(Tutorial.Net(w,()=>null));Read(Tutorial.Jig(w,()=>null));
            var tuna=new Watch();tuna.FitTuna(true);tuna.EnableGrounds(83);Read(Tutorial.Tuna(tuna,()=>null));
            OnNoio(()=>Read(Tutorial.Poles(new HeronTrip(1).W)));OnHeron(()=>{var h=new HeronTrip(1);Read(Tutorial.Ring(h.W));Read(Tutorial.Tow(h.W,false));Read(Tutorial.Tow(h.W,true));});
            OnNorthbound(()=>Read(Tutorial.Pots(new CrabTrip(1).W)));Read(Icing.IceTutorial.Make(IcyTrip(out _)));Read(Tutorial.Repairs(w));
        }

        static void TutorialRods()
        {
            var t=new Trip(1);var w=t.w;
            var lesson=Tutorial.Rods(w);var l=new Lesson(lesson,()=>t.hull);V feet=w.Crew[0].Pos; // feet: where the script fishes from.
            t.Each=l.Step;t.Wait(1);
            for(int n=0;n<6;n++){w.Crew[0].Board(Deck.Casting(n));Check(lesson.Now.Pin()==Deck.Socket(n),"the marker is on the nearest rod, "+n);}
            w.Crew[0].Board(feet);l.On("Take a rod");Check(t.Ask(0,FishAction.Take),"take");t.Wait(1);
            l.On("Cast at the gulls");Check(t.Ask(0,FishAction.Cast),"cast");t.Wait(1);
            // Too early, so the lesson goes back to the cast.
            l.On("Strike when the float dips");t.Wait(w.Fishing.A.Timer);Check(t.Ask(0,FishAction.Strike),"strike");t.Wait(1);
            l.On("Reel it in");t.Reel(0);t.Wait(1);
            l.On("Lift it aboard");Check(t.Ask(0,FishAction.Lift),"lift");t.Wait(60);Check(t.Ask(0,FishAction.GrabFish),"grab");
            l.On("Put it in the chest");w.Crew[0].Board(new V(-.81f,0,-.35f));w.Act(0,ActionKey.OpenIce,t.hull);
            Check(t.Ask(0,FishAction.Deposit),"deposit");t.Wait(1);
            l.On("Add ice");Check(t.Ask(0,FishAction.Ice,-1),"ice");t.Wait(1);
            l.On("Seal the box");Check(t.Ask(0,FishAction.Seal,-1),"seal");t.Wait(1);
            l.On("Carry it to a pad");Check(t.Ask(0,FishAction.Carry,-1),"carry");t.Wait(1);
            w.Crew[0].Board(Deck.Pad(0));Check(t.Ask(0,FishAction.Stow,-1),"latch");
            t.Wait(1);l.Done();
        }

        // The player only works the net. The boat rings the school and comes back by herself, from any side the grounds put her.
        static void TutorialNet()
        {
            foreach(bool burst in new[]{false,true})
            {
                var water=new Watch();water.FitNet(true,true);water.EnableGrounds(83); // Only to learn where the lesson starts.
                var start=Tutorial.Net(water,()=>null);
                var b=new PathBoat(start.Start.Value,start.Heading,true){Burst=burst};b.W.IceOpen=true;
                var l=new Lesson(Tutorial.Net(b.W,()=>b.Kit),()=>b.Hull,()=>$"net {b.Kit.Phase} {b.W.NetRig.Length:F0} m, path {b.W.Path?.Status(b.W.NetRig)} {b.W.PathOver}");
                b.Keys.Panel=0;b.W.Crew[0].Board(NetDrill.Feet);b.Script=new NetCrew();
                for(int i=0;i<30000 && !b.Script.Done;i++){b.Step();l.Step();}
                Check(b.Kit.Herring>=4,"the ring held fish: "+b.Kit.Herring);l.Done();
            }
        }

        static void TutorialSquid()
        {
            var b=new SquidBoat(1);var l=new Lesson(Tutorial.Jig(b.W,()=>b.Rig),()=>b.Hull);
            var fish=(Action<SquidBoat>)null;         // The player on a line, once the lamps are set.
            b.Script=x=>{fish?.Invoke(x);l.Step();};b.Run(1);
            l.On("Work the lamps");b.Stand(0,SquidRig.BoxFeet);Check(b.Do(0,SquidAct.Lamps),"lamps");b.Run(2);
            l.On("Light all four lamps");b.Lamps(4);
            l.On("Let the squid gather");b.Run(2000);
            l.On("Put two lamps out");b.Lamps(2);Check(b.Do(0,SquidAct.Lamps),"leave the lamps");
            l.On("Take a line");fish=Jigger(0,3);
            for(int i=0;i<20000 && b.Rig.Iced==0;i++)b.Run(1);
            b.Run(2);l.Done();
        }

        static void TutorialRing()=>OnHeron(()=>
        {
            var t=new HeronTrip(1);var lesson=Tutorial.Ring(t.W);
            t.Hull=Hull(lesson.Start.Value);
            var l=new Lesson(lesson,()=>t.Hull,()=>$"net {t.Ship.Plant.NetPhase}, aboard {t.Ship.Aboard}");t.Each=l.Step;t.Run(1);
            t.Stand(1,.3f,1.45f);l.On("Shoot the net");t.Must(1,Chore.Net);t.Run(210);
            l.On("Haul the net");t.Must(1,Chore.Net);t.Run(310);
            l.On("Take a deck pusher");t.Stand(1,HeronTrawl.Rack.X,HeronTrawl.Rack.Y);t.Must(1,Chore.TakePusher);t.Run(2);
            l.On("Push them down the hatch");t.Must(1,Chore.HangUp);Toss(t); // By hand, which does as well.
            l.On("Sort a box");t.Stand(1,-1.3f,5.17f);t.Must(1,Chore.Sort);t.Run(2);
            l.On("Gut it");t.Stand(1,-1.3f,6.67f);t.Must(1,Chore.Cut);t.Run(2);
            l.On("Pack it in ice");t.Stand(1,-1.3f,8.17f);t.Must(1,Chore.Pack);t.Run(2);
            l.On("Send it down the chute");t.Stand(1,.6f,8.67f);t.Must(1,Chore.Load);t.Run(100);
            l.On("Climb down to the hold");t.Stand(1,.4f,8.67f,true);t.Run(2);
            l.On("Take the box");t.Must(1,Chore.Take);t.Run(60);
            t.Stand(1,-.6f,HeronDeck.BayZ[1],true);
            l.On("Open a rack");t.Must(1,Chore.Gate,true);t.Run(40);
            l.On("Stow the box");t.Must(1,Chore.Stow);t.Run(2);
            l.On("Shut the rack");t.Must(1,Chore.Release,true);
            for(int i=0;i<100;i++){t.Run(1);t.Ship.Stow(null);} // As the host does every tick.
            t.Run(1);l.Done();
        });

        // She tows through the fish by herself, stops for the haul, and the rest is the deck.
        // from: where the net goes in, world metres, with land in the way of the school. Null for where the tutorial puts her.
        static void Towed(bool shrimp,V? from=null)=>OnHeron(()=>
        {
            var water=new HeronTrip(1);var start=Tutorial.Tow(water.W,shrimp);
            foreach(bool burst in new[]{false,true})
            {
                var b=new PathBoat(from??start.Start.Value,start.Heading){Burst=burst};var t=new HeronTrip(b);t.Inputs[0]=default;
                var trawl=t.Ship.Trawl;
                var l=new Lesson(Tutorial.Tow(b.W,shrimp),()=>t.Hull,()=>$"net {t.Ship.Plant.NetPhase} bag {trawl.Bag} above {trawl.Above:F1} snagged {trawl.Snagged} speed {Harbor.Speed(t.Hull):F1} {b.W.PathOver}"){Early="Take a deck pusher"};
                t.Each=l.Step;
                t.Stand(1,.3f,1.45f);t.Run(1);
                t.Must(1,Chore.FitTrawl,true);t.Run(2);if(shrimp){t.Must(1,Chore.FitShrimp,true);t.Run(2);}
                l.On(shrimp?"Shoot the shrimp net":"Shoot the trawl");t.Must(1,Chore.Net);t.Run(2);
                string tow=shrimp?"Tow along the bottom":"Tow through the school",haul=shrimp?"Haul the shrimp net":"Haul the trawl";
                if(from!=null)
                {
                    var school=b.W.Grounds.Groups.First(g=>g!=null && g.Species==StockKind.Herring);V pen=school.Center;
                    t.Run(500);l.On(tow);
                    Check(b.W.Blocked && b.W.Path==null && b.W.Throttle==0 && school.Center==pen,"she waits, and the fish stay");
                    b.W.Crew[0].Board(Deck.Pilot);b.W.Act(0,ActionKey.Use,t.Hull);t.Run(2);
                    Check(b.W.Pilot==1 && !b.W.Blocked && b.W.Path==null,"the player steers");
                    // First they leave the wheel with land still in the way and the throttle on.
                    b.W.Throttle=.5f;b.W.Act(0,ActionKey.Use,t.Hull);t.Run(2);
                    Check(b.W.Pilot==0 && b.W.Blocked && b.W.Throttle==0,"she stops again");
                    b.W.Act(0,ActionKey.Use,t.Hull);t.Run(2);
                    b.Hull=new Frame(start.Start.Value+V.UnitY*t.Hull.Origin.Y,t.Hull.Rotation,V.Zero,V.Zero,start.Start.Value); // Out to open water.
                    b.W.Act(0,ActionKey.Use,b.Hull);t.Run(2);Check(b.W.Pilot==0 && b.W.Path!=null,"and she goes on by herself");
                    t.Stand(1,.3f,1.45f);
                }
                l.On(tow);for(int i=0;i<15000 && trawl.Bag<8;i++)t.Run(1);
                t.Run(300);l.On(haul);Check(Harbor.Speed(t.Hull)<1,"she waits for the haul");
                t.Must(1,Chore.Net);t.Stand(1,2.6f,5);t.Run(1000);
                l.On("Untie the cod end");
                ClearDeck(t,1,true,out _);
                if(shrimp){l.On("Clear crabs and fish off");PickClean(t,out _,0);}
                t.Run(2);l.Done();
            }
        });
        static void TutorialTrawl()=>Towed(false);
        // A path the player draws is theirs: the trawl tutorial neither ends it before the net is out nor holds her still on it.
        static void TutorialDrawnPath()=>OnHeron(()=>
        {
            var start=Tutorial.Tow(new HeronTrip(1).W,false);
            var b=new PathBoat(start.Start.Value,start.Heading);_=new HeronTrip(b);b.Table();b.Step();var lesson=Tutorial.Tow(b.W,false); // The trip fits her deck and gear.
            string no=b.Draw(false,start.Start.Value+Soundings.Unit(start.Heading)*60);Check(no==null,"the chart takes the path: "+no);
            var drawn=b.W.Path;                       // The player's own path.
            for(int i=0;i<200;i++){b.Step();lesson.Step(b.Hull);}
            Check(b.W.Path==drawn && !drawn.Still && !b.W.Led && drawn.Done>1,"the drawn path goes on");
        });
        static void TutorialShrimp()=>Towed(true);
        // One player, no deckhand: bait, pole, three fish and the hatch. The school stays hungry however long the player takes.
        static void TutorialPoles()=>OnNoio(()=>
        {
            var t=new HeronTrip(1);var lesson=Tutorial.Poles(t.W);t.Hull=Hull(lesson.Start.Value);
            var l=new Lesson(lesson,()=>t.Hull,()=>$"pole {t.Ship.Plant.Poles.Poles[2].Phase}, frenzy {t.Ship.Plant.Poles.Frenzy}");t.Each=l.Step;t.Run(2);
            var rig=t.Ship.Plant.Poles;var pole=rig.Poles[2];
            l.On("Turn on the spray");t.Stand(1,PoleRig.Well.X,PoleRig.Well.Y);t.Must(1,Chore.Spray,true);t.Run(2);
            l.On("Throw bait twice");t.Must(1,Chore.Chum);t.Run(500);Check(rig.Frenzy==0,"ten seconds, and the first scoop is forgotten");l.On("Throw bait twice");t.Must(1,Chore.Chum);t.Run(2);
            l.On("Take a pole");t.Run(PoleRig.Hunger*2); // Dawdles past the time any school would stay.
            Check(rig.School>0 && rig.Frenzy>=.7f,"the school waits, frenzy "+rig.Frenzy);
            t.Stand(1,PoleRig.Rail[2].X,PoleRig.Rail[2].Y);t.Must(1,Chore.TakePole);t.Run(2);l.On("Look down at the water");
            int tick=t.Inputs[0].Seq;float pitch=0;int since=0; // pitch: degrees below level. since: ticks since the bite.
            void Fish(Func<bool> until)
            {
                for(int n=0;!until();n++)
                {
                    Check(n<6000,"no fish at "+lesson.Now?.Goal);
                    since=pole.Phase==PolePhase.Bite?since+1:0;pitch=since>15?MathF.Max(-20,pitch-5):MathF.Min(30,pitch+4);
                    t.Inputs[0]=new Command{Seq=++tick,Yaw=90,Pitch=pitch};t.Run(1);
                }
            }
            Fish(()=>lesson.At==6);l.On("Hang up the pole");Check(pole.Landed==3,"three aboard");t.Must(1,Chore.HangPole);t.Run(40);
            l.On("Throw them down the hatch");Toss(t);t.Run(2);l.Done();
            // Hanging the pole up before the third fish leads back to taking one.
            var early=new HeronTrip(1);var again=Tutorial.Poles(early.W);early.Hull=Hull(again.Start.Value);early.Each=()=>again.Step(early.Hull);
            early.Stand(1,PoleRig.Well.X,PoleRig.Well.Y);early.Run(2);early.Must(1,Chore.Spray,true);early.Must(1,Chore.Chum);early.Run(PoleRig.ThrowTicks);early.Must(1,Chore.Chum);
            early.Stand(1,PoleRig.Rail[2].X,PoleRig.Rail[2].Y);early.Run(2);early.Must(1,Chore.TakePole);early.Run(2);Check(again.At==3,"pole in hand, at "+again.At);
            early.Must(1,Chore.HangPole);early.Run(1);Check(again.At==2,"back to the pole, at "+again.At);
            // With the first two down the hatch and the third still in the air, the lesson waits for it.
            var third=early.Ship.Plant.Poles.Poles[2];var fisher=new Fisher(early,1,2);int turn=0; // turn: number of the latest input.
            for(int want=2;want<=3;want++)
            {
                fisher.Stand();
                while(third.Landed<want){Check(turn<12000,"no fish");fisher.Step(++turn);early.Run(1);}
                early.Must(1,Chore.HangPole);
                if(want==2){early.Run(PoleRig.FlyTicks);Toss(early);}
            }
            early.Run(2);Check(third.Phase==PolePhase.Fly && early.Ship.Trawl.Loose.Count==0 && !again.Finished,"done with a fish in the air");
            early.Run(PoleRig.FlyTicks);Toss(early);early.Run(2);Check(again.Finished,"done, at "+again.At);
        });
        // The run through the school is blocked by land from here. She waits for the player to steer clear, and the tutorial still ends.
        static void TutorialTowByLand()
        {
            V at=default;bool found=false;            // The closest such place with 15 m of water round her, so that she does not drift aground.
            OnHeron(()=>
            {
                var w=new HeronTrip(1).W;var plan=Tutorial.Tow(w,false);
                V pen=plan.Start.Value+Soundings.Unit(plan.Heading)*30; // The school, 30 m ahead of the start.
                for(int far=60;far<900 && !found;far+=20)for(int a=0;a<360 && !found;a+=15)
                {
                    at=pen+Soundings.Unit(a)*far;
                    found=Autopilot.Clear(at,at,w.Bottom,15) && !Autopilot.Clear(at,pen-Soundings.Unit(a)*75,w.Bottom);
                }
            });
            Check(found,"no place with land in the way");Towed(false,at);
        }

        // She follows the tuna, holds still and tows it by herself. The player does the rest alone.
        static void TutorialTuna()
        {
            var w=new Watch();w.FitTuna(true);w.EnableGrounds(83);var start=Tutorial.Tuna(w,()=>null); // Only to learn where the lesson starts.
            // slips: the line parts once in the fight, and later the player drops the harpoon.
            foreach(bool slips in new[]{false,true})
            {
                var b=new TunaBoat(new PathBoat(start.Start.Value,start.Heading){Burst=slips});
                bool parted=!slips,dropped=!slips;       // Each has happened, or will not.
                var lesson=Tutorial.Tuna(b.W,()=>b.Rig);int seen=-1,ticks=0;string log="";float wear=0; // seen: step last seen. wear: most the line wore.
                var crew=TunaCrew(false);b.Script=crew;
                while(ticks<40000 && !lesson.Finished)
                {
                    b.Run(1);lesson.Step(b.Hull);ticks++;wear=MathF.Max(wear,b.Rig.Hooked?.Wear??0);
                    if(!parted && lesson.At==5 && b.Rig.Hooked.Out>40)
                    {
                        parted=true;b.Rig.Hooked.Wear=1;b.Run(1);lesson.Step(b.Hull);
                        Check(b.Rig.Hooked==null && lesson.At==0 && b.W.Path==null,"a parted line starts over with the baits, and she stops");
                    }
                    if(!dropped && lesson.At==8)
                    {
                        dropped=true;Check(b.Rig.Request(1,TunaAct.Harpoon,-1),"hang it up");lesson.Step(b.Hull);
                        Check(lesson.Now.Goal=="Take the harpoon","back to the harpoon");
                    }
                    if(lesson.At!=seen){seen=lesson.At;log+=$"{ticks/50} s {lesson.Now?.Goal??"done"}, ";}
                }
                var f=b.Rig.Hooked;
                Check(parted && dropped,"both slips happened");
                Check(lesson.Finished,$"stuck at {lesson.Now?.Goal}: {f?.Stage} out {f?.Out:F0} strength {f?.Strength:F2} wear {f?.Wear:F2}, path {b.W.Path?.Status(null)} {b.W.PathOver}, lost {b.Rig.Lost}. {log}");
                Console.WriteLine($"      Tuna: worn {wear:F2}, lost {b.Rig.Lost}: {log}");
                b.Run(1);Check(b.W.Path==null,"she is the player's again");
            }
        }

        // Alone at the pier. The player walks the loose ice over the side.
        static void TutorialIce()
        {
            var w=IcyTrip(out _);var hull=NavHull(Harbor.Berth);var input=new Command[6];int seq=0; // hull: she lies at the berth. seq: number of the last input.
            var lesson=Icing.IceTutorial.Make(w);
            var l=new Lesson(lesson,()=>hull,()=>$"aboard {w.Ice.Aboard} g");
            void Run(int ticks=1,float ahead=0){for(int t=0;t<ticks;t++){input[0]=new Command{Seq=++seq,Z=ahead,Yaw=w.Crew[0].Yaw};w.Tick(input,hull,hull,sea);l.Step();}}
            void Do(Icing.IceAct act,int patch=0)=>Check(w.WorkIce(1,act,patch,w.Ice.Revision[patch])<=Icing.Reply.Broke,act+" "+w.IceHands[0].Said);
            void Break(string id)
            {
                int i=Array.FindIndex(Icing.BoatIce.Plan.Patches,p=>p.Id==id);var p=Icing.BoatIce.Plan.Patches[i];
                w.Crew[0].Board(Footing().First(v=>Icing.BoatIce.InReach(v,YawTo(v,p.S,p.F),i)));w.Crew[0].Yaw=YawTo(w.Crew[0].Pos,p.S,p.F);
                for(int n=0;n<9 && w.Ice.Attached[i]>0;n++){Do(Icing.IceAct.Strike,i);Run(Icing.IceTrial.Swing);}
                Run(100);
            }
            Run();l.On("Take the mallet");w.Crew[0].Board(Icing.BoatIce.Rack);Do(Icing.IceAct.TakeMallet);Run();
            l.On("Break the rail ice");
            Break("SR2");l.On("Break the roof ice");Check(w.Ice.LooseGrams()==0,"rail ice stayed aboard");
            Break("RF1");l.On("Swap it for the pusher");Check(w.Ice.LooseGrams()>0,"roof ice on deck");
            w.Crew[0].Board(Icing.BoatIce.Rack);Do(Icing.IceAct.PutAway);Do(Icing.IceAct.TakePusher);Run();
            // Without the tool a step needs, the lesson asks for it again.
            var again=Icing.IceTutorial.Make(IcyTrip(out _));again.Step(hull);Check(again.At==0,"no mallet yet");
            l.On("Push the ice overboard");V heap=lesson.Now.Pin().Value;
            w.Ice.Place(Array.FindIndex(Icing.BoatIce.Plan.Patches,p=>p.Id=="RF1"),5000); // Spray that froze on since. The pusher still ends the lesson.
            w.Crew[0].Board(new V(heap.X-1.05f,0,heap.Z));w.Crew[0].Yaw=90;Do(Icing.IceAct.Lower);Run(250,1);
            Check(w.Ice.LooseGrams()==0 && w.Ice.Aboard==5000 && w.Ice.Imbalance==0,"the loose ice went over the side, "+w.Ice.Aboard);l.Done();
        }

        // One player plays both repair games. First they dawdle, and the boat stays afloat.
        static void TutorialRepairs()
        {
            var w=new Watch();w.Join(1);var hull=Hull(V.Zero);var input=new Command[6];var cmd=new Command(); // cmd: the player's input.
            var l=new Lesson(Tutorial.Repairs(w),()=>hull,()=>$"clear {w.Readings.Clear}, plate {w.Readings.PortPlate}, water {w.Risk.Water.Total}");
            void Run(int ticks=1){for(int t=0;t<ticks;t++){cmd.Seq++;input[0]=cmd;w.Tick(input,hull,hull,sea);l.Step();}}
            Run(3);l.On("Open the stern hatch");Check(w.Readings.Blocked!=0,"the intake is fouled");
            w.Crew[0].Board(Deck.Hatch);w.Act(0,ActionKey.OpenHatch,hull);Run();
            l.On("Pull out three strands");
            var shut=Tutorial.Repairs(w);shut.Step(hull);Check(shut.At==1,"the hatch is open");w.HatchOpen=false;shut.Step(hull);Check(shut.At==0,"a hatch shut again brings its step back");w.HatchOpen=true;
            for(int t=0;t<500 && w.Readings.Blocked!=0;t++){RepairHand.Clear(ref cmd,w);Run();}
            cmd.Panel=0;cmd.Keys=0;Run(10000);
            l.On("Take a patch");shut.Step(hull);Check(shut.At==2,"both lessons want a patch");w.HatchOpen=false;shut.Step(hull);Check(shut.At==0,"also before the patch is taken");w.HatchOpen=true;shut.Step(hull);Check(shut.Now.Goal=="Take a patch","and then the patch");
            Check(w.Risk.End==Loss.None && !w.Risk.Water.Slow && w.Risk.Water.Holes==Bilge.Port,"three minutes later she floats, "+w.Risk.Water.Total);
            Check(w.Safety(1,SafetyAction.TakePatch,w.Crew[0].Revision,hull),"take a patch");Run();
            l.On("Hang it over the leak");w.Crew[0].Board(Danger.Seam(Bilge.Port));cmd.Keys=Buttons.Work;cmd.Panel=Plate.First;Run(2);
            l.On("Tighten all four bolts, twice");for(int t=0;t<2000 && w.Risk.Water.Holes!=0;t++){RepairHand.Seal(ref cmd,w,0);Run();}
            Run();l.Done();
        }

        static void TutorialCrab()=>OnNorthbound(()=>
        {
            var t=new CrabTrip(1);var ship=t.Ship;var lesson=Tutorial.Pots(t.W);
            t.Hull=Ship(lesson.Start.Value);
            var l=new Lesson(lesson,()=>t.Hull,()=>$"rail {ship.Rail} {ship.Pose.Phase} table {ship.Table}");t.Each=l.Step;
            // The player begins on open deck, a few steps from the first marker, with nothing solid between their eyes and it.
            V feet=lesson.Stand.Value,eye=feet+V.UnitY*Deck.Eye(1),mark=lesson.Now.Pin().Value;
            Check(!NorthboundHull.Stops(feet) && ship.Context(0,feet,false,false,out _)==CrabJob.None && V.Distance(feet,NorthboundHull.Guide)<5,"where the player begins");
            for(int i=0;i<=50;i++)foreach(var block in NorthboundHull.Blocks)
                Check(!block.Contains(V.Lerp(eye,mark,i/50f),0,0),block.Name+" hides the first marker");
            t.Stand(1,NorthboundHull.Guide);t.Run();
            l.On("Put a pot out");t.Must(1,CrabJob.Launch);t.Run();
            l.On("Tip it over the side");t.Work(1,1,"set");t.Run(3000); // A minute, so the pot is full and stays full.
            l.On("Lift the full pot");Check(ship.BuoyCrab==20,"it is full already, "+ship.BuoyCrab);
            t.Must(1,CrabJob.Recover);t.Work(1,1,"lift");t.Run();
            l.On("Throw back the small ones");t.Clean(1);
            l.On("Pack the crab");t.Must(1,CrabJob.Sort);t.Run();
            l.On("Lower the basket");t.Stand(1,NorthboundHull.Intake);t.Must(1,CrabJob.Lower);t.Run(60);
            l.On("Climb down to it");t.Stand(1,NorthboundHull.Receiver);t.Run();
            l.On("Carry it to a well");t.Must(1,CrabJob.Take);t.Stand(1,NorthboundHull.Well(2));t.Must(1,CrabJob.Seat);t.Run();
            l.On("Latch it");V pin=lesson.Now.Pin().Value;Check(pin.X==NorthboundHull.Well(2).X && pin.Z==NorthboundHull.Well(2).Z,"the marker is at the basket's well, "+pin);
            t.Must(1,CrabJob.Latch);ship.Stow(null);t.Run();l.Done();
        });
    }
}
