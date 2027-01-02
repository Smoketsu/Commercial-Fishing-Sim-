using System;
using System.IO;
using System.Collections.Generic;
using System.Linq;
using V=System.Numerics.Vector3;

namespace Minnow
{
    // What one screen knows about the net's catch. The net's shape travels separately in NetImage.
    // Netted is a count that every screen shows from the turn round the school on. The kinds and sizes follow once the marker is hooked, so the fish can be drawn in the net.
    public sealed class HaulState
    {
        public struct Loose{public MarketFish Kind;public FishMark Mark;public V Spot;} // A fish lying on deck. Mark: its size and freshness.
        public const int MostLoose=60;                 // Loose fish one message can list. Later ones appear as earlier ones are picked up.
        public const int MostMarks=NetHaul.MostFish+NetHaul.ScoopFish+NetHaul.WellFish+6*NetHaul.ScoopFish; // Fish in every other place at once.
        public const int MostBytes=49+2*MostMarks+15*MostLoose; // Largest message: 49 bytes, 15 for each loose fish and two for each other. Fits one network packet.
        public int Tick;                    // Host tick when this was written. Zero means nothing received.
        public int Sea;                     // Trial epoch this belongs to. Older than the world means ignore it.
        public HaulPhase Phase;
        public byte Purse;                  // Percent of the bottom drawn shut.
        public byte Pocket,Scoop,Big,Herring; // Fish in the closed net from the hook on, in the scoop, and of each kind in the well. Big ones are NetHaul.Large, so mackerel or salmon.
        public byte PocketHerring,ScoopHerring; // How many fish in the pocket and in the scoop are herring. The rest are big ones.
        public byte Lift;                   // Scoop's progress to the well. NetHaul.LiftTicks means it hangs there.
        public float Sway;                  // Scoop's distance from the middle of the well, metres.
        public byte Boxes,IcedBig,IcedHerring;
        public byte RoomBig,RoomHerring; // Fish of each kind the boxes still have room for.
        public byte SpaceBig,SpaceHerring; // Those of them that fit in the tub in the ice chest now.
        public byte Tub;                    // Net fish in the tub while it stands in the chest.
        public bool Packing;                // That box has its ice and takes no more fish.
        public byte Escaped;                // Fish that got out before the bottom shut.
        public byte Netted;                 // Fish the net has round it, see NetHaul.Netted.
        public bool Powered,Overboard;
        public short Spare;                 // Ticks until the spare net is ready.
        public readonly byte[] Held=new byte[6];                 // Fish in each crew slot's arms.
        public readonly MarketFish[] HeldKind=new MarketFish[6]; // and their kind.
        public readonly List<Loose> OnDeck=new List<Loose>();
        readonly List<FishMark> marks=new List<FishMark>(); // Size and freshness of the fish in the pocket, the scoop, the well and each crew slot's arms, in that order. Herring come first in each place.
        // The mark of fish i in one place. seat: crew slot, for Berth.Held.
        public FishMark Mark(Berth at,int i,int seat=0)
        {
            if(at>Berth.Pocket)i+=Pocket;
            if(at>Berth.Scoop)i+=Scoop;
            if(at>Berth.Well){i+=InWell;for(int k=0;k<seat;k++)i+=Held[k];}
            return i<marks.Count?marks[i]:new FishMark(FishMark.Usual,100);
        }
        public int Room(MarketFish kind)=>kind==MarketFish.Herring?RoomHerring:RoomBig;
        public int Space(MarketFish kind)=>kind==MarketFish.Herring?SpaceHerring:SpaceBig;
        public int InWell=>Big+Herring;
        /// <summary>How many fish the pieces in the pocket stand for, see Prices.Pack.</summary>
        public string InPocket=>Prices.Say(PocketHerring*Prices.Pack(MarketFish.Herring,Prices.At)+(Pocket-PocketHerring)*Prices.Pack(NetHaul.Large,Prices.At));
        /// <summary>Fish of this kind in the well.</summary>
        public int Well(MarketFish kind)=>kind==MarketFish.Herring?Herring:Big;
        /// <summary>Fish that still fit in the box in the ice chest are aboard or in the closed net, also when the well has no room for them yet. kind: what is in that box. slot: who asks, whose own fish don't count. spot: place in OnDeck of such a fish, or -1.</summary>
        public bool More(MarketFish kind,int slot,out int spot)
        {
            spot=-1;
            if(Tub is 0 or 4 || Packing)return false;
            spot=OnDeck.FindIndex(f=>f.Kind==kind);
            int Of(int all,int herring)=>kind==MarketFish.Herring?herring:all-herring;
            bool more=spot>=0 || Well(kind)+Of(Scoop,ScoopHerring)+Of(Pocket,PocketHerring)>0;
            for(int i=0;i<Held.Length;i++)more|=i!=slot && Held[i]>0 && HeldKind[i]==kind;
            return more;
        }
        /// <summary>Fish between the net and the ice chest.</summary>
        public int Waiting=>Pocket+Scoop+InWell+OnDeck.Count+Held.Sum(n=>n);
        /// <summary>The box in the ice chest has to be packed now: it is full, begun, or the last one.</summary>
        public bool Pack=>Packing || Tub==4 || Tub>0 && Waiting==0;

