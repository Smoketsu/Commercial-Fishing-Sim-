using System;
using static System.MathF;
using V=System.Numerics.Vector3;

namespace Minnow
{
    public interface IPracticeWater
    {
        float Depth(V p);
        bool Leg(V a,V b,float pad);
        bool Beam(V a,V b,float depth);
        void Move(Population sea,V boat,float throttle,float speed);
        // The rest is used when the main game sails here, see Region.
        float Clearance(V p);              // Metres of open water to the nearest shore, negative on land.
        float Bare(V p);                   // Metres to the nearest hazard the scenery has no solid shape for, such as a mark or the map's edge.
        Population Open(int seed);         // The day's schools for the main game. Rods must not reach net or bottom fish.
        Bank[] Banks {get;}                // Named habitat drawn on the chart.
        BottomGround[] Bottom {get;}       // Longline grounds. May be empty.
        HerringGround[] Herring {get;}     // Net grounds. May be empty.
    }
    public sealed partial class Watch
    {
        internal void OpenBank(int seed)
        {
            StartTrip(seed);
            Mate=new Navigator{Water=BellWater.Map};
            Grounds=BellWater.Map.Spawn(seed);
        }
    }

    // All public points are in hull world coordinates. Chart origin is SW.
    public sealed class BellWater : IPracticeWater
    {
        public const string Id="q2.bell-bank.01";
        public const float Width=2000,Height=1500,Grid=250,ReefRadius=115,BuoyRadius=2;
        public static readonly BellWater Map=new BellWater();
        public static V P(float e,float n)=>Harbor.Berth+Soundings.At(e-225,n-300);
        public static V EN(V p)=>Fishery.Flat(p)-P(0,0);
        public static readonly V Reef=P(870,830),Low=P(435,430),Pair=P(1010,655);
        public static readonly string[] Names={"Inside Bells","Outer Rib","North Run","North / west lip"};
        public static readonly string[] Ids={"lee","rib","north","lip"};
        public static readonly V[][] Routes={
            new[]{Harbor.Berth,P(360,500),P(470,780),P(650,800)},
            new[]{Harbor.Berth,P(520,570),P(1100,730),P(1675,1000)},
            new[]{Harbor.Berth,P(360,500),P(540,1200),P(1160,1270),P(1675,1000)},
            new[]{Harbor.Berth,P(360,500),P(540,1200),P(1160,1270),P(1460,1030)}
        };
        public static readonly V[][] Land={
            new[]{P(0,1500),P(170,1500),P(223,1332),P(133,1266),P(172,1131),P(100,972),P(190,849),P(245,760),P(198,665),P(97,596),P(85,413),P(168,364),P(138,252),P(320,212),P(394,100),P(610,0),P(0,0)},
            new[]{P(669,320),P(695,424),P(784,478),P(877,568),P(971,518),P(1043,534),P(1097,433),P(1142,374),P(1089,250),P(974,211),P(952,139),P(756,208)},
            new[]{P(1277,0),P(1400,128),P(1452,216),P(1590,178),P(1640,250),P(1727,227),P(1753,98),P(1850,0)},
            new[]{P(130,283),P(213.68f,283),P(213.68f,317),P(130,317)},
            new[]{P(128,326),P(187,326),P(187,350),P(128,350)}
        };
        public static readonly V[][] Patches={
            new[]{P(520,760),P(605,690),P(727,735),P(743,851),P(640,921),P(532,859)},
            new[]{P(1390,925),P(1590,822),P(1850,912),P(1910,1100),P(1750,1190),P(1420,1130)}
        };
        public static readonly V[] Shelter={P(175,350),P(510,425),P(753,728),P(740,942),P(312,960)};
        public static float Edge(V p,V a,V b)
        {
            V d=b-a;
            return (p-a-d*Math.Clamp(V.Dot(p-a,d)/Max(.00001f,d.LengthSquared()),0,1)).Length();
        }
        public static float Gap(V p,V[] polygon)
        {
            // Plain numbers instead of vectors: a chart asks this a million times, and Unity runs vector steps slowly there.
            float g=float.MaxValue;                   // Square of the metres to the nearest side so far.
            bool inside=false;                        // Whether p lies in the polygon.
            float x=p.X,y=p.Y,z=p.Z;                  // The point.
            V last=polygon[polygon.Length-1];
            float ax=last.X,ay=last.Y,az=last.Z;      // Start of the side being measured.
            for(int i=0;i<polygon.Length;i++)
            {
                float bx=polygon[i].X,by=polygon[i].Y,bz=polygon[i].Z; // Its end.
                if((az>z)!=(bz>z)&&x<(bx-ax)*(z-az)/(bz-az)+ax)inside=!inside;
                float dx=bx-ax,dy=by-ay,dz=bz-az;     // Along the side, start to end.
                float ox=x-ax,oy=y-ay,oz=z-az;        // From its start to the point.
                float size=dx*dx+dy*dy+dz*dz;         // Its length, squared.
                float t=(ox*dx+oy*dy+oz*dz)/(size>.00001f?size:.00001f); // Nearest place on it, 0 start to 1 end.
                t=t<0?0:t>1?1:t;
                ox-=dx*t;oy-=dy*t;oz-=dz*t;           // From that place to the point.
                float far=ox*ox+oy*oy+oz*oz;          // Metres between them, squared.
                if(far<g)g=far;
                ax=bx;ay=by;az=bz;
            }
            g=Sqrt(g);
            return inside?-g:g;
        }
        // Metres to the map's edge, the reef or, with marks, a bell buoy. None of them can stop a boat by itself.
        public float Bare(V p,bool marks=true)
        {
            p=Fishery.Flat(p);
            V a=EN(p);
            float g=Min(Min(a.X,Width-a.X),Min(a.Z,Height-a.Z));
            g=Min(g,V.Distance(p,Reef)-ReefRadius);
            return marks?Min(g,Min(V.Distance(p,Low),V.Distance(p,Pair))-BuoyRadius):g;
        }
        public float Clearance(V p,bool marks=true)
        {
            p=Fishery.Flat(p);
            float g=Bare(p,marks);
            foreach(var poly in Land)g=Min(g,Gap(p,poly));
            return g;
        }
        public float Depth(V p)
        {
            float g=Clearance(p,false);
            if(g<=0)return 0;
            V a=EN(p);
            float shelf=12+.009f*a.X+2.5f*Sin(a.Z*.012f)+17/(1+Exp((1600-a.X+.38f*(a.Z-975))/54));
            return Min(Shoals.Shelve(p,g),Min(4+.32f*g,shelf));
        }
        public bool Leg(V a,V b,float pad=6.3f)
        {
            a=Fishery.Flat(a);b=Fishery.Flat(b);
            // Signed clearance is 1-Lipschitz. Never step beyond the certified gap.
            float length=V.Distance(a,b);
            for(float d=0;;)
            {
                float gap=Clearance(V.Lerp(a,b,d/Max(length,.0001f)))-pad;
                if(!(gap>.01f))return false;
                if(d+gap>length)return true;
                d+=gap*.95f;
            }
        }
        public bool Beam(V a,V b,float depth)
        {
            if(!Leg(a,b,.55f))return false;
            // A lower bound for the whole beam from the shelf formula and signed distance.
            float near=Max(0,Clearance(a,false)-Inlet.Range(a,b)); // Least distance to shore anywhere on the beam.
            float bound=Min(9.5f+.009f*Min(EN(a).X,EN(b).X),Min(4+.32f*near,Shoals.Shelve(Harbor.Berth+V.UnitX*1000,near)));
            if(bound>depth)return true;
            int n=(int)Max(1,Ceiling(Inlet.Range(a,b)));
            for(int i=1;i<=n;i++)if(Depth(V.Lerp(a,b,(float)i/n))<=depth*i/n)return false;
            return true;
        }
        public static float Distance(V[] route)
        {
            float m=0;
            for(int i=1;i<route.Length;i++)m+=V.Distance(route[i-1],route[i]);
            return m;
        }
        // Species 2 exists only as a local tag. No mutation of the shared StockKind enum.
        public const StockKind Ribbon=(StockKind)2;
        float IPracticeWater.Clearance(V p)=>Clearance(p);
        float IPracticeWater.Bare(V p)=>Bare(p);
        // The mackerel and the herring grounds, in the order of Herring below.
        public Bank[] Banks {get;}={
            new Bank("Inside bells",Habitat.Cove,P(647,800).X,P(647,800).Z,48),
            new Bank("Outer rib",Habitat.Offshore,P(1675,1000).X,P(1675,1000).Z,85),
            new Bank("West lip",Habitat.Headland,P(1478,1020).X,P(1478,1020).Z,40),
            new Bank("Quay reach",Habitat.Cove,P(290,500).X,P(290,500).Z,30),
            new Bank("Middle sound",Habitat.Channel,P(460,650).X,P(460,650).Z,30),
            new Bank("Pair approach",Habitat.Channel,P(650,640).X,P(650,640).Z,30),
            // Mackerel again. Only the practice's own school, on the first bank, and these five are for rods.
            new Bank("Bell lane",Habitat.Channel,P(500,1020).X,P(500,1020).Z,30),
            new Bank("Rib inside",Habitat.Channel,P(1180,720).X,P(1180,720).Z,30),
            new Bank("North run",Habitat.Channel,P(1160,1200).X,P(1160,1200).Z,30),
            new Bank("South edge",Habitat.Offshore,P(1640,850).X,P(1640,850).Z,30),
            new Bank("North edge",Habitat.Offshore,P(1820,1260).X,P(1820,1260).Z,30)};
        const int Rods=6; // Place in Banks of the first of those five.
        public BottomGround[] Bottom {get;}={};
        public HerringGround[] Herring {get;}={
            new HerringGround("Outer rib",P(1675,1000).X,P(1675,1000).Z,32),
            new HerringGround("West lip",P(1478,1020).X,P(1478,1020).Z,32),
            // Closer to the quay, so a short day still has fish. Not in the practice.
            new HerringGround("Quay reach",P(290,500).X,P(290,500).Z,32),
            new HerringGround("Middle sound",P(460,650).X,P(460,650).Z,32),
            new HerringGround("Pair approach",P(650,640).X,P(650,640).Z,32),
            new HerringGround("Middle lip",P(1270,900).X,P(1270,900).Z,32),
            new HerringGround("Outer edge",P(1860,1130).X,P(1860,1130).Z,32)};
        // Rods only ever land mackerel, so the herring here are for nets.
        public Population Open(int seed)
        {
            var schools=Spawn(seed).Groups;
            int first=schools.Length;               // Number of the first school near the quay.
            const int Far=2;                        // Herring grounds the practice's own schools use.
            Array.Resize(ref schools,first+Herring.Length-Far);
            for(int i=first;i<schools.Length;i++)
            {
                var s=schools[i]=new Population.School{Id=i,Home=1,Radius=10,Species=Ribbon,phase=seed%628*.01f+i*2.1f,cruise=.01f,CoreDepth=8.2f};
                s.Start(Herring[Far+i-first].Stock,Herring[Far+i-first].Stock);
            }
            int lines=schools.Length;               // Number of the first mackerel school after the herring.
            Array.Resize(ref schools,lines+Banks.Length-Rods);
            for(int i=lines;i<schools.Length;i++)
            {
                int bank=Rods+i-lines;              // Its place in Banks.
                var s=schools[i]=new Population.School{Id=i,Home=bank,Radius=7,Species=StockKind.Mackerel,phase=seed%628*.01f+i*2.1f,cruise=.01f,CoreDepth=8.2f,
                    den=Banks[bank].Point,range=16};
                ChartedWater.Stock(s,false);s.Center=Position(s,0);
            }
            var sea=new Population(seed,this,schools);
            foreach(var s in sea.Groups)s.netOnly=s.Species==Ribbon;
            // The feeding schools stay over their charted grounds. The practice lets them roam further.
            for(int ground=0;ground<Herring.Length;ground++)
            {
                var s=sea.Groups[ground==0?2:ground==1?4:first+ground-Far]; // The practice's feeding schools are 2 and 4.
                s.den=Herring[ground].Point;s.range=HerringGround.Width*.75f;s.Center=Position(s,0);
            }
            return sea;
        }
        internal Population Spawn(int seed)
        {
            uint r=unchecked((uint)seed*2654435761u);
            float Roll(){r=unchecked(1664525*r+1013904223);return (r>>8)/16777216f;}
            var groups=new Population.School[5];
            groups[0]=new Population.School();groups[0].Start(1,0);groups[0].alive=0;
            for(int i=1;i<=4;i++)
            {
                var s=groups[i]=new Population.School{Id=i,Home=i==1?0:1,Radius=i==1?7:10,
                    Species=i==1?StockKind.Mackerel:Ribbon,phase=Roll()*6.28f,
                    cruise=.008f+.004f*Roll(),CoreDepth=i==3?10.4f:8.2f};
                s.Start(i==1?22:32,i==3?0:i==1?22:26);
                s.Center=Position(s,0);
            }
            return new Population(seed,this,groups);
        }
        static V Position(Population.School s,int tick)
        {
            float a=s.phase+tick*Motor.Dt*s.cruise;
            float u=Cos(a),v=Sin(a);
            if(s.range>0)return s.den+s.range*new V(u,0,.8f*v); // Set by Open only.
            // The others have their own courses, and den says how far a net has driven them off those.
            switch(s.Id)
            {
                case 1:return s.den+P(647+48*u,800+32*v);
                case 2:return s.den+P(1675+83*u,1000+40*v+20*u);
                case 3:return s.den+P(1700+51*u,1100+22*v);
                default:return s.den+P(1478+39*u,1020+33*v);
            }
        }
        public void Move(Population sea,V boat,float throttle,float speed)
        {
            for(int i=1;i<sea.Groups.Length;i++)
            {
                var s=sea.Groups[i];
                s.clock=sea.Tick;
                if(s.Species==ScallopGround.Kind)continue; // They stay where they lie.
                var next=Position(s,sea.Tick);
                s.Velocity=(next-s.Center)/Motor.Dt;s.Center=next;
                bool loud=(Abs(throttle)>.55f||speed>5)&&Inlet.Range(next,boat)<32;
                s.Alarm=Math.Clamp(s.Alarm+(loud?.018f:-.0025f),0,1);
            }
        }
    }
}
