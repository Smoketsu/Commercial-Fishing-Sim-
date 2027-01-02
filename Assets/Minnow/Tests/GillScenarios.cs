using System;
using System.Linq;
using V=System.Numerics.Vector3;
using Q=System.Numerics.Quaternion;

namespace Minnow
{
    // Fishing with the gillnet: setting it, what swims into it, the seal, hauling with one or two people, and what the buyer pays.
    // The hull is a stand-in for Unity's: it moves level with the sea, with the drag, turning and rudder of Vessel.cs.
    public static partial class Scenarios
    {
        static readonly V GillFeet=new V(-1.05f,0,-3.0f); // Between the hauler and the well, in reach of both. Deck metres.
        sealed class GillBoat
        {
            public readonly Watch W=new Watch();
            public readonly GillRig Rig;
            public Frame Hull;
            public readonly Command[] Keys=new Command[6];
            public int Tick;
            public int Silent=-1;                            // Crew slot whose commands do not arrive, or -1.
            public Func<CargoItem[],bool> Commit;            // Books a latched box. Without it boxes are only counted.
            public void Pack(int slot)=>PackNet(W,slot,()=>{Rig.Step(Hull,Keys);Rig.Stow(Commit,false);});
            public Action Script;                            // Runs before every tick when set.
            V speed;                                         // Metres a second.
            float heading,turn;                              // Radians, and radians a second.
            public GillState Seen=>GillState.Read(GillState.From(Rig,W.Grounds.Tick+1,0).Write()); // What a guest is sent.
            // kind: the fish to go for. off: metres from the middle of its school to where the boat starts, on the south side, heading north.
            public GillBoat(int crew,StockKind kind=StockKind.Cod,float off=33,int seed=83)
            {
                for(ulong id=1;id<=(ulong)crew;id++)W.Join(id);
                Check(W.FitGill(true) && W.Fitted==RailKit.Gill,"gear fits");
                W.EnableGrounds(seed);W.IceOpen=true;
                var school=School(kind);
                Hull=new Frame(school.Center+new V(0,.8f,-off),Q.Identity,V.Zero,V.Zero,school.Center);
                Rig=new GillRig(W);Run(1);
            }
            public Population.School School(StockKind kind)=>W.Grounds.Groups.First(g=>g.Id>0 && g.Species==kind);
            public void Run(int ticks)
            {
                while(ticks-->0)
                {
                    Tick++;Script?.Invoke();
                    for(int i=0;i<6;i++)Keys[i].Seq=i==Silent?0:Tick;
                    const float dt=Motor.Dt,mass=6400;
                    var way=Q.CreateFromAxisAngle(V.UnitY,heading);
                    V ahead=V.Transform(V.UnitZ,way),right=V.Transform(V.UnitX,way);
                    float surge=V.Dot(speed,ahead),sway=V.Dot(speed,right);
                    V arm=V.Transform(GillGear.Guide,way);
                    speed+=(ahead*(W.Throttle*13900/mass+Hydro.Drag(surge))-right*(sway*(1.3f+.4f*MathF.Abs(sway)))+Rig.Pull/mass)*dt;
                    float moment=(arm.Z*Rig.Pull.X-arm.X*Rig.Pull.Z)/mass/11.9f; // The net turns her too.
                    turn+=(W.Rudder*surge/14.3f*.6f+moment-(.6f+.5f)*turn)*dt;heading+=turn*dt;
                    var next=new Frame(Hull.Origin+speed*dt,Q.CreateFromAxisAngle(V.UnitY,heading),speed,V.UnitY*turn,Hull.Origin);
                    Rig.Stow(Commit,false); // As the host does every tick, before the clocks move on.
                    W.Tick(Keys,Hull,next,sea);Hull=next;Rig.Step(Hull,Keys);
                }
            }
            public void Until(Func<bool> done,int limit,string what){for(int i=0;i<limit && !done();i++)Run(1);Check(done(),what);}
            public void Stand(int slot,V at){W.Crew[slot].Board(at);Keys[slot]=new Command();}
            public bool Do(int slot,GillAct act)=>Rig.Request((ulong)slot+1,act,Hull);
            public void Helm(int slot){Keys[slot]=default;W.Crew[slot].Board(Deck.Pilot);W.Act(slot,ActionKey.Use,Hull);Check(W.Pilot==(ulong)slot+1,"takes the wheel");}
            public void Go(int slot,float knots){float now=V.Dot(Hull.Velocity,Hull.Direction(V.UnitZ))*1.9438f;Keys[slot].Z=Math.Clamp((knots-now)*.3f-(W.Throttle-knots*.05f),-1,1);}
            // Crew 1 throws the first end, steers north over the school and lets the second anchor go by itself.
            public void Set()
            {
                Stand(0,GillFeet);Check(Do(0,GillAct.Throw) && !Do(0,GillAct.Throw),"first marker");
                Helm(0);Script=()=>Go(0,4);
                Until(()=>Rig.Stage==GillStage.Fishing,3000,"the net runs out");
                Check(Rig.Count==GillRig.Panels+1,"all of it, "+Rig.Count);Script=null;
            }
            // One person at the rail does everything, from what the screen says.
            public void HaulAlone(int slot)
            {
                Stand(slot,GillFeet);Check(Do(slot,GillAct.Hook),"hook");
                Script=()=>
                {
                    var s=Seen;
                    if(s.Held(slot,out _)>0){W.Crew[slot].Board(ChestFeet);Keys[slot].Keys=0;if(Tick%25==0){Do(slot,GillAct.Ice);if(Rig.Held(slot)>0 || Rig.Tub==4)Pack(slot);if(Rig.Held(slot)==0)W.Crew[slot].Board(GillFeet);}return;}
                    string words=GillGuide.Find(W.Crew[slot],s,slot,Hull,W.Cargo,true,out var use,out var take,out _,out _);
                    Keys[slot].Keys=words!=null && words.Contains("LMB")?Buttons.Reel:0;
                    if(Tick%15!=0)return;
                    if(use==GillAct.Pull)Do(slot,use);
                    else if(take!=GillAct.None && s.Count(Berth.Well)>=4)Do(slot,take);
                };
                Until(()=>Rig.Stage==GillStage.Aboard && Rig.Tally(Berth.Scoop)==0,60000,"the net comes home");
                Keys[slot].Keys=0;Script=null;
            }
        }
        // Setting: where it may go, how fast it runs out, one end to the other, and that nothing else fits beside it.
        static void GillSet()
        {
            var full=new Watch();
            Check(full.FitGill(true) && !full.FitLine(true) && !full.FitNet(true) && !full.FitSquid(true) && !full.FitTuna(true) && full.FitGill(false) && full.FitLine(true) && !full.FitGill(true),"one kit at the rail");
            Check(Rigging.Masked(RailKit.Gill,1) && Rigging.Masked(RailKit.Gill,2) && Enumerable.Range(0,6).Count(n=>Rigging.Masked(RailKit.Gill,n))==2,"four rods stay in reach");
            foreach(V feet in new[]{GillFeet,Deckhand.NetFeet})
                Check(!GillGear.Blocked(feet,1.8f) && GillGear.AtRail(feet) && GillGear.AtPen(feet),"one place to stand for the hauler and the fish");
            Check(!GillGear.Blocked(ChestFeet,1.8f) && !GillGear.AtRail(ChestFeet),"the ice chest is clear of it");

            var b=new GillBoat(1);var sea0=b.Hull;
            b.Hull=Dock();b.Stand(0,GillFeet);Check(!b.Do(0,GillAct.Throw),"no net in the harbor");b.Hull=sea0;
            b.Set();
            for(int i=0;i<GillRig.Panels;i++)Check(MathF.Abs(Inlet.Range(b.Rig.Node(i),b.Rig.Node(i+1))-GillRig.Pitch)<.01f,"a net does not stretch");
            Check(Inlet.Range(b.Rig.Node(0),b.Rig.Node(GillRig.Panels))>58,"it stands in a line");
            b.Script=()=>b.Go(0,0);b.Run(3000);b.Script=null;
            for(int i=0;i<b.Rig.Count;i++)Check(MathF.Abs(b.Rig.Node(i).Y+Soundings.Depth(b.Rig.Node(i)))<.01f,"it stands on the bottom");
            Check(b.Rig.Pull==V.Zero,"the boat is free");

            // Too fast: the net holds her back, and is never pulled out faster than it runs.
            b=new GillBoat(1);b.Stand(0,GillFeet);b.Do(0,GillAct.Throw);b.Helm(0);bool rushed=false;int from=b.Tick;
            b.Script=()=>{b.Keys[0].Z=1;rushed|=b.Rig.Rushed;Check(b.Rig.Pull.Length()<=GillRig.MostPull+1,"the pull has a limit");};
            b.Until(()=>b.Rig.Stage==GillStage.Fishing,3000,"it runs out all the same");
            Check(rushed && (b.Tick-from)*Motor.Dt>=GillRig.Length/GillRig.Run-1,$"never faster than it can, {(b.Tick-from)*Motor.Dt:F0} s");

            // Half a net is enough.
            b=new GillBoat(2);b.Stand(1,GillFeet);b.Do(1,GillAct.Throw);b.Helm(0);b.Script=()=>b.Go(0,4);
            b.Until(()=>b.Rig.Count>4,2000,"some of it");Check(!b.Do(1,GillAct.Anchor),"too little net");
            b.Until(()=>b.Rig.Count>GillRig.Panels/2,2000,"half of it");Check(b.Do(1,GillAct.Anchor) && b.Rig.Stage==GillStage.Fishing,"the second anchor by hand");
        }
        // A good set at each ground it is meant for, and one that misses.
        static void GillCatch()
        {
            void Soak(RegionId place,StockKind kind,float miss,int least,int most)
            {
                Region.Use(place);
                try
                {
                    var b=new GillBoat(1,kind);
                    b.Hull=new Frame(b.Hull.Origin+V.UnitX*miss,b.Hull.Rotation,V.Zero,V.Zero,b.Hull.Origin);
                    b.Set();b.Hull=new Frame(b.Rig.Node(10)+V.UnitX*15,b.Hull.Rotation,V.Zero,V.Zero,b.Hull.Origin);b.Script=()=>b.Go(0,0);
                    b.Run(12000);                    // Four minutes.
                    int n=b.Rig.All.Count;
                    Console.WriteLine($"      {place} {kind} {miss} m off: {n} fish in four minutes, {Soundings.Depth(b.Rig.Node(10)):F0} m deep");
                    Check(n>=least && n<=most && n==b.Rig.Struck && n==b.W.Grounds.Captured,$"{n} {kind} at {place}");
                    int other=b.Rig.All.Count(f=>f.Kind!=(MarketFish)(byte)kind);        // Cod that live near the pollock.
                    Check(n-other>=least && (other==0 || kind==StockKind.Pollock) && b.Rig.All.All(f=>f.At==Berth.Pocket && f.Arc>=0 && f.Arc<=GillRig.Length) &&
                        b.Rig.All.Select(f=>(f.Group,f.Sample)).Distinct().Count()==n,"every fish once");
                }
                finally{Region.Use(RegionId.GullInlet);}
            }
            Soak(RegionId.GullInlet,StockKind.Cod,0,6,GillRig.MostFish);Soak(RegionId.NeedleSound,StockKind.Cod,0,6,GillRig.MostFish);
            Soak(RegionId.GullInlet,StockKind.Pollock,0,3,GillRig.MostFish);
            Soak(RegionId.GullInlet,StockKind.Cod,60,0,0);
            Check(GillRig.Kinds.All(k=>k!=MarketFish.Halibut),"halibut are too wide for the mesh");
        }
        // One person sets, waits, hauls, picks and ices. Every fish ends in a box, and the net lies in its bin again.
        static void GillAlone()
        {
            var b=new GillBoat(1);b.Set();b.Script=()=>b.Go(0,0);b.Run(12000);
            b.Until(()=>Harbor.Speed(b.Hull)<1,1000,"stopped");b.Script=null;
            Check(b.Seen.Hookable(b.Hull)==1,"the second marker is beside her");
            int caught=b.Rig.All.Count,from=b.Tick;
            var books=new CommercialHold(1,6);       // The company's books.
            b.Commit=box=>books.Transfer(1,books.Revision,b.W.Fishing.Hold.Clock,0,box);b.HaulAlone(0);
            float took=(b.Tick-from)*Motor.Dt;       // Seconds.
            Console.WriteLine($"      {caught} fish hauled and picked by one person in {took:F0} s");
            Check(took>70 && took<240,"a haul takes a few minutes at most");
            while(b.Rig.Tally(Berth.Well)>0)
            {
                b.Stand(0,GillFeet);Check(b.Do(0,GillAct.Take) && !b.Do(0,GillAct.Take),"an armful");
                b.Stand(0,ChestFeet);Check(b.Do(0,GillAct.Ice),"in the tub");
                if(b.Rig.Held(0)>0){Check(!b.Do(0,GillAct.Ice) && b.Do(0,GillAct.Drop),"no fifth fish");}
                if(b.Rig.Tub==4)b.Pack(0);
            }
            Check(b.Rig.Iced(0)==caught && b.Rig.Boxes==caught/4 && books.Aboard==caught/4*4,"full boxes only");
            b.Rig.Stow(b.Commit,true);
            Check(books.Aboard==caught && b.Rig.All.Count==0 && b.Rig.Boxes==(caught+3)/4 && b.W.Fishing.Hold.ReservedSlots==b.Rig.Boxes,"every fish in the books");
            b.Stand(0,GillFeet);b.Hull=new Frame(b.School(StockKind.Cod).Center+V.UnitY*.8f,Q.Identity,V.Zero,V.Zero,b.Hull.Origin);Check(b.Do(0,GillAct.Throw),"set it again");
        }
        // The hauler waits when nobody picks, the pen fills up, and a net that is left goes back out.
        static void GillRail()
        {
            GillBoat Soaked(){var a=new GillBoat(2,seed:84);a.Set();a.Script=()=>a.Go(0,0);a.Run(15000);a.Until(()=>Harbor.Speed(a.Hull)<1,1000,"stopped");a.Stand(1,GillFeet);return a;}
            var b=Soaked();int caught=b.Rig.All.Count;Check(caught>GillRig.RailHolds+2,"enough fish, "+caught);
            Check(b.Do(1,GillAct.Hook) && !b.Do(1,GillAct.Hook),"hook");
            Check(b.Rig.All.All(f=>f.Arc<=GillRig.Length && f.Arc>=0),"measured from the hooked end");
            b.Script=()=>{b.Go(0,0);b.Keys[1].Keys=Buttons.Reel;};
            b.Until(()=>b.Rig.Jammed,9000,"too many fish at the rail");float stop=b.Rig.Hauled;b.Run(100);
            Check(b.Rig.Hauled==stop && b.Rig.Tally(Berth.Scoop)==GillRig.RailHolds && !b.Do(1,GillAct.Unhook),"it waits there");
            int tugs=0;while(b.Rig.Tally(Berth.Well)==0){Check(b.Do(1,GillAct.Pull),"a pull");tugs++;if(b.Rig.Tally(Berth.Well)==0)b.Run(GillRig.TugGap);}
            Check(tugs>=2 && tugs<=4,"a few pulls each, "+tugs);b.Run(5);Check(!b.Rig.Jammed,"the net runs again");
            b.W.Crew[1].Board(new V(0,0,1.5f));b.Run(20);stop=b.Rig.Hauled;b.Run(20);Check(b.Rig.Hauled==stop,"nobody at the hauler");
            b.W.Crew[1].Board(GillFeet);b.Rig.SwitchedOff=true;b.Run(20);Check(b.Rig.Hauled==stop && !b.Seen.Powered,"no power");b.Rig.SwitchedOff=false;

            // Pulled away with the engine, the net runs back out and comes off the hook. Fish that were already aboard stay.
            int aboard=b.Rig.Tally(Berth.Scoop)+b.Rig.Tally(Berth.Well);
            b.Script=()=>b.Keys[0]=new Command{Z=1};b.Helm(0);
            b.Until(()=>b.Rig.Stage==GillStage.Fishing,9000,"it comes off the hook");
            Check(b.Rig.Tally(Berth.Scoop)+b.Rig.Tally(Berth.Well)==aboard && b.Rig.Count==GillRig.Panels+1,"nothing is lost");

            // The hook is let go before any net is in.
            b=Soaked();b.Do(1,GillAct.Hook);b.Keys[1].Keys=Buttons.Reel;b.Run(50);Check(b.Rig.Hauled>0 && b.Do(1,GillAct.Unhook) && b.Rig.Stage==GillStage.Fishing,"let go");
        }
        // What must never happen to a catch when two people work at once, one of them drops out, or the chest is shut.
        static void GillLoss()
        {
            var b=new GillBoat(3);
            // Puts fish straight into the rig. n: how many. at, seat, arc: as in GillRig.Fish.
            var all=(System.Collections.Generic.List<GillRig.Fish>)typeof(GillRig).GetField("fish",System.Reflection.BindingFlags.Instance|System.Reflection.BindingFlags.NonPublic).GetValue(b.Rig);
            int made=0;                              // Fish made so far, so that each is another one.
            void Put(int n,Berth at,int seat=0,float arc=0){for(int i=0;i<n;i++,made++)all.Add(new GillRig.Fish{Group=1+made/32,Sample=made%32,Lot=made+1,Kind=MarketFish.Cod,At=at,Seat=at==Berth.Scoop?i:seat,Arc=arc,Tugs=1,Air=0});}

            // A shut chest, or one that filled up after the words were read: putting down keeps the fish. Only throwing back loses them.
            ref var hold=ref b.W.Fishing.Hold;
            Put(4,Berth.Held);b.Stand(0,ChestFeet);b.W.IceOpen=false;hold.Slots=GillRig.MaxBoxes;b.Run(1);
            Check(b.Rig.Room(MarketFish.Cod)==0 && b.Rig.Held(0)==4,"no box left");
            Check(!b.Do(0,GillAct.Toss) && b.Do(0,GillAct.Drop) && b.Rig.Tally(Berth.Well)==4,"nothing is thrown away at a shut chest");
            b.Stand(0,GillFeet);b.Do(0,GillAct.Take);b.Stand(0,ChestFeet);b.W.IceOpen=true;
            Check(b.Do(0,GillAct.Drop) && b.Rig.Tally(Berth.Well)==4,"nor at an open one by putting it down");
            b.Stand(0,GillFeet);b.Do(0,GillAct.Take);b.Stand(0,ChestFeet);hold.Slots=0;
            Check(!b.Do(0,GillAct.Toss) && b.Rig.Held(0)==4,"nor while there is room");hold.Slots=GillRig.MaxBoxes;
            // A crewmate takes the last room between reading the words and pressing the key: G still puts the fish down, and only X throws them back.
            string Words(out GillAct g,out GillAct x)=>GillGuide.Find(b.W.Crew[0],b.Seen,0,b.Hull,b.W.Cargo,true,out _,out _,out g,out x);
            hold.Slots=0;Check(Words(out var g,out var x).EndsWith("G  Put down") && x==GillAct.None,"there is room");
            hold.Slots=GillRig.MaxBoxes;Check(Words(out g,out x).EndsWith("X  Throw back") && g==GillAct.Drop && x==GillAct.Toss,"now there is none");
            Check(b.Do(0,g) && b.Rig.Tally(Berth.Well)==4,"G keeps every fish");
            b.Stand(0,GillFeet);b.Do(0,GillAct.Take);b.Stand(0,ChestFeet);Check(b.Do(0,x) && all.Count==0,"X throws them back");hold.Slots=0;

            // One carries four while another fills the pen again. Whoever then falls in finds a place for the fish.
            Put(8,Berth.Well);Put(4,Berth.Scoop);b.Stand(0,GillFeet);b.Stand(1,GillFeet);b.Run(GillRig.TugGap);
            Check(b.Do(0,GillAct.Take) && !b.Do(1,GillAct.Pull) && b.Rig.PenFull && b.Seen.PenFull,"carried fish keep their place");
            GillGuide.Find(b.W.Crew[1],b.Seen,1,b.Hull,b.W.Cargo,true,out var use,out _,out _,out _);Check(use==GillAct.None,"and the words agree");
            string Tip()=>GillGuide.Step(b.Seen,1,false,true,b.Hull,true);
            Check(Tip()=="Ice the carried fish first","and the tip, with the net aboard");
            foreach(var f in all)if(f.At==Berth.Scoop && f.Seat==0)f.Head=true;
            Check(Tip()=="Throw the head away" && b.Do(1,GillAct.Pull) && all.Count==11,"a head needs no place");
            Check(!b.Do(1,GillAct.Pull),"a whole fish does");b.Stand(0,ChestFeet);Check(b.Do(0,GillAct.Ice) && b.Do(1,GillAct.Pull) && b.Rig.Tally(Berth.Well)==5,"and it comes free once four are iced");
            all.Clear();Put(8,Berth.Well);Put(4,Berth.Scoop);b.Stand(0,GillFeet);b.Run(1);b.Do(0,GillAct.Take);
            b.W.Leave(1);b.Run(1);Check(b.Rig.Tally(Berth.Well)==GillRig.PenHolds && b.Rig.Tally(Berth.Scoop)==4,"the pen never overflows");

            // Another player takes the slot between two ticks.
            Check(b.W.Join(1)==0,"back again");b.Stand(0,GillFeet);b.Run(1);b.Do(0,GillAct.Take);Check(b.Rig.Held(0)==4,"an armful");
            b.W.Leave(1);Check(b.W.Join(9)==0,"the same slot");b.Stand(0,GillFeet);
            Check(!b.Rig.Request(9,GillAct.Drop,b.Hull),"no order with another's fish");b.Run(1);
            Check(b.Rig.Held(0)==0 && b.Rig.Tally(Berth.Well)==GillRig.PenHolds,"a new player starts with empty arms");
            all.Clear();b.W.Leave(9);b.W.Join(1);b.Run(1);

            // A guest whose commands stop coming lets go of the hauler.
            b.Set();b.Script=()=>b.Go(0,0);b.Until(()=>Harbor.Speed(b.Hull)<1,2000,"stopped");b.Stand(1,GillFeet);all.Clear();
            Check(b.Do(1,GillAct.Hook) && b.Rig.Turned && b.Seen.Turned,"the second marker, and every screen knows it");
            b.Keys[1].Keys=Buttons.Reel;b.Run(50);float stop=b.Rig.Hauled;Check(stop>0,"hauling");
            b.Silent=1;b.Run(50);Check(b.Rig.Hauled<=stop && b.Rig.Speed==0,"no news, no hauling");b.Silent=-1;b.Run(5);Check(b.Rig.Speed>0,"and on again");

            // A fish at the very end of the net, while the rail is full.
            all.Clear();Put(4,Berth.Scoop);Put(1,Berth.Pocket,0,GillRig.Length);
            b.Until(()=>b.Rig.Jammed,30000,"it waits");b.Run(10);
            Check(b.Rig.Stage==GillStage.Hauling && b.Rig.Tally(Berth.Pocket)==1,"the net is not home without it");
            Check(b.Do(1,GillAct.Pull),"a place");b.Until(()=>b.Rig.Stage==GillStage.Aboard,50,"home");
            Check(b.Rig.Tally(Berth.Scoop)==4 && b.Rig.Tally(Berth.Pocket)==0 && !b.Rig.Turned,"with every fish");

            // Sixteen heads fill the net too, and a marker is hooked at walking pace.
            b=new GillBoat(1);b.Set();
            var full=b.Seen;full.Caught.Clear();for(int i=0;i<GillRig.MostFish;i++)full.Caught.Add(new GillState.Fish{Kind=MarketFish.Cod,At=Berth.Pocket,Head=i>3});
            Check(full.NetFull && full.InNet==4 && GillGuide.Step(full,0,true,true,new Frame(b.Hull.Origin+V.UnitX*90,Q.Identity,V.Zero,V.Zero,V.Zero),true).StartsWith("Net is full"),"heads take up places");
            Frame Passing(float knots)=>new Frame(b.Rig.Node(0)+new V(3,.8f,0),Q.Identity,V.UnitZ*(knots/1.9438f),V.Zero,V.Zero); // She passes the first marker.
            Check(full.Hookable(Passing(2.8f))==0 && full.Hookable(Passing(3.2f))<0 && full.TooFast(Passing(3.2f)) && !full.TooFast(Passing(2.8f)),"three knots");
        }
        // Left alone, a seal eats the catch and leaves heads. It goes when the boat comes.
        static void GillSeal()
        {
            var b=new GillBoat(1);b.Set();var home=b.Hull;
            void Away(float metres){b.Hull=new Frame(b.Rig.Node(10)+new V(metres,.8f,0),home.Rotation,V.Zero,V.Zero,b.Hull.Origin);b.Script=()=>b.Go(0,0);}
            Away(60);b.Until(()=>b.Rig.Seal,20000,"a seal comes");Check(b.Rig.Bitten==0 && b.Seen.Seal,"seen before it eats");
            Away(10);b.Run(5);Check(!b.Rig.Seal,"and goes when the boat comes");b.Run(GillRig.SealFirst);Check(b.Rig.Bitten==0,"and stays away while she is there");
            Away(60);b.Until(()=>b.Rig.Bitten==2,GillRig.SealFirst+GillRig.SealEvery+5,"two fish eaten");
            Check(b.Seen.Heads==2 && b.Rig.All.Count(f=>f.Head)==2,"two heads left");
            Away(10);b.Script=null;b.Hull=new Frame(b.Rig.Node(20)+new V(3,.8f,3),home.Rotation,V.Zero,V.Zero,b.Hull.Origin);
            int whole=b.Seen.InNet;b.HaulAlone(0);
            Check(b.Rig.Iced(0)+b.Rig.Tally(Berth.Well)==whole && b.Rig.All.All(f=>!f.Head),"the heads go over the side");
        }
        // The words on screen name only keys that work, and a packet carries everything.
        static void GillWords()
        {
            var b=new GillBoat(2,seed:84);var said=new System.Collections.Generic.HashSet<string>();bool held=false; // held: the ballast was seen to wait.
            b.Script=()=>
            {
                if(b.Tick%7!=0)return;
                var s=b.Seen;
                for(int k=0;k<2;k++)
                {
                    string words=GillGuide.Find(b.W.Crew[k],s,k,b.Hull,b.W.Cargo,b.W.IceOpen,out var use,out var take,out var drop,out var cut);
                    if(words!=null)
                    {
                        said.Add(words);var parts=PromptLine.Read(words);
                        Check(parts.Count<=2 && parts.All(p=>p.Words.Split(' ').Length<=(p.Keys.Length>0?5:8)),"too long: "+words);
                        Check(!words.Contains("E  ") || use!=GillAct.None || words.Contains("ice chest"),"E does nothing: "+words);
                        Check(!words.Contains("R  ") || take==GillAct.Take,"R does nothing: "+words);
                        Check(!words.Contains("G  ") || drop==GillAct.Drop,"G does nothing: "+words);
                        Check(!words.Contains("X  ") || cut==(words.Contains("back")?GillAct.Toss:GillAct.Unhook),"X does nothing: "+words);
                    }
                    else if(b.Rig.Stage==GillStage.Running && k==1)
                    {
                        bool Holds(V at){var who=b.W.Crew[1];who.Pos=at;return GillGuide.Holds(who,s,0);}
                        held|=Holds(GillFeet);Check(Holds(GillFeet) && GillGear.AtRail(GillFeet),"the ballast waits while the net runs out");
                        Check(!Holds(new V(-.6f,0,-3.1f)) && !Holds(new V(-1.65f,0,-1.5f)) && !Holds(new V(1,0,-2.5f)),"the hatch, the chest and the other side keep their E");
                    }
                    foreach(bool ground in new[]{true,false})
                    {
                        string step=GillGuide.Step(s,k,b.W.Pilot==(ulong)k+1,b.W.Pilot!=0,b.Hull,ground);
                        said.Add(step);Check(step.Split(' ').Length<=9 && !PromptLine.HasKeys(PromptLine.Read(step)),"not a tip: "+step);
                    }
                    if(GillGuide.Inside(s) is string inside)said.Add(inside);
                }
                byte[] data=GillState.From(b.Rig,5,6).Write();var back=GillState.Read(data);
                Check(data.Length<=GillState.MostBytes && data.Length<1200 && back.Write().SequenceEqual(data) && back.Tick==5 && back.Sea==6,"a packet survives the trip");
                for(float arc=0;arc<=GillRig.Length;arc+=2.5f){V p=s.Place(arc,b.Hull.World(GillGear.Guide));Check(!float.IsNaN(p.X+p.Y+p.Z) && V.Distance(p,b.Hull.Origin)<200,"a place on the net");}
            };
            var watching=b.Script;
            b.Stand(1,GillFeet);b.Run(20);b.Do(1,GillAct.Throw);b.Helm(0);b.Script=()=>{watching();b.Go(0,4);};
            b.Until(()=>b.Rig.Stage==GillStage.Fishing,3000,"set");b.Script=()=>{watching();b.Go(0,0);};b.Run(20000);
            b.Do(1,GillAct.Hook);
            b.Script=()=>{watching();b.Keys[1].Keys=Buttons.Reel;b.Do(1,GillAct.Pull);};
            b.Until(()=>b.Rig.Tally(Berth.Well)==GillRig.PenHolds && b.Rig.Jammed,9000,"a full pen");b.Run(20);b.Do(1,GillAct.Take);b.Run(20);b.W.Crew[1].Board(ChestFeet);b.Run(20);b.W.IceOpen=false;b.Run(20);
            foreach(string w in new[]{"E  Throw the first marker","E  Hook the marker","E  Pull the fish free","The pen is full","E  Open ice chest"})Check(said.Any(x=>x.Contains(w)),"never said: "+w);
            Check(held,"nobody stood at the ballast while the net ran out");
            Check(said.Count>14,said.Count+" different lines");
        }
        // Buying it, which kit goes out for which fish, saves, and the sale. All at prices the game had.
        static void GillPurchase()
        {
            bool Allowed(int cleared,params Installation[] owned)=>Commercial.Allowed(Installation.Gillnet,cleared,owned.Contains);
            Check(!Allowed(0) && Allowed(1) && Allowed(1,Installation.Net,Installation.LineKit) && !Allowed(1,Installation.Gillnet) && !Allowed(2,Installation.Heron),"when the shop sells it");
            Check(Commercial.Cost(Installation.Gillnet)==Commercial.Cost(Installation.LineKit),"the price of the longline");
            Func<Installation,bool> only=x=>x==Installation.Gillnet;
            Check(Commercial.Permits(MarketFish.Cod,only) && Commercial.Permits(MarketFish.Pollock,only) && !Commercial.Permits(MarketFish.Halibut,only) && !Commercial.Permits(MarketFish.Herring,only),"what it may land");
            var firm=Tester();var trade=firm.Book.Trade;
            Check(firm.TestGear(Installation.Gillnet,true),"owned");trade=firm.Book.Trade;
            Check(trade.KitFor(MarketFish.Cod,RailKit.None)==RailKit.Gill && trade.KitFor(MarketFish.Pollock,RailKit.None)==RailKit.Gill && trade.KitFor(MarketFish.Halibut,RailKit.None)==RailKit.None &&
                trade.Fit(RailKit.None)==RailKit.Gill && trade.Fit(RailKit.Net)==RailKit.Gill,"the only kit");
            Check(firm.TestGear(Installation.LineKit,true) && firm.TestGear(Installation.Net,true),"three kits");trade=firm.Book.Trade;
            Check(trade.Kits.SequenceEqual(new[]{RailKit.Gill,RailKit.Longline,RailKit.Net}),"in the order they were bought");
            Check(trade.KitFor(MarketFish.Cod,RailKit.None)==RailKit.Longline && trade.KitFor(MarketFish.Cod,RailKit.Gill)==RailKit.Gill && trade.KitFor(MarketFish.Halibut,RailKit.Gill)==RailKit.Longline &&
                trade.KitFor(MarketFish.Herring,RailKit.Gill)==RailKit.Net && trade.Fit(RailKit.Gill)==RailKit.Gill && trade.Fit(RailKit.None)==RailKit.Net,"the kit for the fish");
            Check(PortCodec.ReadReport(PortCodec.Report(firm.Book)).Trade.Owns(Installation.Gillnet),"guests see it");
            Check(MenuWords.Closed(firm.Book,Installation.Gillnet)=="Yours" && MenuWords.Catches(Installation.Gillnet).Length==2 && MenuWords.One(Installation.Gillnet)=="a gillnet","words in the shop");
            var offers=Enumerable.Range(0,300).SelectMany(n=>Contracts.Offers(new Guid(n,1,2,new byte[8]),3,4,0,only)).ToArray();
            Check(offers.Any(o=>o.Fish==MarketFish.Cod && o.Region==RegionId.NeedleSound) && offers.All(o=>o.Fish!=MarketFish.Halibut),"cod jobs for a crew with only this net");
        }
        // The pen under the net: cod and pollock of any size fall in, lie still inside the boards and not in each other.
        static void GillPen()
        {
            var nobody=Array.Empty<(MarketFish,FishMark,V,Q)>();
            foreach(var kind in GillRig.Kinds)
                for(int group=1;group<=8;group++)
                {
                    var pile=new WellPile(true);var pen=new System.Collections.Generic.List<(MarketFish Kind,FishMark Mark)>();
                    for(int i=0;i<GillRig.PenHolds;i++)
                    {
                        var mark=new FishMark(FishMark.Roll(group,i),100);pen.Add((kind,mark));
                        Check(pile.Hold(pen,new[]{(kind,mark,GillGear.Hung(i%GillRig.RailHolds)-GillGear.Mesh,Q.CreateFromAxisAngle(V.UnitZ,-1.2f))},0),"it falls");
                        float high=pile[i].Middle.Y;Check(high>.9f,"from the mesh");
                        for(int n=0;n<400 && !pile.Asleep;n++)pile.Move(-V.UnitY,.02f);
                        Check(pile.Asleep && pile[i].Middle.Y<GillGear.Pen.Size.Y && pile[i].Middle.Y<high-.4f,$"{kind} {i} of school {group} lies in the pen, {pile[i].Middle.Y:F2}");
                    }
                    for(int i=0;i<pile.Count;i++)
                    {
                        foreach(V end in new[]{pile[i].Nose,pile[i].Tail})
                        {
                            V d=end-GillGear.Pen.Centre;
                            Check(MathF.Abs(d.X)<.34f && MathF.Abs(d.Z)<.54f && end.Y>GillGear.Floor-.01f && end.Y<GillGear.Pen.Size.Y+.1f,$"{kind} {i} of school {group} is inside the boards, {d:F2}");
                        }
                        for(int j=0;j<i;j++)Check(V.Distance(pile[i].Middle,pile[j].Middle)>.015f,"not in each other");
                    }
                    pen.RemoveRange(0,4);Check(!pile.Hold(pen,nobody,0) && pile.Count==4 && !pile.Asleep,"the rest slide when some are taken");
                }
        }
        // Two boxes left and one cod in the tub. Three more cod are in the player's arms or in the mesh, and four pollock in the pen. All eight fit, if the cod come first.
        static void SoloGillMixed(){foreach(var who in new[]{Hire.Greenhorn,Hire.Deckhand,Hire.OldHand}){SoloGillMixed(false,who);SoloGillMixed(true,who);}}
        static void SoloGillMixed(bool mate,Hire who)
        {
            var b=new HandBoat(83,w=>Check(w.FitGill(true),"gear fits"),who);
            var rig=new GillRig(b.W);b.Hand.Gill=rig;b.After=()=>{rig.Step(b.Hull,b.Keys);rig.Stow(null,false);};
            b.Run();b.W.Fishing.Hold.Slots=4;b.W.IceOpen=true;b.W.Crew[0].Board(ChestFeet);
            var fish=(System.Collections.Generic.List<GillRig.Fish>)rig.All;
            for(int i=0;i<8;i++)fish.Add(new GillRig.Fish{Sample=i,Kind=i<4?MarketFish.Cod:MarketFish.Pollock,At=i==0?Berth.Held:i>3?Berth.Well:mate?Berth.Held:Berth.Scoop,Seat=i==0 || mate?0:i,Tugs=2,Air=b.W.Fishing.Hold.Clock});
            // The first cod goes into the tub alone.
            for(int i=1;i<4;i++)if(mate)fish[i].At=Berth.Well;
            Check(rig.Request(1,GillAct.Ice,b.Hull),"one cod in the tub");
            for(int i=1;i<4;i++)if(mate)fish[i].At=Berth.Held;
            b.Run(1500);
            if(mate)
            {
                Check(b.W.Fishing.NetTub==1 && !rig.Packing,"the tub waits for the player's fish: "+b.Hand.Doing);
                Check(rig.Request(1,GillAct.Ice,b.Hull),"the player puts them in");
            }
            b.Until(()=>rig.All.Count==0,6000,$"all of it leaves the deck, mate {mate}");
            Check(rig.Boxes==2 && rig.Iced(0)==4 && rig.Iced(1)==4,$"{rig.Iced(0)} cod and {rig.Iced(1)} pollock in {rig.Boxes} boxes, mate {mate}, {who}");
        }
        // A real haul with one cod in the tub. Pollock come aboard first, and the three cod that fill the box hang farther along the net.
        // full: only the last pad is left, and eight pollock fill the pen. They go over the side to make room for the cod. Otherwise two boxes are left for four of each.
        // slip: no pollock and one pad, and the boat pulls the net off the hauler before the fish are in. The box stays open until the marker is hooked again, or until the order is taken back.
        static void SoloGillFar(){SoloGillFar(false,false,false);SoloGillFar(true,false,false);SoloGillFar(false,true,false);SoloGillFar(false,true,true);}
        // back: the player takes the order back while the net stands there.
        static void SoloGillFar(bool full,bool slip,bool back)
        {
            {
                var b=new HandBoat(83,w=>Check(w.FitGill(true),"gear fits"));
                var rig=new GillRig(b.W);b.Hand.Gill=rig;b.After=()=>{rig.Step(b.Hull,b.Keys);rig.Stow(null,false);};
                V school=b.W.Grounds.Groups.First(g=>g.Species==StockKind.Cod).Center;
                b.Hull=HandBoat.Still(school-V.UnitZ*33);b.W.Crew[0].Board(GillFeet);b.Hand.Working=false;b.Run();
                Check(rig.Request(1,GillAct.Throw,b.Hull),"the player throws the marker");
                for(int t=0;t<3000 && rig.Stage!=GillStage.Fishing;t++){b.Hull=new Frame(b.Hull.Origin+V.UnitZ*.04f,b.Hull.Rotation,V.UnitZ*2,V.Zero,b.Hull.Origin);b.Run();}
                b.Hull=HandBoat.Still(b.Hull.Origin);b.W.Crew[0].Board(ChestFeet);b.W.IceOpen=true;b.Run();
                b.W.Fishing.Hold.Slots=(byte)(full || slip?5:4);
                var fish=(System.Collections.Generic.List<GillRig.Fish>)rig.All;
                b.Hand.Working=true;b.Hand.Order();b.Until(()=>rig.Stage==GillStage.Hauling,3000,"hooks a marker");
                fish.Clear();
                fish.Add(new GillRig.Fish{Kind=MarketFish.Cod,At=Berth.Held,Air=b.W.Fishing.Hold.Clock});Check(rig.Request(1,GillAct.Ice,b.Hull),"one cod in the tub");
                int pollock=full?8:slip?0:4;
                for(int i=0;i<pollock+3;i++)fish.Add(new GillRig.Fish{Sample=i+1,Kind=i<pollock?MarketFish.Pollock:MarketFish.Cod,At=Berth.Pocket,Arc=(i<pollock?6:35)+i,Tugs=2});
                if(slip)
                {
                    var there=b.Hull;                    // Beside the marker.
                    for(int t=0;t<3000 && rig.Stage==GillStage.Hauling;t++){b.Hull=new Frame(b.Hull.Origin+V.UnitZ*.06f,b.Hull.Rotation,V.UnitZ*3,V.Zero,b.Hull.Origin);b.Run();}
                    Check(rig.Stage==GillStage.Fishing,"pulled off the hauler");b.Hull=HandBoat.Still(b.Hull.Origin);b.Run(1000);
                    Check(b.W.Fishing.NetTub==1 && !rig.Packing && b.Hand.Doing=="Waiting for a marker","the box waits for the net: "+b.Hand.Doing);
                    if(back)
                    {
                        b.Hand.Order();b.Hand.Order();b.Until(()=>rig.Boxes==1,1500,"the box is closed without the order");
                        return;
                    }
                    b.Hull=HandBoat.Still(there.Origin);b.Until(()=>rig.Stage==GillStage.Hauling,3000,"hooks it again");
                }
                for(int t=0;t<18000 && (fish.Count>0 || rig.Stage!=GillStage.Aboard);t++)
                {
                    V pull=rig.Pull/6400*Motor.Dt*20;    // As in SoloGill.
                    b.Hull=new Frame(b.Hull.Origin+pull*Motor.Dt,b.Hull.Rotation,pull,V.Zero,b.Hull.Origin);b.Run();
                }
                Check(fish.Count==0 && rig.Stage==GillStage.Aboard,$"the haul ends, full {full}: {rig.Stage}, {fish.Count} fish left, "+b.Log.Tail);
                Check(rig.Iced(0)==4 && rig.Iced(1)==(full || slip?0:4) && rig.Boxes==(full || slip?1:2),$"{rig.Iced(0)} cod and {rig.Iced(1)} pollock in {rig.Boxes} boxes, full {full}, slip {slip}");
            }
        }
        // One player who sets and steers, with the hired deckhand at the rail.
        static void SoloGill(){SoloGill(false,0,0);SoloGill(true,0,0);SoloGill(false,1,0,Hire.Greenhorn);SoloGill(false,3,1,Hire.OldHand);}
        // carries: the player has a rod fish in their arms when the last fish of the net is iced.
        // rods: rod fish in the tub when the haul begins. They have to be packed first. fewer: fish taken off the net, so that its last box is part-full. who: how skilled the deckhand is.
        static void SoloGill(bool carries,int rods,int fewer,Hire who=Hire.Deckhand)
        {
            var b=new HandBoat(83,w=>Check(w.FitGill(true),"gear fits"),who);
            var rig=new GillRig(b.W);b.Hand.Gill=rig;b.After=()=>{rig.Step(b.Hull,b.Keys);rig.Stow(null,false);};
            V school=b.W.Grounds.Groups.First(g=>g.Species==StockKind.Cod).Center;
            b.Hull=HandBoat.Still(school-V.UnitZ*33);b.W.Crew[0].Board(GillFeet);b.Run();
            Check(rig.Request(1,GillAct.Throw,b.Hull),"the player throws the marker");b.W.Crew[0].Board(new V(0,0,1.5f));
            for(int t=0;t<3000 && rig.Stage!=GillStage.Fishing;t++){b.Hull=new Frame(b.Hull.Origin+V.UnitZ*.04f,b.Hull.Rotation,V.UnitZ*2,V.Zero,b.Hull.Origin);b.Run();}
            Check(rig.Stage==GillStage.Fishing,"set");b.Hull=HandBoat.Still(b.Hull.Origin);
            b.Run(12000);Check(rig.Stage==GillStage.Fishing && !b.Hand.Doing.Contains("net"),"it leaves the net alone until told, "+b.Hand.Doing);
            Check(b.Hand.Next=="Haul the net","the order");
            b.Until(()=>b.W.Fishing.Owned(Deckhand.Id)<0 && b.W.Fishing.Pending==0 && b.W.Fishing.Hold.Carrier==0,3000,"empty hands");
            b.W.Fishing.Hold=new CatchHold{Clock=b.W.Fishing.Hold.Clock,Revision=b.W.Fishing.Hold.Revision+1};for(int i=0;i<rods;i++)b.W.Fishing.Hold.Land();
            ((System.Collections.Generic.List<GillRig.Fish>)rig.All).RemoveRange(0,fewer);
            b.W.IceOpen=false;b.Hand.Order(); // Shut, since it may have iced a rod fish while it waited.
            int from=b.Tick,caught=rig.All.Count;
            for(int t=0;t<18000 && !(rig.Stage==GillStage.Aboard && rig.All.All(f=>f.At==Berth.Iced));t++)
            {
                V pull=rig.Pull/6400*Motor.Dt*20;    // The boat follows the net. A stand-in for the drag of the hull.
                b.Hull=new Frame(b.Hull.Origin+pull*Motor.Dt,b.Hull.Rotation,pull,V.Zero,b.Hull.Origin);b.Run();
            }
            Console.WriteLine($"      {rig.Iced(0)} of {caught} cod iced by the {who}, {rods} rod fish in the tub first, {(b.Tick-from)*Motor.Dt:F0} s after the order");
            Check(caught>=5 && rig.Iced(0)==caught,"every fish iced: "+b.Log.Tail);
            Check(b.W.Fishing.Hold.Slots==(rods>0?1:0),"the rod fish have their own box");
            Check(b.W.IceOpen,"the chest is open for the last fish");
            if(carries)b.W.Fishing.A=new Rod{Phase=RodPhase.Held,Owner=1,Fish=310,Revision=6};
            b.Run();Check(b.Hand.Next=="Haul the net" && rig.Stage==GillStage.Aboard,"and then it waits for the next order, also for a net set at once");
            b.Until(()=>rig.All.Count==0,1500,"the last box is on its pad");Check(rig.Boxes==(caught+3)/4,"boxes "+rig.Boxes);
            b.Run(200);Check(b.W.IceOpen==carries,"it shuts the ice chest that it opened, but not before a rod fish");
        }
    }
}
