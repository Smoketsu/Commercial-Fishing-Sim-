using static System.MathF;
using V=System.Numerics.Vector3;
namespace Minnow.Editor
{
    internal sealed partial class Loft
    {
        // Fixed details are part of the existing mesh groups. No new rigid bodies or stations.
        // The raised foredeck round the windlass, which is a model of its own: MinnowWindlass in Tools/Quay/minnow.py.
        void Foredeck()
        {
            const float top=.95f;                                       // the deck's height at the windlass, metres
            foreach(int s in Sides)
            {
                // Mushroom vents, with the spindle that screws them shut.
                V v=P(1.02f*s,.90f,5.98f);
                Pipe(Plate,v-.03f*Y,v+.025f*Y,.105f,24);
                Pipe(Light,v+.02f*Y,v+.095f*Y,.062f,20);
                Pipe(Light,v+.075f*Y,v+.10f*Y,.088f,24,.112f);
                Pipe(Light,v+.10f*Y,v+.128f*Y,.112f,24,.055f);
                Pipe(Steel,v+.125f*Y,v+.15f*Y,.014f,8);
                for(int k=0;k<6;k++)
                {
                    V bolt=v+.09f*P(Cos(k*PI/3),0,Sin(k*PI/3));
                    Pipe(Steel,bolt+.02f*Y,bolt+.036f*Y,.009f,6);
                }
                // Bow cleat and the fairlead it serves.
                V c=P(.82f*s,top-.012f,6.52f);
                Bevel(Plate,c.X,c.Y+.006f,c.Z,.13f,.03f,.34f,.008f);
                foreach(int e in Sides)
                {
                    Pipe(Steel,c+.055f*e*Z+.015f*Y,c+.055f*e*Z+.075f*Y,.030f,14,.022f);
                    Pipe(Alloy,c+.05f*e*Z+.078f*Y,c+.165f*e*Z+.092f*Y,.026f,14,.015f);
                    foreach(int k in Sides) Pipe(Steel,c+.13f*e*Z+.04f*k*X+.018f*Y,c+.13f*e*Z+.04f*k*X+.03f*Y,.010f,6);
                }
                Pipe(Alloy,c-.055f*Z+.078f*Y,c+.055f*Z+.078f*Y,.026f,14);
            }
            // Bed under the bow roller, down to the deck.
            Box(Steel,0,.945f,6.99f,.26f,.09f,1.0f);
        }

        void DeckDetails()
        {
            foreach(int s in Sides)
            {
                foreach(float z in new[]{-5.16f,-3.81f,-2.63f,-.79f,.68f})
                {
                    V p=P(s*2.153f,0,z);
                    Pipe(Plate,p,p+.532f*Y,.033f,8);
                    Pipe(Steel,p-.105f*s*X,p+.271f*Y,.027f,8);
                    Box(Plate,p.X-s*.045f,.018f,z,.205f,.036f,.101f);
                }
                for(int i=-2;i<=2;i++)
                {
                    Pipe(Dark,P(s*.485f,.001f,-3.33f+i*.22f),P(s*.485f,.012f,-3.33f+i*.22f),.014f,6);
                    Pipe(Steel,P(s*.466f,.002f,-3.33f+i*.22f),P(s*.466f,.009f,-3.33f+i*.22f),.009f,6);
                }
                for(int i=0;i<3;i++)
                {
                    V p=Deck.Socket(i+(s<0 ? 0:3));
                    Hoop(Light,p+Y*.035f,X,Z,.061f,.009f,16);
                    foreach(int j in Sides)
                        Pipe(Dark,p+.011f*Y+j*.119f*Z,p+.022f*Y+j*.119f*Z,.014f,6);
                }
            }
            // A hung coil between the ladder and the port corner. It is .5 m clear of the spot at x -1.64 where a crew member skis or trails a lure.
            V hook=P(-.86f,.963f,-5.346f);
            Pipe(Steel,hook-.125f*Z,hook+.114f*Z,.026f);
            for(int j=0;j<6;j++)
                Hoop("BD955A",hook+P(.016f*Sin(j),-.291f,j*.021f),X,Y*1.27f,.231f+.007f*j,.018f,24);
            Pipe("BE883B",hook+.216f*X,hook+P(.266f,-.796f,.071f),.016f);
        }

