using System;
using System.Collections.Generic;
using static System.MathF;
using V=System.Numerics.Vector3;
using Q=System.Numerics.Quaternion;

namespace Minnow.Longline
{
    // Engine-free checks of the Tin Minnow kit. Tools/Longline and Unity Edit Mode both run them.
    // They use the real crew, stock and line rules. Only the hull is a stand-in for the Unity Rigidbody.
    public static class DeckKitScenarios
    {
        public static readonly Action[] All={ItemNumbers,WholeTrip,BetterWinch,NeedleTrip,HalibutGoBack,SoundingTrip,NoGround,Trouble,LeavingAndPower,GiveUpLine,Overboard,IceNeedsRoom,PartBoxes,GuestByPackets,Lesson,HiredHand};
        public static Action<string> Log=_=>{}; // Optional sink for measured numbers.
        static void Check(bool ok,string what){if(!ok)throw new Exception("Deck kit: "+what);}

        public sealed class FlatSea:ISea{public float Height(V p)=>0;}
        // Same buoyancy, drag, thrust and turning terms as Vessel.Drive, in calm water.
        // Constants are the HullSettings defaults and Vessel's inertia per kilogram.
        public sealed class Hull
        {
            const float Dry=6400,Draft=.68f,Damping=4.6f,Thrust=13900,Rudder=950; // kg, m, 1/s, N, N per m/s
            static readonly V Centre=new V(0,-.85f,0),Inertia=new V(10.7f,11.9f,2.5f)*Dry;
            public V P,Velocity,Spin; // P is the centre of mass. Spin in world rad/s.
            public Q Turn=Q.Identity;
            V force,torque;           // Totals for this step, in newtons and newton metres.
            public Frame Pose=>new Frame(P-V.Transform(Centre,Turn),Turn,Velocity,Spin,P);
            public Hull(V origin,float heading)
            {
                Turn=Q.CreateFromAxisAngle(V.UnitY,heading*PI/180);
                P=origin+V.UnitY*.8f+V.Transform(Centre,Turn);
            }
            public void Push(V f,V at){force+=f;torque+=V.Cross(at-P,f);}
            // Heel to port is positive, in degrees.
            public float Heel=>Asin(Math.Clamp(Pose.Direction(V.UnitX).Y,-1,1))*180/PI;
            public void Step(float throttle,float rudder)
            {
                const float dt=Motor.Dt;var f=Pose;
                for(int i=0;i<Hydro.Points;i++)
                {
                    V p=f.World(Hydro.Sample(i));
                    Push(V.UnitY*Hydro.Lift(-p.Y,f.At(p).Y,Dry,Draft,Damping),p);
                }
                V fore=f.Direction(V.UnitZ);fore.Y=0;fore=V.Normalize(fore);V right=V.Cross(V.UnitY,fore);
                float surge=V.Dot(Velocity,fore),sway=V.Dot(Velocity,right);
                force+=fore*(throttle*Thrust+Hydro.Drag(surge)*Dry)-right*(sway*(1.3f+.4f*Abs(sway))*Dry)-V.UnitY*(9.81f*Dry);
                Push(-right*(rudder*Hydro.RudderFlow(surge,throttle)*Rudder),P-fore*4.75f);
                torque.Y-=Spin.Y*Dry*6;
                Velocity+=force/Dry*dt;
                var q=Q.Conjugate(Turn);
                Spin+=V.Transform(V.Transform(torque,q)/Inertia,Turn)*dt;Spin*=1-.6f*dt;
                P+=Velocity*dt;
                float rate=Spin.Length();
                if(rate>1e-6f)Turn=Q.Normalize(Q.CreateFromAxisAngle(Spin/rate,rate*dt)*Turn);
                force=torque=default;
            }
        }

