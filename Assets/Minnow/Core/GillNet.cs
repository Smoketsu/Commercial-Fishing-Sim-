using System;
using System.Collections.Generic;
using System.Linq;
using V=System.Numerics.Vector3;

namespace Minnow
{
    // Where the gillnet kit sits on Tin Minnow, deck metres. The hauler stands where the longline's does, and the net passes over a fish pen
    // on its way to the bin, so a fish pulled out of the mesh drops into the pen.
    public static class GillGear
    {
        public static readonly V Guide=LineRig.Guide;     // Roller where the net leaves the boat.
        public static readonly V Control=LineRig.Control; // Hauler controls. Used for reach.
        public static readonly Block Pen=new Block("Fish pen",-1.8f,.3f,-3.3f,.7f,.6f,1.1f);       // Open pen of boards under the net. Longer than the ring net's well, because a big cod is over a metre long.
        public const float Floor=.1f;                     // Height of the floor inside it, metres.
        public static readonly V Mesh=new V(-1.8f,1.2f,-3.3f); // Middle of the net where it hangs over the pen.
        // Where the fish in one place of the mesh hangs. seat: 0 to GillRig.RailHolds-1, from the roller to the bin. Deck metres.
        public static V Hung(int seat)=>Mesh+new V(0,-.12f,.36f-.24f*seat);
        public static readonly Block Bin=new Block("Net bin",-1.88f,.275f,-4.17f,.55f,.55f,.55f); // The net lies in here while it is aboard.
        public const float Mass=140;                      // Weight of the kit in kilograms: hauler, fish pen, net, two anchors and two markers.
        // p: feet in deck metres. height: standing or crouched height in metres.
        public static bool Blocked(V p,float height,float radius=Deck.Radius)=>
            LineRig.Hauler.Contains(p,radius,height) || Pen.Contains(p,radius,height) || Bin.Contains(p,radius,height);
        // Close enough to throw, hook and haul. feet: deck metres.
        public static bool AtRail(V feet){V d=feet-Control;d.Y=0;return d.Length()<=1.5f;}
        // Close enough to pull fish out of the mesh and to take them from the pen.
        public static bool AtPen(V feet){V d=feet-Pen.Centre;d.Y=0;return d.Length()<=1.35f;}
    }

    public sealed partial class Watch
    {
        bool gillFitted;             // True while the gillnet kit is aboard.
        // Returns false on a bigger boat, or when other gear has the rail or the port test weight stands there.
        public bool FitGill(bool fitted)
        {
            if(fitted && (Deck.Big || NetRig!=null || lineFitted || squidFitted || tunaFitted || Cargo<0))return false;
            gillFitted=fitted;return true;
        }
    }

    // Aboard: the net lies in its bin. Running: it runs out behind the boat. Fishing: both ends are anchored and the boat is free.
    // Hauling: one end is hooked and comes in.
    public enum GillStage : byte { Aboard, Running, Fishing, Hauling }
    // What a deckhand can ask for. Hauling is not here: the host reads the held mouse button from Command.
    // Drop puts fish back in the pen and never loses one. Toss throws them over the side at the open chest when no box has room.
    public enum GillAct : byte { None, Throw, Anchor, Hook, Unhook, Pull, Take, Ice, Drop, Toss }