        void Dashboard()
        {
            // The display sits inside a rolled shadow hood. Its top remains below short eye.
            Bevel(Rubber,0,1.245f,3.559f,.871f,.389f,.38f,.024f);
            Bevel(Steel,0,1.25f,3.366f,.858f,.38f,.024f,.009f);
            Bevel(Dark,0,1.25f,3.351f,.827f,.362f,.014f,.006f);
            Bevel(Rubber,0,1.441f,3.48f,.878f,.022f,.404f,.009f);
            // Each face pixel covers 0.9 mm at the glass. The shared gauge
            // centers keep the raised chrome and needles concentric.
            foreach(var d in new[]{HelmFace.Tach,HelmFace.Heat,HelmFace.Bilge,HelmFace.Speed,HelmFace.Helm})
            {
                const float pitch=.0009f;
                V c=P((d.X-HelmFace.Width/2)*pitch,1.25f+(HelmFace.Height/2-d.Y)*pitch,3.339f);
                float rim=d.R>=100 ? .0042f:.0027f;
                Hoop(Alloy,c,X,Y,d.R*pitch-rim,rim,d.R>=100 ? 56:40);
                if(d.X==HelmFace.Helm.X && d.Y==HelmFace.Helm.Y) continue;
                Pipe(Rubber,c+.003f*Z,c-.003f*Z,d.R*pitch*.115f,18);
            }
            foreach(int s in Sides)
            {
                foreach(int j in Sides)
                {
                    V screw=P(.396f*s,1.25f+.162f*j,3.345f);
                    Pipe(Alloy,screw,screw-.006f*Z,.006f,8);
                    Pipe(Dark,screw-.006f*Z-.004f*X,screw-.006f*Z+.004f*X,.001f,5);
                }
            }
            for(int j=-1;j<=1;j++)
            {
                foreach(int a in Sides)
                {
                    Pipe(Dark,P(j*.8f+a*.325f,.899f,3.32f),P(j*.8f+a*.325f,.899f,3.302f),.013f,6);
                    Box(Dark,j*.8f+a*.265f,.193f,3.305f,.123f,.043f,.022f);
                    Pipe(Plate,P(j*.8f+a*.1f,.818f,3.318f),P(j*.8f+a*.1f,.818f,3.246f),.014f);
                }
                Pipe(Light,P(j*.8f-.102f,.818f,3.246f),P(j*.8f+.102f,.818f,3.246f),.015f,12);
            }
            // A recessed radio face and its cord on the starboard side of the console.
            Bevel(Dark,1.014f,1.165f,3.472f,.327f,.184f,.21f,.019f);
            Box(Rubber,1.014f,1.165f,3.362f,.304f,.143f,.017f);
            Box("80BA91",.979f,1.181f,3.352f,.162f,.062f,.009f);
            InkFace("80BA91",P(.979f,1.181f,3.3475f),X*.081f,Y*.031f,832,250,184,92);
            for(int j=0;j<5;j++)
            {
                Box(j==0 ? Stripe : Plate,.913f+j*.032f,1.124f,3.348f,.024f,.019f,.021f);
                Box(Plate,1.116f,1.195f-j*.013f,3.349f,.05f,.004f,.012f);
            }
            Pipe(Steel,P(1.117f,1.132f,3.354f),P(1.117f,1.132f,3.315f),.019f,14);
            Bevel(Rubber,.844f,1.057f,3.257f,.096f,.183f,.065f,.017f);
            for(int j=0;j<5;j++) Box(Steel,.844f,1.116f-j*.012f,3.222f,.069f,.004f,.008f);
            V Flex(int i)=>P(.844f+i*.00248f+.016f*Cos(i*PI*.31f),.978f-.278f*Sin(i*PI/108),3.245f+.016f*Sin(i*PI*.31f));
            for(int j=0;j<108;j++) Pipe(Rubber,Flex(j),Flex(j+1),.005f,5);
            Pipe(Rubber,Flex(108),P(1.107f,1.02f,3.314f),.007f);
            Pipe(Plate,P(.844f,1.113f,3.25f),P(.844f,1.113f,3.369f),.022f);
            for(int i=0;i<7;i++)
                Box(i==3 ? Stripe : Light,.616f,1.195f,3.42f+i*.043f,.05f,.004f,.009f);
            // Chart clips and a pencil with a sharpened tip.
            foreach(int side in Sides)
            {
                Bevel(Plate,-.829f+side*.255f,1.08f,4.039f,.12f,.017f,.062f,.006f);
                Pipe(Dark,P(-.829f+side*.255f,1.087f,4.05f),P(-.829f+side*.255f,1.1f,4.05f),.012f,8);
            }
            Pipe("BE883B",P(-.6f,1.08f,3.88f),P(-.574f,1.08f,3.905f),.01f,8,.001f);
            Bevel("845432",-.869f,1.063f,3.36f,.82f,.052f,.049f,.01f);
            Bevel("845432",.868f,1.063f,3.36f,.82f,.052f,.049f,.01f);
        }
    }
}
