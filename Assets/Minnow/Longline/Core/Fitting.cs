using V=System.Numerics.Vector3;

namespace Minnow.Longline
{
    // Where the gear sits on one boat, and how much that gear can do. The line, hook, fish and crew rules
    // in Set are the same for every boat. Positions are metres in the boat's own Frame.
    public sealed class Fitting
    {
        public string Name;          // Shown in errors only.
        public V Guide;              // Roller outside the rail where the line leaves the boat.
        public V Control;            // Hauler controls. Work at the rail is reached from here.
        public V Selector;           // Pump selector. Unused when Priority is false.
        public V Cleat;              // Horn that holds the buoy line while the weight comes up.
        public V Table;              // Where a landed fish is laid down before icing.
        public V Tray;               // Where an unhooked fish waits to be picked up.
        public V Wheel,Marker;       // Practice helm, and the spot that marks a track from it.
        public V Ring,Aboard;        // Practice life ring, and where a rescued hand is set down.
        public V Join,JoinStep;      // First crew position, and the offset for each later seat.
        public V Rack,RackRun;       // First hook in a tub or rack, and the run from its first to last hook.
        public V TubStep;            // Offset from one tub to the next. Zero when Tubs is 1.
        public int Tubs=1;           // Hooks are shared evenly between this many tubs.
        public int[] Counts;         // Hook counts this boat may carry.
        public float Slow,Run,Boost; // Hauling speeds in m/s with a slack line. Boost needs the priority pump.
        public float WeightSlow,WeightRun; // Hauling speeds in m/s while the end weight is on the line.
        public float Pull;           // Most line load in newtons the hauler passes to the hull while hauling.
        public float Hold;           // Most line load in newtons with the brake or the end weight working.
        public bool Priority;        // Has a second pump the crew can switch to the hauler.
        public bool Safety;          // Set runs its own helm and overboard rescue. False when the game does.
        public bool Charted;         // Fishes the game's charted depths, not Needle Sound's 10 m practice bottom.

        // Hook i of n in boat coordinates. One tub keeps the original single row.
        public V Slot(int i,int n)
        {
            int each=n/Tubs,tub=i/each; // each: hooks in one tub. tub: which tub this hook is in.
            i-=tub*each;
            return new V(Rack.X+i*RackRun.X/(each-1),Rack.Y+i*RackRun.Y/(each-1),Rack.Z+i*RackRun.Z/(each-1))+TubStep*tub;
        }

        // The 1.6 practice boat. Hull measured from the transom. Do not change: Needle Sound depends on it.
        public static readonly Fitting Needle=new Fitting{
            Name="Needle Sound",
            Guide=new V(-3.53f,1.32f,5.22f),Control=new V(-1.55f,1,4.69f),Selector=new V(-1.53f,1.12f,5.85f),
            Cleat=new V(-1.78f,1.11f,4.42f),Table=new V(1.18f,.9f,6.04f),Tray=new V(-1.69f,.96f,5.77f),
            Wheel=new V(-.825f,1.79f,15.34f),Marker=new V(.91f,0,15.34f),Ring=new V(1.71f,1,.16f),Aboard=new V(2.6f,0,1),
            Join=new V(-.87f,0,4.8f),JoinStep=new V(0,0,.43f),
            Rack=new V(-1.69f,.96f,4.57f),RackRun=new V(0,0,1.2f),Counts=new[]{8,12,16},
            Slow=.72f,Run=1.8f,Boost=2.21f,WeightSlow=.78f,WeightRun=1.55f,Pull=8000,Hold=6000,
            Priority=true,Safety=true};

        // The small removable kit. Hull measured from the deck centre. Eight hooks, four in each of two tubs.
        // Slower and weaker than Needle Sound's hauler. Pull stays above the 4,400 N limit in the snag test.
        public static readonly Fitting TinMinnow=new Fitting{
            Name="Tin Minnow",
            Guide=LineRig.Guide,Control=LineRig.Control,Cleat=LineRig.Cleat,Table=IceStation.Opening,Tray=LineRig.Control,
            Join=new V(-.7f,0,-2.5f),
            Rack=new V(-1.64f,.6f,-3.27f),RackRun=new V(0,0,-.36f),TubStep=LineRig.TubB.Centre-LineRig.TubA.Centre,
            Tubs=2,Counts=new[]{8},
            Slow=.6f,Run=1.35f,Boost=1.35f,WeightSlow=.6f,WeightRun=1.2f,Pull=4800,Hold=4800,
            Charted=true};
        // The same kit with each step of a better winch, see Refit. Only the running speeds change, so guests can keep reading TinMinnow.
        static readonly Fitting[] small={TinMinnow,TinMinnow.Faster(new Refit(1,0,0,0).Haul),TinMinnow.Faster(new Refit(2,0,0,0).Haul)};
        /// <summary>Tin Minnow's kit with the winch of this refit.</summary>
        public static Fitting Small(Refit refit)=>small[refit.Winch];
        // haul: what the running speeds are multiplied by.
        Fitting Faster(float haul)
        {
            var f=(Fitting)MemberwiseClone();
            f.Run*=haul;f.Boost*=haul;f.WeightRun*=haul;return f;
        }
    }
}