    /// <summary>
    /// Host side of fishing with a gillnet from Tin Minnow: a wall of thin mesh that stands on the bottom while the crew does something else.
    /// Cod and pollock that swim into it are caught by the gills. This class decides which fish are caught and carries each one to a sold box.
    /// Every number marked "trial" is a guess to be tuned by playing. Guide and sources: Docs/Gillnets.md.
    /// </summary>
    public sealed class GillRig
    {
        public const int Panels=20;           // Pieces of net between its nodes.
        public const float Pitch=3;           // Length of one piece, metres.
        public const float Length=Panels*Pitch; // The whole net, 60 m. Trial.
        public const float High=3;            // From the weights to the floats, metres.
        public const int MostFish=16;         // Fish the net holds. Trial.
        public const int RailHolds=4;         // Fish still in the mesh that fit over the pen. The hauler stops for the next one.
        public const int PenHolds=8;          // Fish the pen under the net holds.
        public const int Armful=4,BoxHolds=4; // Fish one player carries, and fish in a full box.
        public const int MaxBoxes=6;          // Deck pads on Tin Minnow, shared with rod boxes.
        public const float Run=3.1f;          // Fastest the net runs out, metres a second. This is 6 knots.
        public const float LinePace=1.5f;     // Speed of the hauler on the marker's line, metres a second. Trial.
        public const float NetPace=.6f;       // And on the net. Trial.
        public const float HookPace=3;        // Fastest the boat may pass a marker to hook it, knots. The same as at the longline.
        public const float MostPull=4000;     // Most the net pulls on the boat, newtons. Harder, and it slips on the hauler. Trial.
        const float Slow=1500;                // Pull at which the hauler starts to slow down, newtons.
        const float Hang=300,Stretch=130;     // Pull of a net that hangs straight down, newtons, and how much more for each metre it leads away.
        const float Sink=.9f;                 // How fast it sinks, metres a second.
        // Chance that a fish which swims into it is caught. Cod circle in one place and meet the net again and again. A school of pollock passes it once or twice. Trial.
        static float Snag(MarketFish kind)=>kind==MarketFish.Cod?.05f:.15f;
        const int Look=10;                    // Ticks between two looks at who swims where.
        public const int TugGap=12;           // Fewest ticks between two pulls on one fish.
        public const float SealShy=20;        // A seal leaves when the boat comes this close to the net, metres. Trial.
        public const int SealFirst=4500,SealEvery=2250; // Ticks until a seal takes its first fish, 90 s, and until each later one, 45 s. Trial.
        public const int SealShows=750;       // It is seen this long before its first bite, ticks.
        public static readonly MarketFish[] Kinds={MarketFish.Cod,MarketFish.Pollock}; // What the mesh catches. A halibut is too wide for it.

        public sealed class Fish
        {
            public int Group,Sample;          // School and place in it. Together its identity.
            public int Size;                  // Size number, see FishMark.
            public long Lot;                  // Stock claim it was caught under.
            public MarketFish Kind;
            public Berth At;                  // Pocket: in the net outside the boat. Scoop: in the mesh over the pen.
            public int Seat;                  // Crew slot when Held, place over the pen when Scoop.
            public float Arc;                 // Metres along the net from the end that was thrown first, or from the hooked end while hauling.
            public int Tugs;                  // Pulls that still hold it in the mesh.
            public int Tugged;                // Tick of the last pull.
            public bool Head;                 // A seal ate the rest. Worth nothing.
            public int Air=-1,Ice=-1;         // Trip ticks when it came aboard and when it was iced.
            // Cod weigh the same here as on the longline, see DeckKit.Grams.
            public int Grams=>Kind==MarketFish.Cod?FishMark.Grams(CodGrams,Size):NetHaul.Weigh(Kind,Size);
        }
        public const int CodGrams=3550;       // A cod of the usual 72 cm.

