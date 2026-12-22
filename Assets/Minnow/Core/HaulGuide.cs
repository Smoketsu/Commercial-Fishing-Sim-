using System;
using System.IO;
using System.Collections.Generic;
using V=System.Numerics.Vector3;

namespace Minnow
{
    // What one screen knows about the net's catch. The net's shape travels separately in NetImage.
    // Guests are not told how many fish are in the ring until the pocket is alongside.
    public sealed class HaulState
    {
        public struct Loose{public MarketFish Kind;public V Spot;} // A fish lying on deck.
        public const int MostLoose=60;                 // Loose fish one message can list. Later ones appear as earlier ones are picked up.
        public const int MostBytes=43+13*MostLoose;    // Largest message: 43 bytes, and 13 for each loose fish. Fits one network packet.
        public int Tick;                    // Host tick when this was written. Zero means nothing received.
        public int Sea;                     // Trial epoch this belongs to. Older than the world means ignore it.
        public HaulPhase Phase;
        public byte Purse;                  // Percent of the bottom drawn shut.
        public byte Pocket,Scoop,Mackerel,Herring; // Fish in the pocket, in the scoop, and of each kind in the well.
        public byte ScoopHerring;           // How many fish in the scoop are herring. The rest are mackerel.
        public byte Lift;                   // Scoop's progress to the well. NetHaul.LiftTicks means it hangs there.
        public float Sway;                  // Scoop's distance from the middle of the well, metres.
        public byte Boxes,IcedMackerel,IcedHerring;
        public byte RoomMackerel,RoomHerring; // Fish of each kind the boxes still have room for.
        public byte Escaped;                // Fish that got out before the bottom shut.
        public bool Powered,Overboard;
        public short Spare;                 // Ticks until the spare net is ready.
        public readonly byte[] Held=new byte[6];                 // Fish in each crew slot's arms.
        public readonly MarketFish[] HeldKind=new MarketFish[6]; // and their kind.
        public readonly List<Loose> OnDeck=new List<Loose>();
        public int Room(MarketFish kind)=>kind==MarketFish.Herring?RoomHerring:RoomMackerel;
        public int InWell=>Mackerel+Herring;

        public static HaulState From(NetHaul h,int tick,int sea)
        {
            var phase=h.Phase;
            bool seen=phase==HaulPhase.Pocket; // The crew can count the fish now.
            var s=new HaulState{Tick=tick,Sea=sea,Phase=phase,Purse=(byte)(h.Rig.Purse*100),
                Pocket=(byte)(seen?h.Count(Berth.Pocket):0),Scoop=(byte)h.Count(Berth.Scoop),
                Mackerel=(byte)h.Count(Berth.Well,MarketFish.Mackerel),Herring=(byte)h.Count(Berth.Well,MarketFish.Herring),
                ScoopHerring=(byte)h.Count(Berth.Scoop,MarketFish.Herring),Lift=(byte)h.Lift,Sway=h.Sway,Boxes=(byte)h.Boxes,IcedMackerel=(byte)h.Mackerel,IcedHerring=(byte)h.Herring,
                RoomMackerel=(byte)h.Room(MarketFish.Mackerel),RoomHerring=(byte)h.Room(MarketFish.Herring),
                Escaped=(byte)(phase>=HaulPhase.Gathering?Math.Min(255,h.Escaped):0),
                Powered=h.Powered,Overboard=h.Overboard,Spare=(short)h.Spare};
            for(int i=0;i<6;i++){s.Held[i]=(byte)h.Held(i);s.HeldKind[i]=h.HeldKind(i);}
            foreach(var f in h.All)if(f.At==Berth.Deck && s.OnDeck.Count<MostLoose)s.OnDeck.Add(new Loose{Kind=f.Kind,Spot=f.Spot});
            return s;
        }
        public byte[] Write()
        {
            using var buffer=new MemoryStream(256);using var w=new BinaryWriter(buffer);
            w.Write(Tick);w.Write(Sea);w.Write((byte)Phase);w.Write(Purse);w.Write(Pocket);w.Write(Scoop);w.Write(Mackerel);w.Write(Herring);
            w.Write(ScoopHerring);w.Write(Lift);w.Write(Sway);w.Write(Boxes);w.Write(IcedMackerel);w.Write(IcedHerring);w.Write(RoomMackerel);w.Write(RoomHerring);
            w.Write(Escaped);w.Write(Powered);w.Write(Overboard);w.Write(Spare);
            for(int i=0;i<6;i++){w.Write(Held[i]);w.Write((byte)HeldKind[i]);}
            w.Write((byte)OnDeck.Count);
            foreach(var f in OnDeck){w.Write((byte)f.Kind);w.Write(f.Spot.X);w.Write(f.Spot.Y);w.Write(f.Spot.Z);}
            return buffer.ToArray();
        }
        public static HaulState Read(byte[] data)
        {
            using var r=new BinaryReader(new MemoryStream(data));
            var s=new HaulState{Tick=r.ReadInt32(),Sea=r.ReadInt32(),Phase=(HaulPhase)r.ReadByte(),Purse=r.ReadByte(),Pocket=r.ReadByte(),
                Scoop=r.ReadByte(),Mackerel=r.ReadByte(),Herring=r.ReadByte(),ScoopHerring=r.ReadByte(),Lift=r.ReadByte(),Sway=r.ReadSingle(),Boxes=r.ReadByte(),
                IcedMackerel=r.ReadByte(),IcedHerring=r.ReadByte(),RoomMackerel=r.ReadByte(),RoomHerring=r.ReadByte(),
                Escaped=r.ReadByte(),Powered=r.ReadBoolean(),Overboard=r.ReadBoolean(),Spare=r.ReadInt16()};
            for(int i=0;i<6;i++){s.Held[i]=r.ReadByte();s.HeldKind[i]=(MarketFish)r.ReadByte();}
            for(int n=r.ReadByte();n>0;n--)
                s.OnDeck.Add(new Loose{Kind=(MarketFish)r.ReadByte(),Spot=new V(r.ReadSingle(),r.ReadSingle(),r.ReadSingle())});
            return s;
        }
    }

