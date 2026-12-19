using V=System.Numerics.Vector3;
using static System.MathF;
namespace Minnow.Editor
{
    internal sealed partial class Loft
    {
        // Each window has a raked surround, rounded compression seal and thin glazing.
        void Window(V centre,V u,V v,V outward)
        {
            V right=V.Normalize(u), up=V.Normalize(v);
            V inner=centre-outward*.07f;
            float w=u.Length(),h=v.Length();
            V Corner(int i,float inset)
            {
                int corner=i/4%4;
                float angle=(corner+i%4/3f)*PI*.5f;
                return right*((corner==0||corner==3 ? 1 : -1)*(w-.158f)+(.158f-inset)*Cos(angle))
                    +up*((corner<2 ? 1 : -1)*(h-.158f)+(.158f-inset)*Sin(angle));
            }
            V Edge(int i)=>u*((i%16<4 || i%16>=12) ? 1 : -1)+v*(i%16<8 ? 1 : -1);
            for(int i=0;i<16;i++)
            {
                V a=Corner(i,.05f),b=Corner(i+1,.05f),c=Corner(i,.105f),d=Corner(i+1,.105f);
                Panel(Finishes.House,outward,centre+Edge(i),centre+Edge(i+1),centre+b,centre+a);
                Panel(Light,-outward,inner+Edge(i),inner+Edge(i+1),inner+b,inner+a);
                Panel(Rubber,outward,centre+a,centre+b,centre+d,centre+c);
                Panel(Rubber,-outward,inner+a,inner+b,inner+d,inner+c);
                Panel(Dark,-c,inner+c,inner+d,centre+d,centre+c);
                V mid=(centre+inner)*.5f;
                // Keep the two skin surfaces inside the compression seal. Coincident
                // glass gave ray tracers ambiguous hits across the triangle fan.
                foreach(int side in Sides)
                {
                    V surface=mid+side*.002f*outward;
                    Tri(Glass,side*outward,surface,surface+c,surface+d);
                }
            }
        }
        void House()
        {
            Start("Pilothouse");
            foreach(int s in Sides)
            {
                Box(Finishes.House,1.36f*s,.535f,2.64f,.12f,1.07f,3.48f);
                Box(Finishes.House,1.36f*s,2.31f,2.78f,.12f,.18f,3.76f);
                Box(Finishes.House,.96f*s,.535f,.9f,.9f,1.07f,.12f);
                Box(Finishes.House,.96f*s,2.31f,.9f,.9f,.18f,.12f);
                Window(P(.96f*s,1.645f,.835f),X*.45f,Y*.575f,-Z);
                // Parallel angled mullions and a forward leaning windshield.
                for(int i=0;i<3;i++)
                    Window(P(1.42f*s,1.645f,1.596667f+1.173333f*i),Z*.586667f,Y*.575f+Z*.16f,s*X);
                Box(Finishes.House,1.36f*s,1.65f,.929f,.119f,1.19f,.155f);
                Panel(Finishes.House,s*X,P(s*1.42f,1.07f,.86f),P(s*1.42f,2.22f,1.19f),
                    P(s*1.42f,2.22f,.84f),P(s*1.42f,1.07f,.84f));
                Box(Dark,.518f*s,1.19f,.9f,.065f,2.38f,.18f);
                Pipe(Light,P(.62f*s,.64f,.74f),P(.62f*s,1.42f,.74f),.026f);
                foreach(float y in new[]{.64f,1.42f})
                    Pipe(Plate,P(.62f*s,y,.74f),P(.62f*s,y,.88f),.026f);
                Pipe(Light,P(1.45f*s,.995f,.9f),P(1.45f*s,.995f,4.36f),.036f);
                Box(Blue,1.421f*s,.924f,2.64f,.012f,.066f,3.42f);
                Box(Plate,1.425f*s,.687f,1.53f,.017f,.42f,.84f);
                for(int j=0;j<7;j++) Box(Dark,1.44f*s,.56f+.045f*j,1.53f,.03f,.021f,.7f);
                // Roof catwalk rail and side lights.
                for(int j=0;j<=4;j++)
                    Pipe(Alloy,P(1.39f*s,2.52f,1.01f+j*.84f),P(1.39f*s,2.93f,1.01f+j*.84f),.023f);
                Pipe(Alloy,P(1.39f*s,2.93f,1.01f),P(1.39f*s,2.93f,4.37f),.027f);
                Box(Dark,1.45f*s,2.68f,3.51f,.23f,.22f,.46f);
                Pipe(s<0 ? Red : Teal,P(1.557f*s,2.59f,3.57f),P(1.557f*s,2.764f,3.57f),.083f);
            }
            Pipe(Alloy,P(-1.39f,2.93f,4.37f),P(1.39f,2.93f,4.37f),.027f);
            Box(Finishes.House,0,.535f,4.32f,2.84f,1.07f,.114f);
            Box(Finishes.House,0,2.31f,4.64f,2.84f,.18f,.12f);
            Box(Finishes.House,0,2.31f,.9f,1.04f,.18f,.12f);
            for(int i=-1;i<=1;i++)
                Window(P(i*.94667f,1.645f,4.54f),X*.47334f,Y*.575f+Z*.16f,Z);
            Bevel(Light,0,2.465f,2.7f,3.16f,.13f,4.18f,0.034f);
            Box(Dark,0,2.532f,2.7f,3.22f,.047f,4.22f);
            Bevel(Finishes.House,0,2.582f,2.7f,3.16f,.055f,4.18f,0.018f);
            for(int j=-4;j<=4;j++) Box(Light,.302f*j,2.614f,2.75f,.042f,.02f,3.81f);
            Box(Blue,0,2.309f,.816f,1.51f,.175f,.029f);
            Mark("TIN MINNOW",White,P(0,2.309f,.796f),X,Y,.023f);
            Box(Steel,0,2.366f,2.68f,.94f,.065f,.244f);
            Box(White,0,2.329f,2.68f,.882f,.014f,.194f);
            Box(Dark,-.81f,1.12f,1,.178f,.25f,.084f);
            Box(Gold,-.81f,1.14f,1.053f,.103f,.104f,.04f);
            Wipers();
        }

