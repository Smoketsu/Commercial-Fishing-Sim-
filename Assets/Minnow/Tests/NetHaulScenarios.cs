using System;
using System.IO;
using System.Linq;
using System.Collections.Generic;
using System.Numerics;
using V=System.Numerics.Vector3;

namespace Minnow
{
    // Catching fish with Tin Minnow's net, from the ring to a sold box. Real crew, stock, winch and ledger rules.
    // Only the hull is a stand-in for the Unity Rigidbody.
    public static partial class Scenarios
    {
        static readonly V WellFeet=new V(-.75f,0,-3.4f),ChestFeet=new V(-.8f,0,-.35f); // Places to stand, deck metres.

        // A skipper (crew 1) and a deckhand (crew 2) with the net fitted.
        sealed class NetBoat
        {
            public readonly Watch W=new Watch();
            public readonly NetHaul Kit;
            public NetGear Rig=>W.NetRig;
            public Frame Hull;
            public bool Pull;               // The deckhand holds the haul control.
            public bool Rough;              // The skipper passes the marker wide and too fast.
            public NetCrew Script;          // Works the deck instead of the test when set.
            public Func<CargoItem[],bool> Commit; // Books a latched box. Without it boxes are only counted.
            public Deckhand Hand;           // The hired deckhand, who does the same when set.
            public void Hire(Hire who=Minnow.Hire.Deckhand){W.Leave(2);Hand=new Deckhand(W,W.Join(Deckhand.Id),who){Net=Kit};Stand(1,WellFeet);} // The hired deckhand takes crew 2's place.
            readonly Command[] keys=new Command[6];
            float speed,heading;            // Metres per second, radians.
            int tick;
            public NetBoat(int seed=83,int group=0,StockKind kind=StockKind.Herring,float beside=19) // group: school to ring, or 0 for the first one of its kind. beside: metres from the boat to its middle.
            {
                W.Join(1);W.Join(2);Check(W.FitNet(true,true),"net fits");W.EnableGrounds(seed);
                var school=W.Grounds.Groups.First(g=>g.Id>0 && g.Species==kind && (group==0 || g.Id==group));
                if(kind==SalmonRun.Kind)NextRest(W.Grounds,school); // They swim too fast to set round, so the crew waits.
                Hull=new Frame(school.Center+new V(beside,.8f,0),Quaternion.Identity,V.Zero,V.Zero,school.Center);
                Kit=new NetHaul(W);
                W.Crew[0].Board(Deck.Pilot);W.Act(0,ActionKey.Use,Hull);Stand(1,NetDrill.Feet);
            }
            public void Step(int count=1)
            {
                while(count-->0)
                {
                    tick++;
                    keys[0]=new Command{Seq=tick};
                    keys[1]=new Command{Seq=tick,Yaw=239,Pitch=41};
                    if(W.Pilot==1)NetDrill.Return(ref keys[0],Hull,W.Throttle,Rig.Length,Rig.Count>0?Rig.Top(0):Hull.Origin+V.UnitZ*50,Rig.Pinned || Rig.Count==0 && tick>1500);
                    if(Rough && W.Pilot==1 && !Rig.Pinned && Rig.Length>62)
                    {
                        V to=Hull.Local(Rig.Top(0))-NetGear.Roller; // Marker from the roller. Aim to pass it 6 m off.
                        keys[0].X=Math.Clamp(MathF.Atan2(to.X+6,MathF.Max(1,to.Z))*3.2f,-1,1);
                        keys[0].Z=Math.Clamp((.2f-W.Throttle)*50,-1,1);
                    }
                    if(Pull)keys[1].Keys=Rig.Pinned?Buttons.Reel|Buttons.Sprint:Buttons.Reel;
                    if(Pull && Rig.Owner==2 && Rig.Drive==NetDrive.Brake && tick%15==0 && Rig.Load<3200)
                        W.NetRequest(2,Rig.Pinned?NetOrder.Recover:NetOrder.Pay,Rig.Revision);
                    if(Script!=null)
                    {
                        keys[1]=Script.Deckhand(tick,W.Crew[1],1,Rig.Drive,Rig.Load,Rig.Owner==2,Rig.MarkerReady,
                            HaulState.Read(HaulState.From(Kit,tick,0).Write()),W.Fishing,W.Cargo,W.IceOpen,out var order,out var act,out var pack,out bool openIce);
                        if(order!=null)Order(order.Value);
                        if(act!=HaulAct.None)Kit.Request(2,act);
                        if(pack!=null)W.FishRequest(2,pack.Value,-1,W.Fishing.Hold.Revision,Hull);
                        if(openIce)W.Act(1,ActionKey.OpenIce,Hull);
                    }
                    if(Hand!=null)keys[1]=Hand.Step(tick,Hull);
                    speed+=(W.Throttle*13900/6400+Hydro.Drag(speed))*Motor.Dt;
                    float rate=W.Rudder*speed/14.3f;heading+=rate*Motor.Dt;
                    var turn=Quaternion.CreateFromAxisAngle(V.UnitY,heading);var v=V.Transform(V.UnitZ*speed,turn);
                    var next=new Frame(Hull.Origin+v*Motor.Dt,turn,v,V.UnitY*rate,Hull.Origin);
                    Kit.Stow(Commit,false); // As the host does every tick, before the clocks move on.
                    W.Tick(keys,Hull,next,sea);Hull=next;Kit.Step(next);
                }
            }
            // Boxes the armful, and packs each box that is full or in the way.
            public void Box()
            {
                for(int n=0;Kit.Held(1)>0 && n<4;n++)
                {
                    Stand(1,ChestFeet);
                    if(Kit.Space(Kit.HeldKind(1))==0)Pack();
                    Stand(1,ChestFeet);Check(Kit.Request(2,HaulAct.Ice),"in the tub");
                    if(Kit.Tub==4)Pack();
                }
            }
            public void Pack()=>PackNet(W,1,()=>{Kit.Step(Hull);Kit.Stow(Commit,false);});
            public bool Order(NetOrder o)=>W.NetRequest(2,o,Rig.Revision);
            public void Until(Func<bool> done,int limit,string what)
            {
                for(int i=0;i<limit && !done();i++)Step();
                Check(done(),what);
            }
            // Pays out, circles the school and hooks the marker.
            public void Ring()
            {
                Check(Order(NetOrder.Claim),"take winch");Pull=true;
                Until(()=>Rig.MarkerReady,5000,"back to the marker");
                Pull=false;Check(Order(NetOrder.Hook) && Rig.Pinned && !Order(NetOrder.Hook),"hook once");
                Check(!Order(NetOrder.Pay),"a closed ring cannot be paid out");
            }
            public void Haul()
            {
                Pull=true;Until(()=>Kit.Phase==HaulPhase.Pocket,6000,"pocket alongside");Pull=false;Step();
            }
            public void Stand(int slot,V at){W.Crew[slot].Board(at);W.Crew[slot].Yaw=239;W.Crew[slot].Pitch=41;}
            // Every fish taken from the stock is in one place, or was counted as boxed or lost by the caller.
            public void Same(int gone)
            {
                Check(Kit.All.Count+gone==W.Grounds.Captured,"every fish once");
                Check(Kit.All.Select(f=>(f.Group,f.Sample)).Distinct().Count()==Kit.All.Count,"no fish twice");
            }
            public void ScoopOne(bool steady=true)
            {
                Stand(1,WellFeet);Check(Kit.Request(2,HaulAct.Scoop) && !Kit.Request(2,HaulAct.Scoop),"one scoop at a time");
                Check(!Kit.Request(2,HaulAct.Tip),"cannot tip on the way over");
                Until(()=>Kit.Lift==NetHaul.LiftTicks,200,"scoop arrives");
                Until(()=>MathF.Abs(Kit.Sway)<=NetHaul.Steady==steady,600,"scoop sway");
                Check(Kit.Request(2,HaulAct.Tip),"tip");
            }
        }