        public static HaulState From(NetHaul h,int tick,int sea)
        {
            var phase=h.Phase;
            var inside=(phase>=HaulPhase.Pursing && phase<=HaulPhase.Pocket?h.Within:Array.Empty<(MarketFish Kind,FishMark Mark)>()).OrderBy(f=>f.Kind!=MarketFish.Herring).ToArray(); // Fish in the closed net, herring first.
            var s=new HaulState{Tick=tick,Sea=sea,Phase=phase,Purse=(byte)(h.Rig.Purse*100),
                Pocket=(byte)inside.Length,PocketHerring=(byte)inside.Count(f=>f.Kind==MarketFish.Herring),Scoop=(byte)h.Count(Berth.Scoop),
                Big=(byte)h.Count(Berth.Well,NetHaul.Large),Herring=(byte)h.Count(Berth.Well,MarketFish.Herring),
                ScoopHerring=(byte)h.Count(Berth.Scoop,MarketFish.Herring),Lift=(byte)h.Lift,Sway=h.Sway,Boxes=(byte)h.Boxes,IcedBig=(byte)h.Big,IcedHerring=(byte)h.Herring,
                RoomBig=(byte)h.Room(NetHaul.Large),RoomHerring=(byte)h.Room(MarketFish.Herring),
                SpaceBig=(byte)h.Space(NetHaul.Large),SpaceHerring=(byte)h.Space(MarketFish.Herring),Tub=(byte)h.Tub,Packing=h.Packing,
                Escaped=(byte)(phase>=HaulPhase.Gathering?Math.Min(255,h.Escaped):0),
                Powered=h.Powered,Overboard=h.Overboard,Spare=(short)h.Spare,Netted=(byte)h.Netted};
            for(int i=0;i<6;i++){s.Held[i]=(byte)h.Held(i);s.HeldKind[i]=h.HeldKind(i);}
            foreach(var f in h.All)if(f.At==Berth.Deck && s.OnDeck.Count<MostLoose)s.OnDeck.Add(new Loose{Kind=f.Kind,Mark=h.Mark(f),Spot=f.Spot});
            void Note(Berth at,int seat=0) // Adds the marks of one place, herring first.
            {
                foreach(bool herring in new[]{true,false})
                    foreach(var f in h.All)if(f.At==at && (at!=Berth.Held || f.Seat==seat) && f.Kind==MarketFish.Herring==herring)s.marks.Add(h.Mark(f));
            }
            foreach(var f in inside)s.marks.Add(f.Mark);
            Note(Berth.Scoop);Note(Berth.Well);
            for(int i=0;i<6;i++)Note(Berth.Held,i);
            return s;
        }
        public byte[] Write()
        {
            using var buffer=new MemoryStream(256);using var w=new BinaryWriter(buffer);
            w.Write(Tick);w.Write(Sea);w.Write((byte)Phase);w.Write(Purse);w.Write(Pocket);w.Write(Scoop);w.Write(Big);w.Write(Herring);
            w.Write(PocketHerring);w.Write(ScoopHerring);w.Write(Lift);w.Write(Sway);w.Write(Boxes);w.Write(IcedBig);w.Write(IcedHerring);w.Write(RoomBig);w.Write(RoomHerring);
            w.Write(SpaceBig);w.Write(SpaceHerring);w.Write(Tub);w.Write(Packing);
            w.Write(Escaped);w.Write(Powered);w.Write(Overboard);w.Write(Spare);
            for(int i=0;i<6;i++){w.Write(Held[i]);w.Write((byte)HeldKind[i]);}
            foreach(var m in marks)w.Write(m.Bits); // The counts above say how many.
            w.Write((byte)OnDeck.Count);
            foreach(var f in OnDeck){w.Write((byte)f.Kind);w.Write(f.Mark.Bits);w.Write(f.Spot.X);w.Write(f.Spot.Y);w.Write(f.Spot.Z);}
            w.Write(Netted); // Last, so a build from before it reads the rest.
            return buffer.ToArray();
        }
        public static HaulState Read(byte[] data)
        {
            using var r=new BinaryReader(new MemoryStream(data));
            var s=new HaulState{Tick=r.ReadInt32(),Sea=r.ReadInt32(),Phase=(HaulPhase)r.ReadByte(),Purse=r.ReadByte(),Pocket=r.ReadByte(),
                Scoop=r.ReadByte(),Big=r.ReadByte(),Herring=r.ReadByte(),PocketHerring=r.ReadByte(),ScoopHerring=r.ReadByte(),Lift=r.ReadByte(),Sway=r.ReadSingle(),Boxes=r.ReadByte(),
                IcedBig=r.ReadByte(),IcedHerring=r.ReadByte(),RoomBig=r.ReadByte(),RoomHerring=r.ReadByte(),
                SpaceBig=r.ReadByte(),SpaceHerring=r.ReadByte(),Tub=r.ReadByte(),Packing=r.ReadBoolean(),
                Escaped=r.ReadByte(),Powered=r.ReadBoolean(),Overboard=r.ReadBoolean(),Spare=r.ReadInt16()};
            for(int i=0;i<6;i++){s.Held[i]=r.ReadByte();s.HeldKind[i]=(MarketFish)r.ReadByte();}
            int count=s.Pocket+s.Scoop+s.InWell; // Fish that are not on deck.
            foreach(int n in s.Held)count+=n;
            for(;count>0;count--)s.marks.Add(new FishMark(r.ReadUInt16()));
            for(int n=r.ReadByte();n>0;n--)
                s.OnDeck.Add(new Loose{Kind=(MarketFish)r.ReadByte(),Mark=new FishMark(r.ReadUInt16()),Spot=new V(r.ReadSingle(),r.ReadSingle(),r.ReadSingle())});
            if(r.BaseStream.Position<data.Length)s.Netted=r.ReadByte(); // Missing from a host of an older build.
            return s;
        }
    }

