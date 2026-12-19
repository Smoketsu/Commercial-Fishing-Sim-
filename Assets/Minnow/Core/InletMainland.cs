using static System.MathF;
using V=System.Numerics.Vector3;

namespace Minnow
{
    // One ordered waterline for the painted ledges, static hull mesh and swimmer slide.
    // Short straight runs straddle both corners where the shore meets the town.
    public static class InletMainland
    {
        public const float West=-4800,Limit=5200,South=-158,North=-61;
        static V At(float x,float z)=>new V(x,0,z);
        static readonly V[] coast={
            At(-275,-Limit),At(-640,-3800),At(-168,-2930),At(-420,-1900),
            At(-164,-1380),At(-330,-1110),At(-186,-880),At(-252,-762),
            At(-121,-597),At(-90,-538),At(-131,-459),At(-119,-411),
            At(-82,-371),At(-75,-349),At(-52,-330),At(-46,-304),
            At(-57,-291),At(-61,-270),At(-92,-251),At(-97,-242),
            At(-84,-218),At(-63,-208),At(-56,-181),At(-46,-165),
            At(-46,South),At(-46,-153),At(-97,-128),At(-97,North),At(-97,-56),At(-128,-38),
            At(-167,-27),At(-172,-9),At(-161,12),At(-145,27),
            At(-113,38),At(-96,51),At(-99,61),At(-85,78),At(-94,98),
            At(-108,103),At(-117,125),At(-151,147),At(-166,179),
            At(-147,234),At(-112,260),At(-119,280),At(-109,312),
            At(-156,350),At(-243,398),At(-266,465),At(-215,549),At(-229,642),
            At(-173,732),At(-179,826),At(-289,980),At(-438,1170),
            At(-289,1400),At(-172,1760),At(-300,2010),At(-595,2480),
            At(-390,2920),At(-208,3560),At(-441,4130),At(-220,Limit)};
        public static int Count=>coast.Length;
        public static V Point(int i)=>coast[i];
        public static V Rim(int i)=>i<Count?coast[i]:At(West,i==Count?Limit:-Limit);
        static int Segment(float z)
        {
            int lo=0,hi=Count-1;
            while(hi>lo+1)
            {
                int mid=(lo+hi)/2;
                if(z<coast[mid].Z)hi=mid;else lo=mid;
            }
            return lo;
        }
        public static float East(float z)
        {
            int i=Segment(z);
            V a=coast[i],b=coast[i+1];
            return a.X+(b.X-a.X)*System.Math.Clamp((z-a.Z)/(b.Z-a.Z),0,1);
        }
        // Conservative horizontal offset of the two adjacent line segments at a bend.
        static float Offset(float z,float pad)
        {
            float left=Max(-Limit,z-pad),right=Min(Limit,z+pad);
            float x=East(z)+pad;
            for(int j=Segment(left);j<=Segment(right);j++)
            {
                V a=coast[j],b=coast[j+1];
                if(b.Z<left || a.Z>right)continue;
                float slope=(b.X-a.X)/(b.Z-a.Z);
                float dz=System.Math.Clamp(pad*slope/Sqrt(1+slope*slope),Max(left,a.Z)-z,Min(right,b.Z)-z);
                x=Max(x,a.X+(z+dz-a.Z)*slope+Sqrt(Max(0,pad*pad-dz*dz)));
            }
            return x;
        }
        public static bool Contains(V p,float pad)
        {
            if(p.X>=-46+pad || p.X<=West-pad || Abs(p.Z)>=Limit+pad)return false;
            return p.X<Offset(System.Math.Clamp(p.Z,-Limit,Limit),pad);
        }
        public static V Slide(V p)
        {
            float z=System.Math.Clamp(p.Z,-Limit,Limit);
            int i=Segment(z);
            V a=coast[i],d=coast[i+1]-a;
            V n=V.Normalize(new V(d.Z,0,-d.X));
            V q=p+n*(.31f-V.Dot(p-a,n));
            q.X=Max(q.X,Offset(System.Math.Clamp(q.Z,-Limit,Limit),.31f));
            // Nearest outside face on a cap or deep restart. Avoid teleporting across the former island.
            float best=V.DistanceSquared(q,p);
            void Test(V v)
            {
                float distance=V.DistanceSquared(v,p);
                if(distance<best){best=distance;q=v;}
            }
            Test(new V(Offset(z,.31f),p.Y,p.Z));
            Test(new V(West-.31f,p.Y,p.Z));
            Test(new V(p.X,p.Y,(p.Z<0?-1:1)*(Limit+.31f)));
            return q;
        }
    }
}
