using System;
using System.Collections.Generic;
using System.IO;
using V=System.Numerics.Vector3;

namespace Minnow
{
    /// <summary>What one screen knows about the gillnet. Every message is complete, so a lost one needs no repair.</summary>
    public sealed class GillState
    {
        // A caught fish that is not in a box yet.
        public struct Fish
        {
            public MarketFish Kind;
            public FishMark Mark;              // Its size and freshness.
            public Berth At;                   // Pocket: in the net outside the boat. Scoop: in the mesh over the pen.
            public byte Seat;                  // Crew slot when Held, place over the pen when Scoop.
            public float Arc;                  // Metres along the net from its first node, to a quarter of a metre.
            public byte Tugs;                  // Pulls that still hold it in the mesh.
            public bool Head;                  // A seal ate the rest.
        }
        public const int MostSent=80;          // Fish one message can list. More than the net, the pen and six pairs of arms hold.
        public const int MostBytes=60+10*(GillRig.Panels+1)+8*MostSent; // Largest message. Fits one network packet.
        public int Tick;                       // Host tick when this was written. Zero means nothing received.
        public int Sea;                        // Trial epoch this belongs to. Older than the world means ignore it.
        public GillStage Stage;
        public V[] Nodes=Array.Empty<V>();     // Weights along the bottom of the net that are in the water, world metres, from the hooked end while hauling.
        public float Lead,Hauled;              // Line between the hooked marker and the net, and how much of that and of the net has come in, metres.
        public sbyte Touch;                    // First node that still lies on the bottom, or -1.
        public float Load;                     // Pull of the net on the boat, newtons, to 20.
        public float Speed;                    // Of the hauler, metres a second, to a hundredth.
        public bool Jammed,Rushed,Seal,Overboard,Powered,Turned; // As in GillRig.
        public byte Struck,Bitten;             // Counters of fish that swam into the net and of fish a seal took. A change makes a splash.
        public float Last;                     // Where along the net the last of those happened, metres.
        public byte Boxes;                     // Closed boxes.
        public readonly byte[] Iced=new byte[2],Room=new byte[2]; // Fish of each of GillRig.Kinds iced this trip, and how many more the boxes take.
        public readonly byte[] Space=new byte[2]; // Of those, the fish that fit in the tub in the ice chest now.
        public byte Tub;                       // Net fish in the tub while it stands in the chest.
        public bool Packing;                   // That box has its ice and takes no more fish.
        public readonly List<Fish> Caught=new List<Fish>();

        public int Count(Berth at){int n=0;foreach(var f in Caught)if(f.At==at)n++;return n;}
        /// <summary>Whole fish in the net outside the boat.</summary>
        public int InNet{get{int n=0;foreach(var f in Caught)if(f.At==Berth.Pocket && !f.Head)n++;return n;}}
        /// <summary>Heads a seal left in the net outside the boat.</summary>
        public int Heads{get{int n=0;foreach(var f in Caught)if(f.At==Berth.Pocket && f.Head)n++;return n;}}
        /// <summary>Nothing more can swim in. A head takes up a place like a whole fish.</summary>
        public bool NetFull=>Count(Berth.Pocket)>=GillRig.MostFish;
        /// <summary>As GillRig.PenFull: carried fish keep their place in the pen.</summary>
        public bool PenFull=>Count(Berth.Well)+Count(Berth.Held)>=GillRig.PenHolds;
        /// <summary>Whether something hangs in the mesh over the pen. head: the next one to pull is only a head, which needs no place in the pen.</summary>
        public bool Hangs(out bool head)
        {
            int first=99;head=false;           // Lowest place over the pen. That one is pulled first.
            foreach(var f in Caught)if(f.At==Berth.Scoop && f.Seat<first){first=f.Seat;head=f.Head;}
            return first<99;
        }
        /// <summary>Fish in a crew slot's arms, and their kind.</summary>
        public int Held(int slot,out MarketFish kind){int n=0;kind=0;foreach(var f in Caught)if(f.At==Berth.Held && f.Seat==slot){n++;kind=f.Kind;}return n;}
        public int RoomFor(MarketFish kind)=>Room[kind==GillRig.Kinds[0]?0:1];
        public int SpaceFor(MarketFish kind)=>Space[kind==GillRig.Kinds[0]?0:1];
        /// <summary>The box in the ice chest has to be packed now: it is full, begun, or the last one.</summary>
        public bool Pack=>Packing || Tub==4 || Tub>0 && Stage==GillStage.Aboard && Caught.Count==0;
        /// <summary>A marker is in reach, but the boat goes too fast to hook it.</summary>
        public bool TooFast(Frame hull)=>Stage==GillStage.Fishing && Nodes.Length>1 && Hookable(hull)<0 && GillRig.Beside(Nodes[0],Nodes[^1],hull)>=0;
        /// <summary>The marker that can be hooked now, 0 or 1, or -1.</summary>
        public int Hookable(Frame hull)=>Stage!=GillStage.Fishing || Nodes.Length<2?-1:GillRig.Hookable(Nodes[0],Nodes[^1],hull);