        // Packs the net box in the ice chest by hand, as a rod box: ice, lid, into the arms and onto its pad. slot: who does it. tick: steps the gear.
        static void PackNet(Watch w,int slot,Action tick)
        {
            ulong id=w.Crew[slot].Id;int pad=w.Fishing.Hold.Pad;
            bool Ask(FishAction act)=>w.FishRequest(id,act,-1,w.Fishing.Hold.Revision,default);
            w.Crew[slot].Board(ChestFeet);
            Check(!Ask(FishAction.Seal) && Ask(FishAction.Ice) && !Ask(FishAction.Carry) && Ask(FishAction.Seal) && Ask(FishAction.Carry),"ice, lid, lift");
            Check(!Ask(FishAction.Stow),"not at the chest");w.Crew[slot].Board(new V(MathF.Sign(Deck.Pad(pad).X)*.3f,0,Deck.Pad(pad).Z));
            Check(Ask(FishAction.Stow),"latched");tick();
            Check(!w.Fishing.Hold.Netted && w.Fishing.Hold.Stage==Minnow.Pack.Filling && w.Fishing.Hold.Count==0,"an empty tub");
        }

        // One whole set: ring, purse, pocket, scoops, chest, boxes and the empty net home. Guests see the same.
        static void NetCatchTrip()
        {
            var b=new NetBoat();b.W.IceOpen=true;
            Check(HaulState.From(b.Kit,1,0).Phase==HaulPhase.Ready,"ready");
            b.Ring();b.Step();
            Check(b.Kit.InRing>=10 && b.W.Grounds.Captured==0,"fish in the ring are not caught yet, "+b.Kit.InRing);
            b.Haul();
            int caught=b.Kit.Count(Berth.Pocket);
            Check(caught>=8 && caught<=NetHaul.MostFish && b.W.Grounds.Captured==caught,"prompt close keeps most fish "+caught);
            b.Same(0);
            Check(!b.Order(NetOrder.Recover),"a full pocket stays in the water");
            Check(b.Order(NetOrder.Release),"brake holds without a deckhand");
            var books=new CommercialHold(1,6);int boxed=0; // boxed: fish in closed boxes.
            bool Commit(CargoItem[] box)
            {
                if(!books.Transfer(1,books.Revision,b.W.Fishing.Hold.Clock,0,box))return false;
                boxed+=box.Length;return true;
            }
            b.Commit=Commit;
            for(int guard=0;b.Kit.All.Count>0 && guard<40;guard++)
            {
                if(b.Kit.Count(Berth.Pocket)>0 && b.Kit.Count(Berth.Well)<=4)b.ScoopOne();
                b.Stand(1,WellFeet);Check(b.Kit.Request(2,HaulAct.Take) && !b.Kit.Request(2,HaulAct.Take),"one armful");
                Check(!b.Kit.Request(2,HaulAct.Ice),"ice only at the chest");
                b.Step();b.Same(boxed);
                b.Box();if(b.Kit.Count(Berth.Iced)==b.Kit.All.Count && b.Kit.Tub>0)b.Pack(); // The last box may have less than four.
                b.Same(boxed);
            }
            Check(b.Kit.All.Count==0 && boxed==caught && books.Aboard==caught && b.W.Fishing.Hold.ReservedSlots==b.Kit.Boxes,"every fish boxed "+boxed);
            Check(b.Kit.Herring+b.Kit.Big==caught && b.Kit.Boxes>=2,"counts");
            b.Step();b.Stand(1,NetDrill.Feet);Check(b.Order(NetOrder.Claim),"back to the winch");
            b.Pull=true;b.Until(()=>b.Rig.Count==0,2000,"net home");b.Pull=false;b.Step();
            Check(b.Kit.Phase==HaulPhase.Ready && !b.Rig.Pinned && b.Rig.Purse==0 && b.Order(NetOrder.Pay),"ready for another set");
        }

        // A scripted deckhand works a whole set from prompts and guest packets alone, walking the real deck.
        static void NetScriptedSet()
        {
            var b=new NetBoat();b.Script=new NetCrew();
            b.Until(()=>b.Script.Done,12000,"whole set worked from prompts");
            Check(b.Kit.Herring+b.Kit.Big>=6 && b.Kit.Herring+b.Kit.Big==b.W.Grounds.Captured && b.Kit.Phase==HaulPhase.Ready,
                "every caught fish iced "+b.W.Grounds.Captured);
        }

        // The tips of a whole set, for the skipper and the deckhand. Each stays short, and the hook's number is only for the rule that fails.
        static void NetTips()
        {
            var b=new NetBoat{Script=new NetCrew()};
            var said=new[]{new List<string>(),new List<string>()}; // Tips in order: the skipper's, then the deckhand's.
            int waiting=0; // Ticks the skipper was told to hold still although nothing could be hooked.
            string Tip(int slot,int crew=2)
            {
                var n=new NetSight{Job=b.W.Pilot==(ulong)slot+1?NetJob.Skipper:b.Rig.Owner==(ulong)slot+1?NetJob.Winch:NetJob.Deck,Held=b.Kit.Held(slot),HeldKind=b.Kit.HeldKind(slot),Crew=crew,
                    Steered=b.W.Pilot!=0,Manned=b.Rig.Owner!=0,Drive=b.Rig.Drive,Metres=b.Rig.Length,Throttle=MathF.Abs(b.W.Throttle),Ready=b.Rig.MarkerReady,Piled=b.Rig.Piled};
                if(b.Rig.Count>0)n.Aim(b.Hull,b.Rig.Top(0));
                return HaulGuide.Step(HaulState.From(b.Kit,1,0),n);
            }
            Check(Tip(0,1).StartsWith("Alone?"),"one player is sent to the chart at once");
            b.Until(()=>
            {
                for(int i=0;i<2;i++)
                {
                    string tip=Tip(i);
                    Check(tip.Length<=39 && !tip.Contains("port") && !tip.Contains("ecover"),"short and plain: "+tip);
                    if(said[i].Count==0 || said[i][said[i].Count-1]!=tip)said[i].Add(tip);
                    if(tip.StartsWith("Hold still beside"))waiting++;
                }
                return b.Script.Done;
            },12000,"set with tips");
            // Every tip that matters, in the order it is needed.
            void Order(List<string> tips,params string[] wanted)
            {
                int at=0;
                foreach(var w in wanted)
                {
                    int found=tips.FindIndex(at,t=>t.StartsWith(w));
                    Check(found>=0,$"tip '{w}' in turn, after: {string.Join(" | ",tips.Take(at))}");at=found+1;
                }
            }
            Order(said[0],"Pass the school","Turn left","Steer back","Stay still for the hook","Stay still while the net","Stay still while they scoop");
            Order(said[1],"Take the winch","LMB  Pay out","Keep holding","E  Hook","Shift + LMB  Shut","Keep holding, ","E  Leave","Scoop fish","Tip the scoop","Take the fish","Take the winch","Shift + LMB  Haul the last");
            // Moments off the normal path, one tip each.
            void Says(string tip,HaulPhase phase,NetSight n,Action<HaulState> set=null,int crew=2)
            {
                var s=new HaulState{Phase=phase,Powered=true,RoomBig=4,RoomHerring=4};set?.Invoke(s);
                n.Crew=crew;string got=HaulGuide.Step(s,n);
                Check(got==tip && got.Length<=39,$"wanted '{tip}', got '{got}'");
            }
            var hand=new NetSight{Job=NetJob.Winch,Manned=true,Steered=true,Metres=70}; // At the winch, with the skipper steering.
            var free=new NetSight{Job=NetJob.Deck,Steered=true,Metres=70};              // On deck, with nobody at the winch.
            NetSight With(NetSight n,NetDrive drive=NetDrive.Brake,bool stuck=false,bool steered=true,int held=0)
            {n.Drive=drive;n.Stuck=stuck;n.Steered=steered;n.Held=held;n.HeldKind=MarketFish.Herring;return n;}
            var steer=new NetSight{Job=NetJob.Skipper,Steered=true,Manned=true,Metres=70,Range=8,Pace=2}; // At the wheel, close enough and slow enough to hook.
            Says("Hold still beside the marker",HaulPhase.Setting,steer);
            steer.Range=15;Says("Closer to the marker: 15 of 14 m",HaulPhase.Setting,steer);
            steer.Inside=true;Says("Keep the marker on your left",HaulPhase.Setting,steer);
            steer.Pace=4;Says("Slow down: 7.8 of 6 kn",HaulPhase.Setting,steer);
            Says("Reset the winch, left rear corner",HaulPhase.Setting,With(free,NetDrive.Stopped));
            Says("Take the wheel",HaulPhase.Ready,With(free,steered:false));
            Says("Take the wheel",HaulPhase.Setting,With(free,steered:false));
            Says("Someone must take the wheel",HaulPhase.Setting,With(hand,steered:false));
            Says("Let go, then hold LMB",HaulPhase.Setting,With(hand,stuck:true));
            Says("Let go, then Shift + LMB",HaulPhase.Pursing,With(hand,stuck:true));
            Says("Keep holding, net coming in",HaulPhase.Setting,With(hand,NetDrive.Recovering,true));
            Says("Keep holding, net coming in",HaulPhase.Pocket,With(hand,NetDrive.Recovering,true));
            void Full(HaulState s)=>s.RoomBig=s.RoomHerring=0;
            Says("Tip the scoop when it is steady",HaulPhase.Pocket,free,s=>{Full(s);s.Pocket=4;s.Scoop=4;});
            Says("No boxes left. Let the last fish go",HaulPhase.Pocket,free,s=>{Full(s);s.Pocket=4;});
            Says("Throw them back at the open ice chest",HaulPhase.Pocket,With(free,held:2),s=>s.RoomHerring=0);
            Says("Take fish from the well to the ice",HaulPhase.Pocket,free,s=>{s.RoomHerring=0;s.Herring=8;s.Pocket=4;});
            Says("Take the winch, left rear corner",HaulPhase.Pocket,free,s=>{s.RoomHerring=0;s.Herring=3;}); // They stay in the well.
            Says("Take fish from the well to the ice",HaulPhase.Pocket,free,s=>s.Herring=3);
            Says("Shift + LMB  Haul the last net in",HaulPhase.Pocket,hand,s=>s.Herring=3);
            // Alone. Steered without the wheel in hand means the autopilot steers.
            const string draw="Alone? Draw a path at the chart table";
            foreach(var phase in new[]{HaulPhase.Ready,HaulPhase.Setting})
                foreach(var n in new[]{steer,With(hand,steered:false),With(free,steered:false)})Says(draw,phase,n,null,1);
            Says("LMB  Pay out beside the school",HaulPhase.Ready,hand,null,1);
            Says("Take the winch, left rear corner",HaulPhase.Ready,free,null,1);
            Says("Ice the fish left in the well",HaulPhase.Ready,With(free,steered:false),s=>s.Herring=3,1);
            Says("Ice the fish left in the well",HaulPhase.Ready,With(hand,steered:false),s=>s.Herring=3,1); // Still at the winch after the last haul.
            var ahead=steer;ahead.Throttle=.5f;Says("Put the engine in neutral",HaulPhase.Pursing,ahead,null,1); // Took the wheel back.
            var widow=With(hand,steered:false);widow.Living=1; // One player left and a ghost: no autopilot and nobody to steer.
            Says("Needs two: one steers, one hauls",HaulPhase.Ready,widow);Says("Needs two: one steers, one hauls",HaulPhase.Setting,widow);
            Says("Ice the fish left in the well",HaulPhase.Ready,widow,s=>s.Herring=3);
            Says("Keep holding while the boat circles",HaulPhase.Setting,With(hand,NetDrive.Paying),null,1);
            var hook=steer;hook.Manned=false;hook.Ready=true;Says("Hook the marker at the winch",HaulPhase.Setting,hook,null,1); // Still at the wheel.
            Says("Take the winch, left rear corner",HaulPhase.Pursing,hook,null,1);
            Says("Scoop fish at the well, 4 left",HaulPhase.Pocket,hook,s=>s.Pocket=4,1);
            Check(waiting<150,"holding still beside the marker leads to the hook, "+waiting);
            if(Environment.GetEnvironmentVariable("NET_TIPS")!=null)foreach(var t in said)Console.WriteLine("  "+string.Join("\n  ",t.Distinct())+"\n");
        }