        readonly Watch watch;                 // The boat this gear is on.
        readonly Population day;              // Stock of the current trip.
        readonly List<Fish> fish=new List<Fish>(); // Every fish caught this trip that is not boxed or lost yet.
        readonly V[] nodes=new V[Panels+1];   // Weights along the bottom of the net, world metres. The first Count are in the water.
        readonly float[] floor=new float[Panels+1]; // Height of the bottom under each, metres. Below 0.
        readonly V[] feet=new V[6];           // Last place each crew slot stood on deck.
        readonly ulong[] ids=new ulong[6];    // Player in each crew slot at the last tick, so that a new one inherits nothing.
        readonly FishSample[] scan=new FishSample[32]; // Reused list of one school's fish.
        readonly V[] was;                     // Where each fish of each school was at the last look, 32 for each school.
        readonly int[] seen;                  // Tick of that look.
        long operation;                       // Last stock claim number used this trip.
        int laid;                             // Tick at which the last node went over.
        int hunger;                           // Ticks that a seal has had the net to itself.
        public IReadOnlyList<Fish> All=>fish;
        public GillStage Stage {get;private set;}
        public int Count {get;private set;}   // Nodes in the water.
        public V Node(int i)=>nodes[i];
        public float Lead {get;private set;}  // Line between the hooked marker and the net, metres.
        public float Hauled {get;private set;}// Metres of that line, and then of the net, that have come in.
        public int Touch {get;private set;}   // First node that still lies on the bottom while the net comes in, or -1.
        public bool Turned {get;private set;} // The nodes now count from the marker that was thrown second.
        public V Pull {get;private set;}      // Force of the net on the boat at the guide, newtons, level with the sea.
        public float Speed {get;private set;} // Of the hauler now, metres a second.
        public bool Jammed {get;private set;} // Too many fish over the pen, so the hauler waits.
        public bool Rushed {get;private set;} // The boat goes faster than the net can run out.
        public byte Struck {get;private set;} // Counts fish that swam into the net. It only goes up, so every screen can show each one.
        public byte Bitten {get;private set;} // The same for fish a seal took.
        public float Last {get;private set;}  // Where along the net the last of those two happened, metres as in Fish.Arc.
        public bool Seal=>Stage==GillStage.Fishing && hunger>=SealFirst-SealShows && Live>0;
        public int Boxes {get;private set;}   // Closed boxes on the pads.
        readonly int[] iced=new int[Kinds.Length]; // Fish of each kind iced this trip.
        public int Iced(int kind)=>iced[kind];// kind: index into Kinds.
        public bool Overboard {get;private set;}
        public bool SwitchedOff;              // Practice switch that cuts the hauler's power.
        public bool Powered=>!SwitchedOff && watch.Readings.Red==0 && !watch.Risk.Water.Slow; // The hauler runs off the engine.
        public bool For(Population grounds)=>ReferenceEquals(day,grounds);
        public int Tally(Berth at){int n=0;foreach(var f in fish)if(f.At==at)n++;return n;}
        int Tally(Berth at,MarketFish kind){int n=0;foreach(var f in fish)if(f.At==at && f.Kind==kind)n++;return n;}
        /// <summary>A fish at this place would still go into the box that stands in the ice chest.</summary>
        public bool Goes(Berth at)=>Tub>0 && Space(watch.Fishing.Hold.Net)>0 && fish.Any(f=>f.At==at && !f.Head && f.Kind==watch.Fishing.Hold.Net);
        int Live{get{int n=0;foreach(var f in fish)if(f.At==Berth.Pocket && !f.Head)n++;return n;}} // Whole fish in the net.
        /// <summary>No place is free in the pen. The carried fish keep theirs, because whoever falls or puts them down brings them back.</summary>
        public bool PenFull=>Tally(Berth.Well)+Tally(Berth.Held)>=PenHolds;
        public int Held(int slot){int n=0;foreach(var f in fish)if(f.At==Berth.Held && f.Seat==slot)n++;return n;}
        public MarketFish HeldKind(int slot){foreach(var f in fish)if(f.At==Berth.Held && f.Seat==slot)return f.Kind;return 0;}
        /// <summary>Size and freshness of a caught fish, for the screens.</summary>
        public FishMark Mark(Fish f)=>new FishMark(f.Size,FishMark.FreshAt(f.Air,f.Ice,watch.Fishing.Hold.Clock));

        public GillRig(Watch watch)
        {
            if(watch.Fitted!=RailKit.Gill)throw new InvalidOperationException("Fit the gillnet first");
            this.watch=watch;day=watch.Grounds??throw new InvalidOperationException("Start the trip first");
            was=new V[day.Groups.Length*32];seen=new int[was.Length];
        }
        // Repeatable 0 to 1 value for one fish at this moment. salt: what it is for.
        float Chance(int group,int sample,int salt)
        {
            uint n=unchecked((uint)(day.Seed*73856093^group*19349663^sample*83492791^(day.Tick*8+salt)*2654435));
            n^=n>>15;n*=0x2c1b3c6d;n^=n>>12;n*=0x297a2d39;n^=n>>15;
            return (n&0xffffff)/16777216f;
        }

