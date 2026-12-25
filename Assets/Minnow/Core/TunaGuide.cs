using System;
using System.IO;
using V=System.Numerics.Vector3;

namespace Minnow
{
    /// <summary>What one screen knows about the tuna gear. Every message is complete, so a lost one needs no repair.</summary>
    public sealed class TunaState
    {
        public const int Bytes=68;             // Length of every message.
        public int Tick;                       // Host tick when this was written. Zero means nothing received.
        public int Sea;                        // Trial epoch this belongs to. Older than the world means ignore it.
        public bool Near;                      // A school is in reach of the slick.
        public float Slick;                    // How good the slick is, 0 to 1.
        public readonly RodUse[] Use=new RodUse[2]; // The two rods: port corner, starboard corner.
        public readonly byte[] Owner=new byte[2],Seconds=new byte[2]; // Crew slot winding each, counted from 1, and seconds until a new line is tied.
        public byte Harpooner,Gaffer;          // Crew slots with the harpoon and the gaff, counted from 1. 0 for nobody.
        public bool Flying;                    // A missed harpoon is being pulled back in.
        public byte Haulers,Ice;               // One bit for each crew slot on the tail rope, and for each carrying ice.
        public byte Landed;                    // Tuna packed today.
        public byte Throws,Hits,Lost,Chunks,Turns; // Counters. A change makes a sound.
        public readonly byte[] Arms=new byte[6]; // How tired each crew slot's arms are, percent.
        public TunaStage Stage;                // Where the fish is. The rest means nothing while this is None.
        public byte Corner;                    // Rod it hangs on: 0 port, 1 starboard.
        public V At;                           // World place, metres. Hull place once it is alongside.
        public float Deep,Out;                 // Its depth, and line out, metres.
        public float Strength,Strain,Wear,Bled; // Shares, as in TunaRig.Fish. Strain goes up to 2.5. Bled stops at .99 until it has bled out, or rounding would say so early.
        public bool Light,Running,Lifting,Loose,Crossed,Cut; // Drag eased, on a run, swinging up, loose line, line under the hull, gills cut.
        public ushort Pulls,Need;              // Pulls it has come up, and pulls that bring it aboard.
        public byte Guts,Packs;                // Strokes made and loads of ice packed.
        public ushort Kilos;
        public int Socket=>Corner==0?TunaRig.First:TunaRig.Second;