        static Refit fitted;    // What the company bought for the next Boat.
        static float hauled;    // Seconds spent hauling, added up over the trips of WholeTrip.
        // One boat with a helmsman (crew 1) and a deckhand (crew 2).
        public sealed class Boat
        {
            public readonly Watch W=new Watch();
            public readonly Hull H;
            public DeckKit Kit;
            public readonly FlatSea Sea=new FlatSea();
            public readonly Command[] Keys=new Command[6];
            public float Heel,Peak; // Largest heel in degrees and line load in newtons so far.
            Frame old;
            public Boat(V origin,float heading,int seed=83)
            {
                H=new Hull(origin,heading);
                W.Join(1);W.Join(2);
                Check(W.FitLine(true),"kit fits");
                W.EnableGrounds(seed);
                W.Refit=fitted;Kit=new DeckKit(W,1,seed);
                for(int i=0;i<100;i++)H.Step(0,0);
                old=H.Pose;Step();
            }
            public void Step(int count=1)
            {
                while(count-->0)
                {
                    var f=H.Pose;W.Tick(Keys,old,f,Sea);old=f;
                    Kit.Step(f,Sea);
                    H.Push(Kit.Gear.Reaction,f.World(LineRig.Guide));
                    Kit.Loads((p,kg)=>H.Push(-V.UnitY*(9.81f*kg),f.World(p)),false);
                    H.Step(W.Throttle,W.Rudder);
                    Heel=Max(Heel,Abs(H.Heel));Peak=Max(Peak,Kit.Gear.Load);
                }
            }
            public bool Try(ulong id,Act a,int slot=0)
            {
                var s=Kit.Gear;var c=s.Crew[W.Find(id)+1];
                return Kit.Request(id,s.Epoch,s.Revision,c.Lease,c.Seq+1,a,slot);
            }
            public void Do(ulong id,Act a,int slot=0)
            {
                var s=Kit.Gear;
                Check(Try(id,a,slot),$"{a} by {id} in {s.Stage}/{s.Phase}/{s.Recovery}, drive {s.Drive}, call {s.Call}, load {s.Load:F0}");
            }
            public void Stand(ulong id,V at,float yaw=-90)
            {
                ref var s=ref W.Crew[W.Find(id)];int rev=s.Ack;
                s.Board(at);s.Yaw=yaw;Keys[W.Find(id)].Yaw=yaw;s.Ack=rev;
            }
            public static readonly V Rail=new V(-1.2f,0,-2.5f),TubB=new V(-1.25f,0,-3.8f),Chest=new V(-.8f,0,-.35f);
            public void Helm(ulong id)
            {
                Stand(id,Deck.Pilot,0);W.Act(W.Find(id),ActionKey.Use,H.Pose);Check(W.Pilot==id,"helm");
            }
            // Set throttle and rudder directly, as the helm would reach them.
            public void Drive(float speed,float heading)
            {
                var f=H.Pose;float now=V.Dot(H.Velocity,f.Direction(V.UnitZ));
                W.Throttle=Math.Clamp((speed-now)*.25f+speed*.05f,-.3f,.35f);
                float off=Danger.Delta(heading,f.Heading);
                W.Rudder=Math.Clamp(off*.04f,-1,1);
            }
            public void Bait(ulong id)
            {
                Stand(id,new V(-1.25f,0,-3.4f));Step();
                for(int i=0;i<DeckKit.HookCount;i++)
                {
                    if(i==DeckKit.HookCount/2){Stand(id,TubB);Step();}
                    foreach(var a in new[]{Act.Take,Act.Lift,Act.Pierce,Act.Seat,Act.Park}){Do(id,a,i);Step(9);}
                }
                Check(Kit.Gear.Baited==DeckKit.HookCount && Kit.Gear.Loose==0,"every hook baited once");
            }
            public void SetLine(ulong id,float heading)
            {
                var s=Kit.Gear;
                Stand(id,Rail);Step();
                Do(id,Act.ArmA);Step(40);Do(id,Act.ReleaseA);
                for(int i=0;i<200 && s.Phase!=EndPhase.FloatA;i++)Step();
                Do(id,Act.Weight);
                for(int i=0;i<200 && s.Phase!=EndPhase.Paying;i++)Step();
                Do(id,Act.Run);
                for(int i=0;i<9000 && s.Released<DeckKit.HookCount;i++)
                {
                    Drive(1.5f,heading);Step();
                    if(s.Crossed>0)
                    {
                        while(H.Velocity.Length()>.3f){Drive(0,heading);Step();}
                        Do(id,Act.LiftLead);Step(20);Do(id,Act.Clear);
                    }
                    if(s.Driver==0 && s.Released<DeckKit.HookCount)Do(id,Act.Run);
                }
                Check(s.Released==DeckKit.HookCount,"line paid out");
                for(int i=0;i<1500 && H.Velocity.Length()>.5f;i++){Drive(0,heading);Step();}
                Do(id,Act.Weight);Step(40);
                Do(id,Act.ArmB);Step(40);Do(id,Act.ReleaseB);
                for(int i=0;i<200 && s.Stage!=Stage.Soak;i++)Step();
                Check(s.Stage==Stage.Soak && s.Phase==EndPhase.Complete,"line soaking");
                W.Throttle=W.Rudder=0;
            }
            // Steer the roller to a float, going round again when the first pass misses.
            public void Reach(Func<V> target)
            {
                bool away=false; // Opening the range because the float is inside the turning circle.
                for(int i=0;i<20000;i++)
                {
                    var f=H.Pose;var g=f.World(LineRig.Guide);
                    V d=target()-g;d.Y=0;
                    if(d.Length()<3.2f && H.Velocity.Length()<1.1f){W.Throttle=W.Rudder=0;return;}
                    float off=Abs(Danger.Delta(Soundings.Bearing(d),f.Heading));
                    if(d.Length()<14 && off>50)away=true;
                    if(d.Length()>28)away=false;
                    if(away){Drive(3,f.Heading);Step();continue;}
                    Drive(d.Length()>20?3:d.Length()>8?1.4f:.6f,Soundings.Bearing(d));Step();
                }
                Check(false,"boat could not reach the float");
            }
            public int Aboard(){int n=0;foreach(var h in Kit.Gear.Hooks)if(h.Cargo!=Cargo.None && h.Cargo!=Cargo.Lost)n++;return n;}
        }

        static void ItemNumbers()
        {
            // Every hook is within reach of open deck beside its tub, and Needle Sound keeps its own numbers.
            foreach(var fit in new[]{Fitting.Needle,Fitting.TinMinnow})
                foreach(int n in fit.Counts)
                    for(int i=1;i<n;i++)Check(V.Distance(fit.Slot(i,n),fit.Slot(i-1,n))>.05f,"hooks apart "+fit.Name);
            for(int i=0;i<8;i++)
            {
                var hook=Fitting.TinMinnow.Slot(i,8);var tub=(i<4?LineRig.TubA:LineRig.TubB);
                Check(tub.Contains(hook-V.UnitY*.1f,.01f,.1f),"hook over its tub");
                Check(Set.InReach(i<4?new V(-1.25f,0,-3.4f):Boat.TubB,hook),"hook in reach");
            }
            Check(!Fitting.Needle.Charted && Fitting.TinMinnow.Pull>4400,"snag test can fail on both boats");
            bool refused=false;
            try{new Set(1,1,12,fit:Fitting.TinMinnow);}catch(ArgumentOutOfRangeException){refused=true;}
            Check(refused,"more hooks than the boat carries");
        }