        // The same crew and net at Bell Bank. Both feeding schools can be ringed, and one set usually pays at least half of the day a contract counts on.
        static void NetBellBank()
        {
            try
            {
                Region.Use(RegionId.BellBank);
                foreach(int group in new[]{2,4}) // Outer rib and West lip.
                {
                    int fish=0;
                    for(int seed=1;seed<=6;seed++)
                    {
                        var b=new NetBoat(seed,group){Script=new NetCrew()};
                        b.Until(()=>b.Script.Done,12000,"set worked at Bell Bank");
                        fish+=b.Kit.Herring;
                    }
                    Check(fish>=6*6,"herring at school "+group+", "+fish+" in six sets");
                }
            }
            finally{Region.Use(RegionId.GullInlet);}
        }

        // The same crew and net at Ice Strait's first two herring grounds.
        static void NetIceStrait()
        {
            try
            {
                Region.Use(RegionId.IceStrait);
                int first=1+IceStrait.Map.Banks.Length; // Number of the first herring school. The rod schools come before it.
                foreach(int group in new[]{first,first+1}) // West water and Berg alley.
                {
                    int fish=0;
                    for(int seed=1;seed<=6;seed++)
                    {
                        var b=new NetBoat(seed,group){Script=new NetCrew()};
                        b.Until(()=>b.Script.Done,12000,"set worked at Ice Strait");
                        fish+=b.Kit.Herring;
                    }
                    Check(fish>=6*6,"herring at school "+group+", "+fish+" in six sets");
                }
            }
            finally{Region.Use(RegionId.GullInlet);}
        }

        // A new crew: the skipper passes the marker 6 m off without slowing, and the deckhand needs ten seconds to find the keys.
        static void NetRoughSet()
        {
            var b=new NetBoat{Rough=true};b.Ring();
            V gap=b.Hull.Local(b.Rig.Top(0))-NetGear.Roller;gap.Y=0; // Marker from the roller at the moment it was hooked.
            float pace=Harbor.Speed(b.Hull),jump=0;                  // pace: knots. jump: farthest the marker moves in one tick, metres.
            Check(gap.Length()>4.5f || pace>3,$"the old limits would have refused {gap.Length():F1} m at {pace:F1} kn");
            float low=0; // Farthest the bottom line under the marker moves in one tick, metres.
            float Away(){V d=b.Hull.Local(b.Rig.Top(0))-NetGear.Roller;d.Y=0;return d.Length();} // Marker from the roller, metres.
            void Run(int ticks)
            {
                while(ticks-->0)
                {
                    V was=b.Rig.Top(0),under=b.Rig.Lead(0);b.Step();
                    jump=MathF.Max(jump,V.Distance(was,b.Rig.Top(0)));low=MathF.Max(low,V.Distance(under,b.Rig.Lead(0)));
                }
            }
            float start=Away(),far=0; // Distance when hooked, and the farthest it gets in the next half second.
            for(int i=0;i<25;i++){Run(1);far=MathF.Max(far,Away());}
            V held=b.Rig.Top(0); // Where the marker is when the emergency stop is pressed. The boat may still coast toward it.
            Check(b.Order(NetOrder.Stop),"stop");Run(300);
            float still=V.Distance(held,b.Rig.Top(0)); // How far it has moved after six seconds stopped, metres.
            Check(b.Order(NetOrder.ResetStop),"reset stop");Run(400);
            Check(far<=start,$"the marker never drifts away, {start:F1} to {far:F1}");
            Check(still<2,$"the stop holds the marker, which only coasts, {still:F1} m"); // Drawn in, it would come more than 5 m.
            Check(jump<.25f,"the marker comes in smoothly, "+jump);
            Check(low<.25f,"so does the bottom line, "+low);
            b.Haul();b.Same(0);
            Check(b.Kit.Count(Berth.Pocket)>=8,"a rough set still pays, "+b.Kit.Count(Berth.Pocket));
        }

