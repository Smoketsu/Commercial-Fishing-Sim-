using System;
using System.Collections.Generic;
using System.IO;
using Minnow.Heron;
using V=System.Numerics.Vector3;
using Chore=Minnow.Heron.Job; // Minnow.Job is a crew role. This one is a station on the Heron.

namespace Minnow
{
    // Up to four fish of one school that stay together from the net to the hold.
    public struct FishLot
    {
        public int Id;          // Counts up from 1 each trip. The company's books use it to tell lots apart.
        public int School;      // Index of the school in Population.Groups.
        public uint Fish;       // One bit per fish of that school.
        public StockKind Kind;  // Species of the school.
        public byte Crabs,Strays; // Crabs and small fish still among a box of shrimp.
        public int Air,Ice;     // Trip clock when the fish left the water and when the box was iced. Ice is -1 before that.
        public uint Laid;       // Ice on each part of the box so far, see IceBench.Laid.
    }

    // The Blue Heron's working deck in the main game. HeronWatch runs the machines, exactly as in the practice
    // scene. This class adds what the main game needs: real fish from the grounds, and which fish are in which box.
    public sealed class HeronShip
    {
        public const int MaxBoxes=CommercialHold.Racks; // Boxes that her twelve racks hold, 96. There is no other limit on her catch.
        public const int PerBox=4;                    // Fish in one box, as on Tin Minnow.
        public const float RingRadius=6;              // Radius of the floating net ring, metres. Matches the model.
        public const float RingDepth=4;               // Depth the netting reaches, metres.
        const float deeper=4;                         // Metres that each closed tear lets the ring reach deeper: one to fish that noise has driven down, all three to a school that is not feeding, at about 14 m. Trial.
        public static readonly V RingCentre=new V(-10,0,2-HeronHull.Mid); // Middle of the ring beside the boat, deck metres.
        public const float SounderRange=150;          // The net sounder shows schools closer than this, metres.
        const float shrimpRange=5000;                 // Shrimp and scallops stay put, so their grounds are charted and always shown, metres.
        public const float SpillKnots=4.5f;           // Hauling faster than this sweeps the ring open and frees the fish.
        const int overloadTicks=50;                   // One second above the limit trips the breaker.
        const int powerLimit=6;                       // The generator carries any two of the three loads below.

        public readonly HeronWatch Plant=new HeronWatch(Run.Fishing){Fitted=true,Trawl=new HeronTrawl()};
        public HeronTrawl Trawl=>Plant.Trawl;
        public bool Whole {get;private set;}          // The ring holds everything that is left of its school. Host only.
        public int Ringed {get;private set;}          // Animals that InRing stands for, see Prices.Pack.
        public int InRing {get;private set;}          // Fish that would be caught if the haul started now. With the trawl, fish in the net. With the dredge, scallops in it.
        public bool Tripped {get;private set;}        // The breaker opened by itself. Cleared by restoring power.
        public bool Escaped {get;private set;}        // The last haul was too fast and lost its fish.
        bool astern;                                  // Somebody is where the cod end will come down.
        public int SchoolRange {get;private set;}     // Metres from the ring, or from the boat with the trawl, to the nearest school the net can reach, 0 when none.
        public int SchoolBearing {get;private set;}   // Compass bearing to that school, degrees.
        readonly List<FishLot> raw=new List<FishLot>(),sorted=new List<FishLot>(),iced=new List<FishLot>(),chute=new List<FishLot>();
        readonly FishLot[] held=new FishLot[6],loose=new FishLot[96]; // By crew slot, and by crate on the hold floor.
        readonly List<FishLot>[] racks=new List<FishLot>[12];
        readonly ulong[] seats=new ulong[6];          // Player id mirrored into each hand, 0 when empty.
        readonly List<long> claims=new List<long>();  // Population claims of the haul under way, each of at most 12 fish.
        FishLot haul;                                 // School and fish of those claims.
        int lastLot,booked,overload;                  // booked: boxes already in the company's books.
        // Boxes worth of fish anywhere aboard, finished or not.
        public int Aboard=>Stowed+Trawl.BoxCount();
        int Stowed=>Plant.Raw+Plant.Sorted+Plant.Cut+Plant.Boxes; // The same without the trawl's fish.
        public bool Full=>Aboard>=MaxBoxes;
        internal int PoleRoom(int school)=>Math.Min((MaxBoxes-Aboard)*PerBox+Trawl.Gap(school),Trawl.Space); // How many more fish of a school the hold and the deck take from the poles.
        public int Booked=>booked;

        public HeronShip(){for(int i=0;i<12;i++)racks[i]=new List<FishLot>();}

        static int Count(uint bits){int n=0;for(;bits!=0;bits&=bits-1)n++;return n;}
        static FishLot Take(List<FishLot> from,int at=0){var lot=from[at];from.RemoveAt(at);return lot;}