        /// <summary>Call once after every Watch.Tick. hull: the boat now. inputs: the same commands that tick used, by crew slot.</summary>
        public void Step(Frame hull,Command[] inputs)
        {
            if(watch.Fishing.Hold.Stage!=Pack.Filling)foreach(var f in fish)if(f.At==Berth.Iced && f.Ice<0)f.Ice=watch.Fishing.Hold.Clock; // The crew has added ice.
            Overboard=false;bool work=false;         // work: somebody holds the haul button at the rail.
            for(int i=0;i<6;i++)
            {
                var s=watch.Crew[i];
                if(s.Id!=ids[i])PutBack(i);          // Someone else has this slot now.
                ids[i]=s.Id;
                if(s.Id!=0)
                {
                    Overboard|=Danger.Wet(s.Mode);
                    if(s.Mode==Mode.Deck)feet[i]=s.Pos;
                }
                if(s.Id==0 || !watch.FreeForLine(i)){PutBack(i);continue;} // Anyone who leaves, falls or grabs other gear drops their fish in the pen.
                // Number 0 means that nothing came from this player for a tenth of a second, see InputWindow. Then the hauler stops.
                work|=inputs[i].Seq>0 && inputs[i].Has(Buttons.Reel) && GillGear.AtRail(s.Pos) && Held(i)==0;
            }
            V guide=hull.World(GillGear.Guide);
            for(int i=0;i<Count;i++)nodes[i].Y=MathF.Max(floor[i],nodes[i].Y-Sink*Motor.Dt);
            Pull=V.Zero;Speed=0;Jammed=Rushed=false;
            if(Stage==GillStage.Running)Shoot(guide);
            else if(Stage==GillStage.Fishing){Fishing();SealHunts(hull);}
            else if(Stage==GillStage.Hauling)Haul(guide,work && Powered && !Overboard);
        }
        static V Flat(V v){v.Y=0;return v;}
        void Lay(V at)
        {
            nodes[Count]=Flat(at);floor[Count]=-Soundings.Depth(at);Count++;laid=day.Tick;
        }
        // The net runs out behind the boat. guide: the roller, world metres.
        void Shoot(V guide)
        {
            V gone=Flat(guide)-Flat(nodes[Count-1]);float far=gone.Length(); // From the last node to the roller.
            if(Count<=Panels && far>=Pitch && (day.Tick-laid)*Motor.Dt*Run>=Pitch)
            {
                Lay(nodes[Count-1]+gone*(Pitch/far));
                gone=Flat(guide)-Flat(nodes[Count-1]);far=gone.Length();
            }
            if(Count>Panels && far>Pitch){Stage=GillStage.Fishing;return;} // All of it is out, and it takes the second anchor along.
            float over=far-Pitch-1;                  // How far the boat is ahead of the net, metres.
            if(over<=0)return;
            Rushed=true;Pull=gone*(-MathF.Min(MostPull,1200*over)/far);
        }
        // Fish that swim into the net while it stands on the bottom. Where each fish swims comes from the stock, so a net set beside a school catches nothing.
        // shortcut: how deep a pollock swims is not compared, so the net catches it anywhere. Add that once the schools change their depth by day.
        void Fishing()
        {
            if(day.Tick%Look!=0)return;
            V middle=nodes[Count/2];
            for(int g=1;g<day.Groups.Length;g++)
            {
                var school=day.Groups[g];var kind=(MarketFish)(byte)school.Species; // Both enums number these fish alike.
                if(Array.IndexOf(Kinds,kind)<0 || Inlet.Range(school.Center,middle)>Length/2+school.Spread+5)continue;
                int n=day.Query(g,day.Tick,scan,out _); // Free fish in this school.
                for(int i=0;i<n;i++)
                {
                    int k=g*32+scan[i].Index;V from=was[k],to=scan[i].Point; // Its way since the last look.
                    bool known=seen[k]==day.Tick-Look;
                    was[k]=to;seen[k]=day.Tick;
                    if(!known || Tally(Berth.Pocket)>=MostFish)continue;
                    float arc=Crossing(from,to);
                    if(arc<0 || Chance(g,scan[i].Index,0)>=Snag(kind))continue;
                    // Claim it from the shared stock at once, so that a rod or a second set cannot catch it again.
                    long lot=++operation;
                    if(day.Reserve(lot,g,day.Tick,1u<<scan[i].Index,1)==0)continue;
                    day.Close(lot,true);
                    fish.Add(new Fish{Group=g,Sample=scan[i].Index,Size=school.Size(scan[i].Index),Lot=lot,Kind=kind,At=Berth.Pocket,Arc=arc,Tugs=2+(int)(Chance(g,scan[i].Index,1)*3)});
                    Struck++;Last=arc;
                }
            }
        }
        // Where a way through the water crosses the net, metres along it, or -1. a, b: its ends. Seen from above, and only where the net has reached the bottom.
        float Crossing(V a,V b)
        {
            for(int i=0;i+1<Count;i++)
            {
                V p=nodes[i],r=nodes[i+1]-p,s=b-a,d=a-p;
                if(p.Y>floor[i]+1)continue;
                float turn=r.X*s.Z-r.Z*s.X;
                if(MathF.Abs(turn)<1e-6f)continue;
                float along=(d.X*s.Z-d.Z*s.X)/turn,way=(d.X*r.Z-d.Z*r.X)/turn; // Shares of that piece and of the way.
                if(along>=0 && along<1 && way>=0 && way<1)return (i+along)*Pitch;
            }
            return -1;
        }
        /// <summary>A place along the net on the bottom, world metres. arc: metres from its first node.</summary>
        public V Place(float arc)
        {
            if(Count==0)return V.Zero;
            int i=Math.Clamp((int)(arc/Pitch),0,Math.Max(0,Count-2));
            return Count==1?nodes[0]:V.Lerp(nodes[i],nodes[i+1],Math.Clamp(arc/Pitch-i,0,1));
        }
        // A seal finds a net with fish in it that nobody minds. It eats one after the other and leaves the heads, until the boat comes near.
        void SealHunts(Frame hull)
        {
            bool near=false;
            for(int i=0;i<Count;i++)near|=Inlet.Range(nodes[i],hull.Origin)<SealShy;
            if(near){hunger=0;return;}
            if(Live<2 && hunger<SealFirst)return;    // Too little to come for.
            if(Live==0){hunger=0;return;}
            if(++hunger<SealFirst || (hunger-SealFirst)%SealEvery!=0)return;
            int pick=(int)(Chance(0,hunger&31,2)*Live); // Which of the whole fish it takes.
            foreach(var f in fish)
                if(f.At==Berth.Pocket && !f.Head && pick--==0){f.Head=true;f.Tugs=1;Bitten++;Last=f.Arc;break;}
        }

