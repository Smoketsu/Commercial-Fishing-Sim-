using System;
using static System.MathF;
using V=System.Numerics.Vector3;

namespace Minnow
{
    // Ice Strait: a sound between two cold coasts, split by one island. The wind blows in from the open east.
    // The north channel is the short way to the fish and takes the full wind. The south channel is longer and sheltered.
    // World points are hull world metres. Chart points are metres east and north of the south-west corner.
    public sealed class IceStrait : IPracticeWater
    {
        public const string Id="q4.ice-strait.01";
        public const float Width=2000,Height=1500, // Size of the chart, metres. Its edges are closed.
            WindFrom=70,                           // Compass degrees the wind and swell come from.
            Fetch=800,                             // Metres of open water upwind that give the full sea.
            Chop=.45f;                             // Swell where the wind has that much water, against 1 in the worst squall.
        public static readonly IceStrait Map=new IceStrait();
        // e,n: chart metres. The boat starts at P(225,300), the same place on the chart as at Bell Bank.
        public static V P(float e,float n)=>BellWater.P(e,n);
        public static V EN(V p)=>BellWater.EN(p); // World point to chart metres, X east and Z north.

        // Coasts, clockwise or not. The last two are the pier and the buyer's shed, in Bell Bank's places.
        public static readonly V[][] Land={
            // South shore. Stillwater Cove is the notch between the two heads at 900 and 1080 east. Cold Cape runs north at 1450
            // east and keeps the wind out of the south channel.
            new[]{P(0,0),P(0,980),P(70,930),P(140,790),P(95,640),P(120,500),P(85,400),P(150,362),P(138,252),P(300,190),
                P(420,90),P(640,70),P(760,150),P(830,250),P(900,240),P(890,120),P(960,60),P(1060,75),P(1080,250),P(1170,225),
                P(1330,110),P(1400,300),P(1440,520),P(1500,600),P(1560,560),P(1545,380),P(1600,200),P(1640,60),P(1700,0)},
            // North shore.
            new[]{P(0,980),P(0,1500),P(2000,1500),P(2000,1330),P(1800,1290),P(1640,1350),P(1450,1240),P(1250,1290),P(1050,1190),
                P(860,1240),P(700,1130),P(520,1180),P(330,1060),P(210,1120),P(70,930)},
            // Anvil Island.
            new[]{P(600,520),P(690,650),P(860,720),P(1050,700),P(1220,740),P(1330,630),P(1290,490),P(1130,410),P(940,440),P(800,390),P(670,430)},
            new[]{P(130,283),P(213.68f,283),P(213.68f,317),P(130,317)},
            new[]{P(128,326),P(187,326),P(187,350),P(128,350)}
        };
        // An iceberg stuck on the bottom. It never moves.
        public readonly struct Berg
        {
            public readonly V Point;      // Middle, world metres.
            public readonly float Radius, // Waterline radius, metres.
                Tall;                     // Height above the water, metres.
            public Berg(float e,float n,float radius,float tall){Point=P(e,n);Radius=radius;Tall=tall;}
        }
        public static readonly Berg[] Bergs={
            new Berg(760,930,34,17),new Berg(1010,1010,26,12),new Berg(1240,900,42,22),
            new Berg(1520,1010,30,14),new Berg(1660,690,46,24),new Berg(1860,420,24,10),new Berg(480,860,22,9)};
        // One iceberg around its own middle. index: place in Bergs.
        // Corners by row, from the deep to the crown, and by side. Row 2 is the waterline.
        public static V[,] BergShape(int index)
        {
            const int sides = 11, rows = 6;
            var b = Bergs[index]; var dice = new System.Random(700 + index);
            var at = new V[rows, sides];
            float lean = (float)dice.NextDouble() * 6.28f; // Way its summit is pushed off the middle.
            for (int r = 1; r < rows; r++) for (int s = 0; s < sides; s++)
            {
                // Rows: belly, waterline, two shoulders and the crown. The waterline row touches the charted circle.
                float wide = new[] { .8f, .96f, .86f, .62f, .24f }[r - 1] * (.88f + .12f * (float)dice.NextDouble());
                float high = new[] { -9, .4f, .42f * b.Tall, .74f * b.Tall, b.Tall }[r - 1] * (r < 3 ? 1 : .8f + .3f * (float)dice.NextDouble());
                float a = 6.2832f * (s + .3f * ((r - 1) % 2)) / sides;
                at[r, s] = new V(b.Radius * wide * Cos(a), high, b.Radius * wide * Sin(a)) + Max(0, high) / b.Tall * .2f * b.Radius * new V(Cos(lean), 0, Sin(lean));
            }
            // Under water: a belly wider than the waterline, so the ice stands in the sea without a dark gap, then drawn in until the water hides it.
            for (int s = 0; s < sides; s++)
            {
                V edge = Fishery.Flat(at[2, s]); // Straight below the waterline.
                at[1, s] = edge * 1.03f - V.UnitY * 4;
                at[0, s] = edge * .35f - V.UnitY * 20;
            }
            return at;
        }
        // Metres from the berg's middle to its ice at the waterline. way: level direction, any length. The charted circle lies up to 15% farther out.
        public static float BergReach(int index, V way)
        {
            var at = BergShape(index); int sides = at.GetLength(1);
            float Cross(V a, V b) => a.X * b.Z - a.Z * b.X;
            way = V.Normalize(way);
            for (int s = 0; s < sides; s++)
            {
                V a = at[2, s], b = at[2, (s + 1) % sides];
                if (Cross(a, way) >= 0 && Cross(way, b) > 0) return Cross(a, b) / Cross(way, b - a);
            }
            return Bergs[index].Radius; // Never happens, because the edges go all the way round.
        }

