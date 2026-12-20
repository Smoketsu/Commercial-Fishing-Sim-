using V=System.Numerics.Vector3;
using static System.MathF;

namespace Minnow.Editor
{
    internal sealed partial class Loft
    {
        // Waterline origin. One non-playable vessel, no physics or deck stations.
        public static Loft HarborTug()=>new Loft(g=>g.Tug());
        void Tug()
        {
            Start("Pier 07");
            const string navy="122637", oxide="A23121", orange="E65216", pane="173947";
            // A continuous rounded shoulder carries the rubbing belt around both ends.
            const int stations=48;
            V Edge(int i,float scale,float y)
            {
                float a=i*2*PI/stations;
                float x=Sin(a),z=Cos(a);
                float w=Sign(x)*Pow(Abs(x),.63f),l=Sign(z)*Pow(Abs(z),.65f);
                return P(w*scale*(2.42f-.29f*Max(l,0)),y+.53f*Pow(Max(l,0),4),.4f+l*5.05f*scale);
            }
            void Band(string paint,float low,float high,float s,float t)
            {
                for(int j=0;j<stations;j++)
                {
                    var a=Edge(j,s,low);var b=Edge(j+1,s,low);
                    var n=V.Normalize(P((a.X+b.X)*2,0,a.Z+b.Z-.8f));
                    Panel(paint,n,a,b,Edge(j+1,t,high),Edge(j,t,high));
                }
            }
            Band(oxide,-1.75f,.08f,.62f,.93f);
            Band(navy,.08f,.9f,.93f,1);
            Band(Rubber,.9f,1.13f,1.022f,1.022f);
            Band(orange,1.13f,1.47f,1,1);
            Band(White,1.47f,1.54f,1,1);
            for(int i=0;i<stations;i++)
            {
                Tri(Floor,Y,Y*1.35f,Edge(i,1,1.54f),Edge(i+1,1,1.54f));
                Pipe(Rubber,Edge(i,1,1.56f),Edge(i+1,1,1.56f),.083f,8);
            }
            Bevel(orange,0,2.35f,.63f,3.34f,1.95f,4.49f,.14f);
            Bevel(navy,0,3.36f,.75f,3.91f,.22f,4.9f,.068f);
            Bevel(White,0,4.25f,1.24f,3.25f,1.75f,3.44f,.13f);
            Bevel(orange,0,5.18f,1.23f,3.68f,.19f,3.86f,.06f);
            Bevel(navy,0,5.3f,1.23f,3.69f,.068f,3.87f,.025f);
            foreach(int s in Sides)
            {
                for(int i=-1;i<=1;i++)
                {
                    float z=1.24f+i*1.02f;
                    Bevel(Rubber,s*1.634f,4.4f,z,.074f,1.02f,.96f,.036f);
                    Bevel(pane,s*1.68f,4.4f,z,.028f,.9f,.81f,.009f);
                    Bevel(Rubber,i,4.4f,1.24f+s*1.72f,.96f,1.02f,.067f,.031f);
                    Bevel(pane,i,4.4f,1.24f+s*1.77f,.84f,.91f,.033f,.01f);
                    Pipe(Rubber,P(s*1.65f,2.61f,z),P(s*1.72f,2.61f,z),.255f,18);
                    Pipe(pane,P(s*1.72f,2.61f,z),P(s*1.735f,2.61f,z),.191f,18);
                }
                InkFace(null,P(1.69f*s,2,1.16f),Z*s*1.53f,Y*.209f,584,358,176,64);
                // Paired exhaust trunks, stack bands and raked outlets.
                V foot=P(1.17f*s,1.5f,-1.94f);
                Pipe(navy,foot,foot+Y*3.9f,.36f,18);
                Pipe(orange,foot+Y*3.09f,foot+Y*3.66f,.373f,18);
                Pipe(White,foot+Y*3.27f,foot+Y*3.37f,.384f,18);
                Pipe(Steel,foot+Y*3.87f,foot+Y*4.26f-Z*.23f,.24f,16);
                for(int i=0;i<5;i++)
                {
                    float z=-3.3f+i*1.53f;
                    V at=P(s*(i==0 ? 2.21f:i==4 ? 2.15f:2.46f),.84f,z);
                    Hoop(Rubber,at,Z,Y,.43f,.154f,20);
                    foreach(int d in Sides) Pipe(Steel,at+Y*.4f+Z*d*.18f,at-X*s*.36f+Y*.77f+Z*d*.27f,.032f);
                }
                for(int j=0;j<7;j++)
                    Pipe(White,P(s*2.01f,1.51f,-3+j),P(s*2.01f,2.26f,-3+j),.03f);
                foreach(float y in new[]{1.94f,2.26f}) Pipe(White,P(s*2.01f,y,-3),P(s*2.01f,y,3),.026f);
                Pipe(navy,P(s*.87f,1.55f,-3.11f),P(s*.87f,2.53f,-3.11f),.16f);
                Pipe(Stripe,P(s*.45f,1.98f,-3.11f),P(s*.51f,1.98f,-3.11f),.56f,20);
                Pipe(s<0 ? Red:Teal,P(s*1.68f,5.34f,2.55f),P(s*1.68f,5.55f,2.55f),.099f);
                for(int j=0;j<4;j++)
                {
                    float x=s*(.21f+.42f*j);
                    Pipe(Rubber,P(x,.54f,5.45f-.22f*x*x),P(x,2.34f,5.43f-.19f*x*x),.215f,12);
                }
            }
            Pipe("B88E58",P(-.44f,2,-3.11f),P(.44f,2,-3.11f),.42f,20);
            Pipe(navy,P(0,1.48f,-4.22f),P(0,2.19f,-4.22f),.145f,14);
            Pipe(Gold,P(-.47f,2.13f,-4.22f),P(.47f,2.13f,-4.22f),.084f);
            Pipe(White,P(0,5.23f,.71f),P(0,7.55f,.71f),.101f,12,.054f);
            Pipe(White,P(-1.08f,6.52f,.71f),P(1.08f,6.52f,.71f),.046f);
            Pipe(White,P(0,5.28f,2.19f),P(0,5.81f,2.19f),.23f);
            Bevel(Light,0,5.89f,2.19f,1.68f,.15f,.27f,.05f);
            Pipe(Gold,P(0,7.48f,.71f),P(0,7.74f,.71f),.114f,14);
        }
    }
}