        public static TunaState From(TunaRig r,Watch w,Frame hull,int tick,int sea)
        {
            byte Slot(ulong id)=>(byte)(id==0?0:w.Find(id)+1);
            var s=new TunaState{Tick=tick,Sea=sea,Near=r.School!=0,Slick=r.Slick,Harpooner=Slot(r.Harpooner),Gaffer=Slot(r.Gaffer),Flying=r.Flight>0,
                Haulers=r.Haulers,Landed=(byte)r.Landed,Throws=r.Throws,Hits=r.Hits,Lost=r.Lost,Chunks=r.Chunks,Turns=r.Turns};
            for(int k=0;k<2;k++)
            {
                var rod=r.At(k==0?TunaRig.First:TunaRig.Second);
                s.Use[k]=rod.Use;s.Owner[k]=Slot(rod.Owner);s.Seconds[k]=(byte)(rod.Use==RodUse.Rerig?(rod.Timer+49)/50:0);
            }
            for(int i=0;i<6;i++){s.Arms[i]=(byte)MathF.Round(r.Arms[i]*100);if(r.Carries(i))s.Ice|=(byte)(1<<i);}
            var f=r.Hooked;
            if(f==null)return s;
            s.Stage=f.Stage;s.Corner=(byte)(f.Rod==TunaRig.First?0:1);s.At=f.At;s.Deep=f.Deep;s.Out=f.Out;
            s.Strength=f.Strength;s.Strain=f.Strain;s.Wear=f.Wear;s.Bled=f.Bled<1?MathF.Min(f.Bled,.99f):1;s.Light=f.Light;s.Running=f.Run>0;s.Lifting=f.Lifting;s.Cut=f.Cut;
            if(f.Stage==TunaStage.Fight)
            {
                V to=hull.Local(f.At);        // The fish as seen from the deck.
                V d=to-Deck.Socket(f.Rod);d.Y=f.Deep;
                s.Loose=f.Out-d.Length()>TunaRig.Loose*.4f;
                s.Crossed=f.Out>TunaRig.Close+4 && TunaRig.Crossed(f.Rod,to);
            }
            s.Pulls=(ushort)f.Pulls;s.Need=(ushort)f.Need;s.Guts=(byte)f.Guts;s.Packs=(byte)f.Packs;s.Kilos=(ushort)(f.Grams/1000);
            return s;
        }
        static byte Share(float x)=>(byte)MathF.Round(Math.Clamp(x,0,2.5f)*100);
        public byte[] Write()
        {
            using var buffer=new MemoryStream(Bytes);using var w=new BinaryWriter(buffer);
            w.Write(Tick);w.Write(Sea);w.Write(Near);w.Write(Share(Slick));
            for(int k=0;k<2;k++){w.Write((byte)Use[k]);w.Write(Owner[k]);w.Write(Seconds[k]);}
            w.Write(Harpooner);w.Write(Gaffer);w.Write(Flying);w.Write(Haulers);w.Write(Ice);w.Write(Landed);
            w.Write(Throws);w.Write(Hits);w.Write(Lost);w.Write(Chunks);w.Write(Turns);w.Write(Arms);
            w.Write((byte)Stage);w.Write(Corner);w.Write(At.X);w.Write(At.Y);w.Write(At.Z);w.Write(Deep);w.Write(Out);
            w.Write(Share(Strength));w.Write(Share(Strain));w.Write(Share(Wear));w.Write(Share(Bled));
            w.Write((byte)((Light?1:0)|(Running?2:0)|(Lifting?4:0)|(Loose?8:0)|(Crossed?16:0)|(Cut?32:0)));
            w.Write(Pulls);w.Write(Need);w.Write(Guts);w.Write(Packs);w.Write(Kilos);
            return buffer.ToArray();
        }
        /// <summary>Null when the message is not one of these.</summary>
        public static TunaState Read(byte[] data)
        {
            if(data==null || data.Length!=Bytes)return null;
            using var r=new BinaryReader(new MemoryStream(data));
            var s=new TunaState{Tick=r.ReadInt32(),Sea=r.ReadInt32(),Near=r.ReadBoolean(),Slick=r.ReadByte()*.01f};
            for(int k=0;k<2;k++){s.Use[k]=(RodUse)r.ReadByte();s.Owner[k]=r.ReadByte();s.Seconds[k]=r.ReadByte();}
            s.Harpooner=r.ReadByte();s.Gaffer=r.ReadByte();s.Flying=r.ReadBoolean();s.Haulers=r.ReadByte();s.Ice=r.ReadByte();s.Landed=r.ReadByte();
            s.Throws=r.ReadByte();s.Hits=r.ReadByte();s.Lost=r.ReadByte();s.Chunks=r.ReadByte();s.Turns=r.ReadByte();r.ReadBytes(6).CopyTo(s.Arms,0);
            s.Stage=(TunaStage)r.ReadByte();s.Corner=r.ReadByte();s.At=new V(r.ReadSingle(),r.ReadSingle(),r.ReadSingle());s.Deep=r.ReadSingle();s.Out=r.ReadSingle();
            s.Strength=r.ReadByte()*.01f;s.Strain=r.ReadByte()*.01f;s.Wear=r.ReadByte()*.01f;s.Bled=r.ReadByte()*.01f;
            int bits=r.ReadByte();             // The six yes or no values, in the order of Write.
            s.Light=(bits&1)!=0;s.Running=(bits&2)!=0;s.Lifting=(bits&4)!=0;s.Loose=(bits&8)!=0;s.Crossed=(bits&16)!=0;s.Cut=(bits&32)!=0;
            s.Pulls=r.ReadUInt16();s.Need=r.ReadUInt16();s.Guts=r.ReadByte();s.Packs=r.ReadByte();s.Kilos=r.ReadUInt16();
            return s;
        }
        /// <summary>Whether a crew slot winds the rod with the fish.</summary>
        public bool Winds(int slot)=>Owner[0]==slot+1 || Owner[1]==slot+1;
        /// <summary>Whether a crew slot is on the tail rope.</summary>
        public bool Hauls(int slot)=>(Haulers&1<<slot)!=0;
        public bool HasIce(int slot)=>(Ice&1<<slot)!=0;
    }