        // Every screen shows how many fish the net has round it, from the turn until the pocket is empty.
        static void NetFishCount()
        {
            var b=new NetBoat();
            HaulState Seen()=>HaulState.Read(HaulState.From(b.Kit,1,0).Write()); // What a guest gets.
            string Words()=>HaulGuide.Inside(Seen(),b.Rig.Length);
            Check(Words()==null,"nothing to count before the net is out");
            Check(b.Order(NetOrder.Claim),"take winch");b.Pull=true;
            b.Until(()=>b.Rig.Length>NetGear.HookNet-3,3000,"net going out");
            Check(Words()==null && b.Kit.Netted==0,"no count while the net is too short to close");
            b.Until(()=>b.Rig.MarkerReady,5000,"back to the marker");
            int open=Seen().Netted; // Fish counted just before the hook.
            Check(open>=8 && Words()==$"Fish in the ring   {open} of 12","counted while the ring is open: "+Words());
            b.Pull=false;Check(b.Order(NetOrder.Hook) && Seen().Netted==open,"the count stays while the hook takes hold");b.Step();
            Check(Math.Abs(Seen().Netted-open)<=1 && Words().StartsWith("Fish in the net"),$"the hook keeps the fish that were counted, {open} then {Seen().Netted}");
            b.Haul();
            Check(Seen().Netted==b.Kit.Count(Berth.Pocket) && Seen().Netted==Seen().Pocket,"the pocket holds what the count says");
            byte[] old=HaulState.From(b.Kit,1,0).Write();Array.Resize(ref old,old.Length-1); // As a build without the count sends it.
            Check(HaulState.Read(old).Netted==0,"a message without the count still reads");
            foreach(var phase in new[]{HaulPhase.Pursing,HaulPhase.Gathering})
                Check(HaulGuide.Inside(new HaulState{Phase=phase},70)=="No fish in the net","an empty net says so");
            Check(HaulGuide.Inside(new HaulState{Phase=HaulPhase.Setting},70)=="No fish in the ring yet" &&
                HaulGuide.Inside(new HaulState{Phase=HaulPhase.Pocket},9)==null,"an open ring, and an emptied pocket");
        }

        // Every screen can draw the caught fish inside the net from the hook until the pocket is alongside, closer together as it comes in.
        static void NetFishDrawn()
        {
            var b=new NetBoat();
            HaulState Seen()=>HaulState.Read(HaulState.From(b.Kit,1,0).Write()); // What a guest gets.
            Check(Seen().Pocket==0,"no fish before the net is out");
            Check(b.Order(NetOrder.Claim),"take winch");b.Pull=true;
            b.Until(()=>b.Rig.MarkerReady,5000,"back to the marker");
            Check(Seen().Netted>=8 && Seen().Pocket==0,"an open ring holds no fish yet");
            Check(b.Order(NetOrder.Hook),"hook");
            float first=0,room=0; // Radius of the ball of fish at the hook and now, metres.
            for(int n=0;b.Kit.Phase!=HaulPhase.Pocket && n<6000;n++)
            {
                b.Step();var s=Seen();
                Check(s.Pocket>=8 && s.Pocket==s.Netted && s.PocketHerring==s.Pocket,$"the fish drawn are those counted, {s.Pocket} of {s.Netted}");
                if(n%25!=0)continue;
                Check(b.Kit.Within.OrderBy(f=>f.Kind!=MarketFish.Herring).Select((f,i)=>f.Mark.Bits==s.Mark(Berth.Pocket,i).Bits).All(same=>same),"each at its own size");
                var floats=Enumerable.Range(0,b.Rig.Count).Select(b.Rig.Top).ToArray();
                V middle=floats.Aggregate(V.Zero,(sum,p)=>sum+p/floats.Length);
                room=NetBall.Room(floats,middle);if(n==0)first=room;
                for(int i=0;i<s.Pocket;i++)
                {
                    V fish=middle+NetBall.Place(i,n*2+i*137,room);
                    // Shutting the bottom folds the net into a narrow bundle without an inside. The tight ball may stick out of that a little.
                    if(b.Rig.Purse<.6f)Check(Rounds(floats,fish),$"fish {i} is drawn outside the net, {b.Rig.Purse:P0} shut");
                    else for(int turn=0;turn<360;turn+=30)
                        Check(floats.Max(f=>V.Dot(f-fish,V.Transform(V.UnitZ,Quaternion.CreateFromAxisAngle(V.UnitY,turn*MathF.PI/180))))>-.5f,$"fish {i} is drawn beside the net with {b.Rig.Length:F0} m out");
                }
            }
            Check(first==NetBall.Wide && room==NetBall.Tight,$"the ball shrinks with the net, {first} to {room} m");

            // The Blue Heron's nets have a drawn width instead of floats. The ball keeps inside that, and is gone before the net is too small for it.
            foreach(float half in new[]{.1f,.5f,.75f,.8f,1,1.45f,2.9f,6}) // From the middle to the netting, metres.
                foreach(float open in new[]{0,.3f,1f})
                {
                    float ball=NetBall.Fit(half,open);
                    Check(ball==0?half<.77f:ball>=NetBall.Tight && ball<=NetBall.Wide && Enumerable.Range(0,12).All(i=>NetBall.Place(i,0,ball).Length()<half),$"a ball of {ball} m in a net of {half} m");
                }
            Check(NetBall.Fit(6,1)==NetBall.Wide,"plenty of room in the whole ring");

            // Even a small catch keeps the water white, and mostly has a fish in the air.
            foreach(float open in new[]{0f,1f})
            {
                int still=0,none=0;         // Moments without any white water, and without a fish in the air.
                for(int n=0;n<1000;n++)
                {
                    var leaps=Enumerable.Range(0,4).Select(i=>NetBall.Leap(i,n*.06f,open)).ToArray();
                    foreach(var leap in leaps)Check(leap.Height>=-.02f && leap.Height<1.2f && leap.Splash>=0,$"a leap goes {leap.Height:F2} m high");
                    if(leaps.All(leap=>leap.Splash>1))still++;
                    if(leaps.All(leap=>leap.Height<=0))none++;
                }
                Check(still<20 && none<250,$"four fish leave the water still {still} and stay in it {none} times of 1000");
            }

            // A fish that drops from a net falls, bounces once and lies still.
            Check(NetBall.Drop(0).Up>.5f && NetBall.Drop(.35f).Up<.01f && NetBall.Drop(.44f).Up>.03f && NetBall.Drop(1)==(0,0) && NetBall.Drop(99)==(0,0),"a fish drops onto the deck");

            // Rings a crew could also make: long and narrow, and dented on one side.
            var narrow=Enumerable.Range(0,16).Select(i=>new V(i<8?-10.5f+3*i:10.5f-3*(i-8),0,i<8?-1.5f:1.5f)).ToArray();
            var dented=Enumerable.Range(0,36).Select(i=>new V(MathF.Sin(i*MathF.PI/18),0,MathF.Cos(i*MathF.PI/18))*(i<5?2+i:9)).ToArray();
            foreach(var ring in new[]{narrow,dented})
                for(int turn=0;turn<180;turn+=5)
                {
                    var floats=ring.Select(p=>V.Transform(p,Quaternion.CreateFromAxisAngle(V.UnitY,turn*MathF.PI/180))).ToArray();
                    V middle=floats.Aggregate(V.Zero,(sum,p)=>sum+p/floats.Length);
                    for(int i=0;i<360;i++)Check(Rounds(floats,middle+NetBall.Place(4,i,NetBall.Room(floats,middle))),$"a fish is drawn outside a ring turned {turn} degrees"); // Fish 4 swims farthest out.
                }
        }
        // Whether p lies inside the floats, seen from above.
        static bool Rounds(V[] floats,V p)
        {
            bool odd=false; // Crossings of a line from p to the east.
            for(int i=0,j=floats.Length-1;i<floats.Length;j=i++)
                if((floats[i].Z>p.Z)!=(floats[j].Z>p.Z) && p.X<(floats[j].X-floats[i].X)*(p.Z-floats[i].Z)/(floats[j].Z-floats[i].Z)+floats[i].X)odd=!odd;
            return odd;
        }

        // One school is drawn in the net: the one that was in it as it closed.
        static void NetSchoolDrawn()
        {
            V near=new V(3,0,0),far=new V(60,0,0),net=V.Zero; // Middles of the caught school, of another one, and of the net.
            var seen=new NetSchool();
            void Run(bool fish,int epoch,float seconds,params V[] schools){for(float t=0;t<seconds;t+=.02f)seen.Step(schools,net,fish,epoch,.02f);}
            Run(false,1,1,far,near);Check(seen.Share(0)==0 && seen.Share(1)==0,"no school is in an open net");
            Run(true,1,.5f,far,near);Check(seen.Share(1)>.2f && seen.Share(1)<.6f,"the caught school goes over into the net bit by bit");
            Run(true,1,2,far,near);Check(seen.Share(1)==1 && seen.Share(0)==0,"and only that one");
            net=far;Run(true,1,2,far,near);Check(seen.Share(1)==1 && seen.Share(0)==0,"a school that the net passes stays free");
            Run(true,1,.02f,near,far);Check(seen.Share(0)==1 && seen.Share(1)==0,"it stays the one in the net when the drawn schools change places");
            Run(false,1,.5f,near,far);Check(seen.Share(0)>.2f && seen.Share(0)<.8f,"it swims back once the net is empty");
            Run(false,1,.02f,far,far+near*4);Check(seen.Share(0)==0 && seen.Share(1)==0,"another school in its place does not");
            net=V.Zero;Run(true,2,.02f,near,far);Check(seen.Share(0)==1,"who joins now sees it in the net at once");
            Run(false,3,.02f,near,far);Check(seen.Share(0)==0,"a new trip begins with every school free");
        }

