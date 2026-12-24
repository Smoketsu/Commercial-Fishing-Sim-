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
            Box(Teal,-.173f,-.357f,z,.448f,.32f,.77f);
            for(int i=0;i<4;i++)
                Box(Light,-.18f,-.153f,z-.291f+i*.194f,.365f,.088f,.145f);
            Pipe(Stripe,P(.285f,-.43f,z),P(.285f,-.148f,z),.125f,12);
            Pipe(Blue,P(.285f,-.276f,z-.48f),P(.285f,-.276f,z+.48f),.059f);
            // A manifold joins the cylinder heads. Flexible suction hose and
            // flanged unions lead to the wet end under the starboard grate.
            Pipe(Dark,P(-.407f,-.218f,z-.42f),P(-.407f,-.218f,z+.42f),.031f);
            for(int i=0;i<4;i++)
            {
                float port=z-.291f+i*.194f;
                Pipe(Steel,P(-.405f,-.218f,port),P(-.283f,-.15f,port),.024f);
                Pipe(Dark,P(-.064f,-.136f,port),P(-.064f,-.096f,port),.025f,8);
                for(int j=-1;j<=1;j++) Box(Plate,-.226f,-.107f,port+.032f*j,.18f,.007f,.011f);
            }
            V motor=P(.285f,-.148f,z);
            Pipe(Blue,motor-.026f*Y,motor+.015f*Y,.132f,18);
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
            for(int j=-5;j<=5;j++) Box(Steel,j*.09f,-.04f,z,.018f,.03f,1);
            for(int j=-2;j<=2;j++) Box(Plate,0,-.046f,z+j*.197f,1.04f,.02f,.014f);
            Start("Service hatch",Deck.Hatch);
            Box(Plate,0,-.008f,z,1.02f,.02f,.984f);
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
    }
}
