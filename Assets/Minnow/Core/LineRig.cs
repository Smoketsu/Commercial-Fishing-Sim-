using V=System.Numerics.Vector3;

namespace Minnow
{
    // Removable gear fitted to Tin Minnow's port rail. Both kits need the same space, so only one fits.
    // Drum is what a bigger boat fishes with instead: the Blue Heron's stern net or the Northbound's pots. It replaces every rod, so all six sockets are masked.
    // Squid is the jigging gear for a night trip: lines at the six rod sockets and lamps over the cabin. It blocks nobody, but the rods stay ashore.
    // Tuna is the heavy gear for giant tuna: two rods in swivel holders at the stern corners, a bait tub and a harpoon. It blocks nobody either.
    // Gill is the gillnet kit: a rail hauler, a well for the fish and a bin for the net, see GillNet.cs.
    public enum RailKit : byte { None, Net, Longline, Drum, Squid, Tuna, Gill } // Sent by number. Add new ones at the end.

    // Solid parts of whichever kit is fitted. Shared by the host and by guest prediction.
    public static class Rigging
    {
        // p: feet in deck metres. height: standing or crouched height in metres.
        public static bool Blocked(RailKit rig,V p,float height)=>
            rig==RailKit.Net ? NetGear.Blocked(p,height) : rig==RailKit.Gill ? GillGear.Blocked(p,height) : rig==RailKit.Longline && LineRig.Blocked(p,height);
        // n: rod socket 0-5. A masked socket is covered by the kit and cannot be fished.
        public static bool Masked(RailKit rig,int n)=>
            rig==RailKit.Drum || rig==RailKit.Squid || rig==RailKit.Tuna || (rig==RailKit.Net ? NetGear.Masked(n) : (rig==RailKit.Longline || rig==RailKit.Gill) && LineRig.Masked(n));
    }

    // Where the small longline kit sits on Tin Minnow. Deck metres from the deck centre: +X starboard, +Z forward.
    public static class LineRig
    {
        // Point where the line leaves the boat, 0.25 m outside the 2.3 m half-beam so a fish hangs clear of the rail.
        public static readonly V Guide=new V(-2.55f,1.25f,-2.5f);
        // Middle of the hauler controls. Used for reach and for aiming.
        public static readonly V Control=new V(-1.76f,1.02f,-2.5f);
        // Horn that holds the buoy line while the weight is hauled.
        public static readonly V Cleat=new V(-2.02f,1.02f,-2.24f);
        // Powered rail hauler on its clamp-on pedestal, 0.50 x 0.45 m.
        public static readonly Block Hauler=new Block("Line hauler",-1.96f,.5f,-2.5f,.5f,1,.45f);
        // Two 0.55 m line tubs, forward one first.
        public static readonly Block TubA=new Block("Line tub A",-1.88f,.275f,-3.45f,.55f,.55f,.55f);
        public static readonly Block TubB=new Block("Line tub B",-1.88f,.275f,-4.15f,.55f,.55f,.55f);
        // Dry kit weight in kilograms: hauler and pedestal 58, two loaded tubs 2 x 17, two weights and buoys 28.
        public const float Mass=120;
        // Weighted middle of that kit. Also the point where its weight presses on the deck.
        public static readonly V Centre=new V(-1.92f,.4f,-3.15f);

        public static bool Blocked(V p,float height,float radius=Deck.Radius)=>
            Hauler.Contains(p,radius,height)||TubA.Contains(p,radius,height)||TubB.Contains(p,radius,height);
        // The tubs stand in front of the two aft port sockets, as the net kit does.
        public static bool Masked(int n)=>n==1 || n==2;
    }

    public sealed partial class Watch
    {
        bool lineFitted; // true while the small longline kit is bolted on
        public RailKit Fitted=>Deck.Big ? RailKit.Drum : NetRig!=null ? RailKit.Net : lineFitted ? RailKit.Longline : squidFitted ? RailKit.Squid : tunaFitted ? RailKit.Tuna : gillFitted ? RailKit.Gill : RailKit.None;
        // Returns false when the port rail is already taken by the net or by the port test weight.
        public bool FitLine(bool fitted)
        {
            if(fitted && (Deck.Big || NetRig!=null || squidFitted || tunaFitted || gillFitted || Cargo<0))return false;
            lineFitted=fitted;return true;
        }
        // One deckhand with both hands free, on deck, and not holding rope, rod, tote, patch or crew.
        public bool FreeForLine(int slot)
        {
            var s=Crew[slot];
            return CrewRules.Available(s,Box.Owner,Line.User) && !Fishing.Busy(s.Id) && s.Patch==0 && s.Hands==HandPose.Idle;
        }
    }
}