        // Two schools in one ring, more fish than the net holds. The fish on screen are the ones it keeps when the bottom shuts.
        static void NetMixedRing()
        {
            var b=new NetBoat();
            var fish=b.W.Grounds.Groups.First(g=>g.Species==StockKind.Herring);var few=b.W.Grounds.Groups.First(g=>g.Id>0 && g.Species==StockKind.Mackerel); // The large school, and a small one that is counted first.
            Check(few.Id<fish.Id,"the small school comes first");
            few.Start(4,4);b.Ring();few.Center=few.den=fish.Center;few.Alarm=0;b.Step();
            var ring=b.Kit.Within.ToArray();
            Check(b.Kit.InRing>NetHaul.MostFish && ring.Length==NetHaul.MostFish,$"more fish than the net holds, {b.Kit.InRing}");
            int before=ring.Count(f=>f.Kind==MarketFish.Herring);
            b.Pull=true;b.Until(()=>b.Rig.Purse>.97f,3000,"nearly shut");
            var last=b.Kit.Within.Select(f=>(f.Kind,f.Mark.Size)).ToArray();
            b.Until(()=>b.Kit.Phase==HaulPhase.Gathering,3000,"shut");b.Step();
            Check(b.Kit.Within.Select(f=>(f.Kind,f.Mark.Size)).SequenceEqual(last),$"the fish on screen stay the same when the bottom shuts, {before} herring at first");
        }

        // Fish tipped into the well fall, land on each other and come to rest inside it. Two screens with other frame rates show the same fish.
        static void NetWellPile()
        {
            var nobody=Array.Empty<(MarketFish,FishMark,V,Quaternion)>(); // No scoop to fall from.
            foreach(var kind in new[]{MarketFish.Herring,MarketFish.Mackerel,MarketFish.Salmon})
                for(int group=1;group<=6;group++)
                {
                    WellPile fast=new WellPile(),slow=new WellPile(); // At 144 and at 25 frames a second.
                    var well=new List<(MarketFish Kind,FishMark Mark)>();
                    for(int load=0;load<2;load++)
                    {
                        var scoop=new List<(MarketFish,FishMark,V,Quaternion)>();
                        for(int i=0;i<NetHaul.ScoopFish;i++)
                        {
                            var mark=new FishMark(FishMark.Roll(group,4*load+i),100);well.Add((kind,mark));
                            // Hanging nose down in the scoop as NetCatchView draws a long fish, at the worst steady swing.
                            scoop.Add((kind,mark,new V(.05f*(i%2),.05f*i-.25f,0),Quaternion.CreateFromYawPitchRoll(95*i*MathF.PI/180,0,-72*MathF.PI/180)));
                        }
                        Check(fast.Hold(well,scoop,-.2f) && slow.Hold(well,scoop,-.2f),"a tipped load falls from the scoop");
                        for(int i=0;i<NetHaul.ScoopFish;i++) // The place in the scoop is all that counts, not where a screen with lost updates last drew it.
                            Check(V.Distance(fast[4*load+i].Middle,WellPile.Hang(-.2f)+scoop[i].Item3)<.01f,$"{kind} {i} starts to fall over the well");
                        float high=fast[4*load+3].Middle.Y;
                        fast.Move(-V.UnitY,1/144f);
                        for(int i=0;i<NetHaul.ScoopFish;i++)
                            Check(MathF.Abs(Quaternion.Dot(fast[4*load+i].Turn,scoop[i].Item4))>.995f,$"{kind} {i} leaves the scoop turned as it hung there"); // Within 11 degrees.
                        for(int n=0;n<1440 && !fast.Asleep;n++)fast.Move(-V.UnitY,1/144f);
                        for(int n=0;n<250 && !slow.Asleep;n++)slow.Move(-V.UnitY,.04f);
                        Check(fast[4*load+3].Middle.Y<high-.2f,"the fish fall");Rests(fast);Rests(slow);
                    }
                    well.RemoveRange(0,3);Check(!fast.Hold(well,nobody,0),"nothing falls when some are taken");Check(!fast.Asleep && fast.Count==5,"the rest slide when some are taken");
                    for(int n=0;n<1000 && !fast.Asleep;n++)fast.Move(-V.UnitY,.02f);
                    Rests(fast);
                    fast.Move(V.Normalize(new V(.5f,-1,0)),.02f);Check(!fast.Asleep,"they slide when the boat rolls");
                    var late=new WellPile();late.Hold(well,nobody,0);Rests(late,false); // Somebody joins later.

                    void Rests(WellPile p,bool asleep=true)
                    {
                        string what=$"{p.Count} {kind} of school {group}";
                        Check(p.Count==well.Count && Enumerable.Range(0,p.Count).Select(i=>(int)p[i].Mark.Size).OrderBy(size=>size).SequenceEqual(well.Select(f=>(int)f.Mark.Size).OrderBy(size=>size)),what+" are the ones the host counts");
                        Check(p.Asleep || !asleep,what+" come to rest");
                        for(int i=0;i<p.Count;i++)
                        {
                            V a=p[i].Nose-NetHaul.Well,b=p[i].Tail-NetHaul.Well;
                            foreach(V end in new[]{a,b})Check(end.X>-.34f && end.X<.3f && MathF.Abs(end.Z)<.35f && end.Y>-.42f,what+" stay in the well");
                            // The tips of its fins and of its tail stay inside the walls, which are 12 mm thick, or they show through them. From the salmon's model.
                            if(asleep && kind==MarketFish.Salmon)
                                foreach(var (along,high) in new[]{(0f,.192f),(0f,-.133f),(-.5f,.117f),(-.5f,-.117f)}) // Shares of its length: toward the nose, and toward the back.
                                {
                                    V tip=(a+b)/2+V.Transform(new V(along,high,0)*(.6f*p[i].Mark.Scale),p[i].Turn);
                                    Check(tip.Y>.02f || tip.X<.295f && tip.X>-.339f && MathF.Abs(tip.Z)<.352f,$"{what} show through the well at {tip:F3}");
                                }
                            if(asleep)Check(MathF.Max(a.Y,b.Y)<.17f,$"{what} lie in the well, not upright against a wall that is not there, {MathF.Max(a.Y,b.Y):F2}"); // The rim is at .02.
                            Check(V.Dot(V.Transform(V.UnitX,p[i].Turn),V.Normalize(a-b))>.99f,what+" point the way they lie");
                            for(int j=0;j<i;j++)Check(V.Distance(p[i].Middle,p[j].Middle)>.015f,what+" do not lie inside each other");
                        }
                    }
                }
        }

