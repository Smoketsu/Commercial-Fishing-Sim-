using System;
using static System.MathF;
using V=System.Numerics.Vector3;

namespace Minnow
{
    public readonly struct Shore
    {
        public readonly V Center;
        public readonly float X,Z;
        public bool Round=>Z==0;
        public Shore(V center,float x,float z=0){Center=center;X=x;Z=z;}
        public float Gap(V p)
        {
            float x=Abs(p.X-Center.X),z=Abs(p.Z-Center.Z);
            return Round ? Sqrt(x*x+z*z)-X:Max(x-X,z-Z);
        }
        public V Edge(V p)
        {
            V d=Fishery.Flat(p-Center);
            if(Round)return p+(X+.31f-d.Length())*(d.LengthSquared()<1e-8f?V.UnitX:V.Normalize(d));
            float x=X+.31f-Abs(d.X),z=Z+.31f-Abs(d.Z);
            return p+(x<z?V.UnitX*(d.X>=0?x:-x):V.UnitZ*(d.Z>=0?z:-z));
        }
    }

    public static class InletShore
    {
        // Last footprint is the original company-only fender, built by BoatBuilder.
        public static readonly Shore[] Land={
            new Shore(Inlet.Light,11),new Shore(Inlet.Short,4.8f),new Shore(Inlet.Tall,6.4f),
            new Shore(new V(77,0,-16),20),
            new Shore(new V(-83.5f,0,-109.5f),53.5f,48.5f),
            new Shore(new V(-23.25f,0,-96),6.75f,17),
            new Shore(Inlet.Slip,2,5.2f),
            new Shore(new V(-13.91f,0,-96),2.59f,17)};
        public static bool Open(V p,bool quay,float pad=.3f)
        {
            if(Region.Coast!=null)return Region.Coast(p)>=pad;
            for(int i=0;i<Land.Length-(quay?0:1);i++)if(Land[i].Gap(p)<pad)return false;
            return !InletMainland.Contains(p,pad);
        }
        // Slide along the wet face. At a concave junction prefer the nearest
        // free point on either adjoining edge, never an interior shared seam.
        public static V Water(V p,bool quay)
        {
            if(Open(p,quay))return p;
            if(Region.Coast!=null)return Region.Wet(p);
            float best=float.MaxValue;
            V result=p;
            if(InletMainland.Contains(p,.3f))
            {
                V wet=InletMainland.Slide(p);
                if(Open(wet,quay))return wet;
                // At the old western seam both exposed exits are on the town's outer corners.
                Consider(new V(InletMainland.East(InletMainland.South)+.31f,p.Y,InletMainland.South-.31f));
                Consider(new V(InletMainland.East(InletMainland.North)+.31f,p.Y,InletMainland.North+.31f));
            }
            for(int i=0;i<Land.Length-(quay?0:1);i++)
            {
                Shore s=Land[i];
                if(s.Gap(p)>.31f)continue;
                V q=s.Edge(p);
                if(Open(q,quay))return q;
                if(s.Round)continue;
                foreach(int sign in Signs)
                {
                    q=p;q.X=s.Center.X+sign*(s.X+.31f);Consider(q);
                    q=p;q.Z=s.Center.Z+sign*(s.Z+.31f);Consider(q);
                    // Inside corner between pier and retaining wall.
                    for(int j=4;j<Land.Length-(quay?0:1);j++)
                    {
                        var other=Land[j];
                        foreach(int side in Signs)
                        {
                            q.X=other.Center.X+side*(other.X+.31f);Consider(q);
                        }
                    }
                }
            }
            return result;
            void Consider(V v)
            {
                float d=V.DistanceSquared(v,p);
                if(d<best && Open(v,quay)){best=d;result=v;}
            }
        }
        static readonly int[] Signs={-1,1};

        public static V Swimmer(V p,Frame hull,bool quay)
        {
            V q=Water(p,quay);
            if(V.DistanceSquared(q,Motor.OutsideHull(q,hull))<.00001f)return q;
            // Boat pressing into the wall. Find the closest free exit along
            // the hull instead of oscillating between two obstacle projections.
            // i: places along her side, from just past her stern to past her bow. d: squared distance to one.
            V local=hull.Local(q),result=q;
            float best=float.MaxValue;
            for(int i=-12;i<=15;i++)
            foreach(int side in Signs)
            {
                V v=Water(hull.World(new V(side*Deck.Pick(2.72f,3.79f,5.03f),local.Y,i*Deck.Pick(.5f,.8f,1.45f))),quay);
                v.Y=q.Y;
                // The far side only when the side they are on has no way out. 9999: more than any distance along a hull, square metres.
                float d=V.DistanceSquared(v,q)+(side*local.X<0?9999:0);
                if(d<best && V.DistanceSquared(v,Motor.OutsideHull(v,hull))<.00001f){result=v;best=d;}
            }
            return result;
        }
    }
}
