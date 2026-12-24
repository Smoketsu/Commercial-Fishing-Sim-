using static System.MathF;
using V=System.Numerics.Vector3;
namespace Minnow.Editor
{
    internal sealed partial class Loft
    {
        void LooseGear()
        {
            V c=Tote.Home;
            Start("Cargo tote 01",c);
            void Mold(string paint,float x,float y,float z,float w,float h,float d)
                =>Bevel(paint,c.X+x,c.Y+y,c.Z+z,w,h,d,.008f);
            Mold(Blue,0,-.166f,0,.526f,.038f,.526f);
            foreach(int s in Sides)
            {
                // Two open handholds through the short ends with a grippy bridge.
                Mold(Teal,0,-.059f,.248f*s,.51f,.215f,.026f);
                foreach(int end in Sides)
                {
                    Mold(Teal,end*.181f,.095f,.248f*s,.143f,.104f,.026f);
                    Mold(Blue,end*.244f,-.001f,.245f*s,.048f,.327f,.045f);
                }
                Mold(Blue,0,.16f,.25f*s,.56f,.048f,.06f);
                Mold(Gold,0,.152f,.252f*s,.21f,.037f,.054f);
                Mold(Teal,.245f*s,0,0,.026f,.323f,.52f);
                Mold(Blue,.25f*s,.16f,0,.06f,.048f,.48f);
                for(int k=-2;k<=2;k++)
                {
                    Box(Teal,c.X+.265f*s,c.Y-.006f,c.Z+k*.094f,.019f,.297f,.021f);
                    Box(Teal,c.X+k*.093f,c.Y-.049f,c.Z+.265f*s,.017f,.203f,.019f);
                }
                Mold(Blue,.267f*s,-.02f,0,.024f,.094f,.265f);
                InkFace(Blue,c+.279f*s*X-.02f*Y,s*Z*.1245f,Y*.039f,8,358,180,64);
            }
            for(int j=-2;j<=2;j++) Box(Teal,c.X+.083f*j,c.Y-.145f,c.Z,.024f,.011f,.439f);
        }

