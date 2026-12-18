using static System.MathF;
using V=System.Numerics.Vector3;
namespace Minnow.Editor
{
    internal sealed partial class Loft
    {
        // Fixed details are part of the existing mesh groups. No new rigid bodies or stations.
        void Windlass()
        {
            foreach(int s in Sides)
            {
                Pipe(Steel,P(.32f*s,1.16f,6.22f),P(.348f*s,1.16f,6.22f),.195f,28);
                Pipe(Dark,P(.41f*s,1.16f,6.22f),P(.435f*s,1.16f,6.22f),.099f,28);
                Bevel(Steel,.31f*s,1.058f,6.22f,.074f,.33f,.38f,.03f);
                foreach(float z in new[]{5.94f,6.5f})
                    Pipe(Dark,P(.26f*s,.933f,z),P(.26f*s,1.03f,z),.032f,6);
            }
            for(int i=0;i<14;i++)
            {
                V p=P(0,1.351f-.0166f*i,6.24f+.088f*i);
                Hoop(i%3==0 ? "80604B" : Steel,p,Z-.18f*Y,i%2==0 ? X*.62f : Y*.62f,.061f,.012f,12);
            }
            Pipe(Plate,P(-.18f,1.139f,7.43f),P(.18f,1.139f,7.43f),.051f,18);
        }
        void MastDetails(V tip)
        {
            foreach(int s in Sides)
            {
                V lamp=P(1.03f*s,4.55f,.835f);
                for(int i=-2;i<=2;i++)
                    Pipe(Steel,lamp+P(i*.068f,-.12f,0),lamp+P(i*.068f,.12f,0),.007f,6);
                for(int j=0;j<7;j++)
                    Box(Plate,1.03f*s-.153f+.051f*j,4.55f,1.062f,.012f,.233f,.039f);
                Pipe(Plate,P(.96f*s,4.38f,.976f),P(.06f*s,3.87f,1.024f),.026f);
                Pipe(Steel,tip+.084f*s*X,tip+.102f*s*X,.119f,24);
                Pipe(Alloy,tip+.102f*s*X,tip+.128f*s*X,.045f,6);
                Pipe(Plate,P(.14f*s,2.61f,1.32f),P(.14f*s,4.33f,1.028f),.017f,8);
                Pipe(Plate,P(.36f*s,2.61f,2.95f),P(0,3.18f,3.4f),.035f);
                Pipe(Plate,P(.73f*s,2.61f,2.37f),P(.73f*s,2.84f,2.37f),.024f);
                Pipe(Plate,P(.73f*s,2.84f,2.34f),P(.73f*s,2.84f,2.9f),.046f,20,.112f);
                Pipe(Dark,P(.73f*s,2.84f,2.899f),P(.73f*s,2.84f,2.91f),.092f,20);
            }
            for(int i=0;i<6;i++)
            {
                V p=P(0,2.8f+i*.256f,1.284f-i*.043f);
                Pipe(Alloy,p-.148f*X,p+.148f*X,.016f);
            }
            // Slack electrical leads to the flood bar.
            for(int i=0;i<16;i++)
            {
                V Wire(int j)=>P((j-8)*.126f,4.37f-.19f*Abs(Sin(j*PI/8)),.925f);
                Pipe(Rubber,Wire(i),Wire(i+1),.012f,6);
            }
            Pipe(Dark,tip-.49f*Y,tip-.592f*Y,.048f);
            Pipe(Alloy,tip-.522f*Y,tip-.571f*Y,.054f,6);
            Pipe(Plate,P(0,5.77f,.84f),P(0,5.82f,.84f),.105f,18);
            Pipe(Rubber,P(0,3.39f,3.4f),P(0,3.419f,3.4f),.321f,24);
        }

        void DeckDetails()
        {
            foreach(int s in Sides)
            {
                foreach(float z in new[]{-4.98f,-3.81f,-2.63f,-1.09f,.45f})
                {
                    V p=P(s*2.153f,0,z);
                    Pipe(Plate,p,p+.532f*Y,.033f,8);
                    Pipe(Steel,p-.105f*s*X,p+.271f*Y,.027f,8);
                    Box(Plate,p.X-s*.045f,.018f,z,.205f,.036f,.101f);
                }
                // Bolts, grab bars and molded scuff strips on the ice chest.
                Box(White,-1.219f,.481f,-.35f+s*.543f,.026f,.087f,.096f);
                Box(Blue,-1.205f,.197f,-.35f+s*.46f,.027f,.365f,.049f);
                Box(Blue,-1.64f,.104f,-.35f+s*.622f,.781f,.073f,.024f);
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
            // A hung coil at the port quarter keeps the boarding opening free.
            V hook=P(-1.57f,.963f,-5.346f);
            Pipe(Steel,hook-.125f*Z,hook+.114f*Z,.026f);
            for(int j=0;j<6;j++)
                Hoop("BD955A",hook+P(.016f*Sin(j),-.291f,j*.021f),X,Y*1.27f,.231f+.007f*j,.018f,24);
            Pipe("BE883B",hook+.216f*X,hook+P(.266f,-.796f,.071f),.016f);
        }

        void Dashboard()
        {
            // Instrument graduations, face screws, bezels and counterweights.
            for(int j=-1;j<=1;j++)
            {
                V centre=P(j*.255f,1.17f,3.348f);
                Hoop(Light,centre,X,Y,.101f,.006f,40);
                for(int k=-20;k<=20;k++)
                {
                    if(k%5==0) continue;
                    V dir=P(Sin(k*.11f),Cos(k*.11f),0);
                    Pipe(White,centre+dir*.08f,centre+dir*.089f,.001f,4);
                }
                for(int k=-2;k<=2;k++)
                {
                    V p=centre+.055f*P(Sin(k*1.1f),Cos(k*1.1f),0);
                    int n=j==0 ? (int)Abs(k)*15 : j<0 ? 10+5*k : 50+25*k;
                    Mark(n.ToString(),White,p,X,Y,.00225f);
                }
                Mark(j==0 ? "RUD" : j<0 ? "KN" : "PCT",White,centre-.046f*Y,X,Y,.0026f);
                Pipe(Plate,centre+.003f*Z,centre-.004f*Z,.012f,16);
                foreach(int a in Sides)
                {
                    Pipe(Light,centre+P(a*.109f,-.095f,.028f),centre+P(a*.109f,-.095f,.018f),.007f,6);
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
            Mark("16",Dark,P(.974f,1.181f,3.345f),X,Y,.009f);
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
