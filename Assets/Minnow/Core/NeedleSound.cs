using static System.MathF;
using V=System.Numerics.Vector3;

namespace Minnow
{
    // Needle Sound: steep black cliffs on both sides, a volcanic island in the middle, and basalt needles across the way out.
    // Cod lie close to the pier. The better grounds and the halibut are past the needles.
    public sealed class NeedleSound : ChartedWater
    {
        public const string Id="q3.needle-sound.01";
        public static readonly V[] Pier={P(130,283),P(213.68f,283),P(213.68f,317),P(130,317)}; // Same quay face as every charted region.
        public static readonly NeedleSound Map=new NeedleSound(); // Below Pier, which it uses.
        // Coasts run past the chart on three sides, so no edge shows. The way out is east.
        public override V[][] Land {get;}={
            // West and south.
            new[]{P(-600,-500),P(-600,900),P(0,900),P(80,820),P(150,700),P(100,560),P(130,430),P(150,362),P(138,252),P(310,180),
                P(480,90),P(680,60),P(880,170),P(1100,90),P(1350,230),P(1600,140),P(1800,330),P(2000,380),P(2500,300),P(2500,-500)},
            // North.
            new[]{P(-600,900),P(-600,1900),P(2500,1900),P(2500,1250),P(2000,1180),P(1780,1080),P(1560,1160),P(1340,1020),P(1120,1090),
                P(900,960),P(700,1040),P(480,930),P(300,960),P(140,860),P(80,820),P(0,900)},
            // The island.
            new[]{P(960,590),P(940,520),P(980,480),P(1080,430),P(1230,470),P(1300,590),P(1210,690),P(1060,680)},
            Pier
        };
        public override Stack[] Stacks {get;}={
            new Stack(520,500,13,46),new Stack(590,640,17,64),new Stack(650,770,12,37),new Stack(770,540,10,29),
            new Stack(800,830,15,55),new Stack(1440,740,18,70),new Stack(1530,500,12,41),new Stack(1700,830,16,58)};
        static BottomGround Deep(string name,StockKind kind,V p,int stock)=>new BottomGround(name,kind,p.X,p.Z,stock);
        static Bank Rod(string name,Habitat zone,V p)=>new Bank(name,zone,p.X,p.Z,30);
        public override BottomGround[] Bottom {get;}={
            Deep("Pier hole",StockKind.Cod,P(360,430),24),
            Deep("Needle foot",StockKind.Cod,P(520,720),28),
            Deep("South wall",StockKind.Cod,P(800,340),28),
            Deep("Island trench",StockKind.Cod,P(860,660),26),
            Deep("Outer needles",StockKind.Cod,P(1420,600),28),
            // A few halibut among the cod. They are protected here, so nobody fishes for them, but they do take a hook.
            Deep("Needle foot",StockKind.Halibut,P(520,720),5),
            Deep("Island trench",StockKind.Halibut,P(860,660),6),
            Deep("Outer needles",StockKind.Halibut,P(1420,600),6),
            // Farther out, with more fish on each.
            Deep("South gate",StockKind.Cod,P(1750,500),32),
            Deep("Needle gate",StockKind.Cod,P(1600,640),32),
            Deep("East mouth",StockKind.Cod,P(1850,620),32)};
        public override HerringGround[] Herring {get;}={};
        // Mackerel shelter beside every longline ground, so nobody waits with idle rods while a line soaks.
        public override Bank[] Banks {get;}={
            Rod("Pier head",Habitat.Cove,P(290,480)),Rod("First needle",Habitat.Channel,P(450,460)),
            Rod("West bay",Habitat.Cove,P(330,760)),Rod("South wall",Habitat.Headland,P(700,260)),
            Rod("Island lee",Habitat.Headland,P(850,480)),Rod("North race",Habitat.Channel,P(1010,820)),
            // Past the needles: long trips, for full schools of larger fish.
            Rod("South gate",Habitat.Headland,P(1390,380)),Rod("Needle gate",Habitat.Channel,P(1550,580)),
            Rod("North gate",Habitat.Channel,P(1290,770)),Rod("East mouth",Habitat.Offshore,P(1860,560)),Rod("Open door",Habitat.Offshore,P(1860,700))};
        // Deep in the middle, deeper to the east.
        protected override float Floor(V c)=>24+3*Sin(c.X*.012f+c.Z*.006f)+10*Exp(-Pow((c.Z-620-90*Sin(c.X*.004f))/170,2))+8/(1+Exp((1300-c.X)/70));
    }
}