    /// <summary>Turns the last state into what this player's keys do now, and into the next step. The host and guests use the same code.</summary>
    public static class TunaGuide
    {
        /// <summary>
        /// Words for the middle of the screen, or null away from the gear. slot: this player's crew slot. alone: nobody else is aboard.
        /// use, take, drop: what E, R and G do. place: socket of the rod it is about, -1 for none.
        /// </summary>
        public static string Find(Sailor self,TunaState s,int slot,int cargo,bool iceOpen,bool alone,out TunaAct use,out TunaAct take,out TunaAct drop,out int place)
        {
            use=take=drop=TunaAct.None;place=-1;
            if(self.Id==0 || self.Mode!=Mode.Deck)return null;
            V at=self.Pos;var stage=s.Stage;
            bool beside=stage!=TunaStage.None && TunaRig.AtFish(at,s.Socket); // At the rail beside the fish.
            if(s.Winds(slot))
            {
                place=s.Socket;use=TunaAct.Rod;
                if(stage==TunaStage.Side)return "E  Leave rod for harpoon";
                if(stage==TunaStage.Circle)return s.Lifting?"LMB  Wind now     E  Let go":"Wait for the rod to lift";
                return s.Running?s.Light?"RMB  Tighten the drag     E  Let go":"RMB  Ease the drag     E  Let go":
                    s.Light?"RMB  Tighten the drag     E  Let go":"LMB  Wind     E  Let go";
            }
            if(s.Harpooner==slot+1)
            {
                use=TunaAct.Harpoon;
                return stage!=TunaStage.Side?"E  Hang up the harpoon":s.Flying?"Pulling the harpoon back":
                    !TunaRig.AtRail(at,s.Socket) || self.Duck!=0?"Stand at the rail beside it     E  Hang it up":"LMB  Throw     E  Hang it up";
            }
            if(s.Gaffer==slot+1)
            {
                use=TunaAct.Gaff;take=TunaAct.Rope;
                return alone?"R  Rope the tail     E  Let go":"R  Rope the tail alone     E  Let go";
            }
            if(s.Hauls(slot)){use=TunaAct.Haul;return "LMB + RMB  Pull in turn     E  Let go";}
            if(s.HasIce(slot))
            {
                drop=TunaAct.Drop;
                if(!TunaRig.AtBed(at))return "Take the ice to the tuna     G  Tip it out";
                if(s.Guts<TunaRig.Cuts)return "Gut it first     G  Tip it out";
                use=TunaAct.Pack;return "E  Pack the ice     G  Tip it out";
            }
            if(stage==TunaStage.Deck)
            {
                if(TunaRig.AtBed(at) && s.Guts<TunaRig.Cuts){use=TunaAct.Gut;return "E  Gut the tuna";}
                if(iceOpen && Fishery.AtIce(at,cargo)){use=TunaAct.TakeIce;return "E  Take ice";}
                return null;                  // A shut chest has its own words.
            }
            if(beside && stage>TunaStage.Side && !TunaRig.AtRail(at,s.Socket) && !(stage==TunaStage.Roped && s.Cut))return "Step up to the rail"; // From there the fish is in view.
            if(beside)switch(stage)
            {
                case TunaStage.Dart:use=TunaAct.Gaff;return "E  Gaff the head";
                case TunaStage.Gaffed:use=TunaAct.Rope;return "E  Rope the tail";
                case TunaStage.Roped when !s.Cut:use=TunaAct.Bleed;return "E  Cut the gills";
                case TunaStage.Roped when s.Pulls==0 && !TunaRig.AtGate(at):return s.Bled<1?"Let it bleed":"Haul it at the stern"; // Not the ballast behind you.
            }
            if(stage==TunaStage.Roped && TunaRig.AtGate(at)){use=TunaAct.Haul;return s.Bled<1?"E  Haul before it has bled":"E  Haul it aboard";}
            if(stage is TunaStage.Circle or TunaStage.Side && TunaRig.AtRack(at) && s.Harpooner==0){use=TunaAct.Harpoon;return "E  Take the harpoon";}
            for(int k=0;k<2;k++)
            {
                int n=k==0?TunaRig.First:TunaRig.Second; // Socket of this rod.
                if(!Fishery.Reach(at,n))continue;
                place=n;
                switch(s.Use[k])
                {
                    case RodUse.Rerig:return $"New line in {s.Seconds[k]} s";
                    case RodUse.Fish:
                        if(s.Owner[k]!=0 || stage>TunaStage.Side)return null;
                        use=TunaAct.Rod;return "E  Take the rod";
                    case RodUse.Soak:use=TunaAct.Clear;return stage==TunaStage.None?"E  Bring the bait in":"E  Clear this line";
                    default:
                        if(stage!=TunaStage.None || s.Landed>=TunaRig.Limit)return null;
                        use=TunaAct.Bait;return "E  Set a bait";
                }
            }
            if(TunaRig.AtTub(at) && stage==TunaStage.None && s.Landed<TunaRig.Limit){use=TunaAct.Chunk;return "E  Throw bait";}
            return null;
        }