        // One full trip on each ground: bait, set, soak, haul, ice and box, with stock counted throughout.
        static void WholeTrip()
        {
            int total=0; // Fish iced over every ground.
            for(int g=0;g<BottomGround.All.Length;g++)
            {
                var ground=BottomGround.All[g];
                var b=new Boat(ground.Point-Soundings.Unit(40)*24,40,83+g);
                var s=b.Kit.Gear;var day=b.W.Grounds;
                b.Helm(1);b.Bait(2);b.SetLine(2,40);
                b.Step(3500);
                Check(s.Settled,"line on the bottom in "+Soundings.Depth(ground.Point));
                int start=day.Tick;
                b.Reach(()=>s.B);
                b.Stand(2,Boat.Rail,YawTo(b,s.B,Boat.Rail));b.Step();
                b.Do(2,Act.PickB);b.Step(30);
                for(int i=0;i<40 && s.Recovery==RecoveryPhase.Hooked;i++){b.Do(2,Act.Draw);b.Step(30);}
                b.Do(2,Act.Belay);b.Do(2,Act.Thread);
                bool drove=false;                    // Seen at the hauler.
                for(int i=0;i<9000 && s.Recovery==RecoveryPhase.Threaded;i++)
                {
                    if(s.Driver==0 && !b.Try(2,Act.Run)){b.Step(10);continue;}
                    b.Step();
                    if(s.Driver==2){drove=true;Check(s.Working(2) && !s.Working(1),"only whoever runs the hauler has their hands full");}
                }
                Check(drove,"nobody ran the hauler");
                b.Do(2,Act.StowWeight);
                Bring(b);
                Check(s.Stage==Stage.Tail && s.Returned+s.Lost==DeckKit.HookCount,"every hook back or lost");
                b.Stand(2,Boat.Rail);b.Step();b.Do(2,Act.Stow);
                Check(KitGuide.Finished(Stage.Tail,s.Stage),"a coiled line counts as a set");
                int fish=b.Kit.Cod+b.Kit.Halibut;total+=fish;hauled+=(day.Tick-start)*.02f;
                Check(day.Captured==fish && s.Count(Cargo.Iced)==fish && s.Spent+s.Baited==DeckKit.HookCount,"stock, ice and bait agree");
                int free=0,stock=0;foreach(var school in day.Groups){free+=school.Available;stock+=school.Stock;}
                Check(free==stock,"no fish left claimed");
                Log($"{ground.Name}: {Soundings.Depth(ground.Point):F0} m, {b.Kit.Cod} cod, {b.Kit.Halibut} halibut, "+
                    $"haul {(day.Tick-start)*.02f:F0} s, most heel {b.Heel:F1} deg, most load {b.Peak:F0} N");
                Check(b.Heel<12,"heel stays small");
                b.Kit.Stow(null,true);
                Check(b.Kit.Iced.Count==0 && b.Kit.Boxes==(b.Kit.Cod+3)/4+(b.Kit.Halibut+3)/4,"boxed");
                b.Do(2,Act.Restow);b.Step();
                Check(b.Kit.Gear.Stage==Stage.Rack && b.Kit.Gear.Epoch==2 && b.Kit.Cod+b.Kit.Halibut==fish,"second line keeps the count");
                b.Do(2,Act.Take);
            }
            Check(total>0,"the grounds hold fish");
        }
        // With the best winch the same lines are up sooner, and nothing else goes wrong.
        static void BetterWinch()
        {
            hauled=0;WholeTrip();float plain=hauled; // Seconds with the winch she comes with.
            try{fitted=new Refit(2,0,0,0);hauled=0;WholeTrip();}
            finally{fitted=default;}
            Log($"all lines: {plain:F0} s, twin-pump winch {hauled:F0} s");
            Check(hauled<plain,"the better winch is quicker");
        }
        // The same trip on every ground of Needle Sound.
        static void NeedleTrip()
        {
            try{Region.Use(RegionId.NeedleSound);WholeTrip();}
            finally{Region.Use(RegionId.GullInlet);}
        }
        // Halibut are protected at Needle Sound. The crew lets one go at the rail in one press, and it lives.
        static void HalibutGoBack()
        {
            Check(new Boat(BottomGround.All[0].Point,0).Kit.Gear.Protected==Species.None,"nothing is protected in Gull Inlet");
            try
            {
                Region.Use(RegionId.NeedleSound);
                for(int seed=1;;seed++)
                {
                    Check(seed<60,"no halibut took a hook in sixty lines");
                    var b=new Boat(BottomGround.All[3].Point,0,seed);var s=b.Kit.Gear; // Island trench, which has cod and a few halibut.
                    b.Bait(2);b.SetLine(2,0);b.Step(3500);
                    int i=Array.FindLastIndex(s.Hooks,x=>x.Reserved && !x.Snag && x.Kind==Species.Halibut);
                    if(i<0)continue;
                    // Straight to the moment it hangs at the rail. NeedleTrip hauls whole lines.
                    s.Recovery=RecoveryPhase.Idle;s.Next=i;s.Drive=Drive.Brake;s.Driver=0;s.Stage=Stage.Rail;
                    var h=s.Current;h.P=s.Hull.World(LineRig.Guide);h.Air=s.Tick;
                    var school=b.W.Grounds.Groups[h.Sample.Group];
                    int stock=school.Stock,free=school.Available;
                    b.Stand(2,Boat.Rail);b.Step();
                    int crew=b.W.Find(2);var duty=b.W.Duties[crew]=new Duty(new Training()); // As a company gives each of the crew.
                    var guest=new KitPacket();Check(guest.Read(KitPacket.Write(b.Kit,1)),"packet");
                    foreach(var seen in new[]{s,guest.Line}) // The host's screen, and a guest's.
                    {
                        Check(KitGuide.Next(seen,2,KitSpot.Hauler,0,false,false)==Act.Support && KitGuide.Hint(seen,2,KitSpot.Hauler,0,false,false,true,false)=="E  Let halibut go","the prompt");
                        foreach(bool known in new[]{true,false})
                            Check(KitGuide.Step(seen,false,true,false,false,known,out bool alarm)=="Halibut are protected here, let it go" && !alarm,"the reason, also for an old hand");
                    }
                    b.Do(2,Act.Support);
                    Check(!h.Reserved && h.Cargo==Cargo.None && s.Stage==Stage.Rail && school.Stock==stock && school.Available==free+1 && b.W.Grounds.Captured==0,"alive in its school again, never aboard");
                    Check(duty.Contributions==1 && b.Kit.Halibut==0,"counts as good work, not as a catch");
                    Check(KitGuide.Hint(s,2,KitSpot.Hauler,0,false,false,true,false)=="E  Take hook aboard","then the hook");
                    b.Do(2,Act.Unhook);
                    Check(h.Place==Place.Returned && Claimed(b.W)==Array.FindAll(s.Hooks,x=>x.Reserved).Length,"the hook is back");
                    break;
                }
                Check(KitGuide.Step(new Boat(BottomGround.All[0].Point,0).Kit.Gear,true,true,false,false,false,out _)=="Steer to a cod ground","sent after halibut");
            }
            finally{Region.Use(RegionId.GullInlet);}
        }
        // The same in The Sounding, whose halibut lie deeper than anywhere else.
        static void SoundingTrip()
        {
            try{Region.Use(RegionId.TheSounding);WholeTrip();}
            finally{Region.Use(RegionId.GullInlet);}
        }
        // Bell Bank has no cod or halibut, so nobody is told to look for them or to bait the hooks.
        static void NoGround()
        {
            var s=new Boat(BottomGround.All[0].Point,0).Kit.Gear; // A line still on its rack.
            Check(KitGuide.Step(s,true,true,false,false,false,out _)!=null && KitGuide.Step(s,false,true,false,false,false,out _)!=null,"a lesson where there is a ground");
            try
            {
                Region.Use(RegionId.BellBank);
                Check(KitGuide.Step(s,true,true,false,false,false,out _)==null && KitGuide.Step(s,false,true,false,false,false,out _)==null,"no lesson without a ground");
            }
            finally{Region.Use(RegionId.GullInlet);}
        }
        static float YawTo(Boat b,V target,V from)
        {
            V d=b.H.Pose.Local(target)-from;return Atan2(d.X,d.Z)*180/PI;
        }
        // Haul every remaining hook, clear snags, and carry each fish to the ice.
        static void Bring(Boat b)
        {
            var s=b.Kit.Gear;b.W.IceOpen=true;
            for(int guard=0;guard<40000 && s.Stage!=Stage.Tail;guard++)
            {
                if(s.Stage==Stage.Haul)
                {
                    if(s.Snagged)
                    {
                        if(s.Eased<1.2f){if(s.Drive!=Drive.Ease)b.Try(2,Act.Ease);}
                        else
                        {
                            if(s.Drive!=Drive.Brake)b.Do(2,Act.Brake);
                            // Turn the boat to point along the line, as the helm would.
                            if(!b.Try(2,Act.Test)){Face(b);b.Step(5);}
                            else {b.W.Throttle=b.W.Rudder=0;}
                        }
                    }
                    else if(s.Driver==0)b.Try(2,Act.Run);
                    b.Step();continue;
                }
                if(s.Current.Reserved){b.Do(2,Act.Support);if(s.Current.Reserved && s.Stage==Stage.Rail)b.Do(2,Act.Support);} // A protected halibut is gone after the first.
                var h=s.Current;b.Do(2,Act.Unhook);
                if(h.Cargo!=Cargo.Tray)continue;
                b.Do(2,Act.LiftTray);b.Stand(2,Boat.Chest);b.Step(20);
                b.Do(2,Act.Lay);b.Step(10);b.Do(2,Act.Ice);b.Kit.Stow(null,false);
                b.Stand(2,Boat.Rail);b.Step();
            }
        }
        static void Face(Boat b)
        {
            var s=b.Kit.Gear;int other=s.Next+s.Direction;
            V along=other>=0 && other<s.Released?s.Hooks[other].P-s.Current.P:V.UnitZ;along.Y=0;
            float to=Soundings.Bearing(along);
            if(Abs(Danger.Delta(to,b.H.Pose.Heading))>90)to+=180;
            b.Drive(.8f,to);
        }