        // The school gathers in the middle of the net, so a turn begun much too close or too far still closes round it.
        static void NetForgivingTurn()
        {
            try
            {
                foreach(var region in new[]{RegionId.GullInlet,RegionId.BellBank,RegionId.IceStrait,RegionId.TheSounding}) // Each moves its schools in its own way.
                {
                    Region.Use(region);
                    foreach(float beside in new[]{8f,19f,32f})
                    {
                        int least=99; // Fewest fish of six sets.
                        for(int seed=1;seed<=6;seed++)
                        {
                            var b=new NetBoat(seed,beside:beside);b.Ring();b.Step();least=Math.Min(least,b.Kit.Netted);
                        }
                        Check(least>=10,$"a turn begun {beside} m from the fish in {region} holds {least}");
                    }
                }
                // The engine does not scare the fish out from under the ring while the skipper hurries back to the marker.
                foreach(var region in new[]{RegionId.GullInlet,RegionId.BellBank,RegionId.IceStrait})
                {
                    Region.Use(region);
                    var b=new NetBoat(1){Rough=true};
                    Check(b.Order(NetOrder.Claim),"take winch");b.Pull=true;b.Until(()=>b.Rig.Length>90,5000,"net out");
                    Check(b.Kit.Netted>=10,$"after a hurried turn the ring in {region} holds {b.Kit.Netted}");
                }
                // Gull Inlet's herring feed at the surface in turns, and the others go down. None go down out from under a net that closes round them.
                Region.Use(RegionId.GullInlet);
                {
                    var b=new NetBoat(84);
                    var school=b.W.Grounds.Groups.First(g=>g.Id>0 && g.Species==StockKind.Herring);
                    for(int n=0;n<135*50;n++)b.W.Grounds.Advance(new V(9999,0,9999),0,0); // Until they are about to stop feeding.
                    b.Hull=new Frame(school.Center+new V(19,.8f,0),Quaternion.Identity,V.Zero,V.Zero,school.Center);
                    Check(b.Order(NetOrder.Claim),"take winch");b.Pull=true;b.Until(()=>b.Rig.Length>70,5000,"half round");
                    int half=b.Kit.Netted;      // Fish counted while the ring is still open.
                    b.Until(()=>b.Rig.MarkerReady,5000,"back to the marker");
                    Check(half>=10 && b.Kit.Netted>=half,$"the ring held {half} herring half round and {b.Kit.Netted} at the marker");
                }
                // Bell Bank's mackerel have a course of their own instead of a place they keep to.
                Region.Use(RegionId.BellBank);
                for(int seed=1;seed<=6;seed++)
                    foreach(float beside in new[]{8f,19f}) // From farther off they swim out of the net's reach first.
                    {
                        var b=new NetBoat(seed,kind:StockKind.Mackerel,beside:beside);b.Ring();b.Step();
                        Check(b.Kit.Netted>=10,$"a turn begun {beside} m from Bell Bank's mackerel holds {b.Kit.Netted}");
                    }
            }
            finally{Region.Use(RegionId.GullInlet);}
        }

        // An open net held round Bell Bank's mackerel for minutes does not push the rest of their day's course onto the reef.
        static void NetReefClear()
        {
            try
            {
                Region.Use(RegionId.BellBank);
                foreach(int seed in new[]{359,729,1321}) // Days on which it did, before there was a limit.
                {
                    var b=new NetBoat(seed,kind:StockKind.Mackerel);
                    var school=b.W.Grounds.Groups.First(g=>g.Id>0 && g.Species==StockKind.Mackerel);
                    Check(b.Order(NetOrder.Claim),"take winch");b.Pull=true;b.Until(()=>b.Rig.MarkerReady,5000,"back to the marker");
                    b.Pull=false;b.Step(12000); // Four minutes.
                    float driven=school.den.Length(),least=float.MaxValue; // How far the net drove them, and the closest that their middle comes to the reef after that, metres.
                    for(int n=0;n<40000;n++){b.W.Grounds.Advance(V.Zero,0,0);least=MathF.Min(least,BellWater.Map.Bare(school.Center));}
                    Check(driven>20 && least>school.Radius,$"seed {seed}: driven {driven:F0} m, then {least:F0} m from the reef");
                }
            }
            finally{Region.Use(RegionId.GullInlet);}
        }

        // However long and whichever way nets drive the schools of any region, the fish stay where a boat can float and where guests know them.
        static void NetOwnWater()
        {
            try
            {
                foreach(var place in Region.All)
                {
                    Region.Use(place.Id);
                    bool gull=place.Id==RegionId.GullInlet; // Its schools swim home by themselves.
                    for(int turn=0;turn<3;turn++) // The way they are driven: 0 to the nearest shallow water, or else a compass course. Also the seed of the day.
                    {
                        var w=new Watch();w.StartTrip(turn);w.EnableGrounds(turn);var day=w.Grounds;
                        var schools=day.Groups.Skip(1).Where(s=>!s.Bottom && s.Stock>0).ToArray(); // All that a net or a rod can take.
                        var ways=schools.Select(s=>15*(turn>0?Soundings.Unit(turn*120+20):Enumerable.Range(0,16).Select(n=>Soundings.Unit(n*22.5f)).OrderBy(u=>Soundings.Depth(s.den+u*(s.range+30))).First())).ToArray(); // Always 15 m to go.
                        // when: for the message.
                        void Look(string when)
                        {
                            foreach(var s in schools.Where(s=>s.Stock>0))
                            {
                                Check(Soundings.Depth(s.Center)>4,$"{s.Species} {s.Id} of {place.Name} aground {when}, way {turn}");
                                var seen=gull || s.Species==SalmonRun.Kind || Region.Water is NoioBay?s.Species:(StockKind)(byte)place.Rod; // What guests have to see. Herring look like the rod's fish.
                                Check(Banks.Kind(s.Center)==seen,$"guests see another fish than {s.Species} {s.Id} of {place.Name} {when}, way {turn}");
                                Check(!gull || Inlet.Range(s.Center,s.den)<s.range+51,$"{s.Species} {s.Id} of {place.Name} led away {when}");
                                Check(s.Species!=SalmonRun.Kind || Inlet.Range(s.Center,SalmonRun.Stream)>SalmonRun.Closed,"salmon to catch in closed water "+when);
                            }
                        }
                        for(int n=0;n<6000;n++){day.Advance(Away,0,0);for(int k=0;k<schools.Length;k++)NetHaul.Draw(day,schools[k].Id,ways[k]);if(n%50==0)Look("in a net");}
                        Check(gull || schools.All(s=>s.driven.Length()>4) && schools.Count(s=>s.driven.Length()>14)>schools.Length*3/4,"nets hardly move the fish of "+place.Name); // Close to land or to the edge of its water a school may stop.
                        for(int n=gull?46000:0;n<52000;n++){day.Advance(Away,0,0);if(n%250==0)Look("after a net");} // Once round their circuits.
                    }
                }
            }
            finally{Region.Use(RegionId.GullInlet);}
        }

        // Waiting before closing the bottom costs fish, and none of them leave the stock.
        static void NetSlowClose()
        {
            int Set(int wait)
            {
                var b=new NetBoat();b.Ring();b.Step(wait);b.Haul();
                b.Same(0);return b.Kit.Count(Berth.Pocket);
            }
            int quick=Set(0),slow=Set(2500);
            Check(slow<=quick-4,$"quick {quick}, slow {slow}");
        }

        static void NetCutAndSpare()
        {
            var b=new NetBoat();b.Ring();b.Haul();
            b.Order(NetOrder.Release);b.ScoopOne();
            int well=b.Kit.Count(Berth.Well),gone=b.Kit.Count(Berth.Pocket);
            b.Stand(1,NetDrill.Feet);b.Step();
            Check(b.Order(NetOrder.Stop) && b.Order(NetOrder.Cut),"cut");b.Step();
            Check(b.Kit.Phase==HaulPhase.Spare && b.Kit.Count(Berth.Well)==well && b.Kit.Count(Berth.Pocket)==0,"only fish in the water are lost");
            b.Same(gone);
            Check(!b.Order(NetOrder.Claim),"nothing to work yet");
            b.Step(NetHaul.SpareTicks);
            Check(b.Kit.Phase==HaulPhase.Ready && b.Order(NetOrder.Claim) && b.Order(NetOrder.Pay),"spare net");
        }

        // Set after set thrown on deck: the message to guests stops growing, and no fish is lost.
        static void NetMessyDeck()
        {
            var b=new NetBoat();b.Ring();b.Haul();b.Order(NetOrder.Release);b.ScoopOne(false);
            var one=b.Kit.All.First(f=>f.At==Berth.Deck);
            var list=(List<NetHaul.Fish>)b.Kit.All; // Add loose fish directly, as playing five sets would take minutes.
            for(int i=0;i<HaulState.MostLoose+20;i++)list.Add(new NetHaul.Fish{Group=one.Group,Sample=100+i,Kind=one.Kind,At=Berth.Deck,Spot=one.Spot});
            int loose=b.Kit.Count(Berth.Deck);
            Check(HaulState.From(b.Kit,1,0).Write().Length<=HaulState.MostBytes,"message stays within its limit");
            b.Stand(1,WellFeet);Check(b.Kit.Request(2,HaulAct.Pick) && b.Kit.Count(Berth.Deck)<loose,"fish past the limit can still be picked up");
        }