        /// <summary>
        /// Where a place on the net's lower edge is, world metres, while the net leads to or from the boat. arc: metres from its first node. guide: the roller.
        /// Out of the water it hangs in a shallow bow. A place that has come aboard is at the guide.
        /// home: how much has come in, metres, for a screen that smooths it between two messages. Null takes Hauled.
        /// </summary>
        public V Place(float arc,V guide,float? home=null)
        {
            float hauled=home??Hauled;
            int n=Nodes.Length;
            if(n==0)return guide;
            bool hauls=Stage==GillStage.Hauling;
            if(Stage==GillStage.Running && arc>(n-1)*GillRig.Pitch) // Between the last node and the roller.
                return Bow(Nodes[n-1],guide,(arc/GillRig.Pitch-n+1));
            if(hauls)
            {
                int end=Touch<0?n-1:Touch;     // The node it leads to.
                float reach=Lead+end*GillRig.Pitch-hauled,along=Lead+arc-hauled; // Metres from the guide to that node, and to this place.
                if(along<=0)return guide;
                if(along<reach)return Bow(guide,Nodes[end],along/reach);
            }
            int i=Math.Clamp((int)(arc/GillRig.Pitch),0,Math.Max(0,n-2));
            return n==1?Nodes[0]:V.Lerp(Nodes[i],Nodes[i+1],Math.Clamp(arc/GillRig.Pitch-i,0,1));
        }
        static V Bow(V a,V b,float t){t=Math.Clamp(t,0,1);return V.Lerp(a,b,t)-V.UnitY*(MathF.Min(1.5f,.08f*V.Distance(a,b))*4*t*(1-t));}

        public static GillState From(GillRig r,int tick,int sea)
        {
            var s=new GillState{Tick=tick,Sea=sea,Stage=r.Stage,Nodes=new V[r.Count],Lead=r.Lead,Hauled=r.Hauled,Touch=(sbyte)r.Touch,
                Load=r.Pull.Length(),Speed=r.Speed,Jammed=r.Jammed,Rushed=r.Rushed,Seal=r.Seal,Overboard=r.Overboard,Powered=r.Powered,Turned=r.Turned,
                Struck=r.Struck,Bitten=r.Bitten,Last=r.Last,Boxes=(byte)r.Boxes,Tub=(byte)r.Tub,Packing=r.Packing};
            for(int i=0;i<r.Count;i++)s.Nodes[i]=r.Node(i);
            for(int k=0;k<2;k++){s.Iced[k]=(byte)r.Iced(k);s.Room[k]=(byte)r.Room(GillRig.Kinds[k]);s.Space[k]=(byte)r.Space(GillRig.Kinds[k]);}
            foreach(var f in r.All)
                if(f.At!=Berth.Iced && s.Caught.Count<MostSent)
                    s.Caught.Add(new Fish{Kind=f.Kind,Mark=r.Mark(f),At=f.At,Seat=(byte)f.Seat,Arc=f.Arc,Tugs=(byte)f.Tugs,Head=f.Head});
            return s;
        }
        public byte[] Write()
        {
            using var buffer=new MemoryStream(512);using var w=new BinaryWriter(buffer);
            w.Write(Tick);w.Write(Sea);w.Write((byte)Stage);w.Write(Lead);w.Write(Hauled);w.Write(Touch);
            w.Write((byte)Math.Clamp((int)MathF.Round(Load/20),0,255));w.Write((byte)MathF.Round(Speed*100));
            w.Write((byte)((Jammed?1:0)|(Rushed?2:0)|(Seal?4:0)|(Overboard?8:0)|(Powered?16:0)|(Turned?32:0)));
            w.Write(Struck);w.Write(Bitten);w.Write((byte)MathF.Round(Last*4));w.Write(Boxes);
            for(int k=0;k<2;k++){w.Write(Iced[k]);w.Write(Room[k]);w.Write(Space[k]);}
            w.Write(Tub);w.Write(Packing);
            w.Write((byte)Nodes.Length);
            foreach(var p in Nodes){w.Write(p.X);w.Write(p.Z);w.Write((short)MathF.Round(p.Y*100));}
            w.Write((byte)Caught.Count);
            foreach(var f in Caught)
            {
                w.Write((byte)f.Kind);w.Write(f.Mark.Bits);w.Write((byte)f.At);w.Write(f.Seat);
                w.Write((byte)MathF.Round(f.Arc*4));w.Write(f.Tugs);w.Write(f.Head);
            }
            return buffer.ToArray();
        }
        public static GillState Read(byte[] data)
        {
            using var r=new BinaryReader(new MemoryStream(data));
            var s=new GillState{Tick=r.ReadInt32(),Sea=r.ReadInt32(),Stage=(GillStage)r.ReadByte(),Lead=r.ReadSingle(),Hauled=r.ReadSingle(),Touch=r.ReadSByte(),
                Load=r.ReadByte()*20,Speed=r.ReadByte()*.01f};
            int flags=r.ReadByte();            // The six switches, in the order Write packs them.
            s.Jammed=(flags&1)!=0;s.Rushed=(flags&2)!=0;s.Seal=(flags&4)!=0;s.Overboard=(flags&8)!=0;s.Powered=(flags&16)!=0;s.Turned=(flags&32)!=0;
            s.Struck=r.ReadByte();s.Bitten=r.ReadByte();s.Last=r.ReadByte()*.25f;s.Boxes=r.ReadByte();
            for(int k=0;k<2;k++){s.Iced[k]=r.ReadByte();s.Room[k]=r.ReadByte();s.Space[k]=r.ReadByte();}
            s.Tub=r.ReadByte();s.Packing=r.ReadBoolean();
            s.Nodes=new V[r.ReadByte()];
            for(int i=0;i<s.Nodes.Length;i++){float x=r.ReadSingle(),z=r.ReadSingle();s.Nodes[i]=new V(x,r.ReadInt16()*.01f,z);}
            for(int n=r.ReadByte();n>0;n--)
                s.Caught.Add(new Fish{Kind=(MarketFish)r.ReadByte(),Mark=new FishMark(r.ReadUInt16()),At=(Berth)r.ReadByte(),Seat=r.ReadByte(),
                    Arc=r.ReadByte()*.25f,Tugs=r.ReadByte(),Head=r.ReadBoolean()});
            return s;
        }
    }

