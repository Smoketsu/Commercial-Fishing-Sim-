using static System.MathF;
using V=System.Numerics.Vector3;

namespace Minnow
{
    // The White Shelf: a harbor under a snowy volcanic mountain, a low gravel spit that stops the swell,
    // and open crab water to the east. Modelled on Unalaska and Dutch Harbor. All distances are metres.
    public sealed class WhiteShelf : ChartedWater
    {
        public const string Id="q5.white-shelf.01";
        public static readonly WhiteShelf Map=new WhiteShelf();

        // Outlines that stop boats, by number:
        // 0 harbor shore and the southern hills, 1 Ballast Mountain, 2 the spit, 3 the pier, 4 the buyer's shed, 5 the pot yard.
        public override V[][] Land {get;}={
            new[]{P(0,0),P(0,980),P(70,930),P(120,800),P(95,660),P(125,520),P(85,400),P(150,362),P(138,252),P(290,185),
                P(430,95),P(620,60),P(800,130),P(900,90),P(1040,40),P(1120,0)},
            new[]{P(0,980),P(0,1500),P(1250,1500),P(1190,1400),P(1080,1330),P(960,1260),P(820,1290),P(690,1180),P(540,1130),
                P(400,1010),P(260,1040),P(160,960),P(70,930)},
            new[]{P(520,1125),P(600,1000),P(650,860),P(655,740),P(620,640),P(660,610),P(700,700),P(705,860),P(660,1010),P(600,1155)},
            new[]{P(130,283),P(213.68f,283),P(213.68f,317),P(130,317)},
            new[]{P(128,326),P(187,326),P(187,350),P(128,350)},
            new[]{P(90,350),P(187,350),P(187,440),P(110,470)}
        };
        // The Priest, off the mountain's cape, and its two broken neighbours.
        public override Stack[] Stacks {get;}={new Stack(1335,1330,26,58),new Stack(1275,1375,15,24),new Stack(1400,1290,11,9)};
        // Open water kept free of all scenery and grounds, for a drifting light that comes later.
        public static readonly V Lantern=P(1610,400);
        public const float LanternRoom=250; // Radius of that water.
        // name: shown on the pot readout. p: middle. stock: keepers each new day, trial values.
        static CrabGround Pots(string name,V p,int stock)=>new CrabGround(name,p.X,p.Z,stock);
        public static readonly CrabGround[] Crab={
            Pots("Spit shelf",P(900,480),480),Pots("Priest bank",P(1200,1020),640),Pots("Outer shelf",P(1600,880),800)};
        // Her contracts ask for crab only, so the longline and the net have no charted grounds here.
        public override BottomGround[] Bottom {get;}={};
        public override HerringGround[] Herring {get;}={};
        static Bank Rod(string name,Habitat zone,V p)=>new Bank(name,zone,p.X,p.Z,30);
        // Pollock for a crew that waits while pots soak: one school at the quay and one beside each crab ground.
        public override Bank[] Banks {get;}={
            Rod("Pier head",Habitat.Cove,P(290,480)),Rod("Spit lee",Habitat.Channel,P(820,560)),
            Rod("Priest bank",Habitat.Headland,P(1110,1110)),Rod("Outer shelf",Habitat.Offshore,P(1530,960)),
            // Between the crab grounds and beyond them, clear of Lantern.
            Rod("Middle shelf",Habitat.Offshore,P(1230,650)),Rod("South edge",Habitat.Headland,P(1150,450)),
            Rod("Far shelf",Habitat.Offshore,P(1850,850)),Rod("North edge",Habitat.Offshore,P(1700,1030))};
        // c: chart metres. A shallow harbor, then a wide shelf that drops towards the east.
        protected override float Floor(V c)=>22+2*Sin(c.X*.009f+c.Z*.007f)+16/(1+Exp((1050-c.X)/110));
    }
}