        public static readonly string[] Names={"South channel","North channel","Stillwater Cove"};
        public static readonly V[][] Routes={
            new[]{Harbor.Berth,P(420,310),P(700,290),P(860,330),P(1130,330),P(1300,390),P(1375,520),P(1410,680),P(1560,780)},
            new[]{Harbor.Berth,P(540,570),P(670,720),P(860,790),P(1210,800),P(1560,780)},
            new[]{Harbor.Berth,P(420,310),P(700,290),P(860,330),P(985,280),P(985,150)}};
        // Calm water behind land, for a crew that has to clear ice.
        public static readonly V Cove=P(985,150);

        // Charted grounds, with the same meaning as Gull Inlet's lists in Grounds.cs. p is the middle of each one.
        static BottomGround Deep(string name,StockKind kind,V p,int stock)=>new BottomGround(name,kind,p.X,p.Z,stock);
        static HerringGround Net(string name,V p,int stock)=>new HerringGround(name,p.X,p.Z,stock);
        static Bank Rod(string name,Habitat zone,V p)=>new Bank(name,zone,p.X,p.Z,30);
        public BottomGround[] Bottom {get;}={
            Deep("Pier shelf",StockKind.Cod,P(400,430),24),
            Deep("Anvil foot",StockKind.Cod,P(560,330),26),
            Deep("North wall",StockKind.Cod,P(900,1080),28),
            Deep("Strait trench",StockKind.Halibut,P(1130,850),16),
            Deep("East hole",StockKind.Halibut,P(1720,800),18),
            Deep("North mouth",StockKind.Cod,P(1800,1000),32),
            Deep("Far hole",StockKind.Halibut,P(1860,860),21)};
        public HerringGround[] Herring {get;}={
            Net("West water",P(330,660),24),
            Net("Berg alley",P(640,850),28),
            Net("Anvil race",P(1380,850),30),
            Net("Cape race",P(1720,500),30),
            Net("East mouth",P(1700,980),32),
            Net("Far ice",P(1780,600),32),
            Net("Outer mouth",P(1860,920),32)};
        // The pollock keep out of the wind, so rods have fish to work beside every calm stretch.
        public Bank[] Banks {get;}={
            Rod("Pier head",Habitat.Cove,P(290,480)),Rod("Anvil lee",Habitat.Cove,P(540,430)),
            Rod("South channel",Habitat.Channel,P(740,280)),Rod("Stillwater",Habitat.Cove,P(985,190)),
            Rod("Cape lee",Habitat.Headland,P(1240,360)),Rod("West bay",Habitat.Cove,P(300,830)),
            // These lie in the wind. Long trips, for full schools of larger fish.
            Rod("Berg water",Habitat.Channel,P(1120,930)),Rod("Strait end",Habitat.Channel,P(1480,900)),
            Rod("Far hole",Habitat.Offshore,P(1850,800)),Rod("North mouth",Habitat.Offshore,P(1840,1040))};

