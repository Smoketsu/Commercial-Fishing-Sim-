using System;
using System.IO;
using V=System.Numerics.Vector3;

namespace Minnow
{
    /// <summary>What one screen knows about the jigging gear. Every message is complete, so a lost one needs no repair.</summary>
    public sealed class SquidState
    {
        public struct Line
        {
            public byte Owner;                 // Crew slot of whoever has it, counted from 1. 0 for nobody.
            public JigPhase Phase;
            public float Depth;                // Metres of line in the water, to a tenth.
            public byte Squid;                 // Squid on the jigs.
            public byte Pulls;                 // Pulls left in a tangle.
            public byte Seconds;               // Until a new line is tied.
            public byte Caught,Lost;           // Counters of squid that grabbed and got off. A change makes a sound.
            public byte Basket;                // Squid in the basket beside it.
            public byte Tens;                  // Full tens among them, ready to carry.
            public bool Falling;               // The jigs are falling after a stroke.
        }
        public const int Bytes=98;             // Length of every message.
        public int Tick;                       // Host tick when this was written. Zero means nothing received.
        public int Sea;                        // Trial epoch this belongs to. Older than the world means ignore it.
        public byte LampHand;                  // Crew slot at the lamp box, counted from 1. 0 for nobody.
        public byte Lit;                       // Lamps switched on.
        public bool Powered;                   // The engine drives the lamps.
        public bool Scared;                    // The school has bolted for now.
        public bool Near;                      // A school is in reach of the light.
        public float Tilt,Side;                // Where the lamps lean, and where the squid are: -1 port, 1 starboard.
        public float Gather;                   // Share of the school under the boat, 0 to 1.
        public byte Deep;                      // Depth of the school, metres.
        public byte Boxes,Iced,Room;           // Closed boxes, tens iced tonight, and tens the boxes still have room for.
        public readonly Line[] Lines=new Line[6];
        public readonly byte[] Held=new byte[6]; // Tens in each crew slot's arms.
        public readonly byte[] Ink=new byte[6];  // Ink left on each crew slot's face, in steps of 4 ticks.
        public int Shining=>Powered?Lit:0;