    /// <summary>Turns the last state into what this player's keys do now, and into the next step. The host and guests use the same code.</summary>
    public static class GillGuide
    {
        /// <summary>
        /// Words for the middle of the screen, or null away from the gear. slot: this player's crew slot. hull: the boat. cargo: where the weight stands,
        /// see IceAccess. use, take, drop, cut: what E, R, G and X do. Any of them may be None.
        /// </summary>
        public static string Find(Sailor self,GillState s,int slot,Frame hull,int cargo,bool iceOpen,out GillAct use,out GillAct take,out GillAct drop,out GillAct cut)
        {
            use=take=drop=cut=GillAct.None;
            if(self.Id==0 || self.Mode!=Mode.Deck)return null;
            int held=s.Held(slot,out var kind);
            if(held>0)
            {
                drop=GillAct.Drop;
                string load=$"{Prices.Count(kind,held)} {MenuWords.Fish(kind).ToLowerInvariant()}"; // What the arms hold.
                if(!Fishery.AtIce(self.Pos,cargo))return $"Carry {load} to the ice chest     G  Put down";
                if(!iceOpen)return "E  Open ice chest     G  Put down";
                if(s.RoomFor(kind)==0){cut=GillAct.Toss;return $"No box left for {load}     X  Throw back";} // Not on G: a crewmate may take the last room after this player has read "Put down".
                if(s.SpaceFor(kind)==0)return HaulGuide.NoTub+"     G  Put down";
                use=GillAct.Ice;return $"E  Box {load}     G  Put down";
            }
            bool rail=GillGear.AtRail(self.Pos),well=GillGear.AtPen(self.Pos);
            int inWell=s.Count(Berth.Well);
            string pick=null;                  // Words for the fish in the mesh over the pen.
            if(well)
            {
                if(inWell>0)take=GillAct.Take;
                bool hangs=s.Hangs(out bool head);
                if(hangs && !head && s.PenFull)pick=inWell>=GillRig.PenHolds?"The pen is full":"Ice the carried fish first";
                else if(hangs){use=GillAct.Pull;pick=head?"E  Throw the head away":"E  Pull the fish free";}
            }
            string tray=take==GillAct.None?null:"R  Take fish from the pen",work=null; // Words for the pen, and for the hauler.
            if(rail)
                switch(s.Stage)
                {
                    case GillStage.Aboard:
                        if(pick==null && Soundings.Suitable(Fishery.Flat(hull.World(GillGear.Guide)),0)){use=GillAct.Throw;work="E  Throw the first marker";}
                        break;
                    case GillStage.Running:
                        if(pick==null && s.Nodes.Length>GillRig.Panels/2){use=GillAct.Anchor;work="E  Drop the second anchor now";}
                        break;
                    case GillStage.Fishing:
                        if(pick==null && s.Hookable(hull)>=0){use=GillAct.Hook;work="E  Hook the marker";}
                        break;
                    case GillStage.Hauling:
                        if(s.Hauled<s.Lead)cut=GillAct.Unhook;
                        work=s.Jammed?null:"Hold LMB  Haul";
                        if(work!=null && pick==null && tray==null && cut!=GillAct.None)tray="X  Let go of the marker";
                        break;
                }
            // Only two actions fit.
            var words=new List<string>(3);
            foreach(string part in new[]{work,pick,tray})if(part!=null && words.Count<2)words.Add(part);
            return words.Count==0?null:string.Join("     ",words);
        }