    // Turns the last received state into the one next useful action and its on-screen words.
    // The host and guests use the same code, so they get the same answers.
    public static class HaulGuide
    {
        internal static float Aim(Sailor s,V point) // 1 when the player looks straight at the point.
        {
            V eye=s.Pos+V.UnitY*(s.Height-.15f),d=point-eye;
            float pitch=s.Pitch*MathF.PI/180;
            V view=Motor.Wish(new Command{Yaw=s.Yaw,Z=1})*MathF.Cos(pitch)-V.UnitY*MathF.Sin(pitch);
            return V.Dot(view,d)/MathF.Max(.01f,d.Length());
        }
        public const string NoTub="Pack the box in the chest first"; // The fish in hand can't go in the tub now, see Fishery.NetSpace.
        // Actions for the E, R and G keys. Any of them may be None. slot: this player's crew slot.
        // use: what E does. take: what R does. drop: what G does. The returned words are null away from the net's work places.
        // sharks: Threat.Hungry, so a fish thrown from beside the well draws them off.
        public static string Find(Sailor self,HaulState s,int slot,int cargo,bool iceOpen,out HaulAct use,out HaulAct take,out HaulAct drop,bool sharks=false)
        {
            use=take=drop=HaulAct.None;
            if(self.Id==0 || self.Mode!=Mode.Deck)return null;
            int held=s.Held[slot];
            bool loose=false; // A fish on deck within reach and in view, of the kind already in hand.
            foreach(var f in s.OnDeck)
                loose|=held<NetHaul.ScoopFish && (held==0 || f.Kind==s.HeldKind[slot]) && NetHaul.AtFish(self.Pos,f.Spot) && Aim(self,f.Spot+V.UnitY*.05f)>.8f;
            if(held>0)
            {
                drop=HaulAct.Drop;
                string load=$"{Prices.Count(s.HeldKind[slot],held)} {s.HeldKind[slot].ToString().ToLowerInvariant()}";
                if(Fishery.AtIce(self.Pos,cargo))
                {
                    if(!iceOpen)return "E  Open ice chest     G  Put down";
                    if(s.Room(s.HeldKind[slot])==0){drop=HaulAct.Toss;return $"No box left for {load}     G  Throw back";} // An act of its own, because a crewmate may take the last room after this player has read "Put down".
                    if(s.Space(s.HeldKind[slot])==0)return NoTub+"     G  Put down";
                    use=HaulAct.Ice;return $"E  Box {load}     G  Put down";
                }
                string down="G  Put down"; // Words for the G key.
                if(sharks && NetHaul.AtWell(self.Pos)){drop=HaulAct.Feed;down="G  Throw one to the sharks";}
                if(loose){use=HaulAct.Pick;return "E  Pick up fish     "+down;}
                return $"Carry {load} to the ice chest     {down}";
            }
            if(loose){use=HaulAct.Pick;return "E  Pick up fish";}
            if(!NetHaul.AtWell(self.Pos) || Aim(self,NetHaul.Well)<.72f)return null;
            if(s.InWell>0)take=HaulAct.Take;
            string tray=take==HaulAct.None?"":"     R  Take fish from the well";
            if(s.Scoop>0)
            {
                if(s.Lift<NetHaul.LiftTicks)return "Scoop coming over"+tray;
                if(s.InWell+s.Scoop>NetHaul.WellFish)return "Well is full"+tray;
                use=HaulAct.Tip;
                return (MathF.Abs(s.Sway)<=NetHaul.Steady?"E  Tip the scoop   /   Steady":"E  Tip the scoop   /   Swinging, fish may miss")+tray;
            }
            if(s.Phase==HaulPhase.Pocket && s.Pocket>0)
            {
                if(s.RoomBig+s.RoomHerring==0){drop=HaulAct.Open;return "No boxes left     G  Let the last fish go"+tray;}
                use=HaulAct.Scoop;return $"E  Scoop fish     {s.InPocket} in the pocket"+tray;
            }
            return take==HaulAct.None?null:"R  Take fish from the well";
        }
        /// <summary>
        /// The one thing this player should do next with the net, in a few words that fit one line. s: the catch. n: what else the screen shows.
        /// A line starts with a key only where that key works at once. Away from the winch, the prompt at the crosshair names the key. "LMB" and "Shift + LMB" stand for the winch keys. Keys.Say puts in the player's own keys.
        /// </summary>
        public static string Step(HaulState s,NetSight n)
        {
            bool alone=n.Crew<2;                            // Nobody else aboard, so only the autopilot can steer while this player hauls.
            bool solo=alone || n.Living==1;                 // One player left to do both jobs. With a ghost aboard the autopilot won't steer either.
            bool steers=n.Job==NetJob.Skipper && !alone,winch=n.Job==NetJob.Winch; // Which of the two jobs this player has now. Alone, the next one is always on deck.
            if(s.Overboard)return "Get the swimmer aboard first";
            if(!s.Powered)return "No power to the winch";
            if(n.Held>0)return s.Room(n.HeldKind)>0?"Take the fish to the ice chest":"Throw them back at the open ice chest";
            if(n.Job==NetJob.Deck && s.Pack)return s.Packing?"Seal the box and carry it to its pad":"Add ice to the box in the chest";
            // A lone player who took the wheel back still has to stop the engine before leaving it for the winch.
            if(s.Phase>=HaulPhase.Pursing && s.Phase<=HaulPhase.Gathering && (steers || n.Job==NetJob.Skipper && n.Throttle>.05f))
                return n.Throttle>.05f?"Put the engine in neutral":"Stay still while the net comes in";
            string take=n.Drive==NetDrive.Stopped?"Reset the winch, left rear corner":"Take the winch, left rear corner";
            bool fits=s.Big>0 && s.RoomBig>0 || s.Herring>0 && s.RoomHerring>0; // Some fish in the well still have a box to go in.
            const string wheel="Someone must take the wheel";
            if(solo && (!alone || !n.Steered || n.Job==NetJob.Skipper) && (s.Phase==HaulPhase.Ready && !fits || s.Phase==HaulPhase.Setting && !n.Ready))
                return alone?"Alone? Draw a path at the chart table":"Needs two: one steers, one hauls";
            switch(s.Phase)
            {
                case HaulPhase.Spare:return $"Spare net ready in {(s.Spare+49)/50} s";
                case HaulPhase.Ready:
                    if(steers)return "Pass the school on your left, 4 to 5 kn";
                    if(winch && (n.Steered || !solo || !fits))return n.Steered?Pay("Pay out beside the school"):wheel;
                    return fits?"Ice the fish left in the well":!n.Steered?"Take the wheel":n.Manned?"Wait for the skipper to line up":take;
                case HaulPhase.Setting:
                    if(n.Ready)return steers?"Stay still for the hook":winch?"E  Hook the net marker now":"Hook the marker at the winch";
                    if(!n.Steered)return winch?wheel:"Take the wheel";
                    if(winch && n.Drive==NetDrive.Recovering)return "Keep holding, net coming in";
                    if(n.Piled)return steers?"Net is piling up. Speed up":winch?"Let go until the boat pulls away":"Wait for the boat to pull away";
                    if(steers)return n.Metres<TurnBack?"Turn left round the school":n.Range>Approach?"Steer back to the net marker":Failing(n);
                    if(winch)return n.Metres>=NetGear.Capacity?"Wait for the net marker":n.Drive==NetDrive.Paying?"Keep holding while the boat circles":Pay("Pay out the net");
                    return n.Manned?"Wait for the skipper to circle":take;
                case HaulPhase.Pursing:
                    if(!winch)return !n.Manned?take:n.Drive==NetDrive.Recovering?$"Net closing, {s.Purse}% shut":"Wait for the winch to shut the net";
                    return Wind("Shut the net now",$"{s.Purse}% shut");
                case HaulPhase.Gathering:
                    if(!winch)return n.Manned?"Wait at the well for the fish":take;
                    return Wind("Haul the net in");
                default:
                    // Fish in the well are safe, so the last net can come in before they are iced.
                    if(s.Pocket+s.Scoop==0)return winch?Wind("Haul the last net in"):steers?"Stay still for the last net":
                        fits?"Take fish from the well to the ice":n.Manned?"Wait for the last net":take;
                    if(steers)return "Stay still while they scoop";
                    if(winch)return "E  Leave the winch to scoop fish";
                    if(s.Scoop>0 && s.InWell+s.Scoop<=NetHaul.WellFish)return "Tip the scoop when it is steady";
                    if(s.Scoop==0 && s.RoomBig+s.RoomHerring==0)return "No boxes left. Let the last fish go";
                    if(s.Scoop==0 && s.InWell+NetHaul.ScoopFish<=NetHaul.WellFish)return $"Scoop fish at the well, {s.InPocket} left";
                    return "Take fish from the well to the ice"; // With no box for them, the chest is also where they go over the side.
            }
            // After a brake by hand the winch starts only on a fresh press.
            string Pay(string job)=>n.Stuck?"Let go, then hold LMB":"LMB  "+job;
            string Wind(string job,string going="net coming in")=>n.Drive==NetDrive.Recovering?"Keep holding, "+going:
                n.Stuck?"Let go, then Shift + LMB":"Shift + LMB  "+job;
        }
        /// <summary>Whether there are fish in the net, for every screen, or null while there is nothing to tell. s: the catch. metres: net out.</summary>
        public static string Inside(HaulState s,float metres)
        {
            bool open=s.Phase==HaulPhase.Setting; // The ring still has a gap, so fish can swim in or out.
            if(s.Phase==HaulPhase.Ready || s.Phase==HaulPhase.Spare || open && metres<NetGear.HookNet)return null;
            if(s.Netted==0)return open?"No fish in the ring yet":s.Phase==HaulPhase.Pocket?null:"No fish in the net"; // An empty pocket is one they have just emptied.
            return $"The {(open?"ring":"net")} is {s.Netted*100/NetHaul.MostFish}% full";
        }
        const float TurnBack=60;           // Metres of net out when the skipper leaves the circle for the marker.
        const float Approach=15;           // Metres from the marker where the hook's limits start to matter.
        // The first limit that keeps the marker from being hooked. Shows a number only for that one. Enough net is always out by TurnBack.
        static string Failing(NetSight n)
        {
            const float knots=1.9438f; // Knots in one metre per second.
            if(n.Pace>NetGear.HookPace)return $"Slow down: {n.Pace*knots:F1} of {NetGear.HookPace*knots:F0} kn";
            if(n.Inside)return "Keep the marker on your left";
            return n.Range>NetGear.HookNear?$"Closer to the marker: {n.Range:F0} of {NetGear.HookNear:0.#} m":"Hold still beside the marker";
        }
    }

