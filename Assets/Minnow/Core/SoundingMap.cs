using System.Linq;
using static System.MathF;
using V=System.Numerics.Vector3;

namespace Minnow
{
    // The Sounding as the game sails it: Seward's chart from SoundingWater, and its fishing grounds.
    // The way out leads past the slips and between two rock arms. The grounds lie in the bay outside.
    public sealed class SoundingMap : ChartedWater
    {
        public const string Id=SoundingWater.Id;
        public static readonly SoundingMap Map=new SoundingMap();
        // Shore first, then the docks, floats and other things a boat would hit.
        public override V[][] Land {get;}=SoundingWater.Land.Concat(SoundingWater.Docks).Concat(SoundingWater.Floats).Concat(SoundingWater.Others).ToArray();
        // Pile clusters. 5: metres they stand above the water, as SoundingArt draws them.
        public override Stack[] Stacks {get;}=SoundingWater.Piles.Select(m=>{V c=EN(m.Point);return new Stack(c.X,c.Z,m.Radius,5);}).ToArray();
        static BottomGround Deep(string name,StockKind kind,V p,int stock)=>new BottomGround(name,kind,p.X,p.Z,stock);
        static HerringGround Net(string name,V p,int stock)=>new HerringGround(name,p.X,p.Z,stock);
        static Bank Rod(string name,Habitat zone,V p)=>new Bank(name,zone,p.X,p.Z,30);
        public override BottomGround[] Bottom {get;}={
            Deep("Breakwater drop",StockKind.Cod,P(960,570),26),
            Deep("Town wall",StockKind.Cod,P(1230,500),28),
            Deep("South ledge",StockKind.Cod,P(1550,570),28),
            Deep("Flats edge",StockKind.Halibut,P(1000,800),18),
            Deep("Bay slope",StockKind.Halibut,P(1450,690),18),
            Deep("Outer ledge",StockKind.Cod,P(1830,590),32),
            Deep("Outer slope",StockKind.Halibut,P(1740,720),24)};
        public override HerringGround[] Herring {get;}={
            Net("Outer mouth",P(1010,520),26),
            Net("Middle water",P(1200,660),30),
            Net("Mud line",P(900,860),30),
            Net("South run",P(1700,650),30),
            Net("Outer bay",P(1870,680),32)};
        // Pollock shelter beside every longline ground, so nobody waits with idle rods while a line soaks.
        public override Bank[] Banks {get;}={
            Rod("Harbor mouth",Habitat.Channel,P(880,480)),Rod("Town shore",Habitat.Cove,P(1150,440)),
            Rod("Flats edge",Habitat.Headland,P(920,740)),Rod("Mid bay",Habitat.Channel,P(1350,700)),
            Rod("South shore",Habitat.Headland,P(1600,490)),
            // Near the open sea: long trips, for full schools of larger fish.
            Rod("Outer shore",Habitat.Headland,P(1850,540)),Rod("Outer slope",Habitat.Offshore,P(1780,780))};
        protected override float Floor(V c)=>SoundingWater.Depth(P(c.X,c.Z));
        // The survey measured the harbor right up to its docks and floats, so only the real shore gets a beach. Zero inside anything solid.
        public override float Depth(V p)
        {
            float gap=Clearance(p),floor=Floor(EN(p)); // Metres to anything solid, and the measured depth.
            if(gap<=0)return 0;
            floor=Max(.01f,floor); // The survey rounds shallow mud to 0, which Shoals would take for a wall.
            if(Shoals.Shelve(p,gap)>=floor)return floor; // The shore is no nearer than that, so its beach is lower still.
            p=Fishery.Flat(p);
            float shore=float.MaxValue; // Metres to the nearest natural shore or breakwater.
            foreach(var land in SoundingWater.Land)shore=Min(shore,BellWater.Gap(p,land));
            return Min(Shoals.Shelve(p,shore),floor);
        }
    }
}