        // Missed tips, dropped armfuls, a guest leaving, a swimmer and lost power.
        static void NetHands()
        {
            var b=new NetBoat();b.Ring();
            Check(!b.Kit.Request(2,HaulAct.Scoop),"nothing to scoop yet");
            b.Pull=true;b.Step(100);
            Check(b.Rig.Drive==NetDrive.Recovering,"hauling");
            b.Kit.SwitchedOff=true;b.Step(2);
            Check(b.Rig.Drive==NetDrive.Brake && !b.Order(NetOrder.Recover),"no power, brake holds");
            b.Kit.SwitchedOff=false;b.Step(2);
            int swimmer=b.W.Join(3);b.W.Crew[swimmer].Mode=Mode.Swim;b.W.Crew[swimmer].Pos=b.Hull.World(new V(6,-1.3f,-6));
            b.Step(2);
            Check(b.Rig.Drive==NetDrive.Brake && !b.Order(NetOrder.Recover) && b.Kit.Overboard,"brake for a swimmer");
            b.W.Leave(3);b.Step(2);b.Haul();
            b.Order(NetOrder.Release);
            b.ScoopOne(false);
            int spilled=b.Kit.Count(Berth.Deck);
            Check(spilled>0 && spilled<=2,"off-centre tip spills "+spilled);b.Same(0);

            // The words and keys a guest gets come from the packet alone.
            var seen=HaulState.Read(HaulState.From(b.Kit,9,4).Write());
            Check(seen.Tick==9 && seen.Sea==4 && seen.OnDeck.Count==spilled && seen.Pocket==b.Kit.Count(Berth.Pocket) &&
                seen.InWell==b.Kit.Count(Berth.Well),"guest copy");
            FishMark[] Marks(Berth at)=>b.Kit.All.Where(f=>f.At==at).OrderBy(f=>f.Kind!=MarketFish.Herring).Select(b.Kit.Mark).ToArray();
            Check(Marks(Berth.Well).Select((m,i)=>m.Bits==seen.Mark(Berth.Well,i).Bits).All(same=>same) &&
                Marks(Berth.Pocket).Select((m,i)=>m.Bits==seen.Mark(Berth.Pocket,i).Bits).All(same=>same) &&
                Marks(Berth.Deck).SequenceEqual(seen.OnDeck.Select(f=>f.Mark)),"a guest sees every fish at its size");
            // The largest message still reaches guests whole.
            var most=HaulState.From(b.Kit,9,4);
            while(most.OnDeck.Count<HaulState.MostLoose)most.OnDeck.Add(new HaulState.Loose{Kind=MarketFish.Herring,Spot=WellFeet});
            Check(most.Write().Length<=HaulState.MostBytes && HaulState.Read(most.Write()).OnDeck.Count==HaulState.MostLoose,"largest guest copy");
            var look=b.W.Crew[1];look.Yaw=270;look.Pitch=40;
            string words=HaulGuide.Find(look,seen,1,0,true,out var use,out var take,out _);
            Check(words!=null && take==HaulAct.Take && use!=HaulAct.None,"prompt at the well: "+words);

            Check(b.Kit.Request(2,HaulAct.Pick),"pick up spilled fish");b.Step();
            int held=b.Kit.Held(1);
            Check(held>0,"in hand");
            b.W.Leave(2);b.Step();
            Check(b.Kit.Count(Berth.Held)==0 && b.Kit.Count(Berth.Deck)>=held,"a guest who leaves drops their fish");b.Same(0);
            Check(!b.Kit.Request(2,HaulAct.Pick),"gone");
            b.Kit.Loads((p,kg)=>Check(kg>0 && kg<200 && Deck.Supported(new V(p.X,0,p.Z)),"weight on deck"),false);
        }

        // Rod boxes and net boxes share six pads. With none left the crew can still empty the net and go home.
        static void NetFullBoxes()
        {
            var b=new NetBoat();b.W.IceOpen=true;b.Ring();b.Haul();b.Order(NetOrder.Release);
            b.W.Fishing.Hold.Slots=5; // Pads already used by rod boxes.
            int start=b.Kit.Count(Berth.Pocket);
            Check(b.Kit.Room(MarketFish.Herring)==4,"one pad left");
            b.ScoopOne();b.Stand(1,WellFeet);Check(b.Kit.Request(2,HaulAct.Take),"take");
            int first=b.Kit.Held(1);
            b.Stand(1,ChestFeet);Check(b.Kit.Request(2,HaulAct.Ice),"ice");
            b.Pack();
            Check(b.Kit.Full && b.Kit.Boxes==1,"boxes full");
            b.Stand(1,WellFeet);b.Kit.Request(2,HaulAct.Scoop); // The host allows it. The prompt offers to let the fish go instead.
            while(b.Kit.Count(Berth.Scoop)>0)
            {
                b.Until(()=>b.Kit.Lift==NetHaul.LiftTicks && MathF.Abs(b.Kit.Sway)<=NetHaul.Steady,900,"steady");
                Check(b.Kit.Request(2,HaulAct.Tip) && b.Kit.Request(2,HaulAct.Take),"tip and take");
                b.Stand(1,ChestFeet);Check(!b.Kit.Request(2,HaulAct.Ice) && b.Kit.Request(2,HaulAct.Toss),"throw back");
            }
            b.Stand(1,WellFeet);
            if(b.Kit.Count(Berth.Pocket)>0)Check(b.Kit.Request(2,HaulAct.Open),"let the rest go");
            b.Step();
            Check(start>=first && b.Kit.All.Count==0 && b.Rig.Keep==0,"net can come home");
        }

        // Net fish of every size lie inside the tray and under its cover, and the crew's ice does not hide them.
        static void NetTray()
        {
            foreach(var kind in new[]{MarketFish.Herring,MarketFish.Mackerel,MarketFish.Pollock,MarketFish.Salmon,MarketFish.Cod})
                foreach(float size in new[]{FishMark.Least,1,FishMark.Most})foreach(bool iced in new[]{false,true})for(int i=0;i<4;i++)
                {
                    float length=FishMark.Length(kind)*.01f*size;string what=$"{kind} {size}, iced {iced}, {i}";
                    V at=IceStation.NetFish(i,kind,length,size,iced,out float grow);
                    float half=WellPile.Half(kind)*size*grow; // Half its thickness as drawn, metres.
                    Check(length*grow<=.801f && MathF.Abs(at.X)+.145f*length*grow<=IceStation.Inside/2+.001f,"inside the walls: "+what);
                    Check(at.Y-half>=-.042f && at.Y+half<.121f && (!iced || at.Y+half>IceStation.Flakes),"between bottom and cover: "+what);
                }
        }
        // Four pads hold rod boxes. The net takes only the other two, or the buyer would refuse the catch. A box in the chest takes no fifth fish and no other kind.
        static void NetIceRush()
        {
            var b=new NetBoat();b.W.IceOpen=true;b.Ring();b.Haul();b.Order(NetOrder.Release);b.W.Fishing.Hold.Slots=4;
            var hold=new CommercialHold(1,6);b.Commit=box=>hold.Transfer(1,hold.Revision,b.W.Fishing.Hold.Clock,4,box);
            CatchHold Tub()=>b.W.Fishing.Hold;
            for(int n=0;n<6 && !b.Kit.Full;n++) // Armfuls.
            {
                b.ScoopOne();b.Stand(1,WellFeet);Check(b.Kit.Request(2,HaulAct.Take),"take");
                b.Stand(1,ChestFeet);b.Kit.Request(2,HaulAct.Ice);
                Check(b.Kit.Tub<=4 && b.Kit.Tub==b.Kit.Count(Berth.Iced) && b.Kit.All.Where(f=>f.At==Berth.Iced).All(f=>f.Kind==Tub().Net && f.Ice<0),"one kind in the tub, without ice yet");
                Check(!Tub().Room && !b.W.Fishing.CanLift && Tub().CurrentCents==0,"no rod fish among them, and the net's fish are paid by weight only once");
                if(b.Kit.Held(1)>0)Check(!b.Kit.Request(2,HaulAct.Ice),"no fifth fish");
                var fresh=Enumerable.Range(0,Tub().Count).Select(k=>Tub().Mark(k).Bits).OrderBy(x=>x).ToArray(); // What every screen draws in the tub.
                Check(fresh.SequenceEqual(b.Kit.All.Where(f=>f.At==Berth.Iced).Select(f=>b.Kit.Mark(f).Bits).OrderBy(x=>x)),"each at its size");
                b.Kit.SetDown(1);b.Pack();
            }
            Check(b.Kit.Full && b.Kit.Boxes==2 && Tub().Slots==4 && Tub().ReservedSlots==2,"two boxes, then no more");
            Check(b.Kit.Count(Berth.Iced)==0 && hold.Used==2,"all of it can be sold");
        }