        // Line and net between the guide and node i, metres.
        float Free(int i)=>Lead+i*Pitch-Hauled;
        // One tick with an end hooked. The net leads from the guide to the first node that still lies on the bottom, and pulls the boat there, so
        // she follows it by herself. guide: the roller, world metres. work: the hauler turns.
        void Haul(V guide,bool work)
        {
            Touch=-1;
            for(int i=0;i<Count && Touch<0;i++)if(Free(i)>=V.Distance(guide,nodes[i]))Touch=i;
            int end=Touch<0?Count-1:Touch;           // The node it leads to.
            V way=Flat(nodes[end]-guide);float far=way.Length();
            float pull=MathF.Min(MostPull,Hang+Stretch*far);
            if(Touch<0)                              // Taut to the far anchor. It gives as the boat goes on.
            {
                float give=V.Distance(guide,nodes[end])-Free(end); // Metres it is short.
                // Nearly home, the last piece lifts the far anchor off the bottom instead.
                if(far>6){Hauled-=MathF.Min(give,Run*Motor.Dt);pull=MostPull;if(Hauled<=0){Release();return;}}
            }
            if(far>.01f)Pull=way*(pull/far);
            if(work)
            {
                Speed=watch.Refit.Haul*(Hauled<Lead?LinePace:NetPace)*Math.Clamp(1-(pull-Slow)/(MostPull-Slow),.15f,1);
                float to=Hauled+Speed*Motor.Dt;      // Where the hauler wants to be.
                foreach(var f in fish.Where(f=>f.At==Berth.Pocket).OrderBy(f=>f.Arc).ToArray())
                {
                    if(Lead+f.Arc>to)break;
                    int seat=0;while(fish.Any(o=>o.At==Berth.Scoop && o.Seat==seat))seat++; // Free place over the pen.
                    if(seat>=RailHolds){to=Lead+f.Arc;Jammed=true;break;}
                    f.At=Berth.Scoop;f.Seat=seat;f.Air=watch.Fishing.Hold.Clock;
                }
                if(Jammed)Speed=0;
                Hauled=MathF.Max(Hauled,to);
            }
            // Net, anchors and markers are home. A fish at the very end that waits for a free place at the rail comes in first.
            if(Hauled>=Lead+(Count-1)*Pitch && Tally(Berth.Pocket)==0){Stage=GillStage.Aboard;Count=0;Hauled=Lead=0;Turned=false;Pull=V.Zero;}
        }
        void Release(){Stage=GillStage.Fishing;Hauled=Lead=0;Touch=-1;Pull=V.Zero;hunger=0;}
        /// <summary>The marker in reach of the hauler: 0 for the first one, 1 for the second, or -1.</summary>
        // first, second: the markers. hull: the boat.
        public static int Beside(V first,V second,Frame hull)
        {
            V guide=hull.World(GillGear.Guide);
            float a=Inlet.Range(first,guide),b=Inlet.Range(second,guide);
            return MathF.Min(a,b)>NetGear.HookNear?-1:a<=b?0:1;
        }
        /// <summary>The marker that can be hooked now, or -1. The boat also has to be slow enough. Everyone's screen asks the same.</summary>
        public static int Hookable(V first,V second,Frame hull)=>Harbor.Speed(hull)>HookPace?-1:Beside(first,second,hull);

