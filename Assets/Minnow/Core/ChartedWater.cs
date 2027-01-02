using System;
using System.Linq;
using static System.MathF;
using V=System.Numerics.Vector3;

namespace Minnow
{
    // A region drawn from coast polygons, round rocks and lists of fishing grounds. A new region only fills in the data.
    // World points are hull world metres. Chart points are metres east and north of the south-west corner, as at Bell Bank.
    public abstract class ChartedWater : IPracticeWater
    {
        // A steep rock standing in the sea.
        public readonly struct Stack
        {
            public readonly V Point;                 // Middle, world metres.
            public readonly float Radius,Tall;       // Waterline radius and height above the water, metres.
            public Stack(float e,float n,float radius,float tall){Point=P(e,n);Radius=radius;Tall=tall;}
        }
        // e,n: chart metres. The boat starts at P(225,300) in every charted region.
        public static V P(float e,float n)=>BellWater.P(e,n);
        public static V EN(V p)=>BellWater.EN(p); // World point to chart metres, X east and Z north.
        public const float Width=2000,Height=1500; // Size of the chart, metres. Its edges are closed.
        public abstract V[][] Land {get;}          // Coast polygons, clockwise or not.
        public abstract Stack[] Stacks {get;}      // Rocks away from the coast.
        public abstract Bank[] Banks {get;}        // Fish for rods, of the kind in Region.Rod.
        public abstract BottomGround[] Bottom {get;}
        public abstract HerringGround[] Herring {get;}
        protected abstract float Floor(V chart);   // Depth away from the shores, metres. chart: chart metres.
        readonly (V Low,V High)[] boxes;           // The corners of the box round each polygon of Land.
        internal const int RodFish=24;                      // Fish in a rod school on a new day, unless it lives far out.
        // Fish in the rod school that lives at p, a world position.
        internal static int RodStock(V p)=>Population.Full(p)?Population.MaxFish:RodFish;
        // Fills it. first: the school nearest the quay, which all feeds. In the others near the quay two thirds do.
        internal static void Stock(Population.School s,bool first){int n=RodStock(s.den);s.Start(n,first || n>RodFish?n:n*2/3);}

        protected ChartedWater()
        {
            boxes=Land.Select(land=>(land.Aggregate(V.Min),land.Aggregate(V.Max))).ToArray();
        }
        // Metres from p to the nearest coast, rock or chart edge. Negative inside one.
        public float Clearance(V p)
        {
            return Min(Shore(p),Bare(p));
        }
        // Metres to the chart's edge. Every coast and rock has walls, so only the edge cannot stop a boat by itself.
        public float Bare(V p)
        {
            V a=EN(p);
            return Min(Min(a.X,Width-a.X),Min(a.Z,Height-a.Z));
        }
        // The same without the chart's edges, which are only open sea.
        public float Shore(V p)
        {
            p=Fishery.Flat(p);
            float g=float.MaxValue;
            foreach(var s in Stacks)g=Min(g,V.Distance(p,s.Point)-s.Radius);
            var land=Land;
            for(int i=0;i<boxes.Length;i++)
            {
                var (low,high)=boxes[i];                                     // Its corners.
                float x=p.X<low.X?low.X-p.X:p.X>high.X?p.X-high.X:0;         // Metres to the box, east or west. 0 beside it.
                float z=p.Z<low.Z?low.Z-p.Z:p.Z>high.Z?p.Z-high.Z:0;         // The same, north or south.
                float far=x*x+z*z;                                           // Metres to the box, squared. 0 inside. No coast in it is nearer.
                if(far==0 || g>0 && far<g*g)g=Min(g,BellWater.Gap(p,land[i]));
            }
            return g;
        }
        public virtual float Depth(V p)
        {
            float g=Clearance(p);
            return g<=0?0:Min(Shoals.Shelve(p,g),Min(4+.32f*g,Floor(EN(p))));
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
            for(int i=1;i<=n;i++)if(Depth(V.Lerp(a,b,(float)i/n))<=depth*i/n)return false;
            return true;
        }
        // The day's fish. seed: the trip's. Rods catch the rod schools only, nets the herring too, and the longline the bottom fish.
        public Population Open(int seed)
        {
            var dice=new Random(seed^0x4e53);
            var rod=Region.RodOf(this); // Mackerel or pollock.
            var groups=new Population.School[1+Banks.Length+Herring.Length+Bottom.Length];
            groups[0]=new Population.School();groups[0].Start(1,0);groups[0].alive=0; // No chance bites away from a school.
            for(int i=1;i<groups.Length;i++)
            {
                int m=i-1,h=m-Banks.Length,b=h-Herring.Length; // Place in each list. The first one inside its list is the ground.
                var s=groups[i]=new Population.School{Id=i,phase=(float)dice.NextDouble()*6.28f,cruise=.006f+.004f*(float)dice.NextDouble()};
                if(h<0)
                {
                    s.Home=m;s.den=Banks[m].Point;s.range=16;s.Radius=7;s.CoreDepth=8;s.Species=rod;Stock(s,m==0);
                }
                else if(b<0)
                {
                    s.Species=StockKind.Herring;s.den=Herring[h].Point;s.range=HerringGround.Width*.6f;s.Radius=7;s.CoreDepth=8;
                    s.netOnly=true;s.Start(Herring[h].Stock,Herring[h].Stock);
                }
                else
                {
                    s.Species=Bottom[b].Species;s.den=Bottom[b].Point;s.range=BottomGround.Width*.5f;
                    s.Radius=s.Species==StockKind.Halibut?20:22;
                    s.CoreDepth=100;s.Start(Bottom[b].Stock,0); // Sample keeps them just above the seabed.
                }
                s.Center=Position(s,0);
            }
            return new Population(seed,this,this is SoundingMap?groups.Concat(SalmonRun.Open(groups.Length,dice)).ToArray():
                this is NoioBay?groups.Concat(NoioFish.Open(groups.Length,dice)).ToArray():groups);
        }
        // Each school circles its ground. tick: the trip clock.
        internal static V Position(Population.School s,int tick)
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
                V next=s.Species==SalmonRun.Kind?SalmonRun.Move(s,sea.Tick):Position(s,sea.Tick);
                s.Velocity=(next-s.Center)/Motor.Dt;s.Center=next;
                bool loud=(Abs(throttle)>.55f || speed>5) && Inlet.Range(next,boat)<32;
                s.Alarm=Math.Clamp(s.Alarm+(loud?.018f:-.0025f),0,1);
            }
        }
    }
}