        // Copies the real crew into the plant, so its reach tests see where everybody stands. hull: places the ones who are in the air.
        // tote, ring: ids of whoever carries the tote and holds the life ring.
        internal void Mirror(Sailor[] crew,Command[] inputs,Frame hull,ulong tote,ulong ring)
        {
            astern=false;
            for(int i=0;i<6;i++)
            {
                var s=crew[i];
                V feet=s.Local?s.Pos:hull.Local(s.World(hull));
                if(!s.Local && feet.Y>-.9f)feet.Y=0; // A jump ends on this spot.
                astern|=s.Id!=0 && s.Mode!=Mode.Ghost && HeronHull.CodEnd.Contains(feet,Deck.Radius,1.78f);
                if(seats[i]!=s.Id){Trawl.PutBack(i);Plant.Poles?.PutBack(i);Trawl.Table.Leave(i);Trawl.Shuck.Leave(i);Trawl.Mend.Leave(i);Trawl.Fish.Leave(i);Trawl.Gut.Leave(i);Trawl.Icing.Leave(i);Plant.Crew[i]=new Hand();seats[i]=s.Id;}
                var h=Plant.Crew[i];
                h.Active=s.Id!=0 && s.Mode==Mode.Deck;h.Engaged=s.Patch!=0 || !CrewRules.Available(s,tote,ring);
                h.Pos=s.Pos+V.UnitZ*HeronHull.Mid;
                h.Yaw=s.Yaw;h.Pitch=s.Pitch;h.Brace=s.Braced!=0;h.Duck=s.Duck!=0;
                if(inputs!=null){h.Input=inputs[i];h.Ease=2;}
            }
        }
        bool Bait(StockKind kind)=>kind==PoleRig.Nehu && Plant.Poles!=null; // Live bait goes into the tank and takes no box.
        // Most fish of this kind that one haul of the ring net can take now: what the tank, or the hold and the deck, have room for.
        int Room(StockKind kind)=>Bait(kind)?PoleRig.Tank-Plant.Poles.Bait:Math.Min((MaxBoxes-Aboard)*PerBox,Trawl.Space);
        // Whether the sounder points to a school. A scallop bed with only a few left is not worth a tow.
        static bool Worth(Population.School s)=>s.Species==ScallopGround.Kind?s.Available>=ScallopGround.Thin:s.Free!=0;
        // The fish of the best school inside the ring. ring: middle of the ring in the world. The net closes under a school whose
        // middle is in the ring, so that comes up whole as soon as the net is deep enough for one of its fish.
        FishLot Look(Population grounds,V ring)
        {
            var best=new FishLot();
            float near=Trawl.Shrimping || Trawl.Dredging?shrimpRange:SounderRange; // Distance to the closest school so far.
            SchoolRange=0;
            for(int i=1;i<grounds.Groups.Length;i++)
            {
                var school=grounds.Groups[i];  // School.Bottom says the same, but Tools/Operations builds with an older Grounds.cs.
                if(!Trawl.Takes(school.Species))continue;
                float range=Inlet.Range(school.Center,ring);
                if(range<near && Worth(school))
                {
                    near=range;SchoolRange=Math.Max(1,(int)range);
                    V to=school.Center-ring;SchoolBearing=((int)(MathF.Atan2(to.X,to.Z)*57.29578f)+360)%360;
                }
                if(range>RingRadius+school.Spread)continue;
                uint inside=0;
                for(int n=0;n<school.Capacity;n++)
                {
                    if((school.Free&(1u<<n))==0)continue;
                    var fish=school.Sample(n,grounds.Tick);
                    if(fish.Depth<=RingDepth+deeper*Trawl.Mend.Closed && Inlet.Range(fish.Point,ring)<=RingRadius)inside|=1u<<n;
                }
                if(inside!=0 && range<=RingRadius)inside=school.Free;
                if(Count(inside)>Count(best.Fish))best=new FishLot{School=i,Fish=inside,Kind=school.Species};
            }
            return best;
        }
        // Runs one E or R press for crew slot i. Only the host calls this. expected: the job the player saw.
        // clock: trip clock in ticks. hull: the boat now. Returns false when nothing happened.
        internal bool Use(int i,int click,Chore expected,bool alt,Population grounds,Frame hull,int clock)
        {
            var h=Plant.Crew[i];
            if(h.Box!=(held[i].Id!=0))throw new InvalidOperationException("Crate without fish");
            if(expected==Chore.Net)
            {
                if(grounds==null || Plant.NetPhase==0 && (Full || Trawl.Landed || Trawl.Open))return false;
                if(Plant.NetPhase==0)Escaped=false;
                if(Trawl.On)
                {
                    bool shoot=Plant.NetPhase==0;
                    if(!Plant.Use(i,click,expected,alt))return false;
                    Plant.Haul=0; // The fish land in the cod end, not on the sorting table.
                    if(shoot)Trawl.Shoot(hull);
                    Plant.NetTime=shoot?HeronTrawl.ShootSeconds:HeronTrawl.HaulSeconds;
                    return true;
                }
                if(Plant.NetPhase==2 && Plant.Context(i,alt)==Chore.Net && Plant.NetTime<=0 && Plant.Power)
                {
                    haul=Look(grounds,hull.World(RingCentre));
                    uint seen=haul.Fish;haul.Fish=0; // seen: the fish inside the ring, one bit each.
                    for(int room=Room(haul.Kind);seen!=0 && room>0;room=Room(haul.Kind)-Count(haul.Fish)) // Population hands out at most 12 at once.
                    {
                        long op=grounds.NextRodOperation();
                        uint some=grounds.Reserve(op,haul.School,grounds.Tick,seen,room);
                        if(some==0)break;
                        claims.Add(op);haul.Fish|=some;seen&=~some;
                    }
                    Plant.Haul=0; // The fish land on deck, or in the bait tank.
                    if(Plant.Use(i,click,expected,alt))return true;
                    Release(grounds);return false;
                }
            }
            if(expected==Chore.Sort || expected==Chore.Cut && sorted.Count>0 && Gutted(sorted[0].Kind) || expected==Chore.Pack && iced.Count>0 && iced[0].Ice<0)return false; // These are games. The bench takes the box in the next tick.
            int bay=Plant.Bay(h.Pos),crate=Plant.Nearest(h.Pos); // Read before the press moves anything.
            if(!Plant.Use(i,click,expected,alt))return false;
            switch(expected)
            {
                case Chore.Cut:iced.Add(Take(sorted));break;
                case Chore.Pack:held[i]=Take(iced);break;
                case Chore.Return:iced.Insert(0,held[i]);held[i]=default;break;
                case Chore.Load:chute.Add(held[i]);held[i]=default;break;
                case Chore.Take:held[i]=Take(chute);break;
                case Chore.Stow:racks[bay].Add(held[i]);held[i]=default;break;
                case Chore.Remove:held[i]=Take(racks[bay],racks[bay].Count-1);break;
                case Chore.Pickup:held[i]=loose[crate];loose[crate]=default;break;
                case Chore.Power:Tripped=false;overload=0;break;
            }
            return true;
        }
        void Release(Population grounds)
        {
            foreach(long op in claims)grounds?.Close(op,false);
            claims.Clear();haul=default;Plant.Haul=0;
        }
        // The boat is picked up and thrown: a net in the water goes with its catch, and so does every crate that isn't behind a closed gate or in somebody's arms.
        // shortcut: a new net is on the drum at once and costs nothing, charge for it when the kraken comes in contracts
        internal void Shaken(Population grounds)
        {
            if(Plant.NetPhase!=0){Release(grounds);if(Trawl.On)Trawl.Lose(grounds);Trawl.Mend.Tear();Plant.NetPhase=0;Plant.NetTime=0;}
            Array.Clear(Plant.Loose,0,96);Array.Clear(loose,0,96);
            for(int b=0;b<12;b++)
                while(!Plant.Shut[b] && Plant.Count[b]>Plant.Strapped[b]){Plant.Count[b]--;racks[b].RemoveAt(racks[b].Count-1);}
            for(int i=0;i<6;i++)Plant.Poles?.PutBack(i);
            Plant.Revision++;
        }
        // Crew slot i has a pusher or a fishing pole in both hands.
        internal bool Holds(int i)=>Trawl.Holds(i) || Plant.Poles?.Held(i)>=0;
        // Crew slot i drops the crate, pusher or pole in their arms.
        internal void Drop(int i)
        {
            Trawl.PutBack(i);Plant.Poles?.PutBack(i);
            var h=Plant.Crew[i];
            if(!h.Box)return;
            bool below=h.Lower;
            int spot=Array.FindIndex(Plant.Loose,b=>!b.On); // ReleaseBox uses the first free place.
            Plant.Spill(i);
            if(below)loose[spot]=held[i];else iced.Insert(0,held[i]);
            held[i]=default;
        }
        // One 50 Hz tick after the crew has moved. pumping: the bilge pump runs. red: the engine is overheated.
        internal void Step(Population grounds,Frame hull,float throttle,bool pumping,bool red,int clock)
        {
            Trawl.Stock=grounds;
            V ahead=hull.Direction(V.UnitZ),right=hull.Direction(V.UnitX);
            Plant.Speed=V.Dot(hull.Velocity,ahead);
            Plant.Throttle=throttle;Plant.Heading=hull.Heading;
            // Plant.Roll is positive with the starboard side up. Plant.Pitch is positive bow down, which slides
            // loose crates forward.
            Plant.Roll=MathF.Asin(Math.Clamp(right.Y,-1,1))*57.29578f;
            Plant.Pitch=-MathF.Asin(Math.Clamp(ahead.Y,-1,1))*57.29578f;
            Span<int> before=stackalloc int[12];
            for(int b=0;b<12;b++)before[b]=Plant.Count[b];
            Span<bool> was=stackalloc bool[96];
            for(int k=0;k<96;k++)was[k]=Plant.Loose[k].On;
            bool hauling=Plant.NetPhase==3;
            if(hauling && claims.Count>0 && MathF.Abs(Plant.Knots)>SpillKnots){Release(grounds);Escaped=true;}
            Trawl.Blocked=hauling && Trawl.On && astern && Plant.NetTime<=.1f;
            if(Trawl.Blocked)Plant.NetTime=.1f; // The winch waits until they stand clear.
            if(!PoleRig.Here)Plant.Poles=null;else Plant.Poles??=new PoleRig();
            Plant.Step();
            Trawl.Tow(Plant,grounds,hull,MaxBoxes-Stowed);
            if(!Trawl.On && grounds!=null && (Plant.NetPhase is 1 or 2))
                for(int i=1;i<grounds.Groups.Length;i++) // The netting keeps a school calm and draws it to the middle of the ring, as Tin Minnow's net does.
                {
                    V way=Fishery.Flat(hull.World(RingCentre))-Fishery.Flat(grounds.Groups[i].Center); // From the school to that middle.
                    if(Trawl.Takes(grounds.Groups[i].Species) && way.Length()<=NetHaul.HerdReach)NetHaul.Draw(grounds,i,way);
                }
            if(hauling && Plant.NetPhase==0)
            {
                if(Trawl.On)Trawl.Land(grounds,clock);else Land(grounds,clock);
                Trawl.Mend.Tear();
            }
            Plant.Poles?.Step(Plant,grounds,hull,PoleRoom,
                (school,index,at,speed,yaw)=>Trawl.Swing(school,index,at,speed,yaw,clock));
            Trawl.Step(Plant,lot=>{lot.Id=++lastLot;raw.Add(lot);Plant.Raw++;Plant.Made++;Plant.Revision++;},clock);
            for(int n=0;n<32 && Plant.NetPhase==3 && Trawl.Within.Count<HeronTrawl.Shown;n++) // The ring net's catch.
                if((haul.Fish&(1u<<n))!=0)Trawl.Within.Add(((MarketFish)(byte)haul.Kind,new FishMark(Trawl.Size(haul.School,n),100)));
            if(claims.Count>0){Trawl.Bag=Count(haul.Fish);Trawl.Tally=Trawl.Bag*Prices.Pack((MarketFish)(byte)haul.Kind,Prices.At);}
            var table=Trawl.Table;
            if(table.Clean){table.Clear();sorted.Add(Take(raw));Plant.Raw--;Plant.Sorted++;Plant.Revision++;}
            if(!table.Busy && raw.Count>0 && raw[0].Kind==ShrimpGround.Kind)
            {
                table.Load(Count(raw[0].Fish),raw[0].Crabs,raw[0].Strays,raw[0].Id);Plant.Revision++;
            }
            var shuck=Trawl.Shuck;
            if(shuck.Clean)
            {
                var lot=Take(raw);                    // The box that has just been shucked.
                for(int n=0,k=0;n<32;n++)             // k: place on the table of fish n of the school.
                    if((lot.Fish&(1u<<n))!=0 && (shuck.Lost>>k++&1)!=0)lot.Fish&=~(1u<<n);
                shuck.Clear();Plant.Raw--;Plant.Revision++;
                if(lot.Fish!=0){sorted.Add(lot);Plant.Sorted++;} // Nothing goes on when every one of them was cut to pieces.
            }
            if(!shuck.Busy && raw.Count>0 && raw[0].Kind==ScallopGround.Kind){shuck.Load(Count(raw[0].Fish));Plant.Revision++;}
            StepBenches(clock);
            HeronHull.Bagged=Trawl.Landed;HeronHull.Hanging=!Trawl.Dredging;
            int next=0; // Crates falling from racks this tick took free places in the same order as the racks.
            for(int b=0;b<12;b++)
                if(Plant.Count[b]<before[b])
                {
                    while(was[next] || !Plant.Loose[next].On)next++;
                    loose[next++]=Take(racks[b],racks[b].Count-1);
                }
            int load=(Plant.NetTime>0?3:0)+(pumping?2:0)+(Plant.Drop>0?2:0);
            overload=Plant.Power && load>powerLimit?overload+1:0;
            if(Plant.Power && (red || overload>overloadTicks))
            {
                Plant.Power=false;Tripped=true;Plant.Revision++;
            }
            if(grounds!=null && Plant.Tick%10==0)
            {
                var look=Look(grounds,Trawl.On?hull.Origin:hull.World(RingCentre));
                int inside=Math.Min(Count(look.Fish),Room(look.Kind)); // No more than the crew will get.
                Whole=look.Fish!=0 && look.Fish==grounds.Groups[look.School].Free;
                Trawl.Beds=0;int bed=0; // bed: its place in ScallopGround.All, in the same order as their schools.
                foreach(var s in grounds.Groups)if(s.Species==ScallopGround.Kind){if(Worth(s))Trawl.Beds|=1<<bed;bed++;}
                InRing=Trawl.Dredging?Trawl.Keep:Trawl.On?Trawl.Bag:Plant.NetPhase==3?Count(haul.Fish):inside;
                Ringed=Trawl.On || Plant.NetPhase==3?Trawl.Tally:inside*Prices.Pack((MarketFish)(byte)look.Kind,Prices.At);
            }
        }
        static bool Gutted(StockKind kind)=>kind!=ShrimpGround.Kind && kind!=ScallopGround.Kind; // Whether the knife goes to it at the second bench.
        // Moves the boxes that are done at a bench on to the next one, puts new ones there, and notes what lies on each for the screens.
        void StepBenches(int clock)
        {
            var fish=Trawl.Fish;var gut=Trawl.Gut;var ice=Trawl.Icing;
            if(fish.Clean){fish.Clear();sorted.Add(Take(raw));Plant.Raw--;Plant.Sorted++;Plant.Revision++;}
            if(!fish.Busy && raw.Count>0 && Gutted(raw[0].Kind)){fish.Load(Count(raw[0].Fish),raw[0].Id);Plant.Revision++;}
            if(gut.Clean){gut.Clear();iced.Add(Take(sorted));Plant.Sorted--;Plant.Cut++;Plant.Revision++;}
            int on=iced.FindIndex(l=>l.Id==ice.Box); // The box that got ice in this tick. Somebody may just have put another one in front of it.
            if(on>=0)
            {
                var lot=iced[on];lot.Laid=ice.Laid;
                if(lot.Ice<0 && !ice.Busy){lot.Ice=clock;Plant.Revision++;}
                iced[on]=lot;
            }
            if(iced.Count==0)ice.Clear();
            else if(ice.Box!=iced[0].Id)ice.Load(iced[0].Id,iced[0].Ice<0?iced[0].Laid:IceBench.Whole); // One that somebody brought back is ready.
            for(int b=0;b<3;b++)
            {
                var from=b==0?raw:b==1?sorted:iced;var lot=from.Count>0?from[0]:default; // The box at the front of this bench.
                var box=Trawl.Benches[b];box.Kind=(MarketFish)(byte)lot.Kind;box.Fish.Clear();
                if(lot.Kind==ShrimpGround.Kind || b==0 && lot.Kind==ScallopGround.Kind)continue; // ShrimpView and ScallopView draw these.
                for(int n=0;n<32;n++)
                    if((lot.Fish&(1u<<n))!=0)box.Fish.Add(new FishMark(Trawl.Size(lot.School,n),FishMark.FreshAt(lot.Air,lot.Ice,clock)));
            }
            if(!gut.Busy && sorted.Count>0 && Gutted(sorted[0].Kind)){gut.Load(sorted[0].Id,Trawl.Benches[1]);Plant.Revision++;}
        }
        void Land(Population grounds,int clock)
        {
            foreach(long op in claims)grounds.Close(op,true);
            claims.Clear();
            if(haul.Kind==PoleRig.Nehu){Plant.Poles?.Fill(Count(haul.Fish));haul=default;return;}
            Trawl.Dump(haul,clock,Plant.Tick);haul=default;
        }
        // Books every new box behind a fully closed rack gate. commit: puts the fish in the company's hold and
        // says whether it accepted them. Null in practice, where boxes are only counted.
        public bool Stow(Func<CargoItem[],bool> commit)
        {
            bool changed=false;
            for(int b=0;b<12;b++)
            {
                if(!Plant.Shut[b] || Plant.Gate[b]>.01f)continue;
                while(Plant.Strapped[b]<racks[b].Count)
                {
                    var lot=racks[b][Plant.Strapped[b]];
                    var box=new CargoItem[Count(lot.Fish)];
                    int offset=0; // Position of the fish inside its lot.
                    var kind=(MarketFish)(byte)lot.Kind;
                    for(int n=0;n<32;n++)
                        if((lot.Fish&(1u<<n))!=0)
                        {
                            int size=CommercialHold.Sized(kind)?Trawl.Size(lot.School,n):-1; // Size number of fish n.
                            box[offset]=new CargoItem(lot.Id,offset++,lot.School,n,kind,lot.Air,
                                NetHaul.Weigh(kind,size),Custody.Box,booked,lot.Ice,size:size);
                        }
                    if(commit!=null && !commit(box))return changed;
                    booked++;Plant.Strapped[b]++;Plant.Revision++;changed=true;
                }
            }
            return changed;
        }
    }