    // Turns the last received state into the one next useful action and its on-screen words.
    // The host and guests use the same code, so they get the same answers.
    public static class HaulGuide
    {
        static float Aim(Sailor s,V point) // 1 when the player looks straight at the point.
        {
            V eye=s.Pos+V.UnitY*(s.Height-.15f),d=point-eye;
            float pitch=s.Pitch*MathF.PI/180;
            V view=Motor.Wish(new Command{Yaw=s.Yaw,Z=1})*MathF.Cos(pitch)-V.UnitY*MathF.Sin(pitch);
            return V.Dot(view,d)/MathF.Max(.01f,d.Length());
        }
        // Actions for the E, R and G keys. Any of them may be None. slot: this player's crew slot.
        // use: what E does. take: what R does. drop: what G does. The returned words are null away from the net's work places.
        // sharks: they are at the net, so a fish thrown from beside the well draws them off.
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
                string load=$"{held} {s.HeldKind[slot].ToString().ToLowerInvariant()}";
                if(Fishery.AtIce(self.Pos,cargo))
                {
                    if(!iceOpen)return "E  Open ice chest     G  Put fish down";
                    if(s.Room(s.HeldKind[slot])==0)return $"No box left for {load}     G  Throw back";
                    use=HaulAct.Ice;return $"E  Ice {load}     G  Put down";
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
                if(s.RoomMackerel+s.RoomHerring==0){drop=HaulAct.Open;return "No boxes left     G  Let the last fish go"+tray;}
                use=HaulAct.Scoop;return $"E  Scoop fish     {s.Pocket} in the pocket"+tray;
            }
            return take==HaulAct.None?null:"R  Take fish from the well";
        }
        // One line describing the set, for the corner readout.
        public static string Status(HaulState s,bool markerReady,bool piled)
        {
            if(s.Overboard)return "Crew in the water   /   Winch braked";
            if(!s.Powered)return "No power to the winch";
            switch(s.Phase)
            {
                case HaulPhase.Spare:return $"Spare net ready in {(s.Spare+49)/50} s";
                case HaulPhase.Ready:return "Net aboard   /   Pay out beside a school";
                case HaulPhase.Setting:return piled?"Slack piling up   /   Move the boat":markerReady?"Marker alongside   /   Hook it":"Circle to port, back to the marker";
                case HaulPhase.Pursing:return $"Fish can dive out   /   Bottom {s.Purse}% shut";
                case HaulPhase.Gathering:return "Bottom shut   /   Haul the net in";
                default:return s.Pocket+s.Scoop>0?$"Pocket alongside   /   {s.Pocket} fish":"Pocket empty   /   Haul the last net in";
            }
        }
    }
}