        // Only the map's edges. The shores and bergs have collision shapes.
        public float Bare(V p)
        {
            V a=EN(p);
            return Min(Min(a.X,Width-a.X),Min(a.Z,Height-a.Z));
        }
        // Metres from p to the nearest coast, berg or chart edge. Negative inside one.
        public float Clearance(V p)
        {
            p=Fishery.Flat(p);
            V a=EN(p); // The same point in chart metres.
            float g=Min(Min(a.X,Width-a.X),Min(a.Z,Height-a.Z));
            foreach(var b in Bergs)g=Min(g,V.Distance(p,b.Point)-b.Radius);
            foreach(var poly in Land)g=Min(g,BellWater.Gap(p,poly));
            return g;
        }
        const float Shallow=20; // Least depth away from the shores, metres.
        public float Depth(V p)
        {
            float g=Clearance(p);
            if(g<=0)return 0;
            V a=EN(p);
            // A trench runs along the north channel and widens east of the island. off is metres from its middle.
            float off=a.Z-(850-60*Sin(a.X*.0035f));
            float trench=22*Exp(-off*off/(2*130*130))+10/(1+Exp((1500-a.X)/60));
            return Min(4+.32f*g,Shallow+2+2*Sin(a.X*.011f+a.Z*.007f)+trench);
        }
        // True when a hull pad metres wide each side can go straight from a to b.
        public bool Leg(V a,V b,float pad=6.3f)
        {
            a=Fishery.Flat(a);b=Fishery.Flat(b);
            float length=V.Distance(a,b);
            // Clearance changes by at most a metre per metre, so a step the size of the gap cannot skip a shore.
            for(float d=0;;)
            {
                float gap=Clearance(V.Lerp(a,b,d/Max(length,.0001f)))-pad;
                if(!(gap>.01f))return false;
                if(d+gap>length)return true;
                d+=gap*.95f;
            }
        }
        // True when a sounder at a sees a target depth metres down at b.
        public bool Beam(V a,V b,float depth)
        {
            if(!Leg(a,b,.55f))return false;
            int n=(int)Max(1,Ceiling(Inlet.Range(a,b))); // One check a metre.
            if(Min(Shallow,4+.32f*(Clearance(a)-n))>depth)return true; // Deep enough all the way.
            for(int i=1;i<=n;i++)if(Depth(V.Lerp(a,b,(float)i/n))<=depth*i/n)return false;
            return true;
        }
        // 0 behind land, 1 with Fetch metres of open water upwind. Scales the sea and the spray at p.
        public float Exposure(V p)
        {
            p=Fishery.Flat(p);
            V up=Soundings.Unit(WindFrom); // Towards the wind.
            for(float d=0;d<Fetch;)
            {
                V q=p+up*d;
                // The chart ends in open sea to the east, not in a shore.
                if(EN(q).X>=Width)return 1;
                float gap=float.MaxValue; // Metres to the nearest shore. Bergs are too small to stop a swell.
                foreach(var poly in Land)gap=Min(gap,BellWater.Gap(q,poly));
                if(gap<=1)return d/Fetch;
                d+=gap*.95f;
            }
            return 1;
        }

        // The day's fish. seed is the trip seed. Rods ignore the herring and the bottom fish, as at Gull Inlet.
        public Population Open(int seed)
        {
            var dice=new Random(seed^0x49434531);
            var rod=Region.RodOf(this); // Pollock.
            int rods=Banks.Length,herring=Herring.Length; // Schools of each kind.
            var groups=new Population.School[1+rods+herring+Bottom.Length];
            groups[0]=new Population.School();groups[0].Start(1,0);groups[0].alive=0; // No chance bites away from a school.
            for(int i=1;i<groups.Length;i++)
            {
                int m=i-1,h=m-rods,b=h-herring; // Place in each list. The first one inside its list is the ground.
                var s=groups[i]=new Population.School{Id=i,phase=(float)dice.NextDouble()*6.28f,cruise=.006f+.004f*(float)dice.NextDouble()};
                if(m<rods)
                {
                    s.Home=m;s.den=Banks[m].Point;s.range=16;s.Radius=7;s.CoreDepth=8;s.Species=rod;ChartedWater.Stock(s,m==0);
                }
                else if(h<herring)
                {
                    var g=Herring[h];
                    s.Species=StockKind.Herring;s.den=g.Point;s.range=HerringGround.Width*.6f;s.Radius=7;s.CoreDepth=8;
                    s.netOnly=true;s.Start(g.Stock,g.Stock);
                }
                else
                {
                    var g=Bottom[b];
                    s.Species=g.Species;s.den=g.Point;s.range=BottomGround.Width*.5f;s.Radius=g.Species==StockKind.Halibut?20:22;
                    s.CoreDepth=100;s.Start(g.Stock,0); // Sample keeps them just above the seabed.
                }
                s.Center=Position(s,0);
            }
            return new Population(seed,this,groups);
        }
        // Each school circles its ground. tick is the trip clock.
        static V Position(Population.School s,int tick)
        {
            float a=s.phase+tick*Motor.Dt*s.cruise; // Angle round the ground, radians.
            return s.den+s.range*new V(Cos(a),0,.7f*Sin(a));
        }
        // Moves every school one tick. boat, throttle and speed decide which ones it scares.
        public void Move(Population sea,V boat,float throttle,float speed)
        {
            for(int i=1;i<sea.Groups.Length;i++)
            {
                var s=sea.Groups[i];
                s.clock=sea.Tick;
                V next=Position(s,sea.Tick);
                s.Velocity=(next-s.Center)/Motor.Dt;s.Center=next;
                bool loud=(Abs(throttle)>.55f || speed>5) && Inlet.Range(next,boat)<32;
                s.Alarm=Math.Clamp(s.Alarm+(loud?.018f:-.0025f),0,1);
            }
        }
    }
}
