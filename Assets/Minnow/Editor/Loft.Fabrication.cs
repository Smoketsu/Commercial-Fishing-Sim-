using UV=System.Numerics.Vector2;
using V=System.Numerics.Vector3;
using static System.MathF;

namespace Minnow.Editor
{
    internal sealed partial class Loft
    {
        // The first four are scuppers. The forward port is a mooring fairlead.
        // One per bay between the first six hull stations, clear of the vertical frames.
        internal static readonly float[] Ports={-4.855f,-3.12f,-1.17f,.27f,2.115f};
        internal const int Drains=4;

        void OpenPlate(int side,int bay,bool outer,V[] prev,V[] rib)
        {
            bool drain=bay<Drains;
            float z=Ports[bay],baseY=drain ? .004f : .302f;
            float half=drain ? .173f : .195f, height=drain ? .128f : .148f;
            V along=side*X;
            V Corner(int i)
            {
                i%=8;
                bool aft=i==0 || i>=5;
                bool low=i<=2 || i==7;
                return (aft ? prev : rib)[outer ? (low ? 5:6) : (low ? 8:7)];
            }
            V Edge(int i,float x,float lip)
            {
                int k=i%8;
                float bevel=drain ? .025f : .043f;
                float end=k==0 || k>=5 ? -1 : 1;
                float high=k>=3 && k<=6 ? 1 : -1;
                bool flat=k<2 || k==4 || k==5;
                return along*x+Z*(z+end*(half+lip-(flat ? bevel:0)))+
                    Y*(baseY+height/2+high*(height/2+lip-(flat ? 0:bevel)));
            }
            float skin=outer ? 2.3f : 2.3f*.954f;
            V face=outer ? along : -along;
            V centre=along*skin+Z*z+Y*(baseY+height/2);
            for(int j=0;j<8;j++)
            {
                V a=Edge(j,skin,0),b=Edge(j+1,skin,0);
                Panel(Finishes.Shell,face,Corner(j),Corner(j+1),b,a);
                if(outer)
                    Panel(Steel,centre-(a+b)*.5f,a,b,Edge(j+1,2.3f*.954f,0),Edge(j,2.3f*.954f,0));
                // Rolled lip and weld toe. Keep the lower sill flush on the inside.
                if(!outer && drain && j==0) continue;
                float offset=outer ? .014f : -.009f;
                V c=Edge(j,skin+offset,.01f),d=Edge(j+1,skin+offset,.01f);
                Panel(Light,face,a,b,d,c);
                Panel(Plate,face,c,d,Edge(j+1,skin,drain ? .027f : .042f),Edge(j,skin,drain ? .027f : .042f));
            }
            if(!outer) return;
            if(drain)
            {
                // Low removable strainer along the deck edge and two guard rods in the throat.
                Box(Dark,side*2.113f,.002f,z,.163f,.004f,.41f);
                for(int i=-4;i<=4;i++)
                    Box(Plate,side*2.113f,.007f,z+i*.045f,.155f,.009f,.015f);
                foreach(int s in Sides)
                {
                    Box(Steel,side*(2.113f+s*.081f),.006f,z,.012f,.012f,.41f);
                    V p=along*2.245f+Z*(z+s*.063f);
                    Pipe(Plate,p,p+.135f*Y,.01f,8);
                }
            }
            else
            {
                foreach(int s in Sides)
                {
                    V p=centre+Z*(s*.23f);
                    Pipe(Alloy,p,p+along*.019f,.018f,6);
                }
            }
        }