        // Puts the kit straight into a haul with one real fish on the current hook.
        static Boat Hauling(out Hook hook)
        {
            for(int seed=1;seed<40;seed++)
            {
                var ground=BottomGround.All[2];
                var b=new Boat(ground.Point,0,seed);var s=b.Kit.Gear;
                b.Bait(2);b.SetLine(2,0);b.Step(2500);
                int i=Array.FindLastIndex(s.Hooks,h=>h.Reserved && !h.Snag);
                if(i<0)continue;
                b.Reach(()=>s.B);
                b.Stand(2,Boat.Rail,YawTo(b,s.B,Boat.Rail));b.Step();
                if(!b.Try(2,Act.PickB))continue;
                s.Recovery=RecoveryPhase.Idle;s.Stage=Stage.Haul;s.Next=i;s.Left=30;
                hook=s.Hooks[i];b.Step(5);return b;
            }
            throw new Exception("Deck kit: no fish in forty seeds");
        }
        static int Claimed(Watch w){int n=0;foreach(var g in w.Grounds.Groups)n+=g.Stock-g.Available;return n;}

        static void LeavingAndPower()
        {
            var b=Hauling(out var hook);var s=b.Kit.Gear;
            int claims=Claimed(b.W); // Fish on hooks, which must survive each fault.
            b.Do(2,Act.Run);b.Step(20);Check(s.Driver==2 && s.Feed>0,"guest runs the hauler");
            b.Kit.SwitchedOff=true;b.Step();
            Check(s.Drive==Drive.Brake && s.Driver==0 && Claimed(b.W)==claims,"power loss brakes and keeps fish");
            Check(!b.Try(2,Act.Run),"no power, no hauling");
            b.Kit.SwitchedOff=false;b.Do(2,Act.Run);b.Step(5);
            b.Stand(2,Boat.Chest);b.Step();
            Check(s.Drive==Drive.Brake && Claimed(b.W)==claims,"walking away brakes");
            b.Stand(2,Boat.Rail);b.Step();b.Do(2,Act.Run);b.Step(5);
            b.W.Leave(2);b.Step();
            Check(s.Drive==Drive.Brake && !s.Crew[2].Online && Claimed(b.W)==claims,"leaving brakes");
            Check(!b.Kit.Request(2,s.Epoch,s.Revision,1,99,Act.Run),"a guest who left cannot act");
            b.W.Join(9);b.Stand(9,Boat.Rail);b.Step();
            Check(b.W.Find(9)==1 && s.Crew[2].Online,"rejoin takes the free seat");
            Check(!b.Kit.Request(9,s.Epoch,s.Revision,1,99,Act.Run),"old lease refused");
            b.Do(9,Act.Run);
            for(int i=0;i<3000 && s.Stage==Stage.Haul;i++){b.Step();if(s.Driver==0 && s.Stage==Stage.Haul)b.Try(9,Act.Run);}
            Check(s.Stage==Stage.Rail && s.Current==hook && hook.Reserved,"same fish reaches the rail");
            b.Do(9,Act.Support);if(s.Stage==Stage.Rail)b.Do(9,Act.Support);
            b.Do(9,Act.Unhook);b.Do(9,Act.LiftTray);b.Step();
            Check(b.W.Grounds.Captured==1,"landed once");
            b.W.Leave(9);b.Step();
            Check(hook.Cargo==Cargo.Dropped && Deck.Supported(hook.Drop),"carried fish stays on deck");
            b.W.Join(12);b.Stand(12,hook.Drop);b.Step();b.Do(12,Act.LiftTray);
            Check(hook.HeldBy==2 && b.W.Grounds.Captured==1,"picked up again, still one fish");
            b.Do(12,Act.Drop);b.Stand(12,Boat.Rail);b.Step();b.Do(12,Act.Inspect);
            Check(!b.Try(12,Act.Abandon),"a landed fish blocks abandoning the line");
            b.Stand(12,hook.Drop);b.Step();b.Do(12,Act.LiftTray);
            // Taking the helm puts the fish down instead of losing it.
            b.Helm(12);b.Step();
            Check(hook.Cargo==Cargo.Dropped,"helm frees the hands");
        }
        static void GiveUpLine()
        {
            var b=Hauling(out var hook);var s=b.Kit.Gear;
            s.Crossed=1;s.Lifted=true;
            b.Do(2,Act.Inspect);b.Do(2,Act.Abandon);
            Check(!KitGuide.Finished(Stage.Haul,s.Stage) && s.Crossed==0 && !s.Lifted,"a line given up is no finished set, and no longer crossed");
            Check(s.Stage==Stage.Closed && Claimed(b.W)==0 && b.W.Grounds.Captured==0,"wet fish go free, none landed");
            b.Do(2,Act.Restow);b.Step();
            Check(b.Kit.Gear.Stage==Stage.Rack && b.Kit.Gear.Epoch==2,"a fresh line can be racked");
            // Cutting the main line leaves the marker at the other end, and the soaking time no longer matters.
            b=Hauling(out _);s=b.Kit.Gear;s.Snagged=true;
            b.Do(2,Act.Inspect);b.Do(2,Act.CutMain);
            Check(s.Stage==Stage.Soak && s.FromB,"line left on the first marker");
            Check(Tip(s,false)=="Hook the first marker at the left rail" && Tip(s,true).StartsWith("First marker"),"the marker that is left is named");
        }
        // The lesson for a deckhand, or for the helm when steers is set.
        static string Tip(Set s,bool steers,bool full=false,bool heavy=false,bool known=false)=>KitGuide.Step(s,steers,true,full,heavy,known,out _);
        // Things that go wrong, set by hand on a line that never leaves the boat.
        static void Trouble()
        {
            var s=new Boat(BottomGround.All[2].Point,0).Kit.Gear;
            s.Stage=Stage.Setting;s.Phase=EndPhase.Paying;
            Check(Tip(s,true)=="Hold 3 kn","speed for a fast line");
            s.Drive=Drive.Slow;Check(Tip(s,true)=="Hold 1.8 kn","speed for a slow line");
            s.Hooks[1].Claim=1;Check(Tip(s,true)=="Stop the boat" && Tip(s,false)=="Finish the hook being baited","a hook still in hand stops the line");
            s.Crossed=1;Check(Tip(s,false,known:true)=="Line crossed: lift and clear it","crossed line");
            s.Load=Set.LiftLimit+1;Check(Tip(s,true,known:true)=="Line crossed: back up for slack","a tight line can't be lifted");
            // One look at the line with this pull, so many ticks later.
            var pull=new PullWarning();bool See(float load,int later){s.Load=load;s.Tick+=later;return pull.See(s);}
            s.Crossed=0;Check(!See(PullWarning.Heavy+1,1),"no pull warning while setting");
            s.Stage=Stage.Haul;Check(!See(PullWarning.Heavy-1,1) && See(PullWarning.Heavy+1,1),"starts at the limit");
            for(int i=0;i<6;i++)Check(See(900,5) && See(2000,60) && See(PullWarning.Heavy+1,1),"stays while the pull swings");
            Check(See(900,PullWarning.Hold-1) && !See(900,1) && !See(PullWarning.Eased+1,1),"goes when the pull stays low");
            Check(See(PullWarning.Heavy+1,1) && See(PullWarning.Eased,PullWarning.Hold) && !See(900,PullWarning.Hold),"a pull right at the lower limit has not eased");
            See(PullWarning.Heavy+1,1);s.Snagged=true;Check(!See(PullWarning.Heavy+1,1),"a snag has its own warning");
            s.Drive=Drive.Brake; // As a snag sets it in the game.
            string Held(float eased){s.Eased=eased;return KitGuide.Hint(s,2,KitSpot.Hauler,0,false,false,true,false);} // The prompt at the hauler with so many metres let out.
            Check(Held(0)=="Snagged     R  Let line out" && Held(1.2f).StartsWith("E  Test snag     Shift + X  Unlock cutting"),"a snag that will not come free can be cut");
            s.Eased=0;s.Snagged=false;
            Check(!See(PullWarning.Eased+1,1),"and leaves none behind");
            Check(Tip(s,false,heavy:true,known:true).StartsWith("Heavy") && Tip(s,true,heavy:true,known:true).StartsWith("Heavy"),"a heavy pull warns a skilled crew too");
        }
        static void Overboard()
        {
            var b=Hauling(out _);var s=b.Kit.Gear;int claims=Claimed(b.W);
            b.Do(2,Act.Run);b.Step(5);
            b.W.Act(0,ActionKey.Overboard,b.H.Pose);
            for(int i=0;i<200 && b.W.Crew[0].Mode!=Mode.Swim;i++)b.Step();
            b.Step();
            Check(b.Kit.Overboard && s.Drive==Drive.Brake && !b.Try(2,Act.Run),"rescue brakes the hauler");
            // The swimmer uses the normal stern ladder with the kit fitted.
            ref var swimmer=ref b.W.Crew[0];
            swimmer.Pos=b.H.Pose.World(Deck.Ladder-V.UnitY*1.1f-V.UnitZ*.3f);
            b.W.Act(0,ActionKey.Use,b.H.Pose);
            Check(swimmer.Mode==Mode.Climbing,"ladder in reach");
            b.Step(Motor.ClimbTicks+5);
            Check(b.W.Crew[0].Mode==Mode.Deck && !b.Kit.Overboard && Claimed(b.W)==claims,"back aboard, no fish lost");
            b.Do(2,Act.Run);
        }
        // Places a landed fish on the ice chest without repeating a whole haul.
        static void Table(Boat b,Species kind,int index,int group)
        {
            var h=b.Kit.Gear.Hooks[0];
            h.Sample=new Sample{Group=group,Index=index,Tick=b.W.Grounds.Tick,Kind=kind,Size=FishMark.Usual,Operation=1000+index+group*40};
            h.Cargo=Cargo.Table;h.Air=b.W.Grounds.Tick;h.Frozen=0;
        }
        static void IceNeedsRoom()
        {
            var b=new Boat(BottomGround.All[2].Point,0);b.Stand(2,Boat.Chest);b.Step();
            Table(b,Species.Cod,0,17);
            Check(!b.Try(2,Act.Ice),"closed chest");
            b.W.IceOpen=true;b.W.Fishing.Hold.Slots=6;
            Check(!b.Try(2,Act.Ice) && b.Kit.Gear.Hooks[0].Cargo==Cargo.Table,"full deck keeps the fish on the table");
            b.W.Fishing.Hold.Slots=5;b.Do(2,Act.Ice);
            Check(b.W.Fishing.Hold.Full && !b.Try(2,Act.Ice),"last pad promised, fish iced once");
            Table(b,Species.Halibut,1,20);
            Check(!b.Try(2,Act.Ice),"second species needs its own box");
            // The crew must be able to clear that fish, or it blocks the chest and the next line.
            var s=b.Kit.Gear;var halibut=s.Hooks[0];var seen=new KitPacket();
            Check(seen.Read(KitPacket.Write(b.Kit,1)) && seen.Full,"guests are told there is no room");
            Check(seen.Line.Hooks[0].Mark(0).Bits==halibut.Mark(s.Tick).Bits && seen.Line.Hooks[0].Told!=Hook.Unknown,"guests see the fish at its size");
            Check(KitGuide.Next(seen.Line,2,KitSpot.Chest,0,true,seen.Full)==Act.Drop &&
                KitGuide.Hint(seen.Line,2,KitSpot.Chest,0,true,seen.Full,true,false).StartsWith("No room"),"prompt says no room");
            seen.Line.Stage=Stage.Done;Check(Tip(seen.Line,false,seen.Full)=="Clear the fish on the chest","tip says to clear the chest");
            Check(KitGuide.OnDeck(s) && !b.Try(2,Act.Abandon),"fish on the chest blocks giving up the line");
            int landed=b.Kit.Cod+b.Kit.Halibut;
            b.Do(2,Act.Drop);
            Check(halibut.Cargo==Cargo.Lost && !KitGuide.OnDeck(s) && b.Kit.Cod+b.Kit.Halibut==landed && b.Kit.Iced.Count==1,"thrown back, never counted");
            Table(b,Species.Cod,2,17);b.Do(2,Act.Ice);
            Check(b.Kit.Iced.Count==2,"cod still fits its own box");
            Table(b,Species.Cod,3,17);b.Do(2,Act.Drop);
            Check(s.Hooks[0].Cargo==Cargo.Table,"a fish with room is never thrown back");
            Check(!b.Try(2,Act.Pass,1),"no handing fish to the hauler driver");
        }
        static void PartBoxes()
        {
            var b=new Boat(BottomGround.All[2].Point,0);b.Stand(2,Boat.Chest);b.W.IceOpen=true;b.Step();
            var hold=new CommercialHold(1,6);int tries=0;
            bool Commit(CargoItem[] box)=>tries++>0 && hold.Transfer(1,hold.Revision,b.W.Grounds.Tick,0,box);
            for(int i=0;i<5;i++){Table(b,Species.Cod,i,17);b.Do(2,Act.Ice);}
            Table(b,Species.Halibut,2,20);b.Do(2,Act.Ice);
            b.Kit.Stow(Commit,false);Check(b.Kit.Boxes==0 && b.Kit.Iced.Count==6,"a refused box is kept");
            b.Kit.Stow(Commit,false);Check(b.Kit.Boxes==1 && hold.Count==4,"one full box");
            b.Kit.Stow(Commit,true);b.Kit.Stow(Commit,true);
            Check(b.Kit.Boxes==3 && hold.Count==6 && b.Kit.Iced.Count==0 && hold.Used==3,"part boxes close once");
            // Five pads hold rod boxes. Cod iced by several people between two ticks fill the last box and no more, so all of it can be sold.
            var last=new Boat(BottomGround.All[2].Point,0);last.Stand(2,Boat.Chest);last.W.IceOpen=true;last.Step();last.W.Fishing.Hold.Slots=5;
            var books=new CommercialHold(1,6);
            for(int i=0;i<4;i++){Table(last,Species.Cod,i,17);last.Do(2,Act.Ice);}
            Table(last,Species.Cod,4,17);Check(!last.Try(2,Act.Ice),"a fifth cod has no box");
            last.Kit.Stow(box=>books.Transfer(1,books.Revision,last.W.Grounds.Tick,5,box),true);
            Check(last.Kit.Iced.Count==0 && books.Count==4,"the last box can be sold");
            int cents=0;foreach(var x in hold.Batches(b.W.Grounds.Tick))cents+=x.Cents;
            Check(cents==5*Prices.Of(MarketFish.Cod,Prices.Now)+Prices.Of(MarketFish.Halibut,Prices.Now),"cod and halibut keep their own prices: "+cents);
        }