        public const string RunsOut="The net is running out"; // Stands in for the prompt of the ballast while Holds is true.
        /// <summary>
        /// True where E would move the ballast beside a net that runs out. There it waits. A loose fish, the hatch, the chest and a crewmate keep their keys.
        /// self: the player. s: the net. cargo: where the weight stands.
        /// </summary>
        public static bool Holds(Sailor self,GillState s,int cargo)=>
            s.Stage==GillStage.Running && GillGear.AtRail(self.Pos) && Deck.Nearby(self.Pos,self.Mode,cargo)==Fixture.Ballast;

        /// <summary>
        /// The one thing this player should do next, in up to nine words. slot: this player's crew slot, -1 for none. pilot: this player has the wheel.
        /// steered: somebody has. hull: the boat. ground: a school the net catches is near enough to set round.
        /// </summary>
        public static string Step(GillState s,int slot,bool pilot,bool steered,Frame hull,bool ground)
        {
            if(s.Overboard)return "Someone is in the water";
            if(s.Stage==GillStage.Hauling && !s.Powered)return "No power for the hauler";
            var kind=default(MarketFish);int held=slot<0?0:s.Held(slot,out kind); // This player's own armful.
            if(held>0)return s.RoomFor(kind)>0?"Take the fish to the ice chest":"Throw them back at the open chest";
            if(s.Pack && !pilot && slot>=0)return s.Packing?"Seal the box and carry it to its pad":"Add ice to the box in the chest";
            int rail=s.Count(Berth.Scoop),well=s.Count(Berth.Well); // Fish in the mesh over the pen, and in it.
            bool hangs=s.Hangs(out bool head),full=hangs?!head && s.PenFull:well>=GillRig.PenHolds; // full: the pen has to be emptied before anything else can come free.
            string ice=well>=GillRig.PenHolds?"The pen is full. Ice the fish":"Ice the carried fish first"; // What to do then.
            switch(s.Stage)
            {
                case GillStage.Running:
                    if(s.Rushed)return pilot?"Slow down. The net runs out too fast":"Too fast for the net";
                    if(pilot)return "Steer straight ahead, 3 to 5 knots";
                    return steered?"The net runs out by itself":"Take the wheel and go straight ahead";
                case GillStage.Fishing:
                    if(s.Hookable(hull)>=0)return pilot?"Marker in reach. Stop here":"Hook the marker at the hauler";
                    if(s.Seal)return "A seal eats your fish. Go to the net";
                    if(s.InNet>0 && s.TooFast(hull))return "Slow down to hook the marker";
                    if(s.NetFull)return pilot?"Net is full. Bring a marker alongside":"Net is full. Haul it in";
                    if(well>0 && !pilot)return "Ice the fish in the pen";
                    return s.InNet==0?"Leave the net. Fish with the rods":"Go back to a marker to haul";
                case GillStage.Hauling:
                    if(!pilot && full)return ice;
                    if(!pilot && head)return s.Jammed?"Throw the head away, or the net waits":"Throw the head away";
                    if(s.Jammed)return "Pull a fish free, or the net waits";
                    if(pilot)return s.Load>2500?"Ease back toward the net":"Engine in neutral. The net pulls the boat";
                    return rail>0?"Haul, and pull the fish free":"Run the hauler at the left rail";
                default:
                    if(!pilot && rail>0)return full?ice:head?"Throw the head away":"Pull the last fish free";
                    if(!pilot && well>0)return "Ice the fish in the pen";
                    if(!ground)return pilot?"Go to a cod or pollock ground":"No fish for this net here";
                    return pilot?"Stop. Throw the marker at the left rail":"Throw the marker at the hauler";
            }
        }
        /// <summary>What the net holds, for the panel, or null while it is not fishing. A head a seal left takes up its place, so it counts as full.</summary>
        public static string Inside(GillState s)=>s.Stage<GillStage.Fishing?null:
            $"The net is {s.Count(Berth.Pocket)*100/GillRig.MostFish}% full"+(s.Heads>0?$"    {s.Heads*100/GillRig.MostFish}% eaten":"");
    }
}
