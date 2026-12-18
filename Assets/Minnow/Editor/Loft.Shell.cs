using V=System.Numerics.Vector3;
using static System.MathF;

namespace Minnow.Editor
{
    internal sealed partial class Loft
    {
        // Longitudinal stations from the square transom to the raked stem.
        // Each section carries keel, chine, boot stripe, sheer and a returned inner wall.
        void Shell()
        {
            Start("Welded hull");
            float[] stations={-5.5f,-4,-2,0,1.5f,3,4.4f,5.35f,5.62f,5.87f,6.12f,6.35f,6.57f,6.78f,6.97f,7.14f,7.29f,7.39f};
            float[] beams={2.3f,2.3f,2.3f,2.3f,2.3f,2.3f,2.3f,2.3f,2.234f,2.12f,1.966f,1.79f,1.58f,1.34f,1.07f,.77f,.41f,.056f};
            foreach(int s in Sides)
            {
                V[] prev=null;
                for(int j=0;j<stations.Length;j++)
                {
                    float z=stations[j],w=beams[j];
                    float rise=Clamp01((z-1)/6.32f), rake=Clamp01((z-3)/4.32f);
                    float top=.56f+.39f*rise, belt=-.37f+.37f*rise*rise;
                    V At(float y,float scale=1)=>P(s*w*scale,y,z-rake*rake*(top-y)*.72f);
                    V[] rib={At(-1.66f,0),At(-1.32f,.77f),At(-.91f,.96f),At(-.68f,.985f),
                        At(belt,.998f),At(belt+.118f),At(top),At(top,.954f),At(0,.954f)};
                    string[] finish={Dark,Dark,Steel,Plate,Stripe,Alloy,Light,Plate};
                    if(prev!=null)
                    {
                        for(int k=0;k<finish.Length;k++)
                        {
                            V n=k==0 ? -Y : k==6 ? Y : (k==7 ? -s : s)*X;
                            Panel(k>=2 && k!=6 ? Finishes.Shell : finish[k],n,prev[k],prev[k+1],rib[k+1],rib[k]);
                        }
                        Pipe(Light,prev[6],rib[6],.054f);
                        Pipe(Plate,prev[2],rib[2],.037f,8);
                        if(j<8)
                        {
                            Pipe(Plate,prev[5]+Y*.103f,rib[5]+Y*.103f,.045f,12);
                            Pipe(Light,prev[3]+Y*.13f,rib[3]+Y*.13f,.033f,10);
                            Pipe(Light,prev[8]+Y*.08f,rib[8]+Y*.08f,.028f,8);
                        }
                        // Raised, sealed forepeak beyond the working deck.
                        if(j>=8)
                        {
                            V Mid(V p)=>P(0,p.Y,p.Z);
                            Panel(Plate,Y,prev[7],rib[7],Mid(rib[7]),Mid(prev[7]));
                        }
                    }
                    if(j==stations.Length-1)
                    {
                        V centre=P(0,-.45f,z-.97f);
                        for(int k=0;k<6;k++)
                            Tri(k<2 ? Dark : Plate,Z,centre,rib[k],rib[k+1]);
                        Tri(Plate,Z,centre,rib[6],P(0,top,z));
                    }
                    if(j==0)
                    {
                        V mid=P(0,-.65f,z);
                        for(int k=0;k<3;k++) Tri(Dark,-Z,mid,rib[k],rib[k+1]);
                        Tri(Plate,-Z,mid,rib[3],P(0,-.68f,z));
                    }
                    prev=rib;
                }

                // Reinforced rail with a gap for the swimmer and three sockets per side.
                Box(Finishes.Shell,1.45f*s,.28f,-5.45f,1.7f,.56f,.105f);
                Pipe(Light,P(.61f*s,.56f,-5.5f),P(2.3f*s,.56f,-5.5f),.054f);
                Pipe(Alloy,P(.61f*s,.98f,-5.45f),P(2.25f*s,.98f,-5.45f),.036f);
                foreach(float x in new[]{.61f,1.26f,2.25f})
                    Pipe(Alloy,P(x*s,.48f,-5.45f),P(x*s,.98f,-5.45f),.031f);
                for(int i=0;i<=12;i++)
                {
                    float z=-5.45f+10.9f*i/12;
                    Box(Alloy,s*2.2f,.28f,z,.073f,.56f,.07f);
                    Pipe(Light,P(s*2.25f,.54f,z),P(s*2.25f,.98f,z),.029f,8);
                    if(i>0 && i<12)
                    {
                        Pipe(Plate,P(s*2.302f,.018f,z),P(s*2.302f,.542f,z),.007f,6);
                        foreach(float y in new[]{.047f,.513f})
                            Pipe(Steel,P(s*2.302f,y,z),P(s*2.319f,y,z),.014f,6);
                    }
                    if(i%2==1 && z<2)
                    {
                        Box(Rubber,s*2.307f,.32f,z,.022f,.1f,.34f);
                        Pipe(Light,P(s*2.321f,.38f,z-.175f),P(s*2.321f,.38f,z+.175f),.017f,6);
                    }
                }
                // Toe plates, tensioned stays and a chock at each end.
                foreach(float z in new[]{-4.15f,.71f})
                {
                    Pipe(Steel,P(s*2.25f,.54f,z),P(s*2.25f,.64f,z),.075f,16);
                    Pipe(Plate,P(s*2.25f,.54f,z),P(s*2.25f,.94f,z),.043f,16);
                    Hoop(Dark,P(2.275f*s,.987f,z),X,Y,.057f,.013f,18);
                }
                Pipe(Light,P(s*2.25f,.98f,-5.45f),P(s*2.25f,.98f,5.45f),.037f);
                Pipe(Alloy,P(s*2.25f,.98f,5.45f),P(0,.98f,5.45f),.035f);
                Pipe(Light,P(s*1.12f,.65f,5.45f),P(s*1.12f,.98f,5.45f),.03f);
                Box(Plate,s*1.15f,.42f,5.45f,2.3f,.84f,.09f);
                Mark("TIN MINNOW",Dark,P(s*2.313f,.183f,3.52f),s*Z,Y,.043f);
                // Stand-off bracket for the life ring above the starboard rail.
                if(s>0)
                    foreach(float x in new[]{1.45f,1.83f})
                    {
                        Pipe(Steel,P(x,.53f,-5.435f),P(x,1.34f,-5.435f),.022f);
                        Pipe(Steel,P(x,.723f,-5.435f),P(x,.723f,-5.22f),.022f);
                    }
                for(int i=0;i<2;i++) Fender(s,i==0 ? -4.15f : .71f);
                // Boarding ladder, with handrails returning over the sill.
                float lx=s*.41f;
                Pipe(Stripe,P(lx,-1.8f,-5.72f),P(lx,.81f,-5.72f),.043f);
                Pipe(Stripe,P(lx,.81f,-5.72f),P(lx,.81f,-5.22f),.043f);
                Pipe(Stripe,P(lx,.81f,-5.22f),P(lx,0,-5.22f),.043f);
                for(int i=0;i<2;i++)
                    Pipe(Steel,P(lx,-.24f-i*.78f,-5.72f),P(lx,-.24f-i*.78f,-5.36f),.038f);
            }
            for(int i=0;i<6;i++)
                Box(i==0 ? Gold : Alloy,0,-.045f-i*.306f,-5.72f,.82f,.062f,.145f);
            // Gap is flush. The ladder has no hidden wall above deck level.
            Box(Finishes.Shell,0,-.36f,-5.46f,4.6f,.72f,.08f);

            // Bow roller, chain guide and windlass.
            Box(Steel,0,1.01f,6.76f,.34f,.135f,1.54f);
            Pipe(Alloy,P(-.42f,1.16f,6.22f),P(.42f,1.16f,6.22f),.17f,16);
            foreach(int s in Sides)
            {
                Pipe(Dark,P(.14f*s,1.16f,6.22f),P(.29f*s,1.16f,6.22f),.204f,16);
                Box(Alloy,s*.14f,1.1f,7.27f,.04f,.18f,.53f);
                Pipe(Steel,P(.07f*s,1.07f,7.41f),P(.41f*s,.67f,7.37f),.06f,8,.105f);
            }
            Windlass();
        }
        static float Clamp01(float x)=>Max(0,Min(1,x));
        void Fender(int s,float z)
        {
            float x=2.62f*s;
            V tip=P(x,.375f,z);
            for(int side=-1;side<=1;side+=2)
                Pipe("AE956D",P(2.25f*s,1,z+side*.055f),tip,.012f);
            Hoop(Dark,tip,X,Y,.053f,.023f,24);
            // Continuous inflatable body with swaged eye and raised abrasion ribs.
            float[] r={.037f,.12f,.176f,.235f,.273f,.298f,.318f,.327f,.328f,.323f,.312f,.291f,.26f,.218f,.167f,.111f,.085f,.069f};
            V Point(int i,int j)=>P(x+r[i]*Cos(j*PI/20),-.677f+.058f*i,z+r[i]*Sin(j*PI/20));
            for(int i=1;i<r.Length;i++)
                for(int j=0;j<40;j++)
                    Panel(i>=15 ? Dark : Red,P(Cos(j*PI/20),0,Sin(j*PI/20)),
                        Point(i-1,j),Point(i,j),Point(i,j+1),Point(i-1,j+1));
            foreach(int k in new[]{6,8,10}) Hoop(Red,P(x,-.677f+.058f*k,z),X,Z,r[k],.006f,40);
            Pipe(Dark,P(x,.28f,z),P(x,.336f,z),.074f,20);
        }
    }
}