    // What one player's screen knows about the working deck. The host reads its live HeronShip. Guests read packets
    // of about 450 bytes, up to 2100 with fish all over the deck and crates all over the hold. Every packet is complete, so a lost one needs no repair.
    public sealed class ShipPacket
    {
        const byte layout=157;                        // Raise when the fields below or in HeronTrawl.Write change.
        public HeronWatch Plant {get;private set;}    // Null until the first packet.
        public int Epoch {get;private set;}=-1;       // Trial the packet belongs to, the same number as Snapshot.Epoch.
        public int InRing,Ringed,Aboard,Booked,SchoolRange,SchoolBearing; // Same meaning as in HeronShip.
        public bool Tripped,Escaped;                  // Same meaning as in HeronShip.
        public bool Full=>Aboard>=HeronShip.MaxBoxes;
        public const int Datagram=1200;               // A longer packet has to go reliably, because only then does the network cut it into pieces.
        const int header=19;                          // Bytes before the trawl's part. The plant follows that.
        int tick;                                     // Host tick of the last packet, so a late one is ignored.
        // Host: point this screen at the live deck.
        public void Follow(HeronShip s,int epoch)
        {
            Plant=s.Plant;Epoch=epoch;tick=s.Plant.Tick;
            InRing=s.InRing;Ringed=s.Ringed;Aboard=s.Aboard;Booked=s.Booked;Tripped=s.Tripped;Escaped=s.Escaped;
            SchoolRange=s.SchoolRange;SchoolBearing=s.SchoolBearing;
        }
        // Guest: runs the plant on by one tick until the next packet. Only the host ends a haul, because only the host knows what it
        // brings and whether the stern is clear for the trawl.
        public void Predict()
        {
            if(Plant.NetPhase==3)Plant.NetTime=MathF.Max(Plant.NetTime,.1f);
            Plant.Step();
        }
        public static byte[] Write(HeronShip s,int epoch)
        {
            var trawl=new MemoryStream();
            s.Trawl.Write(new BinaryWriter(trawl));
            s.Plant.Poles?.Write(new BinaryWriter(trawl)); // Only in Noio Bay.
            byte[] plant=HeronWire.Write(s.Plant,0),data=new byte[header+trawl.Length+plant.Length];
            BitConverter.GetBytes(epoch).CopyTo(data,0);
            data[4]=(byte)s.InRing;data[5]=(byte)s.Aboard;data[6]=(byte)s.Booked;
            data[7]=(byte)((s.Tripped?1:0)|(s.Escaped?2:0)|(s.Plant.Poles!=null?8:0));
            BitConverter.GetBytes((ushort)s.SchoolRange).CopyTo(data,8);
            BitConverter.GetBytes((ushort)s.SchoolBearing).CopyTo(data,10);
            data[12]=layout;
            BitConverter.GetBytes((ushort)trawl.Length).CopyTo(data,13);BitConverter.GetBytes(s.Ringed).CopyTo(data,15);
            trawl.ToArray().CopyTo(data,header);plant.CopyTo(data,header+(int)trawl.Length);
            return data;
        }
        // False when the packet is damaged, late or from an earlier trial. The old state then stays.
        public bool Read(byte[] data)
        {
            if(data==null || data.Length<=header || data.Length>4096 || data[12]!=layout)return false;
            int epoch=BitConverter.ToInt32(data,0);
            if(epoch<Epoch)return false;
            int split=header+BitConverter.ToUInt16(data,13); // Where the plant starts.
            if(split>=data.Length)return false;
            HeronWatch next;
            try
            {
                next=HeronWire.Read(data.AsSpan(split).ToArray(),out _,true);
                var trawl=new MemoryStream(data,header,split-header);
                next.Trawl=HeronTrawl.Read(new BinaryReader(trawl));
                if((data[7]&8)!=0)next.Poles=PoleRig.Read(new BinaryReader(trawl));
                if(trawl.Position!=trawl.Length)return false;
            }
            catch(Exception e) when(e is IOException || e is InvalidDataException){return false;} // The second is not an IOException.
            if(epoch==Epoch && next.Tick<=tick)return false;
            next.Fitted=true;Plant=next;HeronHull.Bagged=next.Trawl.Landed;HeronHull.Hanging=!next.Trawl.Dredging;Epoch=epoch;tick=next.Tick;
            InRing=data[4];Ringed=BitConverter.ToInt32(data,15);Aboard=data[5];Booked=data[6];Tripped=(data[7]&1)!=0;Escaped=(data[7]&2)!=0;
            SchoolRange=BitConverter.ToUInt16(data,8);SchoolBearing=BitConverter.ToUInt16(data,10);
            return true;
        }
    }