        void Wipers()
        {
            V up=WetGlass.Up,n=WetGlass.Normal;
            V Pivot(int i)=>WetGlass.Centre(i/2)+up*WetGlass.Mount+X*(i%2*.031f-.028f)+n*.074f;
            for(int i=0;i<6;i++)
            {
                V p=Pivot(i);
                Pipe(Steel,p-n*.1f,p,.022f);
                Pipe(Alloy,p,p+n*.015f,.011f);
            }
            Start(WetGlass.Rail);
            for(int i=0;i<3;i++)
            {
                V c=WetGlass.Centre(i)+n*.014f-X*WetGlass.Travel+up*WetGlass.BladeY(-WetGlass.Travel);
                Beam(Rubber,c,X*.009f,up*WetGlass.HalfBlade,n*.009f);
                Beam(Dark,c+.016f*n,X*.007f,up*.369f,n*.008f);
                foreach(int sign in Sides)
                    Pipe(Steel,c+n*.054f,c+n*.023f+up*(.267f*sign),.006f,8);
                Beam(Dark,c+.060f*n,X*.032f,up*.014f,n*.012f);
            }
            for(int i=0;i<6;i++)
            {
                V p=Pivot(i);
                Start(WetGlass.Link(i),p);
                V pin=p+up*(WetGlass.BladeY(-WetGlass.Travel)-WetGlass.Mount)-X*WetGlass.Travel;
                Pipe(Rubber,p,pin,i%2==0?.010f:.006f,8);

                Pipe(Alloy,pin-n*.013f,pin+n*.016f,.011f,8);
            }
        }