        // A guest who knows only what the packets say, and acts only on the prompts the game shows.
        sealed class Guest
        {
            readonly Boat b;
            KitPacket view=new KitPacket(); // Everything this guest has been told.
            public ulong Id;           // Network id. Changes when the guest rejoins.
            public int Seat,Orders;    // Seat 1-6, and orders the host accepted.
            public readonly HashSet<string> Tips=new HashSet<string>(); // Every tip this guest was shown, without its numbers.
            public static int Largest; // Biggest packet seen, in bytes.
            LineCrew hands=new LineCrew(); // Walks the deck and picks the next action.
            PullWarning pull;          // Whether the line pulls too hard, as on this guest's screen.
            public Guest(Boat boat,ulong id){b=boat;Rejoin(id);}
            public float Soak{set=>hands.Soak=value;} // Seconds the script leaves the line down.
            public void Rejoin(ulong id){Id=id;Seat=b.W.Find(id)+1;view=new KitPacket();hands=new LineCrew();}
            public void Step()
            {
                if(b.Kit.Gear.Tick%5==0) // Ten times a second, as SeaTrial sends it.
                {
                    var data=KitPacket.Write(b.Kit,1);
                    Largest=Math.Max(Largest,data.Length);Check(data.Length<=1100,"packet of "+data.Length+" bytes must fit one unreliable message");
                    Check(view.Read(data) && !view.Read(data),"each packet read once");
                    foreach(var h in view.Line.Hooks)Check(h.Place!=Place.Sea || h.P.Y>-1.2f || h.Kind==Species.None,"a fish below the surface was sent");
                }
                var s=view.Line;
                if(s==null)return;
                var self=b.W.Crew[Seat-1];
                b.Keys[Seat-1]=hands.Deckhand(self.Ack+1,self,s,Seat,b.W.Cargo,b.W.IceOpen,view.Full,out var act,out int hook,out bool openIce);
                bool heavy=pull.See(s);
                foreach(bool steers in new[]{true,false})foreach(bool known in new[]{true,false})
                {
                    string step=KitGuide.Step(s,steers,true,view.Full,heavy,known,out bool alarm); // The tip beside the prompt.
                    Check(step==null || step.Split(new[]{' '},StringSplitOptions.RemoveEmptyEntries).Length<=8 && !PromptLine.HasKeys(PromptLine.Read(step)),"tip too long or with a key: "+step);
                    Check(!known || alarm || step==null || step.StartsWith("Let it soak"),"lesson after it was learned: "+step);
                    Check(!steers || s.Phase!=EndPhase.HeldA || step==null,"the helm is told about a marker in hand: "+step);
                    if(step!=null && !steers)Tips.Add(step.Split(new[]{"  "},StringSplitOptions.None)[0]);
                }
                if(openIce)b.W.Act(Seat-1,ActionKey.OpenIce,b.H.Pose);
                if(act==Act.None)return;
                var spot=KitGuide.Find(self,s,Seat,b.W.Cargo,out _);
                Check(!string.IsNullOrEmpty(KitGuide.Hint(s,Seat,spot,hook,b.W.IceOpen,view.Full,true,false)),"no prompt for "+act);
                if(b.Kit.Request(Id,s.Epoch,s.Revision,s.Crew[Seat].Lease,s.Crew[Seat].Seq+1,act,hook))Orders++;
            }
        }
        static void GuestByPackets()
        {
            var ground=BottomGround.All[1]; // Long ledge: the longest haul of the six.
            var b=new Boat(ground.Point-Soundings.Unit(40)*24,40,84);b.Helm(1);
            var s=b.Kit.Gear;var guest=new Guest(b,2);var helm=new LineCrew();
            bool left=false; // The guest has dropped out once, with the hauler running.
            for(int i=0;i<60000 && b.Kit.Gear.Epoch==1;i++)
            {
                guest.Step();
                (b.W.Throttle,b.W.Rudder)=helm.Helm(b.H.Pose,s,40);
                b.Step();
                if(!left && s.Stage==Stage.Haul && s.Driver==2 && s.Returned>=2)
                {
                    left=true;int claims=Claimed(b.W),landed=b.W.Grounds.Captured;
                    b.W.Leave(2);b.Step(50);
                    Check(s.Drive==Drive.Brake && Claimed(b.W)==claims && b.W.Grounds.Captured==landed,"guest loss brakes, fish kept");
                    b.W.Join(7);guest.Rejoin(7);
                }
            }
            Check(b.Kit.Gear.Epoch==2,$"guest stuck in {s.Stage}/{s.Phase}/{s.Recovery}, drive {s.Drive}, call {s.Call}, at {b.W.Crew[1].Pos}");
            Check(left && b.Kit.Cod+b.Kit.Halibut==b.W.Grounds.Captured,"every fish counted once after the rejoin");
            Check(b.Kit.Cod>0,"guest iced a fish");
            foreach(string tip in new[]{"Bait the hooks","Pick up the first marker","Throw the first marker","Pay out the hooks","Drop the end weight",
                "Pick up the second marker","Throw the second marker","Let it soak","Hook the marker at the left rail","Pull the marker in","Tie the line to the cleat","Thread the hauler",
                "Haul up the weight","Stow the weight","Haul the line","Lift the fish aboard","Unhook the fish","Pick up the fish","Coil the line"})
                Check(guest.Tips.Contains(tip),"never shown: "+tip);
            Log($"Guest trip: {guest.Orders} accepted orders, one rejoin, {b.Kit.Cod} cod, largest packet {Guest.Largest} bytes");
        }
        // The tutorial in LineTutorial.cs: one player works the line and nobody steers. Every step comes up once, in order.
        // The first time the script hooks the marker as soon as it can. The second time it waits until the boat has drifted off and had to come back.
        static void Lesson(){Lesson(60);Lesson(220);Lesson(60,true);}
        // soak: seconds the script leaves the line down. giveUp: it gives the first line up while hauling, and has to start over.
        static void Lesson(float soak,bool giveUp=false)
        {
            var plan=LineTutorial.Make(new Watch(),()=>null);
            var b=new Boat(plan.Start.Value,plan.Heading);b.W.Leave(2);var player=new Guest(b,1){Soak=soak};
            var lesson=LineTutorial.Make(b.W,()=>b.Kit);
            int at=-1;string log="";                  // Step last seen, and each step with the second it came up.
            for(int i=0;i<60000 && !lesson.Finished;i++)
            {
                player.Step();b.Step();lesson.Step(b.H.Pose);
                if(giveUp && b.Kit.Gear.Stage==Stage.Haul)
                {
                    giveUp=false;b.Do(1,Act.Inspect);b.Do(1,Act.Abandon);
                    lesson.Step(b.H.Pose);
                    Check(lesson.At==0 && lesson.Now.Fact==null && lesson.Now.Pin()==LineRig.Control && Tip(b.Kit.Gear,false)=="Set up a fresh line","a line given up starts the tutorial over, and the card says how");
                    at=0;log+="given up, ";
                }
                if(lesson.At==at)continue;
                // The last fish is usually on ice before the line is all in, so that step passes at once.
                Check(lesson.At==at+1 || lesson.At==at+2 && lesson.Steps[at+1].Goal=="Ice the last fish",$"tutorial went from step {at+1} to {lesson.At+1}: {log}");
                at=lesson.At;log+=$"{i/50} s {lesson.Now?.Goal??"done"}, ";
            }
            var s=b.Kit.Gear;
            Check(lesson.Finished,$"tutorial stuck in {s.Stage}/{s.Phase}/{s.Recovery}, drive {s.Drive}, load {s.Load:F0}, marker {KitGuide.Gap(s,s.B):F1} m, path {b.W.Path?.Status(null)} {b.W.PathOver}: {log}");
            Check(b.Kit.Cod+b.Kit.Halibut>0,"no fish in the tutorial");
            b.Step();Check(b.W.Path==null && b.W.Throttle==0,"she is the player's again");
            // And a path they draw then is left alone.
            b.Stand(1,Array.Find(Deck.Stations,x=>x.Kind==Fixture.Chart).Point);b.Keys[0].Panel=1;b.Step();
            string no=b.W.TakePath(1,new[]{b.H.Pose.Origin+b.H.Pose.Direction(V.UnitZ)*60},false,b.H.Pose);Check(no==null,"the chart takes the path: "+no);
            var drawn=b.W.Path;LineTutorial.Make(b.W,()=>b.Kit).Step(b.H.Pose);Check(b.W.Path==drawn && !drawn.Still && !b.W.Led,"the drawn path goes on");
            foreach(var step in lesson.Steps)
                Check(step.Goal.Split(' ').Length<=5 && (step.Fact==null || step.Fact.Split(' ').Length<=8),"too long: "+step.Goal);
            Log("Tutorial: "+log);
        }

