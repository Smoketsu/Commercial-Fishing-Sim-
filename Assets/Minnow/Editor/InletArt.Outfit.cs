using static System.MathF;
using V=System.Numerics.Vector3;

namespace Minnow.Editor
{
    public sealed partial class InletArt
    {
        // Knotted parlour pots, with runners and a hoop entrance.
        void Pot(V p)
        {
            int wire=0x35534c;
            for(int s=-1;s<=1;s+=2)
            {
                Box(wood,p+P(s*.51f,.05f,0),P(.118f,.09f,.88f));
                for(int i=0;i<4;i++)
                    Box(wire,p+P(0,.097f+i*.15f,s*.416f),P(1.21f,.026f,.026f));
                for(int i=-5;i<=5;i++)
                    Box(wire,p+P(i*.12f,.321f,s*.416f),P(.018f,.476f,.018f));
                for(int i=-3;i<=3;i++)
                    Box(wire,p+P(s*.6f,.321f,i*.134f),P(.022f,.475f,.019f));
                Box(wood,p+P(0,.56f,s*.408f),P(1.23f,.042f,.06f));
            }
            for(int i=-5;i<=5;i++)
                Box(wire,p+P(i*.12f,.54f,0),P(.024f,.025f,.864f));
            Loop(salt,p+P(.45f,.32f,0),Z*.17f,Y*.15f,.024f,9);
            Box(rust,p+P(.32f,.49f,.442f),P(.23f,.109f,.027f));
        }
        void Outfit()
        {
            for(int k=0;k<2;k++)
                for(int j=0;j<3;j++)
                    Pot(P(-13.62f,.703f+k*.58f,-11.16f+j*.93f));
            for(int j=0;j<5;j++)
            {
                float z=-13.38f+j*5.81f;
                V hook=P(-17.09f,3.28f,z);
                Pole(iron,hook-X*.41f,hook+X*.17f,.061f);
                for(int k=0;k<4;k++)
                    Loop(j%2==1?0x938063:0x534734,hook+P(k*.052f,-.69f,0),Y*(.69f+.024f*k),Z*.283f,.032f);
                for(int k=0;k<2;k++)
                {
                    V bob=hook+P(.08f,-1.25f+.39f*k,.5f+.28f*k);
                    Pole(wood,hook,bob,.025f,5);
                    Pole(white,bob-Y*.28f,bob,.119f,8,.124f);
                    Pole(k==0?red:ochre,bob,bob+Y*.245f,.125f,8,.04f);
                }
            }
            for(int j=-2;j<=2;j++)
            {
                V p=P(-16.55f,3.76f,j*5);
                Pole(iron,p-X*.96f+Y*.31f,p+Y*.31f,.047f);
                Pole(iron,p+Y*.34f,p+Y*.15f,.06f);
                Pole(0x234642,p+Y*.056f,p+Y*.211f,.286f,12,.094f);
                Ball(white,p,P(.151f,.102f,.151f));
            }
            for(int j=-6;j<=6;j++)
            {
                float z=j*2.51f;
                Pole(0x283731,P(-11.76f,-.8f,z),P(-11.76f,.26f,z),.222f,10);
                for(int k=0;k<4;k++)
                {
                    float y=.96f+k*.047f;
                    Pole(k%2==0?0xb49a6d:0x806345,P(-11.76f,y,z),P(-11.76f,y+.041f,z),.222f,10);
                }
                for(int k=0;k<2;k++)
                    B(k==0?0x4c3c31:0x63513e,-11.51f,.3f+k*.24f,z,.094f,.221f,2.49f);
            }
            // Weathered shingle courses on the outer gables.
            for(int s=-1;s<=1;s+=2)
            for(int row=0;row<27;row++)
            for(int j=0;j<30;j++)
            {
                float z=(j-15)*.296f+9.5f*s+.142f*(row%2);
                float y=.705f+row*.247f;
                if(row>21 && Abs(z-9.5f*s)>(8.95f-y)*1.54f)continue;
                V a=P(-17.39f,y,z);
                int c=Shade(s>0?0x918b77:0x897360,.8f+.04f*((j*17+row*3+j*row)%10));
                V b=a+Z*.291f,d=Y*.24f-X*.014f;
                Quad(c,a,a+d,b+d,b);
            }
        }
    }
}
