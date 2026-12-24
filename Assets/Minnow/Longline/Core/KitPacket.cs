using System.IO;

namespace Minnow.Longline
{
    // What one screen knows about Tin Minnow's line kit. The host points it at the live kit.
    // Guests fill it from packets. Hidden fish are never sent, so guests cannot see bites early.
    public sealed class KitPacket
    {
        public Set Line {get;private set;}  // Line, hooks, crew and floats. Null until the first packet.
        public int Sea;                     // Trial epoch this belongs to. Older than the world means ignore it.
        public int Boxes;                   // Closed longline boxes on the pads.
        public int Loose;                   // Iced fish waiting for a full box.
        public int Cod,Halibut;             // Fish iced this trip.
        public bool Powered,Overboard,Full; // Hauler has power. Someone is in the water. No room for the fish on the chest.
        readonly Packet.View view=new Packet.View{Fit=Fitting.TinMinnow}; // Rebuilds Line from bytes.

        void Take(DeckKit kit,int sea)
        {
            Sea=sea;Boxes=kit.Boxes;Loose=kit.Iced.Count;Cod=kit.Cod;Halibut=kit.Halibut;
            Powered=kit.Powered;Overboard=kit.Overboard;Full=kit.Full;
        }
        public void Follow(DeckKit kit,int sea){Take(kit,sea);Line=kit.Gear;}
        public static byte[] Write(DeckKit kit,int sea)
        {
            var p=new KitPacket();p.Take(kit,sea);
            using var buffer=new MemoryStream(1150);
            using var w=new BinaryWriter(buffer);
            w.Write(p.Sea);w.Write((byte)p.Boxes);w.Write((byte)p.Loose);w.Write((byte)p.Cod);w.Write((byte)p.Halibut);
            w.Write(p.Powered);w.Write(p.Overboard);w.Write(p.Full);
            // Viewer 0: one copy serves every guest. The boat's own speed and course are already in the world snapshot.
            w.Write(Packet.Write(kit.Gear,0,Drill.OpenWater,0,0));
            return buffer.ToArray();
        }
        // False when the packet is older than what is already shown.
        public bool Read(byte[] data)
        {
            using var r=new BinaryReader(new MemoryStream(data));
            int sea=r.ReadInt32();
            if(sea<Sea)return false;
            int boxes=r.ReadByte(),loose=r.ReadByte(),cod=r.ReadByte(),halibut=r.ReadByte();
            bool powered=r.ReadBoolean(),overboard=r.ReadBoolean(),full=r.ReadBoolean();
            if(!view.Read(r.ReadBytes(data.Length)))return false;
            Sea=sea;Boxes=boxes;Loose=loose;Cod=cod;Halibut=halibut;Powered=powered;Overboard=overboard;Full=full;
            Line=view.State;Line.Protected=DeckKit.Protected;return true;
        }
    }
}