    // Words for the Heron's stations in the main game. HeronUI already has most of them.
    public static class ShipGuide
    {
        // The text for crew slot seat, or null when no station of the Heron is in reach.
        public static string Hint(ShipPacket p,int seat)
        {
            string text=Station(p,seat);
            var t=p.Plant.Trawl;
            if(p.Plant.Context(seat,true)!=Chore.Toss)return text;
            int slot=t.Nearest(p.Plant.Crew[seat].Pos);
            var one=t.Loose.Find(f=>f.Slot==slot);    // What R would throw.
            return (text==null?"":text+"     ")+(one.Kind==Rubble.Kind?"R  Throw the "+Rubble.Name(one.Mark)+" over the side":one.Kind==ScallopGround.Kind?"R  Throw scallop in the hatch":"R  Throw fish in the hatch");
        }
        static string Station(ShipPacket p,int seat)
        {
            var w=p.Plant;var h=w.Crew[seat];
            var job=w.Context(seat);          // What E would do here.
            var other=w.Context(seat,true);   // What R would do here.
            var t=w.Trawl;
            if(w.Poles?.Hint(w,seat) is string pole)return pole;
            string some=Some(t);              // What is in the net.
            if(job==Chore.Untie)return (t.Dredging?"E  Dump the dredge   /   ":"E  Untie cod end   /   ")+some;
            if(job==Chore.None && t.Shuck.Busy && ShrimpTable.At(h) && !t.Holds(seat))
            {
                int held=t.Shuck.Held(seat);  // The shell this player has the knife in.
                return t.Shuck.Hurt(seat)?"Cut your glove   Slide the knife slower":t.Shuck.Left==0?"All shucked":held<0?"Hold LMB on a shell  Put the knife in":
                    t.Shuck.Shells[held].Stage==Shell.Shut?"Slide the knife slowly across":t.Shuck.Shells[held].Stage==Shell.Slit?"Flick it open":
                    t.Shuck.Shells[held].Torn?"Meat is torn   Slide slower or lose it":"Slide slowly to scoop the meat out";
            }
            if(job==Chore.None && t.Table.Busy && ShrimpTable.At(h) && !t.Holds(seat))
                return t.Table.Hurt(seat)?"Pinched   Grab crabs from behind":t.Table.Count==0?"Clean":
                    "Hold LMB  Grab a crab or fish, flick it over the side";
            if(job==Chore.None && !t.Holds(seat))
            {
                if(t.Fish.Busy && ShrimpTable.At(h))
                {
                    int held=Array.FindIndex(t.Fish.Strays,s=>s.On && s.Seat==seat); // What this player has in their hand.
                    return t.Fish.Hurt(seat)?"Pinched   Grab crabs from behind":t.Fish.Count==0?"Sorted":held<0?"Hold LMB  Grab a fish and flick it forward, rubbish over the side":
                        FishTable.Fish(held)?"Flick it forward to the next bench":"Flick it over the side";
                }
                if(t.Gut.Busy && ShrimpTable.At(h,1))
                    return t.Gut.Hurt(seat)?"The knife slipped   Follow the line":t.Gut.Left==0?"All gutted":t.Gut.Seat==seat?"Draw the knife along the line":
                        t.Gut.Seat>=0?"Somebody has the knife in":"Hold LMB at the ring  Gut the fish"+(t.Gut.Left>1?"   /   "+t.Gut.Left+" left":"");
                if(t.Icing.Busy && ShrimpTable.At(h,2))
                    return t.Icing.Scoop(seat)==0?"Hold LMB on the ice  Fill the scoop":"Hold LMB  Shake ice over the whole box";
            }
            if(t.Holds(seat))return job==Chore.HangUp?"E  Hang up pusher":(t.Loose.Exists(f=>f.Kind==Rubble.Kind)?"Hold LMB  Push rock out of the port to starboard     G  Put down":"Hold LMB  Walk to push fish     G  Put down");
            if(job==Chore.TakePusher)return "E  Take deck pusher";
            if(job==Chore.None && t.Mend.Busy && NetBench.At(w,seat))
                return t.Mend.Hurt(seat)?"You skipped a knot   The twine is tangled":Array.Exists(new[]{0,1,2},n=>t.Mend.Holder(n)==seat)?"Draw it to the next knot   Skip none":
                    $"Hold LMB on a needle  Mend the net   /   {NetBench.Tears-t.Mend.Closed} torn";
            if(job==Chore.None && other==Chore.None && !h.Box)return w.Fault==1 && h.Lower?"Chute jammed. Lock the feed on deck":null;
            if(job==Chore.Net && w.NetTime<=0 && w.Power && Math.Abs(w.Knots)<=3)
            {
                string gear=t.Dredging?"dredge":t.Shrimping?"shrimp net":t.On?"trawl":"net",swap=other==Chore.FitRing?"     R  Fit ring net":
                    other==Chore.FitTrawl?"     R  Fit trawl":other==Chore.FitShrimp?"     R  Fit shrimp net":other==Chore.FitDredge?"     R  Fit scallop dredge":"";
                return w.NetPhase==0?t.Landed?t.Dredging?"Empty the dredge first":"Empty the cod end first":t.Open?"The net is still emptying":
                    p.Full?$"Hold full   /   {HeronShip.MaxBoxes} boxes aboard":(t.Mend.Wanted?"Somebody is mending the net!   ":"")+"E  Shoot "+gear+swap:
                    $"E  Haul {gear}   /   "+(t.Dredging?some:$"{Prices.Say(p.Ringed)} {(t.Shrimping?"shrimp":"fish")} in the {(t.On?"net":"ring")}");
            }
            if(job==Chore.Power && !w.Power)return p.Tripped?"E  Reset breaker":"E  Restore power";
            if(job==Chore.Sort && w.Raw==0)return "Nothing to sort";
            if(job==Chore.Cut && w.Sorted==0)return "Nothing to gut";
            if(job==Chore.Cut && t.Benches[1].Kind==MarketFish.Scallop)return "E  Bag the meat  /  "+w.Sorted+" waiting";
            if(job==Chore.Pack)return w.Cut==0?"Nothing to ice":"E  Take iced crate"+(w.Cut>1?"  /  "+(w.Cut-1)+" more waiting":"");
            string text=HeronUI.Prompt(w,seat);
            return h.Box?text+"     G  Put down":text;
        }
        // What is in the net or the dredge, for the crew to read.
        static string Some(HeronTrawl t)=>t.Dredging?Prices.Say(t.Tally)+" scallops, "+(t.Bag-t.Keep)+" rocks":Prices.Say(t.Tally)+(t.Shrimping?" shrimp":" fish");
        public static string Net(ShipPacket p)
        {
            var w=p.Plant;var t=w.Trawl;
            if(t.Blocked && w.Power && Math.Abs(w.Knots)<3.5f)return "Stand clear of the stern";
            if(w.NetTime>0)
            {
                string what=w.NetPhase==1?"Shooting":"Hauling";
                return !w.Power?what+" stopped   No power":Math.Abs(w.Knots)>=3.5f?what+" stopped   Slow down":
                    $"{what}   {w.NetTime:F0} s"+(w.NetPhase!=3?"":t.Dredging?(w.NetTime<HeronTrawl.Hang && t.Bag>0?"   Mind the dredge":""):$"   {Prices.Say(p.Ringed)} {(t.Shrimping?"shrimp":"fish")}");
            }
            string some=Some(t); // What is in the net.
            string clear=t.Loose.Count>0?"   Clear the deck first":t.Dredging?"   Dredge full":"   Net full"; // What lies on deck takes the room of the next haul.
            if(t.Landed)return t.Dredging?t.Open?"Tipped out":"On deck":t.Open?"Cod end open":some+" in the cod end";
            if(t.Dredging && w.NetPhase==2)
                return t.Broke?"Weak link broke   Haul the dredge in":t.Fast?"Fast on a boulder   Engine to neutral":t.Slack?"Rope slack   Tow on":p.Full?"Enough for the hold":t.Stuffed?clear.Trim():
                    t.Above<=.5f?"On the bottom":$"{t.Above:F0} m off the bottom   Slow down"; // Catch says what is in it.
            if(t.Shrimping && w.NetPhase==2 && t.Slack)return "Rope slack   Tow on";
            if(t.Open)return "The fish drop on deck";
            if(t.Stuffed && !p.Full)return (w.NetPhase==0?"On the drum":t.On?some:"Set")+clear;
            if(t.Shrimping && w.NetPhase==2 && !p.Full)
                return (t.Snagged?"Snagged   Speed up":t.Shut?"Mouth shut   Tow faster":(t.Above<.5f?"On the bottom":$"{t.Above:F0} m off the bottom")+(t.Above>HeronTrawl.Band?"   Too fast":""))+"   "+some;
            if(t.On)return w.NetPhase==0?Drum(t):p.Full?some+"   Enough for the hold":
                (t.Shut?"Mouth shut   Tow faster":"Towing")+"   "+some;
            if(w.NetPhase==2 && p.InRing==0 && p.SchoolRange>0 && p.SchoolRange<HeronShip.RingRadius && !p.Full && w.Poles==null)return "Set   School too deep"+(t.Mend.Closed<NetBench.Tears?"   Mend the net":"");
            if(w.NetPhase==2)return $"Set   {Prices.Say(p.Ringed)} fish in the ring";
            return p.Escaped?"Too fast   Catch lost":Drum(t);
        }
        static string Drum(HeronTrawl t)=>"On the drum"+(t.Mend.Closed>0?$"   {t.Mend.Closed} of {NetBench.Tears} mended":"");
        // What lies loose on deck, each kind by its own name whatever gear is on the winch now. Null for a clear deck.
        public static string Pile(HeronTrawl t)
        {
            int rocks=0,shells=0,shrimp=0,fish=0; // Rubble, and the animals that the pieces on deck stand for.
            foreach(var f in t.Loose)
            {
                int many=Prices.Pack((MarketFish)(byte)f.Kind,Prices.At);
                if(f.Kind==Rubble.Kind)rocks++;else if(f.Kind==ScallopGround.Kind)shells+=many;else if(f.Kind==ShrimpGround.Kind)shrimp+=many;else fish+=many;
            }
            string text=(shells>0?", "+Prices.Say(shells)+" scallops":"")+(shrimp>0?", "+Prices.Say(shrimp)+" shrimp":"")+(fish>0?", "+Prices.Say(fish)+" fish":"")+(rocks>0?", "+rocks+" rocks":"");
            return text==""?null:text.Substring(2)+" on deck";
        }
        // Whether there are scallops in the dredge, on a line of its own from the tow until it is empty. gained: how many came in just now. Null when there is nothing to tell.
        public static string Catch(ShipPacket p,int gained)
        {
            var t=p.Plant.Trawl;
            if(!t.Dredging || t.Broke || t.Open && t.Keep==0 || !t.Landed && p.Plant.NetPhase<2)return null;
            return t.Keep>0?"Scallops in the dredge   "+Prices.Say(t.Tally)+(gained>0?"   +"+Prices.Count(MarketFish.Scallop,gained):""):t.Bag>0?"Only rock in the dredge":p.Plant.NetPhase==2?"Nothing in the dredge yet":"Nothing in the dredge";
        }
        public static string Chute(HeronWatch w)=>w.Damage?"Handwheel broken":w.Fault==1?"Jammed":w.Locked?"Locked":
            !w.Power?"No power":w.Waiting==2?"Full":w.Drop>0?"Moving":"Ready";
    }

