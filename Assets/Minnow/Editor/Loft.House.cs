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
        // Dome bolts round a window's frame. centre, u, v, outward: as given to Window.
        void Bolts(V centre,V u,V v,V outward)
        {
            float w=u.Length(),h=v.Length();
            void Head(float a,float b)
            {
                V p=centre+u*(a*(1-.026f/w))+v*(b*(1-.026f/h));
                Pipe(Steel,p,p+outward*.004f,.0085f,8,.006f);
            }
            foreach(int s in Sides) for(int i=-1;i<=1;i++)
            {
                Head(i*.62f,s);
                Head(s,i*.62f);
            }
        }
        void House()
        {
            Start("Pilothouse");
            foreach(int s in Sides)
            {
                Box(Finishes.House,1.36f*s,.535f,2.64f,.12f,1.07f,3.48f);
                Box(Finishes.House,1.36f*s,2.31f,2.78f,.12f,.18f,3.76f);
                Box(Finishes.House,Deck.AftSide*s,.535f,.9f,Deck.AftPanel,1.07f,.12f);
                Box(Finishes.House,Deck.AftSide*s,2.31f,.9f,Deck.AftPanel,.18f,.12f);
                Window(P(Deck.AftSide*s,1.645f,.835f),X*(Deck.AftPanel/2),Y*.575f,-Z);
                Bolts(P(Deck.AftSide*s,1.645f,.835f),X*(Deck.AftPanel/2),Y*.575f,-Z);
                // Parallel angled mullions and a forward leaning windshield.
                for(int i=0;i<3;i++)
                {
                    Window(P(1.42f*s,1.645f,1.596667f+1.173333f*i),Z*.586667f,Y*.575f+Z*.16f,s*X);
                    Bolts(P(1.42f*s,1.645f,1.596667f+1.173333f*i),Z*.586667f,Y*.575f+Z*.16f,s*X);
                }
                // This corner post stays 3 mm inside the 1.42 m skin, clear of the window seal in front of it.
                Box(Finishes.House,1.36f*s,1.65f,.929f,.114f,1.19f,.155f);
                Panel(Finishes.House,s*X,P(s*1.42f,1.07f,.86f),P(s*1.42f,2.22f,1.19f),
                    P(s*1.42f,2.22f,.84f),P(s*1.42f,1.07f,.84f));
                // The door frame stands 2 mm proud of the wall end at DoorHalf, so the two do not flicker.
                Bevel(Dark,(Deck.DoorHalf+.0315f)*s,1.19f,.9f,.067f,2.38f,.18f,.010f);
                // Rubber seal down the edge of the frame, ending under the name board, and hinge bosses.
                Bevel(Rubber,(Deck.DoorHalf+.006f)*s,1.125f,.803f,.014f,2.17f,.014f,.004f);
                foreach(float y in new[]{.34f,1.19f,2.04f})
                {
                    Pipe(Steel,P((Deck.DoorHalf+.035f)*s,y-.05f,.800f),P((Deck.DoorHalf+.035f)*s,y+.05f,.800f),.014f,12);
                    foreach(int j in Sides) Pipe(Plate,P((Deck.DoorHalf+.035f)*s,y+j*.056f,.800f),P((Deck.DoorHalf+.035f)*s,y+j*.050f,.800f),.017f,12);
                }
                Pipe(Light,P((Deck.DoorHalf+.082f)*s,.64f,.74f),P((Deck.DoorHalf+.082f)*s,1.42f,.74f),.026f);
                foreach(float y in new[]{.64f,1.42f})
                    Pipe(Plate,P((Deck.DoorHalf+.082f)*s,y,.74f),P((Deck.DoorHalf+.082f)*s,y,.88f),.026f);
                Pipe(Light,P(1.45f*s,.995f,.9f),P(1.45f*s,.995f,4.36f),.036f);
                Box(Blue,1.421f*s,.924f,2.64f,.012f,.066f,3.42f);
                // Engine-room vent: a framed plate with slanted louvres.
                Bevel(Plate,1.426f*s,.687f,1.53f,.02f,.42f,.84f,.006f);
                Box(Rubber,1.434f*s,.687f,1.53f,.012f,.33f,.70f);
                foreach(int e in Sides) Bevel(Plate,1.444f*s,.687f,1.53f+e*.362f,.03f,.36f,.026f,.005f);
                for(int j=0;j<8;j++)
                    Beam(Plate,P(1.448f*s,.548f+.040f*j,1.53f),X*(.014f*s)-Y*.013f,X*(.0016f*s)+Y*.0018f,Z*.35f);
                foreach(int e in Sides) foreach(int k in Sides)
                    Pipe(Steel,P(1.435f*s,.687f+k*.19f,1.53f+e*.40f),P(1.443f*s,.687f+k*.19f,1.53f+e*.40f),.010f,6);
                // Drip rail over the side windows, and the angle that covers the aft corner.
                Pipe(Light,P(1.428f*s,2.262f,.86f),P(1.428f*s,2.262f,4.70f),.014f,10);
                Bevel(Light,1.412f*s,.55f,.848f,.034f,1.04f,.034f,.008f);
                // Roof catwalk rail and side lights.
                for(int j=0;j<=4;j++)
                {
                    V post=P(1.39f*s,2.60f,1.01f+j*.84f);
                    Pipe(Alloy,post-.08f*Y,post+.33f*Y,.021f);
                    Pipe(Plate,post,post+.018f*Y,.042f,16,.034f);
                    Pipe(Light,post+.29f*Y,post+.312f*Y,.021f,12,.030f);
                }
                Pipe(Alloy,P(1.39f*s,2.93f,1.01f),P(1.39f*s,2.93f,4.37f),.027f);
                // Sidelight: a screened box, its lens between two caps.
                Bevel(Dark,1.415f*s,2.69f,3.51f,.05f,.22f,.46f,.008f);
                Bevel(Dark,1.52f*s,2.69f,3.292f,.19f,.22f,.022f,.006f);
                Bevel(Dark,1.505f*s,2.588f,3.51f,.21f,.018f,.44f,.005f);
                Pipe(s<0 ? Red : Teal,P(1.515f*s,2.60f,3.52f),P(1.515f*s,2.745f,3.52f),.066f,24);
                Pipe(Dark,P(1.515f*s,2.745f,3.52f),P(1.515f*s,2.772f,3.52f),.078f,24,.060f);
                Pipe(Dark,P(1.515f*s,2.597f,3.52f),P(1.515f*s,2.618f,3.52f),.078f,24);
            }
            Pipe(Alloy,P(-1.39f,2.93f,4.37f),P(1.39f,2.93f,4.37f),.027f);
            Box(Finishes.House,0,.535f,4.32f,2.70f,1.07f,.114f);       // Between the side walls, so that no two faces share a plane.
            Box(Finishes.House,0,2.31f,4.64f,2.84f,.18f,.12f);
            Box(Finishes.House,0,2.31f,.9f,1.04f,.18f,.12f);
            for(int i=-1;i<=1;i++)
                Window(P(i*.94667f,1.645f,4.54f),X*.47334f,Y*.575f+Z*.16f,Z);
            Bevel(Light,0,2.465f,2.7f,3.16f,.13f,4.18f,0.034f);
            Box(Dark,0,2.532f,2.7f,3.22f,.047f,4.22f);
            Bevel(Finishes.House,0,2.582f,2.7f,3.16f,.055f,4.18f,0.018f);
            for(int j=-4;j<=4;j++) Box(Light,.302f*j,2.614f,2.75f,.042f,.02f,3.81f);
            Box(Blue,0,2.309f,.816f,1.51f,.175f,.029f);
            InkFace(Blue,P(0,2.309f,.8015f),X*.755f,Y*.0875f,8,124,1008,110);
            Box(Steel,0,2.366f,2.68f,.94f,.065f,.244f);
            Box(White,0,2.329f,2.68f,.882f,.014f,.194f);
            Bevel(Dark,-.81f,1.12f,1,.178f,.25f,.084f,.004f);
            Box(Gold,-.81f,1.14f,1.053f,.103f,.104f,.04f);
            InkFace(Dark,P(-.81f,1.12f,1.042f),-X*.089f,Y*.125f,312,358,112,144);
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
                // A raised frame pressed into each door, and a finger latch. The middle door has slots that let warm air out.
                foreach(int e in Sides)
                {
                    Bevel(Steel,i*.8f+e*.318f,.50f,3.311f,.012f,.44f,.012f,.004f);
                    Bevel(Steel,i*.8f,.50f+e*.226f,3.311f,.648f,.012f,.012f,.004f);
                }
                Pipe(Light,P(i*.8f,.752f,3.316f),P(i*.8f,.752f,3.304f),.016f,16);
                Box(Dark,i*.8f,.752f,3.3035f,.004f,.02f,.002f);
                if(i==0) for(int j=0;j<6;j++) Bevel(Rubber,0,.36f+j*.034f,3.311f,.36f,.013f,.008f,.003f);
            }
            // Paper chart, depth contours and a plotting rule.
            Box(Finishes.Paper,-.829f,1.065f,3.742f,.694f,.01f,.642f);
            Pipe(Stripe,P(-1.04f,1.08f,3.45f),P(-.6f,1.08f,3.88f),.01f);
            Bevel(Steel,.68f,1.118f,3.55f,.228f,.144f,.404f,0.016f);
            Box(Rubber,.68f,1.194f,3.55f,.056f,.017f,.362f);
            // Guide rails beside the throttle's slot, and the ends of its spindle.
            foreach(int e in Sides)
            {
                Bevel(Plate,.68f+e*.031f,1.196f,3.55f,.007f,.016f,.366f,.002f);
                Pipe(Light,P(.68f+e*.112f,1.155f,3.55f),P(.68f+e*.119f,1.155f,3.55f),.021f,18);
                Pipe(Dark,P(.68f+e*.119f,1.155f,3.55f),P(.68f+e*.123f,1.155f,3.55f),.010f,6);
            }
            Bevel(Blue,.99f,1.14f,3.84f,.34f,.164f,.39f,0.017f);
            for(int i=0;i<4;i++) Box(i==0 ? Red : Gold,.882f+.07f*i,1.224f,3.74f,.041f,.023f,.086f);
            InkFace(Blue,P(.99f,1.222f,3.84f),X*.153f,Z*.178f,440,358,128,144);
            // Steering shaft: a rubber boot in three steps where it leaves the console.
            V shaft=P(0,.887f,3.4f),lean=(P(0,.947f,3.18f)-shaft)/.228f; // lean: unit direction toward the wheel.
            Pipe(Steel,shaft,shaft+.228f*lean,.048f);
            for(int i=0;i<3;i++) Pipe(Rubber,shaft+(.088f+i*.020f)*lean,shaft+(.108f+i*.020f)*lean,.092f-i*.011f,24,.084f-i*.011f);
            Pipe(Plate,shaft+.148f*lean,shaft+.160f*lean,.060f,24);
            Start("Helm glass",P(0,1.25f,3.342f));
            Rect("Helm",current.Pivot,.4032f*X,.1728f*Y,-Z);
            V t=P(.68f,1.17f,3.55f);
            Start("Throttle",t);
            Pipe(Alloy,t,t+.186f*Y,.024f,16,.016f);
            Pipe(Plate,t+.166f*Y,t+.186f*Y,.021f,16,.025f);
            // Ribbed grip with a tapered cap at each end, and the button that frees the lever from neutral.
            Pipe(Stripe,t+.22f*Y-.070f*X,t+.22f*Y+.070f*X,.040f,28);
            foreach(int e in Sides) Pipe(Dark,t+.22f*Y+.070f*e*X,t+.22f*Y+.086f*e*X,.043f,28,.034f);
            for(int j=-3;j<=3;j++) Pipe(Stripe,t+.22f*Y+(j*.017f-.004f)*X,t+.22f*Y+(j*.017f+.004f)*X,.0435f,28);
            Pipe(Gold,t+.22f*Y-.086f*X,t+.22f*Y-.092f*X,.015f,16);
            V wheel=P(0,.947f,3.18f);
            Start("Wheel",wheel);
            // The grip with its stitched seams. Nothing is outside .210 m, because the gauges must show over the wheel.
            Hoop(Rubber,wheel,X,Y,.189f,.0198f,72);
            for(int j=0;j<20;j++)
            {
                V arm=P(Sin((j+.5f)*PI/10),Cos((j+.5f)*PI/10),0),run=P(arm.Y,-arm.X,0); // arm: out from the hub. run: along the rim.
                Pipe(Dark,wheel+.189f*arm-.0018f*run,wheel+.189f*arm+.0018f*run,.0208f,14);
            }
            // White whipping on the spoke that stands upright when the rudder is amidships.
            for(int j=-3;j<=3;j++)
            {
                V arm=P(Sin(j*.034f),Cos(j*.034f),0),run=P(arm.Y,-arm.X,0);
                Pipe(Light,wheel+.189f*arm-.0027f*run,wheel+.189f*arm+.0027f*run,.0208f,14);
            }
            Pipe(Plate,wheel-.04f*Z,wheel+.05f*Z,.066f,40);
            Pipe(Dark,wheel-.041f*Z,wheel-.047f*Z,.051f,40);
            Hoop(Light,wheel-.048f*Z,X,Y,.041f,.002f,36);
            InkFace(Dark,wheel-.047f*Z,X*.051f,Y*.051f,680,250,136,92,40);
            for(int j=0;j<6;j++)
            {
                V pin=wheel+.058f*P(Sin(j*PI/3),Cos(j*PI/3),0);
                Pipe(Light,pin-.038f*Z,pin-.046f*Z,.0045f,6);
            }
            for(int j=0;j<6;j++)
            {
                V arm=P(Sin(j*PI/3),Cos(j*PI/3),0);
                Pipe(Alloy,wheel+.05f*arm,wheel+.175f*arm,.0155f,14,.0105f);
                Pipe(Plate,wheel+.160f*arm,wheel+.174f*arm,.0135f,14);
                Pipe(Plate,wheel+.062f*arm,wheel+.072f*arm,.019f,14);
            }
            V knob=wheel+P(.13364f,-.13364f,0);
            Pipe(Steel,knob-Z*.048f,knob+Z*.025f,.019f,16);
            Pipe(Gold,knob-Z*.078f,knob-Z*.046f,.026f,20,.034f);
            Pipe(Gold,knob-Z*.096f,knob-Z*.078f,.016f,20,.026f);
        }
    }
}