    /// <summary>Where the fish in the closed net are drawn: a ball in its middle that is squeezed as the net comes in. Only for the picture, the host never asks.</summary>
    public static class NetBall
    {
        public const float Tight=.61f,Wide=2.4f; // Radius of the ball in the pocket alongside, and with plenty of net round it, metres.
        const float Clear=.8f;              // Share of the open water between the middle and the nearest netting that the fish use.
        /// <summary>Radius of the ball, metres. floats: the top of the closed net in order, world metres. middle: their middle.</summary>
        public static float Room(ReadOnlySpan<V> floats,V middle)
        {
            // shortcut: the ball sticks out of a ring narrower than about 1.2 m, and of one bent so far that its middle lies outside it. No ring in 3,280 simulated
            // shapes was like that until its bottom was mostly shut, and a shut net has no inside to keep to. Pick another middle if an open one ever does.
            float near=float.MaxValue;      // Level distance from the middle to the nearest netting, metres.
            for(int i=0,j=floats.Length-1;i<floats.Length;j=i++)
            {
                V a=floats[j]-middle,way=floats[i]-floats[j];a.Y=way.Y=0; // One panel: its start from the middle, and its length and direction.
                float along=way.LengthSquared()<1e-6f?0:Math.Clamp(-V.Dot(a,way)/way.LengthSquared(),0,1); // Share of the panel up to its nearest point.
                near=MathF.Min(near,(a+way*along).Length());
            }
            return Math.Clamp(near*Clear,Tight,Wide);
        }
        /// <summary>Radius of the ball in a net drawn half metres wide to each side, or 0 when no fish fit into it any more. open: see Open.</summary>
        public static float Fit(float half,float open)=>half*Clear<Tight?0:MathF.Min(Tight+(Wide-Tight)*open,half*Clear);
        const float Air=.8f;                // Time a leap out of the water takes, seconds.
        /// <summary>How open the net is round the fish: 0 in the pocket alongside, 1 with plenty of room. The farther off, the bigger the fish and their splashes are drawn. room: see Room.</summary>
        public static float Open(float room)=>Math.Clamp((room-Tight)/(Wide-Tight),0,1);
        /// <summary>
        /// Penned fish mill about with their backs out of the water and leap in turn, about every two seconds each. That is what a crew sees of them from the deck.
        /// i: the fish. time: seconds. open: see Open. Returns the height of its middle above the water in metres, how far its nose points up in degrees,
        /// and the seconds since it last broke the surface, on its way out or back in.
        /// </summary>
        public static (float Height,float Nose,float Splash) Leap(int i,float time,float open)
        {
            float every=1.7f+.4f*(i%3),t=time+i*.83f; // Seconds from one leap to the next, and its own clock.
            t=MathF.Max(0,t-every*MathF.Floor(t/every)); // Seconds since it left the water. Rounding can take it just below 0.
            if(t>=Air)return (-.01f,0,t-Air);
            float u=t/Air;                  // Share of the leap that is done.
            return (-.01f+4*(.45f+.6f*open)*u*(1-u),55-110*u,t);
        }
        /// <summary>A fish that drops out of a net onto deck or a table: how far it still is above where it comes to rest, metres, and how far it still has to turn over, degrees. age: seconds since it fell.</summary>
        public static (float Up,float Turn) Drop(float age)
        {
            const float high=.6f,land=.35f,hop=.9f; // Metres it falls, the seconds that takes, and the speed at which it bounces, metres a second.
            if(age<0)return (high,270);
            if(age<land)return (high*(1-age*age/(land*land)),270*(1-age/land));
            float t=age-land,up=MathF.Max(0,hop*t-4.905f*t*t); // One small bounce.
            return (up,up*300);
        }
        /// <summary>Place of fish i from the middle of the net, level, metres. turn: its way round the ball, degrees. room: see Room.</summary>
        public static V Place(int i,float turn,float room)
        {
            float a=turn*MathF.PI/180,wide=room/Tight; // The angle in radians, and the ball's size against the tight one.
            return new V(MathF.Sin(a),0,MathF.Cos(a))*((.25f+.09f*(i%5))*wide);
        }
    }