        void WorkDeck()
        {
            Start("Working deck");
            DeckDetails();
            // Four plates leave a true inspection well under a walkable grating.
            float z=Deck.Hatch.Z;
            Box(Finishes.Decking,0,-.06f,(5.5f+z+.5f)/2,4.4f,.12f,5-z);
            Box(Finishes.Decking,0,-.06f,(Sill+z-.5f)/2,4.4f,.12f,z-.5f-Sill);
            foreach(int s in Sides)
            {
                Box(Finishes.Decking,s*1.36f,-.06f,z,1.68f,.12f,1);
                Box(Plate,s*.52f,-.315f,z,.027f,.61f,1);
                Box(Plate,0,-.315f,z+.5f*s,1.04f,.61f,.027f);
                for(int i=0;i<3;i++)
                {
                    int n=i+(s<0 ? 0:3);
                    V pad=Deck.Pad(n);
                    foreach(int j in Sides)
                    {
                        Box(Plate,pad.X+j*.313f,.002f,pad.Z,.026f,.004f,.646f);
                        Box(Plate,pad.X,.002f,pad.Z+j*.313f,.651f,.004f,.026f);
                    }
                    InkFace(null,pad+Y*.002f+Z*.146f,X*.064f,Z*.061f,8+112*n,250,96,92);
                    V p=Deck.Socket(n);
                    // Rod holder: a tube with a rolled lip, held to the rail by a yellow casting with two split collars.
                    Pipe(Alloy,p-Y*.300f,p+Y*.020f,.052f,24);
                    Pipe(Alloy,p+Y*.014f,p+Y*.032f,.052f,24,.066f);
                    Pipe(Light,p+Y*.032f,p+Y*.037f,.066f,24,.060f);
                    Pipe(Rubber,p+Y*.036f,p+Y*.0385f,.049f,24);
                    Pipe(Dark,p-Y*.316f,p-Y*.262f,.058f,20);
                    Bevel(Gold,p.X-s*.004f,.958f,p.Z,.128f,.066f,.176f,.016f);
                    Bevel(Gold,p.X-s*.062f,.958f,p.Z,.02f,.05f,.10f,.008f);
                    foreach(int j in Sides)
                    {
                        V rail=P(s*2.25f,.98f,p.Z+j*.116f);             // Collar round the top rail.
                        Pipe(Gold,rail-.022f*Z,rail+.022f*Z,.050f,20);
                        Bevel(Gold,s*2.205f,.957f,p.Z+j*.105f,.085f,.044f,.056f,.010f);
                        Pipe(Steel,rail+.030f*Y,rail+.056f*Y,.0105f,6);
                        V nut=P(p.X-s*.068f,.958f,p.Z+j*.066f);
                        Pipe(Steel,nut,nut-.014f*s*X,.011f,6);
                    }
                    // Brace from the tube to the bulwark.
                    Pipe(Plate,p-.20f*Y-.012f*Y,p-.20f*Y+.012f*Y,.060f,20);
                    Bevel(Plate,s*2.178f,.80f,p.Z,.07f,.018f,.05f,.004f);
                    Box(Blue,p.X,.416f,p.Z,.05f,.284f,.298f);
                    InkFace(Blue,P(s*2.115f,.416f,p.Z),-Z*s*.149f,Y*.142f,8+112*n,250,96,92);
                }
                // Two blank deck fittings reserved for future equipment.
                Box(Steel,s*1.33f,.009f,-5.125f,.426f,.018f,.318f);
                Pipe(Rubber,P(s*1.33f,.018f,-5.125f),P(s*1.33f,.025f,-5.125f),.116f,12);
                Box(Gold,s*.522f,.005f,z,.04f,.01f,1.085f);
                Box(Gold,0,.005f,z+s*.521f,1.03f,.01f,.04f);
            }
            Box(Rubber,0,-.62f,z,1.04f,.04f,1);
            Machinery(z);
            Pipe(Stripe,P(.285f,-.43f,z),P(.285f,-.148f,z),.125f,28);
            Pipe(Blue,P(.285f,-.276f,z-.48f),P(.285f,-.276f,z+.48f),.059f);
            // A manifold joins the cylinder heads. Flexible suction hose and
            // flanged unions lead to the wet end under the starboard grate.
            Pipe(Dark,P(-.407f,-.218f,z-.42f),P(-.407f,-.218f,z+.42f),.031f);
            for(int i=0;i<4;i++)
            {
                float port=z-.291f+i*.194f;
                Pipe(Steel,P(-.405f,-.218f,port),P(-.283f,-.15f,port),.024f);
                Pipe(Dark,P(-.064f,-.136f,port),P(-.064f,-.096f,port),.025f,8);
            }
            V motor=P(.285f,-.148f,z);
            Pipe(Blue,motor-.026f*Y,motor+.015f*Y,.132f,28);
            for(int i=0;i<8;i++) // Bolts round the pump motor's flange, and the cooling ribs below it.
            {
                V arm=P(Cos((i+.5f)*PI/4),0,Sin((i+.5f)*PI/4));
                Pipe(Steel,motor+.112f*arm+.012f*Y,motor+.112f*arm+.022f*Y,.009f,6);
                Pipe(Stripe,motor+.125f*arm-.25f*Y,motor+.125f*arm-.05f*Y,.009f,6);
            }
            Pipe(Alloy,motor+.015f*Y,motor+.026f*Y,.075f,12);
            Pipe(Rubber,motor+.026f*Y,motor+.039f*Y,.044f,10);
            foreach(int side in Sides)
            {
                V joint=motor-.128f*Y+.228f*side*Z;
                Pipe(Alloy,joint-.018f*Z,joint+.018f*Z,.087f,12);
                Pipe(Stripe,joint+.02f*side*Z,joint+.05f*side*Z,.071f,12);
                Pipe(Gold,motor-.179f*X+side*.39f*Z,motor-.179f*X+side*.243f*Z,.016f);
                Pipe(Gold,motor-.179f*X+side*.243f*Z,motor-.115f*X+side*.036f*Z,.016f);
            }
            // The after starboard corner is left open for the flap over the sea strainer, "gate" in Tools/Engineering/models.py.
            // j: which bar. cut: how much shorter it is there, metres.
            for(int j=-5;j<=5;j++) {float cut=j>2 ? .288f:0;Box(Steel,j*.09f,-.04f,z+cut/2,.018f,.03f,1-cut);}
            for(int j=-2;j<=2;j++) {float cut=j==-2 ? .325f:0;Box(Plate,-cut/2,-.046f,z+j*.197f,1.04f-cut,.02f,.014f);}
            Start("Service hatch",Deck.Hatch);
            Box(Finishes.Decking,0,-.008f,z,1.02f,.02f,.984f);
            Box(Dark,0,.004f,z-.336f,.29f,.008f,.092f);
            Box(Light,0,.012f,z-.336f,.215f,.015f,.027f);
            for(int i=-3;i<=3;i++) Box(Alloy,i*.115f,.005f,z+.066f,.022f,.009f,.592f);

            foreach(int s in Sides)
            {
                Bevel(Rubber,.368f*s,.005f,z-.337f,.117f,.012f,.079f,.005f);
                Pipe(Alloy,P(.368f*s,.01f,z-.337f),P(.368f*s,.018f,z-.337f),.03f,8);
                Box(Dark,.368f*s,.019f,z-.337f,.041f,.003f,.006f);
                for(int k=0;k<5;k++)
                    Box(k%2==0 ? Gold:Dark,.46f*s,.006f,z-.34f+k*.159f,.062f,.011f,.11f);
            }
            InsulatedChest();
        }

