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
            At(-51,-299),At(-49,-295),At(-57,-291),At(-67,-283),At(-63,-279),At(-61,-270),
            At(-73,-265),At(-70,-261),At(-78,-255),At(-92,-251),At(-97,-242),
            At(-102,-236),At(-94,-230),At(-95,-226),At(-84,-218),At(-63,-208),At(-61,-203),
            At(-68,-197),At(-65,-192),At(-56,-189),At(-56,-181),At(-49,-178),At(-46,-165),
            At(-46,South),At(-46,-153),At(-97,-128),At(-97,North),At(-97,-56),At(-101,-52),At(-111,-49),At(-108,-46),At(-116,-41),At(-128,-38),
            At(-141,-35),At(-154,-31),At(-167,-27),At(-175,-20),At(-178,-13),At(-172,-9),
            At(-170,-4),At(-154,4),At(-161,12),At(-160,19),At(-145,27),
            At(-123,34),At(-113,38),At(-100,40),At(-95,43),At(-98,47),At(-96,51),
            At(-102,56),At(-101,60),At(-96,63),At(-91,65),At(-93,69),At(-86,73),
            At(-85,78),At(-88,81),At(-96,84),At(-98,88),At(-92,92),At(-94,98),
            At(-108,103),At(-113,111),At(-110,115),At(-117,125),At(-126,130),
            At(-140,135),At(-146,138),At(-151,147),At(-171,160),At(-166,179),
            At(-169,192),At(-150,205),At(-157,221),At(-147,234),At(-121,246),
            At(-123,251),At(-112,260),At(-125,274),At(-119,280),At(-106,295),At(-109,312),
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
        // Metres from open water at p to the nearest point of the coast. Only looks 16 metres round. MaxValue when nothing is that near.
        public static float Gap(V p)
        {
            const float reach=16;
            float best=float.MaxValue;
            if(p.X>=-46+reach || Abs(p.Z)>=Limit)return best; // The coast never comes further east than -46.
            for(int i=Segment(Max(-Limit,p.Z-reach));i<=Segment(Min(Limit,p.Z+reach));i++)
            {
                V a=coast[i],d=coast[i+1]-a; // One straight run of coast.
                V q=a+d*System.Math.Clamp(((p.X-a.X)*d.X+(p.Z-a.Z)*d.Z)/d.LengthSquared(),0,1); // Its nearest point.
                best=Min(best,Sqrt((p.X-q.X)*(p.X-q.X)+(p.Z-q.Z)*(p.Z-q.Z)));
            }
            return best<reach?best:float.MaxValue;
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