        // Five places taken, three herring in the sixth box and a fourth iced in the day's last tick. The full box is paid once.
        // In the game an armful is iced by a request, which comes between two ticks, so inside the last one this is a check of the rules only.
        static void NetLastTick()
        {
            // inside: iced after the crew's last tick, instead of just before it. early: part-full boxes are closed as the last tick starts, as they once were.
            foreach(var (inside,early) in new[]{(false,false),(true,false),(true,true)})
            {
                string file=Path.Combine(Path.GetTempPath(),"Minnow-"+Guid.NewGuid().ToString("N")); // The company's save.
                try
                {
                    var p=new Payday(Company.Test(),b=>PortCodec.Save(file,b),1);p.Join(Guid.NewGuid(),"A",1);
                    Check(p.TestGear(Installation.Net,true) && p.Depart(1,p.Book.Revision),"sails "+p.Error);
                    var b=new NetBoat();b.W.IceOpen=true;b.Ring();b.Haul();b.Order(NetOrder.Release);
                    b.W.Fishing.Hold=RodLoad(5).Hold;               // Five boxes of rod fish.
                    b.W.Fishing.Hold.Clock=Harbor.DayTicks-3000;    // The last minute of the day.
                    b.Stand(1,WellFeet);Check(b.Kit.Request(2,HaulAct.Scoop),"scoop");
                    b.Until(()=>b.Kit.Lift==NetHaul.LiftTicks && MathF.Abs(b.Kit.Sway)>NetHaul.Steady && MathF.Abs(b.Kit.Sway)<=.3f,900,"swinging a little");
                    Check(b.Kit.Request(2,HaulAct.Tip) && b.Kit.Count(Berth.Deck)==1 && b.Kit.Request(2,HaulAct.Take) && b.Kit.Held(1)==3,"three in hand, one on deck");
                    b.Stand(1,ChestFeet);Check(b.Kit.Request(2,HaulAct.Ice),"three in the tub");
                    b.Stand(1,b.Kit.All.First(f=>f.At==Berth.Deck).Spot);Check(b.Kit.Request(2,HaulAct.Pick),"the fourth");
                    int Worth(Berth at)=>b.Kit.All.Where(f=>f.At==at).Sum(f=>FishMark.Worth(Prices.Of(f.Kind,Prices.Now),f.Size)); // Cents for the fish there.
                    int four=Harbor.Price(Worth(Berth.Iced)+Worth(Berth.Held),true),three=Harbor.Price(Worth(Berth.Iced),true); // Dollars for the box at the late price, with and without the fourth.
                    b.Stand(1,ChestFeet);
                    while(Harbor.DayTicks-p.Left<b.W.Fishing.Hold.Clock)p.Tick(default);
                    void Stow(bool seal)=>b.Kit.Stow(box=>p.TransferCargo(p.Book.Generation,p.HoldRevision,ref b.W.Fishing,box),seal);
                    bool iced=false,over=false; // iced: the fourth herring got into the box. over: the day has ended.
                    while(!over)
                    {
                        bool last=p.Left==1; // This is tick 63,000.
                        if(last && !inside)iced=b.Kit.Request(2,HaulAct.Ice);
                        Stow(early && last);b.Step();
                        if(last && inside)iced=b.Kit.Request(2,HaulAct.Ice);
                        over=p.Tick(b.W.Fishing,Loss.None,()=>{Stow(true);return b.W.Fishing;});
                    }
                    int box=p.Book.Last.Gross-Harbor.Secured(b.W.Fishing.Hold,true); // Dollars for the sixth box.
                    string what=$"iced inside the tick {inside}, closed early {early}: ${box}";
                    Check(p.Book.Last.Ticks==Harbor.DayTicks && p.Book.Last.Late && b.Kit.Boxes==1 && iced==!early,"one sixth box, "+what);
                    Check(box==(early?three:four),what+$" of {three} or {four}");
                    Check(p.Pay(1,p.Book.Revision,new[]{0}),"paid "+p.Error);
                    var back=PortCodec.Load(file); // The same company, opened again.
                    Check((back.Last.Gross,back.Banked,back.Cash)==(p.Book.Last.Gross,p.Book.Banked,p.Book.Cash) && back.Cash==200+back.Last.Gross,"the same after a reload, "+what);
                }
                finally {foreach(string end in new[]{"",".lock",".new"})File.Delete(file+end);}
            }
        }

        // Herring come with the net only. Rods cannot catch them, and mackerel stay as they were.
        static void NetHerringStock()
        {
            foreach(int seed in new[]{7,41,83})
            {
                var plain=new Population(seed);var net=Population.WithHerring(seed);
                for(int i=0;i<plain.Groups.Length;i++)
                    Check(plain.Groups[i].Stock==net.Groups[i].Stock && plain.Groups[i].Center==net.Groups[i].Center,"rod fish unchanged");
                var herring=net.Groups.Skip(plain.Groups.Length).ToArray();
                Check(herring.Length==HerringGround.All.Length && herring.All(g=>g.Species==StockKind.Herring),"herring placed");
                for(int t=0;t<20000;t++)net.Advance(Harbor.Berth,0,0);
                for(int i=0;i<herring.Length;i++)
                {
                    var g=herring[i];
                    Check(Soundings.Suitable(g.Center,1) && Inlet.Range(g.Center,HerringGround.All[i].Point)<HerringGround.Width+12,"herring keep to their ground "+i);
                    Check(net.Patch(g.Center)!=g.Id && net.Dip(g.Center,0,1,net.NextRodOperation())!=g.Id,"rods cannot take herring");
                }
            }
            var w=new Watch();w.Join(1);w.FitNet(true);w.EnableGrounds(7);
            Check(w.Grounds.Groups.All(g=>g.Species!=StockKind.Herring),"plain winch practice has no herring");
        }

        // Buying the net, choosing between it and the longline, selling herring and reloading the save.
        static void NetPurchase()
        {
            string file=Path.Combine(Path.GetTempPath(),"Minnow-"+Guid.NewGuid().ToString("N"));
            try
            {
                var host=Guid.NewGuid();var mate=Guid.NewGuid();
                Payday.CreateTestCompany(file,host,"Skipper");
                Payday p=null;
                void Resume(){p=new Payday(PortCodec.Load(file),b=>PortCodec.Save(file,b),1);p.Join(host,"Skipper",1);p.Join(mate,"Guest",2);p.Choose(1,p.Book.Revision,true,0);}
                bool Buy(Installation item)=>p.PurchaseFit(1,p.Book.Revision,p.Book.Generation,item,Commercial.Cost(item),x=>true);
                Resume();
                int cash=p.Book.Cash;
                Check(Commercial.Cost(Installation.Net)==600 && !Commercial.Allowed(Installation.Net,0,x=>false),"600 dollars after the first contract");
                Check(p.Book.Trade.Fit(RailKit.Net)==RailKit.None && Buy(Installation.Net) && !Buy(Installation.Net) && p.Book.Cash==cash-600,"bought once");
                Resume();
                Check(p.Book.Trade.Fit(RailKit.None)==RailKit.Net && p.Book.Trade.Fit(RailKit.Longline)==RailKit.Net,"net fitted after a reload");
                Check(Buy(Installation.LineKit) && p.Book.Trade.Fit(RailKit.None)==RailKit.Longline,"newest kit by default");
                Check(p.Book.Trade.Fit(RailKit.Net)==RailKit.Net,"captain's choice");
                p.Book.Rail=RailKit.Net;
                Check(PortCodec.ReadReport(PortCodec.Report(p.Book)).Rail==RailKit.Net,"guests see the choice");
                Check(p.Depart(1,p.Book.Revision),"second contract");
                var f=default(Fishery);
                Check(p.TransferCargo(p.Book.Generation,p.HoldRevision,ref f,LoadBoxes(1,MarketFish.Herring)),"land herring");
                ReturnToBuyer(p);
                Check(p.Bell(1,p.Book.Generation,p.Book.Lines,Dock(),f) && p.Book.Last.Gross==150 && p.Pay(1,p.Book.Revision,new[]{0,0}),"a box of herring sells for 150 dollars");
                Resume();
                Check(p.Book.Last.Audit.Count==4 && p.Book.Trade.Owns(Installation.Net),"receipt reloads");
            }
            finally {File.Delete(file);File.Delete(file+".lock");}
        }
    }
}