        void Bridge()
        {
            Start("Bridge fittings");
            Dashboard();
            Box(Dark,0,.507f,3.832f,2.5f,1.014f,.994f);
            Bevel(Steel,0,1.028f,3.82f,2.54f,.064f,1,0.016f);
            for(int i=-1;i<=1;i++)
            {
                Bevel(Plate,i*.8f,.56f,3.327f,.765f,.79f,.025f,0.009f);
                Box(Rubber,i*.8f,.813f,3.304f,.231f,.048f,.04f);
            }
            // Paper chart, depth contours and a plotting rule.
            Box(Finishes.Paper,-.829f,1.065f,3.742f,.694f,.01f,.642f);
            Pipe(Stripe,P(-1.04f,1.08f,3.45f),P(-.6f,1.08f,3.88f),.01f);
            Bevel(Rubber,0,1.163f,3.561f,.84f,.254f,.379f,0.026f);
            for(int j=-1;j<=1;j++)
            {
                float x=j*.255f;
                Pipe(Alloy,P(x,1.17f,3.381f),P(x,1.17f,3.36f),.107f,48);
                Pipe(Dark,P(x,1.17f,3.36f),P(x,1.17f,3.352f),.096f,48);
                for(int i=-4;i<=4;i++)
                {
                    V a=P(Sin(i*.55f),Cos(i*.55f),0);
                    V c=P(x,1.17f,3.35f);
                    Pipe(i==4 ? Red : White,c+a*.072f,c+a*.088f,.004f,5);
                }

            }
            Bevel(Steel,.68f,1.118f,3.55f,.228f,.144f,.404f,0.016f);
            Box(Rubber,.68f,1.194f,3.55f,.056f,.017f,.362f);
            Bevel(Blue,.99f,1.14f,3.84f,.34f,.164f,.39f,0.017f);
            for(int i=0;i<4;i++) Box(i==0 ? Red : Gold,.882f+.07f*i,1.224f,3.74f,.041f,.023f,.086f);
            Pipe(Steel,P(0,.95f,3.4f),P(0,1.055f,3.18f),.07f);
            for(int j=-1;j<=1;j++)
            {
                V dial=P(j*.255f,1.17f,3.348f);
                Start(j<0 ? "Speed" : j==0 ? "Rudder" : "Engine",dial);
                Pipe(Gold,dial,dial+Y*.072f,.006f,6);
            }
            V t=P(.68f,1.17f,3.55f);
            Start("Throttle",t);
            Pipe(Alloy,t,t+.22f*Y,.021f);
            Pipe(Stripe,t+.22f*Y-.086f*X,t+.22f*Y+.086f*X,.044f,30);
            V wheel=P(0,1.055f,3.18f);
            Start("Wheel",wheel);
            Hoop(Rubber,wheel,X,Y,.283f,.026f,72);
            Pipe(Plate,wheel-.04f*Z,wheel+.05f*Z,.066f,40);
            Pipe(Dark,wheel-.041f*Z,wheel-.047f*Z,.051f,40);
            Hoop(Light,wheel-.048f*Z,X,Y,.041f,.002f,36);
            Mark("TM",White,wheel-.049f*Z,X,Y,.0047f);
            for(int j=0;j<6;j++)
            {
                V pin=wheel+.058f*P(Sin(j*PI/3),Cos(j*PI/3),0);
                Pipe(Light,pin-.038f*Z,pin-.046f*Z,.0045f,6);
            }
            for(int j=0;j<6;j++) Pipe(Alloy,wheel,wheel+.28f*P(Sin(j*PI/3),Cos(j*PI/3),0),.013f,8);
            Pipe(Steel,wheel+Y*.283f-Z*.048f,wheel+Y*.283f+Z*.025f,.019f,16);
            Pipe(Gold,wheel+Y*.283f-Z*.078f,wheel+Y*.283f-Z*.046f,.026f,20,.034f);
            Pipe(Gold,wheel+Y*.283f-Z*.096f,wheel+Y*.283f-Z*.078f,.016f,20,.026f);
        }
    }
}
