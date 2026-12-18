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
                =>Box(paint,c.X+x,c.Y+y,c.Z+z,w,h,d);
            Mold(Teal,0,-.162f,0,.55f,.046f,.55f);
            foreach(int s in Sides)
            {
                Mold(Teal,.252f*s,0,0,.031f,.335f,.53f);
                Mold(Teal,0,0,.25f*s,.51f,.335f,.035f);
                Mold(Blue,0,.16f,.25f*s,.56f,.048f,.06f);
                Mold(Blue,.25f*s,.16f,0,.06f,.048f,.48f);
                Mold(Gold,0,.075f,.27f*s,.2f,.055f,.02f);
                Mold(Gold,.27f*s,.075f,0,.02f,.055f,.2f);
                for(int k=-1;k<=1;k++)
                {
                    Mold(Teal,.265f*s,-.005f,.17f*k,.025f,.29f,.026f);
                    Mold(Teal,.17f*k,-.005f,.265f*s,.026f,.29f,.025f);
                }
            }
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
            Box(Finishes.Decking,0,-.06f,(5.5f+z+.5f)/2,4.6f,.12f,5-z);
            Box(Finishes.Decking,0,-.06f,(-5.5f+z-.5f)/2,4.6f,.12f,z+5);
            foreach(int s in Sides)
            {
                Box(Finishes.Decking,s*1.41f,-.06f,z,1.78f,.12f,1);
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
                    Mark((n+1).ToString(),Alloy,pad+Y*.006f,X,Z,.039f);
                    V p=Deck.Socket(n);
                    Bevel(Gold,p.X,.963f,p.Z,.145f,.102f,.32f,0.013f);
                    Pipe(Steel,p-Y*.315f,p+Y*.032f,.063f);
                    Pipe(Rubber,p+Y*.031f,p+Y*.036f,.049f);
                    Box(Blue,p.X,.416f,p.Z,.05f,.284f,.298f);
                    Mark((n+1).ToString(),White,P(s*2.104f,.416f,p.Z),-Z*s,Y,.036f);
                }
                // Two blank deck fittings reserved for future equipment.
                Box(Steel,s*1.33f,.009f,-5.125f,.426f,.018f,.318f);
                Pipe(Rubber,P(s*1.33f,.018f,-5.125f),P(s*1.33f,.025f,-5.125f),.116f,12);
                foreach(float at in new[]{-5.02f,3.35f})
                {
                    Pipe(Dark,P(s*2.25f,.48f,at),P(s*2.25f,.68f,at),.072f);
                    Pipe(Steel,P(s*2.25f,.68f,at-.22f),P(s*2.25f,.68f,at+.22f),.046f);
                }
                Box(Gold,s*.522f,.005f,z,.04f,.01f,1.085f);
                Box(Gold,0,.005f,z+s*.521f,1.03f,.01f,.04f);
            }
            Box(Rubber,0,-.62f,z,1.04f,.04f,1);
            Box(Teal,-.173f,-.357f,z,.448f,.32f,.77f);
            for(int i=0;i<4;i++)
                Box(Light,-.18f,-.153f,z-.291f+i*.194f,.365f,.088f,.145f);
            Pipe(Stripe,P(.285f,-.43f,z),P(.285f,-.148f,z),.125f,12);
            Pipe(Blue,P(.285f,-.276f,z-.48f),P(.285f,-.276f,z+.48f),.059f);
            for(int j=-5;j<=5;j++) Box(Steel,j*.09f,-.04f,z,.018f,.03f,1);
            for(int j=-2;j<=2;j++) Box(Plate,0,-.046f,z+j*.197f,1.04f,.02f,.014f);
            Start("Service hatch",Deck.Hatch);
            Box(Plate,0,-.008f,z,1.02f,.02f,.984f);
            Box(Dark,0,.004f,z-.336f,.29f,.008f,.092f);
            Box(Light,0,.012f,z-.336f,.215f,.015f,.027f);
            for(int i=-3;i<=3;i++) Box(Alloy,i*.115f,.005f,z+.066f,.022f,.009f,.592f);

            Start("Ice station");
            Bevel(Teal,-1.64f,.29f,-.35f,.85f,.58f,1.25f,0.027f);
            foreach(int s in Sides)
            {
                Box(Teal,-1.64f+s*.39f,.628f,-.35f,.07f,.237f,1.25f);
                Box(Teal,-1.64f,.628f,-.35f+s*.59f,.78f,.237f,.07f);
                Box(Rubber,-1.204f,.554f,-.35f+s*.34f,.029f,.097f,.21f);
                Box(Light,-1.188f,.554f,-.35f+s*.34f,.03f,.042f,.153f);
            }
            for(int j=0;j<5;j++)
                for(int k=0;k<7;k++)
                    Box((j+k)%3==0 ? White : "BBE6E7",-1.91f+j*.133f,.592f+((j*4+k)%5)*.016f,-.772f+k*.14f,.122f,.079f,.123f);
            // Hinge runs along the outboard side so the open lid stays inside the chest footprint.
            Start("Ice lid",P(-2.045f,.762f,-.35f));
            Bevel(White,-1.64f,.774f,-.35f,.85f,.072f,1.25f,0.022f);
            Box(Blue,-1.634f,.815f,-.35f,.67f,.011f,.97f);
            Box(Light,-1.289f,.837f,-.35f,.086f,.038f,.274f);
        }
    }
}
