using static System.MathF;
using V=System.Numerics.Vector3;

namespace Minnow.Editor
{
    internal sealed partial class Loft
    {
        void FeedingKit()
        {
            Start("Strip");
            BaitHook();
            Pipe(Pearl,P(0,-.007f,0),P(.006f,-.071f,-.008f),.014f,9,.009f);
            Pipe(Flank,P(.006f,-.071f,-.008f),P(.025f,-.114f,-.02f),.009f,8,.002f);
            Pipe("E48666",P(.008f,-.009f,0),P(.012f,-.083f,-.009f),.008f,8,.003f);
            Start("Jig");
            BaitHook();
            Pipe(Stripe,V.Zero,-Y*.021f,.006f,12,.014f);
            Pipe(Chrome,-Y*.021f,-Y*.084f,.014f,12,.005f);
            Pipe(Azure,P(.009f,-.021f,.002f),P(.004f,-.076f,0),.006f,9,.003f);
            Pipe(Brass,P(-.012f,-.014f,0),P(.012f,-.014f,0),.005f);
            Pipe(Eva,P(-.013f,-.014f,0),P(.013f,-.014f,0),.0026f);

            Start("Gull");
            Pipe(White,-Z*.19f,Z*.08f,.029f,10,.071f);
            Pipe(White,Z*.08f,Z*.16f,.071f,10,.039f);
            Pipe(White,P(0,.041f,.085f),P(0,.07f,.188f),.057f,10,.042f);
            Pipe(Gold,P(0,.061f,.187f),P(0,.045f,.255f),.019f,8,.004f);
            Pipe(Eva,P(-.047f,.078f,.162f),P(.047f,.078f,.162f),.006f,10);
            foreach(int s in Sides) Tri(White,s*Y,-Z*.11f,P(.086f,.016f,-.266f),P(-.086f,.016f,-.266f));
            foreach(int s in Sides)
            {
                Start(s<0 ? "WingL":"WingR");
                foreach(int face in Sides)
                {
                    V wrist=P(s*.29f,.104f,.08f),back=P(s*.30f,.067f,-.082f);
                    Panel(Pearl,Y*face,Z*.09f,wrist,back,-Z*.077f);
                    V joint=P(s*.495f,.048f,-.007f),edge=P(s*.45f,.021f,-.114f);
                    Panel(Flank,Y*face,wrist,joint,edge,back);
                    Tri(Carbon,Y*face,joint,P(.661f*s,-.02f,-.153f),edge);
                    for(int j=0;j<4;j++)
                        Tri(Carbon,Y*face,edge,joint,P((.49f+.038f*j)*s,.011f-.009f*j,-.145f-.008f*j));
                }
            }
        }

        void BaitHook()
        {
            Hoop(Chrome,V.Zero,X,Y,.004f,.0012f,10);
            Pipe(Carbon,V.Zero,-Y*.084f,.0017f,7);
            V Curve(int i)=>P(.014f*(Cos(PI*i/10)-1),-.084f-.014f*Sin(PI*i/10),0);
            for(int j=0;j<10;j++) Pipe(Chrome,Curve(j),Curve(j+1),.0016f,6);
            Pipe(Chrome,Curve(10),P(-.026f,-.063f,0),.0016f,7,.00025f);
        }
    }
}