        // The hired deckhand sets, hauls and ices one line while the captain steers, and holds nothing of it when told to stop.
        static void HiredHand()
        {
            var b=new Boat(BottomGround.All[0].Point-Soundings.Unit(40)*24,40);b.W.Leave(2);
            int slot=b.W.Join(Deckhand.Id);b.Helm(1);
            var hand=new Deckhand(b.W,slot){Line=new LineHand(b.Kit)};var helm=new LineCrew();int tick=0;
            Check(hand.Next=="Work the longline","rods first");
            void Go()
            {
                b.Keys[0].Seq=++tick;b.Keys[slot]=hand.Step(tick,b.H.Pose);
                (b.W.Throttle,b.W.Rudder)=helm.Helm(b.H.Pose,b.Kit.Gear,40);b.Step();
            }
            hand.Order();
            for(int i=0;i<30000 && b.Kit.Gear.Stage!=Stage.Haul;i++)Go();
            Check(b.Kit.Gear.Stage==Stage.Haul,"line set, soaked and picked up, now "+b.Kit.Gear.Stage+" "+hand.Doing);
            for(int i=0;i<500 && b.Kit.Gear.Driver!=slot+1;i++)Go();
            hand.Order();for(int i=0;i<200;i++)Go();
            Check(hand.Doing=="Standing by" && b.Kit.Gear.Driver==0 && b.Kit.Gear.Carry(slot+1)==null,"stops in the middle of a haul: "+hand.Doing);
            hand.Order();hand.Order();                // Rods, then the line again.
            for(int i=0;i<40000 && hand.Next!="Work the longline";i++)Go();
            Log($"hired deckhand: one line in {tick/3000f:F1} min, {b.Kit.Cod} cod, {b.Kit.Halibut} halibut");
            Check(b.Kit.Gear.Epoch==2 && b.Kit.Gear.Stage==Stage.Rack,"a fresh line lies in the tubs, "+b.Kit.Gear.Stage);
        }
    }
}