        void Fabrication(int s)
        {
            // Clipped backing plates and through-welded horn cleats.
            foreach(float z in new[]{-5.02f,3.35f})
            {
                float y=.56f+.39f*Clamp01((z-1)/6.32f);
                V p=P(2.25f*s,y,z);
                Bevel(Plate,p.X,y+.028f,z,.167f,.065f,.46f,.017f);
                foreach(int sign in Sides)
                {
                    V foot=p+.073f*sign*Z+.059f*Y;
                    Pipe(Steel,foot,foot+.077f*Y,.039f,10,.028f);
                    V tip=p+.132f*Y+.095f*sign*Z;
                    Pipe(Alloy,tip,tip+.144f*sign*Z+.024f*Y,.034f,12,.021f);
                    foreach(int edge in Sides)
                    {
                        V bolt=p+.16f*sign*Z+.052f*edge*X+.06f*Y;
                        Pipe(Steel,bolt,bolt+.013f*Y,.014f,6);
                    }
                }
                Pipe(Alloy,p+.132f*Y-.098f*Z,p+.132f*Y+.098f*Z,.034f,12);
            }

            // Aluminum backing plates with replaceable black inserts.
            foreach(float z in new[]{-4.15f,.71f})
            {
                Bevel(Steel,s*2.31f,.231f,z,.031f,.55f,.47f,.014f);
                for(int i=-2;i<=2;i++)
                    Bevel(Rubber,s*2.337f,.232f,z+i*.082f,.041f,.502f,.068f,.012f);
                foreach(int end in Sides)
                {
                    V fastener=P(s*2.327f,.461f,z+end*.208f);
                    Pipe(Light,fastener,fastener+.013f*s*X,.012f,6);
                }
            }
            // A stem shoe protects the cutwater. Follow the rake of the last station.
            if(s<0) return;
            V stem=P(0,.95f,7.39f);
            Pipe(Plate,stem,stem-P(0,1.77f,1.2744f),.081f,12,.057f);
            for(int j=0;j<4;j++)
            {
                V stud=stem-P(0,.21f+j*.32f,.72f*(.21f+j*.32f));
                Pipe(Steel,stud,stud+P(0,-.048f,.074f),.022f,6);
            }
        }

        // Revolve a rounded fender profile. The seam faces the backing pad.
        // Moulded rings are part of the silhouette instead of separate intersecting tori.
        void Fender(int s,float z)
        {
            float x=s*2.687f;
            const int steps=32;
            (float y,float r)[] profile={
                (-.642f,.022f),(-.635f,.085f),(-.605f,.158f),(-.557f,.224f),
                (-.491f,.273f),(-.417f,.307f),(-.344f,.323f),(-.298f,.327f),
                (-.29f,.333f),(-.281f,.327f),(-.249f,.327f),(-.241f,.333f),
                (-.232f,.327f),(-.2f,.325f),(-.192f,.331f),(-.183f,.324f),
                (-.107f,.313f),(-.025f,.289f),(.05f,.249f),(.12f,.195f),
                (.177f,.139f),(.208f,.119f),(.221f,.116f),(.231f,.123f),(.244f,.114f),
                (.269f,.091f),(.301f,.068f)};
            float angle=(s>0 ? PI : 0)+(z<0 ? -.23f : .31f);
            V Dir(int j)=>P(Cos(angle+j*2*PI/steps),0,Sin(angle+j*2*PI/steps));
            V Point(int i,int j)=>P(x,profile[i].y,z)+Dir(j)*profile[i].r;
            UV Coord(int i,int j)=>new UV((float)j/steps,(profile[i].y+.65f)/.96f);
            for(int i=1;i<profile.Length;i++)
                for(int j=0;j<steps;j++)
                {
                    Panel(Finishes.Fender,Dir(j)+Dir(j+1),Point(i-1,j),Point(i,j),Point(i,j+1),Point(i-1,j+1));
                    var uv=current.FenderUV;
                    uv.Add(Coord(i-1,j));uv.Add(Coord(i,j));uv.Add(Coord(i,j+1));
                    uv.Add(Coord(i-1,j));uv.Add(Coord(i,j+1));uv.Add(Coord(i-1,j+1));
                }
            Pipe(Rubber,P(x,-.643f,z),P(x,-.63f,z),.023f,12);
            Pipe(Dark,P(x,.282f,z),P(x,.323f,z),.081f,16,.061f);
            V eye=P(x,.371f,z);
            Hoop(Dark,eye,X,Y,.055f,.024f,20);
            Hoop(Plate,eye,X,Y,.032f,.005f,16);
            V valve=P(x+s*.108f,.257f,z);
            Pipe(Dark,valve-s*.025f*X,valve,.018f,10);
            Pipe(Steel,valve,valve+s*.004f*X,.011f,6);
            const string rope="AE956D";
            foreach(int sign in Sides)
            {
                V line=eye+.016f*Y+.036f*sign*Z;
                V rail=P(2.31f*s,.984f,z+sign*.049f);
                Pipe(rope,line,rail,.013f,8);
                Hoop(rope,P(2.25f*s,.98f,z+sign*.049f),X,Y,.054f,.013f,12);
            }
            Pipe(rope,eye+.016f*Y-.047f*Z,eye+.016f*Y+.047f*Z,.013f,8);
            V axis=V.Normalize(P(-s*.377f,.597f,0));
            for(int j=0;j<3;j++)
                Hoop(rope,eye+.016f*Y+axis*(.107f+j*.019f),Z,P(axis.Y,-axis.X,0)*.51f,.047f,.01f,10);
        }
    }
}