    /// <summary>Which of the drawn schools is the one in the closed net, and how far it has gone over into it. Only for the picture, the host never asks.</summary>
    public sealed class NetSchool
    {
        const float Reach=17.5f;            // Farthest that its middle may be from the middle of the net when that closes, metres: the ring that the whole net makes.
        const float Jump=6;                 // Farthest that a school swims between two frames, even with some updates lost, metres. Beyond that it is another school.
        int slot=-1;                        // Its place among the drawn schools, or -1 for none. The places change hands as schools come and go.
        V real;                             // Where it really was in the last frame, world metres.
        float share;                        // 0 swims free, 1 is in the net.
        bool full;                          // The net held fish in the last frame.
        int trip=-1;                        // Epoch of the last frame.
        /// <summary>How far the school in place i has gone over into the net, 0 to 1.</summary>
        public float Share(int i)=>i==slot?share:0;
        /// <summary>Once a frame. schools: where each drawn school really is. net: middle of the net. fish: whether it is closed with fish in it. epoch: of this trip. dt: seconds since the last frame.</summary>
        public void Step(ReadOnlySpan<V> schools,V net,bool fish,int epoch,float dt)
        {
            bool joined=epoch!=trip;        // A new trip, or this player just joined.
            if(joined || slot<0){slot=-1;share=0;}
            // It is chosen once, as the net closes: the nearest one, because the net gathers it in its middle. Others may pass later.
            if(fish && (joined || !full)){slot=Nearest(schools,net,Reach);share=joined?1:0;}
            else if(slot>=0)slot=Nearest(schools,real,Jump);
            full=fish;trip=epoch;
            if(slot<0)return;
            real=schools[slot];
            share=Math.Clamp(share+(fish?.7f:-.7f)*dt,0,1);
            if(share==0 && !fish)slot=-1;   // It is back where it swims.
        }
        // The school nearest to p, or -1 if none is within reach metres.
        static int Nearest(ReadOnlySpan<V> schools,V p,float reach)
        {
            int best=-1;
            for(int i=0;i<schools.Length;i++)
            {
                float far=Fishery.Flat(schools[i]-p).Length();
                if(far<reach){best=i;reach=far;}
            }
            return best;
        }
    }