        public const int Soon=15000;          // Ticks before the day ends when the warning comes up, five minutes. Trial.
        /// <summary>A fish that is on the line or beside the boat is lost with a sale or at the end of the day. One on deck is sold as it is.</summary>
        public static bool Over(TunaStage stage)=>stage>TunaStage.None && stage<TunaStage.Deck;
        /// <summary>What a sale does with a fish that isn't packed, for behind the price in the prompt, or null. The price leaves out the one on deck.</summary>
        public static string Sale(TunaStage stage)=>Over(stage)?", lose the tuna":stage==TunaStage.Deck?" plus deck tuna":null;
        /// <summary>The warning before such a fish is lost, or null. tied: the boat is at the buyer. clock: ticks left in the day, 0 or less without one.</summary>
        public static string Warn(TunaStage stage,bool tied,int clock)=>
            !Over(stage)?null:tied?"Get the tuna aboard before you sell":clock>0 && clock<=Soon?"Get the tuna aboard before the day ends":null;

        /// <summary>
        /// The one thing this player should do next, in up to eight words. slot: this player's crew slot, -1 for none. speed: the boat's, in knots.
        /// pilot: this player has the wheel. held: the anchor holds the boat.
        /// </summary>
        public static string Step(TunaState s,int slot,bool pilot,float speed,bool held)
        {
            bool winds=slot>=0 && s.Winds(slot);
            // The rod without the fish still has its line out, which wears the hooked one until the harpoon holds. See TunaRig.StepFish.
            bool crossed=s.Use[1-s.Corner]==RodUse.Soak && !(slot>=0 && s.Harpooner==slot+1);
            switch(s.Stage)
            {
                case TunaStage.Fight:
                    if(pilot)return held?"Tuna on! Raise the anchor":s.Crossed?"Turn. The line is under the boat":s.Out>60?"Follow the tuna":"Slow down. Keep it off the corner";
                    if(crossed)return "Clear the other line";
                    if(held)return "Tell the captain to raise the anchor";
                    if(winds)
                    {
                        if(s.Arms[slot]>=95)return "Arms spent. Rest, or swap";
                        if(s.Loose)return "Loose line. Wind fast";
                        if(s.Running)return s.Strain>1?"Ease the drag before the line parts":"Let it run. Do not wind";
                        return s.Light?"It rests. Tighten the drag":"It rests. Wind";
                    }
                    return s.Owner[s.Corner]==0?"Take the rod":s.Crossed?"The line is under the boat":"Swap in when the angler tires";
                case TunaStage.Circle:
                    if(pilot)return "It circles below. Keep her still";
                    if(crossed)return "Clear the other line";
                    if(winds)return "Wind only while the rod lifts";
                    return s.Owner[s.Corner]==0?"Take the rod":s.Harpooner==0?"Get the harpoon, right of the door":"Stand ready at the rail";
                case TunaStage.Side:return crossed && !pilot?"Clear the other line":slot>=0 && s.Harpooner==slot+1?"Aim behind the fin":s.Harpooner==0?"Get the harpoon, right of the door":pilot?"Keep her still":"Get ready to gaff it";
                case TunaStage.Dart:return "Gaff it at the rail";
                case TunaStage.Gaffed:return slot>=0 && s.Gaffer==slot+1?"Hold on. Call for the tail rope":"Rope the tail";
                case TunaStage.Roped:
                    if(!s.Cut)return "Cut the gills to bleed it";
                    if(s.Pulls>0 && s.Pulls<s.Need)return "Everyone on the rope at the stern";
                    if(s.Bled<1)return pilot?"Tow it slowly, 1 to 6 knots":speed<TunaRig.TowLeast?"Bleeding. Towing slowly is faster":"Bleeding. Wait";
                    return speed>TunaRig.HaulKnots?"Slow down to haul it aboard":"Haul it aboard at the stern";
                case TunaStage.Deck:
                    if(s.Guts<TunaRig.Cuts)return "Gut it, then pack it in ice";
                    return "Carry ice from the chest to it";
            }
            if(s.Landed>=TunaRig.Limit)return "That is the day's limit. Head home";
            if(!s.Near)return pilot?"Go to a tuna ground and anchor":"No tuna here. Go to a ground";
            if(!held && speed>TunaRig.Calm)return pilot?"Stop and drop the anchor":"Wait until the boat stops";
            if(s.Use[0]==RodUse.Ready && s.Use[1]==RodUse.Ready)return "Set the baits, both stern corners";
            if(s.Slick<TunaRig.Enough)return "Throw bait from the tub, steadily";
            return "Keep the bait going. They are near";
        }
    }
}
