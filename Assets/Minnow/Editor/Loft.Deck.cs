using V=System.Numerics.Vector3;
namespace Minnow.Editor
{
    internal sealed partial class Loft
    {
        void LooseGear()
        {
            V rack=Deck.Rack;
            Start("Life ring",rack);
            V Arc(int i)=>rack+.345f*(X*System.MathF.Cos(i*System.MathF.PI/16)+Y*System.MathF.Sin(i*System.MathF.PI/16));
            for(int i=0;i<32;i++)
                Pipe(i%8<2 ? White : Stripe,Arc(i),Arc(i+1),.068f,12);
            Hoop(White,rack,X,Y,.439f,.011f,32);
            for(int i=1;i<32;i+=8) Pipe(White,Arc(i),rack+(Arc(i)-rack)*1.28f,.015f);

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

        void Rig()
        {
            Start("Mast and running gear");
            Pipe(Plate,P(0,2.58f,1.17f),P(0,5.62f,.82f),.095f,12,.057f);
            Pipe(Alloy,P(-1.24f,4.39f,.953f),P(1.24f,4.39f,.953f),.046f);
            foreach(int s in Sides)
            {
                Pipe(Alloy,P(1.18f*s,2.57f,1.26f),P(.08f*s,4.82f,.91f),.051f);
                Pipe(Rubber,P(1.4f*s,2.62f,4.35f),P(0,5.3f,.86f),.011f,6);
                Bevel(Dark,1.03f*s,4.55f,.955f,.42f,.288f,.194f,0.03f);
                Box(White,1.03f*s,4.55f,.85f,.348f,.214f,.018f);
                Pipe(Steel,P(.72f*s,4.39f,.95f),P(.72f*s,5.91f+s*.25f,.95f),.015f,6,.007f);
                Pipe(White,P(.72f*s,4.39f,.95f),P(.72f*s,4.86f,.95f),.038f);
                Pipe(Dark,P(1.21f*s,2.55f,1.05f),P(1.21f*s,3.42f,1.05f),.094f);
                Pipe(Steel,P(1.21f*s,3.42f,1.05f),P(1.21f*s,3.54f,.74f),.094f);
                Box(Blue,1.09f*s,2.372f,.61f,.416f,.189f,.19f);
                Box(Gold,1.09f*s,2.365f,.508f,.332f,.124f,.025f);
            }
            Pipe(Dark,P(0,5.45f,.84f),P(0,5.6f,.84f),.114f);
            Pipe(Gold,P(0,5.6f,.84f),P(0,5.8f,.84f),.09f);
            Pipe(Plate,P(0,2.6f,3.4f),P(0,3.37f,3.4f),.087f);
            Pipe(White,P(0,3.27f,3.4f),P(0,3.47f,3.4f),.318f,16);
            Bevel(Light,0,3.56f,3.4f,1.62f,.146f,.202f,0.029f);
            Box(Blue,0,3.525f,3.51f,1.26f,.024f,.025f);
            // A fixed stowed lifting spar. Its tackle terminates above crew headroom.
            V tip=P(0,4.43f,-2.14f);
            MastDetails(tip);
            Pipe(Alloy,P(0,2.76f,1.14f),tip,.069f);
            Pipe(Rubber,P(0,5.27f,.85f),tip,.016f,6);
            Pipe(Rubber,P(0,5.11f,.87f),tip-.12f*Y,.014f,6);
            Pipe(Gold,tip-.091f*X,tip+.091f*X,.158f,12);
            Pipe(Rubber,tip,tip-Y*.59f,.015f,6);
            Hoop(Gold,tip-Y*.659f,Z,Y,.081f,.018f,12);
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
                    Bevel(Gold,p.X,.963f,p.Z,.145f,.102f,.32f,0.013f);
                    Pipe(Steel,p-Y*.315f,p+Y*.032f,.063f);
                    Pipe(Rubber,p+Y*.031f,p+Y*.036f,.049f);
                    Pipe(Dark,p-Y*.31f,p-Y*.263f,.071f,12);
                    Pipe(Steel,p-.18f*Y,p-.18f*Y+s*.115f*X,.021f,8);
                    Pipe(Alloy,p+.033f*Y,p+.04f*Y,.04f,16);
                    Pipe(Rubber,p+.04f*Y,p+.042f*Y,.035f,16);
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