        // The engine to port in the service well: block, sump, rocker covers, injector pipes, belt and filters.
        // z: middle of the well. It stays inside x -.41 to .05, y -.60 to -.093 and .47 m fore and aft of z, clear of the grating and the pump.
        void Machinery(float z)
        {
            const float mid=-.173f;                                   // the engine's middle line
            Bevel(Teal,mid,-.335f,z,.400f,.230f,.740f,.018f);         // block
            Bevel(Teal,mid,-.225f,z,.436f,.045f,.770f,.010f);         // cylinder head
            Bevel(Dark,mid,-.248f,z,.446f,.006f,.776f,.002f);         // gasket
            Bevel(Dark,mid,-.505f,z,.330f,.120f,.700f,.020f);         // sump
            foreach(int s in Sides) foreach(int e in Sides)           // rubber feet on the bearers
            {
                Bevel(Plate,mid+s*.205f,-.47f,z+e*.27f,.07f,.02f,.10f,.004f);
                Pipe(Rubber,P(mid+s*.215f,-.52f,z+e*.27f),P(mid+s*.215f,-.48f,z+e*.27f),.030f,16);
                Bevel(Plate,mid+s*.215f,-.56f,z+e*.27f,.08f,.08f,.12f,.006f);
            }
            for(int i=0;i<4;i++)
            {
                float port=z-.291f+i*.194f;                           // middle of one cylinder
                Bevel(Light,-.18f,-.163f,port,.350f,.078f,.150f,.016f);
                for(int j=-1;j<=1;j++) Bevel(Light,-.226f,-.1225f,port+.034f*j,.17f,.010f,.012f,.003f);
                foreach(int s in Sides)                               // bolts that hold each cover, on their own ears
                {
                    Pipe(Light,P(-.18f+s*.165f,-.205f,port-.088f),P(-.18f+s*.165f,-.182f,port-.088f),.013f,12);
                    Pipe(Steel,P(-.18f+s*.165f,-.182f,port-.088f),P(-.18f+s*.165f,-.172f,port-.088f),.009f,6);
                }
                Bevel(Teal,.033f,-.335f,port,.02f,.11f,.12f,.006f);   // side cover
                // Injector, and its bent steel pipe from the fuel rail.
                Pipe(Plate,P(-.064f,-.130f,port),P(-.064f,-.112f,port),.013f,6);
                V a=P(.036f,-.205f,port-.03f),b=P(.022f,-.135f,port-.012f),c=P(-.030f,-.108f,port),d=P(-.064f,-.116f,port);
                Pipe(Alloy,a,b,.0048f,6);Pipe(Alloy,b,c,.0048f,6);Pipe(Alloy,c,d,.0048f,6);
            }
            Pipe(Alloy,P(.036f,-.212f,z-.36f),P(.036f,-.212f,z+.36f),.012f,12);   // fuel rail
            // Front of the engine: three pulleys and the belt round them. Each run lies along a line that touches both pulleys.
            float front=z+.385f;
            V crank=P(mid,-.44f,front),water=P(mid,-.27f,front),alt=P(mid+.262f,-.30f,front);
            foreach(var (hub,size) in new[]{(crank,.070f),(water,.048f),(alt,.034f)})
            {
                Pipe(Steel,hub,hub+.045f*Z,size*.35f,14);
                Pipe(Plate,hub+.020f*Z,hub+.026f*Z,size+.006f,28);
                Pipe(Rubber,hub+.026f*Z,hub+.038f*Z,size+.004f,28);
                Pipe(Plate,hub+.038f*Z,hub+.044f*Z,size+.006f,28);
            }
            void Belt(V a,float ra,V b,float rb,float side)           // a, b: pulley middles. ra, rb: belt radii there. side: which of the two tangents.
            {
                V run=V.Normalize(b-a),off=P(-run.Y,run.X,0)*side;
                float turn=(ra-rb)/(b-a).Length();                    // sine of the tangent's lean toward the smaller pulley
                V touch=off*System.MathF.Sqrt(1-turn*turn)+run*turn,from=a+touch*ra,to=b+touch*rb,along=V.Normalize(to-from);
                Beam(Rubber,(from+to)/2+.032f*Z,(to-from)/2,V.Cross(Z,along)*.003f,Z*.006f);
            }
            Belt(crank,.071f,water,.049f,1);Belt(water,.049f,alt,.035f,1);Belt(alt,.035f,crank,.071f,1);
            Pipe(Alloy,alt-.09f*Z,alt+.012f*Z,.048f,20);              // alternator
            for(int j=0;j<4;j++) Pipe(Dark,alt+(-.075f+j*.02f)*Z,alt+(-.067f+j*.02f)*Z,.0495f,20);
            // Oil and fuel filters low on the inboard side, seen past the pump.
            for(int j=0;j<2;j++)
            {
                V can=P(.066f,-.42f,z-.27f+j*.12f);
                Pipe(j==0 ? Gold : Light,can-.055f*Y,can+.045f*Y,.036f,20);
                Pipe(Dark,can+.045f*Y,can+.060f*Y,.040f,20);
                Pipe(Teal,can+.052f*Y,P(.02f,can.Y+.052f,can.Z),.018f,12);
            }
            // Filler cap, dipstick and the wiring along the head.
            Pipe(Gold,P(-.28f,-.124f,z+.291f),P(-.28f,-.104f,z+.291f),.024f,16);
            Pipe(Gold,P(.034f,-.25f,z+.10f),P(.050f,-.14f,z+.10f),.0045f,6);
            for(int j=0;j<8;j++)
                Pipe(Rubber,P(-.385f,-.262f+.006f*(j%2),z-.36f+j*.09f),P(-.385f,-.262f+.006f*((j+1)%2),z-.27f+j*.09f),.0085f,8);
        }
    }
}