        /// <summary>A crew order. id: sender. hull: the boat now. False, and nothing changes, when it does not apply any more.</summary>
        public bool Request(ulong id,GillAct act,Frame hull)
        {
            int slot=watch.Find(id);
            if(id==0 || slot<0 || ids[slot]!=id || !watch.FreeForLine(slot))return false;
            V at=watch.Crew[slot].Pos,guide=hull.World(GillGear.Guide);
            int held=Held(slot);
            bool rail=held==0 && GillGear.AtRail(at),chest=Fishery.AtIce(at,watch.Cargo);
            switch(act)
            {
                case GillAct.Throw:
                    if(!rail || Stage!=GillStage.Aboard || Tally(Berth.Scoop)>0 || !Soundings.Suitable(Flat(guide),0))return false;
                    Lay(guide);Stage=GillStage.Running;hunger=0;return true;
                case GillAct.Anchor:                 // Not all of the net has to go out.
                    if(!rail || Stage!=GillStage.Running || Count<=Panels/2)return false;
                    Stage=GillStage.Fishing;return true;
                case GillAct.Hook:
                    if(!rail || Stage!=GillStage.Fishing)return false;
                    int marker=Hookable(nodes[0],nodes[Count-1],hull);
                    if(marker<0)return false;
                    if(marker==1)                    // From here on everything is measured from the hooked end.
                    {
                        Array.Reverse(nodes,0,Count);Array.Reverse(floor,0,Count);Turned=!Turned;
                        foreach(var f in fish)if(f.At==Berth.Pocket)f.Arc=(Count-1)*Pitch-f.Arc;
                    }
                    Stage=GillStage.Hauling;Hauled=0;Touch=0;
                    Lead=MathF.Max(V.Distance(guide,nodes[0]),guide.Y-floor[0])*1.02f;
                    return true;
                case GillAct.Unhook:
                    if(!rail || Stage!=GillStage.Hauling || Hauled>=Lead)return false; // With net aboard it has to come in, or the boat has to pull it out again.
                    Release();return true;
                case GillAct.Pull:
                    if(held>0 || !GillGear.AtPen(at))return false;
                    var stuck=fish.Where(f=>f.At==Berth.Scoop && day.Tick-f.Tugged>=TugGap).OrderBy(f=>f.Seat).FirstOrDefault(); // The one it pulls at.
                    if(stuck==null || !stuck.Head && PenFull)return false;
                    stuck.Tugged=day.Tick;
                    if(--stuck.Tugs>0)return true;
                    if(stuck.Head)fish.Remove(stuck); // Over the side.
                    else {stuck.At=Berth.Well;watch.Duties[slot]?.Credit(Contribution.Fish);}
                    return true;
                case GillAct.Take:
                    if(held>0 || !GillGear.AtPen(at))return false;
                    var first=fish.Find(f=>f.At==Berth.Well && f.Kind==watch.Fishing.Hold.Net)??fish.Find(f=>f.At==Berth.Well); // Those that go with the fish in the tub come first.
                    if(first==null)return false;
                    foreach(var f in fish.Where(f=>f.At==Berth.Well && f.Kind==first.Kind).Take(Armful)){f.At=Berth.Held;f.Seat=slot;}
                    return true;
                case GillAct.Ice:
                    if(held==0 || !chest || !watch.IceOpen)return false;
                    var kind=HeldKind(slot);int room=Math.Min(held,watch.Fishing.NetSpace(kind));
                    if(room==0)return false;
                    foreach(var f in fish.Where(f=>f.At==Berth.Held && f.Seat==slot).Take(room)){f.At=Berth.Iced;watch.Fishing.Hold.Fill(kind,f.Air,f.Size);} // The ice comes with the crew's next step.
                    iced[Array.IndexOf(Kinds,kind)]+=room;
                    return true;
                case GillAct.Drop:
                    if(held==0)return false;
                    PutBack(slot);return true;
                case GillAct.Toss:
                    if(held==0 || !chest || !watch.IceOpen || Room(HeldKind(slot))>0)return false;
                    fish.RemoveAll(f=>f.At==Berth.Held && f.Seat==slot);return true;
                default:return false;
            }
        }
        internal void PutBack(int slot){foreach(var f in fish)if(f.At==Berth.Held && f.Seat==slot)f.At=Berth.Well;}