    public enum NetJob : byte { Skipper, Winch, Deck } // Who has the wheel, who holds the winch, and everyone else.
    /// <summary>What one player's screen knows besides the catch, for the tip about the next step.</summary>
    public struct NetSight
    {
        public NetJob Job;       // This player's job at the moment. Deck at the wheel too while the autopilot steers.
        public int Held;         // Fish in this player's arms,
        public MarketFish HeldKind; // and their kind.
        public int Crew;         // Players aboard, this one included. The autopilot works only for one.
        public int Living;       // Those of them who are not ghosts.
        public bool Steered;     // Someone has the wheel, or the autopilot steers.
        public bool Manned;      // Someone holds the winch.
        public bool Stuck;       // The winch button is still down from before the winch was braked by hand, so holding it does nothing.
        public NetDrive Drive;   // What the winch is doing.
        public float Metres;     // Net out, metres.
        public float Range;      // Level distance from the roller to the net marker, metres.
        public bool Inside;      // The marker lies more than NetGear.HookSide to the right of the roller, where it can't be hooked.
        public float Pace;       // The boat's speed at the roller, metres per second.
        public float Throttle;   // Engine order, from -1 astern to 1 ahead. Its size is what counts.
        public bool Ready;       // The marker can be hooked now.
        public bool Piled;       // Slack net is piling up beside the boat.
        /// <summary>Fills in what follows from the boat and the marker. hull: the boat. marker: end of the net, world metres.</summary>
        public void Aim(Frame hull,V marker)
        {
            V roller=hull.World(NetGear.Roller);
            V gap=hull.Local(marker)-NetGear.Roller;gap.Y=0; // Marker from the roller, deck metres. Negative X is outboard.
            V pace=hull.At(roller);pace.Y=0;
            // shortcut: the marker's own drift is left out, so the speed shown can be a little off. Send it with the net if players miss hooks.
            Range=gap.Length();Inside=gap.X>NetGear.HookSide;Pace=pace.Length();
        }
    }
}