        public static SquidState From(SquidRig r,Watch w,int tick,int sea)
        {
            var s=new SquidState{Tick=tick,Sea=sea,LampHand=(byte)(r.LampHand==0?0:w.Find(r.LampHand)+1),Lit=(byte)r.Lit,Powered=r.Powered,
                Scared=r.Fright>0,Near=r.School!=0,Tilt=r.Tilt,Side=r.Side,Gather=r.Gather,Deep=(byte)MathF.Round(r.Deep),
                Boxes=(byte)r.Boxes,Iced=(byte)r.Iced,Room=(byte)r.Room};
            for(int i=0;i<6;i++)
            {
                var l=r.Lines[i];
                s.Lines[i]=new Line{Owner=(byte)(l.Owner==0?0:w.Find(l.Owner)+1),Phase=l.Phase,Depth=l.Depth,Squid=(byte)l.Squid,
                    Pulls=(byte)(l.Phase==JigPhase.Tangle?l.Timer:0),Seconds=(byte)(l.Phase==JigPhase.Rerig?(l.Timer+49)/50:0),Caught=l.Caught,Lost=l.Lost,
                    Basket=(byte)Math.Min(255,r.Basket(i)*SquidRig.Ten+r.Loose(i)),Tens=(byte)r.Basket(i),
                    Falling=l.Since>=SquidRig.FallFrom && l.Since<=SquidRig.FallTo};
                s.Held[i]=(byte)r.Held(i);s.Ink[i]=(byte)((r.Ink[i]+3)/4);
            }
            return s;
        }
        public byte[] Write()
        {
            using var buffer=new MemoryStream(Bytes);using var w=new BinaryWriter(buffer);
            w.Write(Tick);w.Write(Sea);w.Write(LampHand);w.Write(Lit);w.Write(Powered);w.Write(Scared);w.Write(Near);
            w.Write((sbyte)MathF.Round(Tilt*100));w.Write((sbyte)MathF.Round(Side*100));w.Write((byte)MathF.Round(Gather*100));
            w.Write(Deep);w.Write(Boxes);w.Write(Iced);w.Write(Room);
            for(int i=0;i<6;i++)
            {
                var l=Lines[i];
                w.Write(l.Owner);w.Write((byte)l.Phase);w.Write((byte)MathF.Round(l.Depth*10));w.Write(l.Squid);w.Write(l.Pulls);w.Write(l.Seconds);
                w.Write(l.Caught);w.Write(l.Lost);w.Write(l.Basket);w.Write(l.Tens);w.Write(l.Falling);
                w.Write(Held[i]);w.Write(Ink[i]);
            }
            return buffer.ToArray();
        }
        /// <summary>Null when the message is not one of these.</summary>
        public static SquidState Read(byte[] data)
        {
            if(data==null || data.Length!=Bytes)return null;
            using var r=new BinaryReader(new MemoryStream(data));
            var s=new SquidState{Tick=r.ReadInt32(),Sea=r.ReadInt32(),LampHand=r.ReadByte(),Lit=r.ReadByte(),Powered=r.ReadBoolean(),Scared=r.ReadBoolean(),
                Near=r.ReadBoolean(),Tilt=r.ReadSByte()*.01f,Side=r.ReadSByte()*.01f,Gather=r.ReadByte()*.01f,Deep=r.ReadByte(),
                Boxes=r.ReadByte(),Iced=r.ReadByte(),Room=r.ReadByte()};
            for(int i=0;i<6;i++)
            {
                s.Lines[i]=new Line{Owner=r.ReadByte(),Phase=(JigPhase)r.ReadByte(),Depth=r.ReadByte()*.1f,Squid=r.ReadByte(),Pulls=r.ReadByte(),
                    Seconds=r.ReadByte(),Caught=r.ReadByte(),Lost=r.ReadByte(),Basket=r.ReadByte(),Tens=r.ReadByte(),Falling=r.ReadBoolean()};
                s.Held[i]=r.ReadByte();s.Ink[i]=r.ReadByte();
            }
            return s;
        }
        /// <summary>Socket of the line a crew slot has in hand, -1 for none.</summary>
        public int LineOf(int slot){for(int n=0;n<6;n++)if(Lines[n].Owner==slot+1)return n;return -1;}
    }