    public sealed partial class Watch
    {
        // The Blue Heron's deck machinery, null aboard the other boats.
        public HeronShip Ship {get;private set;}
        void ResetShip()
        {
            Ship=Deck.Boat==Boat.BlueHeron?new HeronShip():null;
            Crab=Deck.Boat==Boat.Northbound?new NorthboundShip():null;
        }
        void DropCrate(ulong id)
        {
            int i=Find(id);
            if(Ship==null || i<0)return;
            Ship.Drop(i);
            if(Crew[i].Hands>=HandPose.Crate)Crew[i].Hands=HandPose.Idle;
        }
        // Host only. A press on one of the Heron's own stations. click: rises with every press of this player.
        public bool ShipRequest(ulong id,int click,Chore job,bool alt,Frame hull)
        {
            int i=Find(id);
            if(Ship==null || i<0 || id==0)return false;
            if(Kraken.Carries && job is Chore.Net or Chore.TakePole or Chore.Chum)return false; // No net, line or bait into the sea from a boat in the air.
            ref var s=ref Crew[i];
            bool crate=s.Hands>=HandPose.Crate; // Or a pusher.
            if(s.Hands==HandPose.Gnome || s.Mode!=Mode.Deck || s.Partner!=0 || s.Patch!=0 && job!=Chore.Ladder && job!=Chore.Escape && job!=Chore.Power ||
                !crate && !CrewRules.Available(s,Box.Owner,Line.User))return false;
            Ship.Mirror(Crew,null,hull,Box.Owner,Line.User);
            bool shoot=job==Chore.Net && Ship.Plant.NetPhase==0;
            if(!Ship.Use(i,click,job,alt,Grounds,hull,Fishing.Hold.Clock))return false;
            if(shoot)Snatch(Ship.Trawl.Mend.Snatch(Ship.Plant,i),hull);
            var h=Ship.Plant.Crew[i];
            if(job==Chore.Ladder || job==Chore.Escape)
            {
                // shortcut: the inside ladders move a person at once, add a climb when there is an animation for it
                h.Climb=0;s.Board(h.Pos-V.UnitZ*HeronHull.Mid);
            }
            s.Hands=h.Box?HandPose.Crate:Ship.Holds(i)?HandPose.Pusher:HandPose.Idle;
            return true;
        }
        // The net runs out with somebody's hands still in it. over: who, a bit for each crew slot. It pulls them up over the tub and out over the port rail.
        void Snatch(int over,Frame hull)
        {
            for(int i=0;i<6;i++)
            {
                if((over>>i&1)==0)continue;
                ref var s=ref Crew[i];
                // Above the tub and the rail, and clear of the drum and the canopy's post.
                s.Pos=hull.World(new V(s.Pos.X,1.15f,Math.Clamp(s.Pos.Z,2.7f-HeronHull.Mid,3.85f-HeronHull.Mid)));
                s.Velocity=hull.At(s.Pos)+hull.Direction(new V(-6.5f,3.2f,0)); // Trial.
                s.Mode=Mode.Air;s.Duck=s.Braced=s.Thrown=0;s.Revision++;
            }
        }
        void StepShip(Command[] inputs,Frame hull)
        {
            if(Ship==null)return;
            for(int i=0;i<6;i++) // A crate falls when its carrier is knocked down, grabbed or washed away.
                if((Ship.Plant.Crew[i].Box || Ship.Holds(i)) && (Crew[i].Mode!=Mode.Deck || Crew[i].Partner!=0))DropCrate(Crew[i].Id);
            Ship.Mirror(Crew,inputs,hull,Box.Owner,Line.User);
            Ship.Plant.WinchPace=Refit.Haul;
            Ship.Step(Grounds,hull,Throttle,Risk.Water.Pump!=0,Readings.Red!=0,Fishing.Hold.Clock);
            for(int i=0;i<6;i++)
            {
                var h=Ship.Plant.Crew[i];
                if(h.Stun>0) // A sliding crate hit their legs.
                {
                    h.Stun=0;
                    if(Crew[i].Mode==Mode.Deck && Crew[i].Protected==0){Release(Crew[i].Id);Crew[i].KnockDown();}
                }
                if(h.Box)Crew[i].Hands=HandPose.Crate;
                else if(Ship.Holds(i))Crew[i].Hands=HandPose.Pusher;
                else if(Crew[i].Hands>=HandPose.Crate)Crew[i].Hands=HandPose.Idle;
            }
        }
    }
}