        /// <summary>How many more fish of this kind the boxes can take. They are packed as the ring net's are, see NetHaul.Room.</summary>
        public int Room(MarketFish kind)=>watch.Fishing.NetRoom(kind);
        public int Space(MarketFish kind)=>watch.Fishing.NetSpace(kind); // Of those, the fish that fit in the tub now.
        /// <summary>Net fish in the tub while it stands in the ice chest, and whether that box has its ice and takes no more.</summary>
        public int Tub=>watch.Fishing.NetTub;
        public bool Packing=>Tub>0 && watch.Fishing.Hold.Stage!=Pack.Filling;
        /// <summary>
        /// Books the box that stands latched on its pad. sealAll takes the one still being packed too, just before a sale or the deadline. commit records one box
        /// in the company's books and returns false to try again later. In practice it is null and boxes are only counted.
        /// </summary>
        public void Stow(Func<CargoItem[],bool> commit,bool sealAll)
        {
            ref var hold=ref watch.Fishing.Hold;
            if(!hold.Netted || hold.Stage!=Pack.Latched && !sealAll)return;
            var box=fish.Where(f=>f.At==Berth.Iced).ToArray();int now=hold.Clock;
            if(commit!=null && !commit(box.Select(f=>new CargoItem(f.Lot,0,f.Group,f.Sample,f.Kind,
                f.Air,f.Grams,Custody.Box,Boxes,f.Ice<0?now:f.Ice,size:f.Size)).ToArray()))return;
            fish.RemoveAll(f=>f.At==Berth.Iced);Boxes++;hold.Clear();
        }
        /// <summary>Weights to hang on the hull, as deck position and kilograms. booked: the company's books already weigh the boxes.</summary>
        public void Loads(Action<V,float> add,bool booked)
        {
            add(GillGear.Bin.Centre,GillGear.Mass);
            foreach(var f in fish)
                if(f.At!=Berth.Pocket)add(f.At==Berth.Held?feet[f.Seat]:f.At==Berth.Iced?watch.Tray:GillGear.Pen.Centre,f.Grams*.001f);
            if(!booked)for(int i=0;i<Boxes;i++)add(Deck.Pad(5-i),12);
        }
    }
}