    /// <summary>Turns the last state into what this player's keys do now, and into the next step. The host and guests use the same code.</summary>
    public static class SquidGuide
    {
        /// <summary>
        /// Words for the middle of the screen, or null away from the gear. slot: this player's crew slot. use, take, drop, cut: what E, R, G and X do.
        /// place: rod socket the order is about, -1 for none. sharks: they are about, so the lamp hand is reminded of the dark.
        /// </summary>
        public static string Find(Sailor self,SquidState s,int slot,int cargo,bool iceOpen,bool sharks,
            out SquidAct use,out SquidAct take,out SquidAct drop,out SquidAct cut,out int place)
        {
            use=take=drop=cut=SquidAct.None;place=-1;
            if(self.Id==0 || self.Mode!=Mode.Deck)return null;
            if(s.LampHand==slot+1)
            {
                use=SquidAct.Lamps;cut=SquidAct.Dark;
                if(sharks && s.Shining>0)return "X  All lamps out     E  Let go";
                return "W + S  Lamps on or off     E  Let go"; // Only two actions fit. The panel at the top right shows A + D.
            }
            int mine=s.LineOf(slot),held=s.Held[slot];
            if(mine>=0)
            {
                place=mine;use=SquidAct.Line;var l=s.Lines[mine];
                bool wet=(l.Phase==JigPhase.Down || l.Phase==JigPhase.Haul) && (l.Depth>.5f || l.Squid>0); // The line is out, or has squid to haul in.
                if(!wet && l.Squid==0 && l.Tens>0)take=SquidAct.Take;
                switch(l.Phase)
                {
                    case JigPhase.Haul:return "LMB + RMB  Haul in turn";
                    case JigPhase.Rail:return "Ink! Duck or look away";
                    case JigPhase.Tangle:cut=SquidAct.Cut;return "LMB + RMB  Untangle in turn     X  Cut the line";
                    case JigPhase.Rerig:return $"New line in {l.Seconds} s"+(take==SquidAct.None?"":"     R  Take squid");
                    default:
                        if(!wet)return "Hold RMB  Let line out"+(take==SquidAct.None?"     E  Put down":"     R  Take squid");
                        return l.Squid>0?$"{l.Squid*Prices.Pack(MarketFish.Squid,Prices.At)/SquidRig.Ten} on the line     LMB  Haul in":"Hold RMB  Let line out     LMB  Haul in";
                }
            }
            for(int n=0;n<6;n++)if(Fishery.Reach(self.Pos,n) && (place<0 || V.Distance(self.Pos,Deck.Casting(n))<V.Distance(self.Pos,Deck.Casting(place))))place=n;
            bool basket=place>=0 && s.Lines[place].Tens>0; // Squid ready to carry here.
            if(held>0)
            {
                drop=SquidAct.Drop;
                string load=$"{Prices.Count(MarketFish.Squid,held)} squid"; // What the arms hold.
                if(Fishery.AtIce(self.Pos,cargo))
                {
                    if(!iceOpen)return "E  Open ice chest     G  Put down";
                    if(s.Room==0)return "No box left     G  Throw back";
                    use=SquidAct.Ice;return $"E  Ice {load}     G  Put down";
                }
                if(basket && held<SquidRig.Armful){take=SquidAct.Take;return "R  Take more squid     G  Put down";}
                return $"Take {load} to the ice     G  Put down";
            }
            if(place>=0)
            {
                bool free=s.Lines[place].Owner==0 && s.Lines[place].Tens<SquidRig.BasketHolds; // The line can be taken.
                if(free)use=SquidAct.Line;
                if(basket)take=SquidAct.Take;
                if(free || basket)return (free?"E  Take the line":"")+(free && basket?"     ":"")+(basket?"R  Take squid":"");
            }
            if(!SquidRig.AtBox(self.Pos))return null;
            if(s.LampHand!=0)return "Lamps in use";
            use=SquidAct.Lamps;return "E  Work the lamps";
        }

        /// <summary>
        /// The one thing this player should do next, in up to eight words. slot: this player's crew slot, -1 for none. speed: the boat's, in knots.
        /// pilot: this player has the wheel. held: the anchor holds the boat.
        /// </summary>
        public static string Step(SquidState s,int slot,bool pilot,float speed,bool held)
        {
            int mine=slot<0?-1:s.LineOf(slot);
            if(!s.Powered)return "No power for the lamps";
            if(slot>=0 && s.Held[slot]>0)return s.Room>0?"Take the squid to the ice chest":"Throw them back at the open chest";
            if(!s.Near)return pilot?"Go to a squid ground and anchor":"No squid here. Go to a ground";
            if(!held && speed>SquidRig.Calm)return pilot?"Stop and drop the anchor":"Wait until the boat stops";
            if(slot>=0 && s.LampHand==slot+1)
            {
                if(s.Lit==0)return "Light all four, one at a time";
                if(s.Scared)return "Scared. Switch one lamp at a time";
                if(s.Lit>=3 && s.Gather<.7f)return "Wait while the squid gather";
                if(s.Gather<.25f)return "Light more lamps to gather them";
                if(s.Lit>=3)return "Put lamps out, slowly. They will rise";
                return "Keep the squid under your crew";
            }
            if(mine>=0)
            {
                var l=s.Lines[mine];
                if(l.Phase==JigPhase.Tangle)return "A shark fouled your line";
                if(l.Phase==JigPhase.Haul)return "One arm, then the other. Keep it even";
                if(l.Phase==JigPhase.Down && l.Depth<2)return s.LampHand==0?$"Let it down to the squid, {s.Deep} m":"Ask the lamp hand how deep";
                return l.Tens>=SquidRig.BasketHolds?"Basket full. Ice the squid":"Look up sharply, then let it fall";
            }
            if(s.LampHand==0 && s.Lit==0)return "Take the lamps, right of the door";
            return "Take a line at the rail";
        }
    }
}
