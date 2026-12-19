using static System.MathF;
using V=System.Numerics.Vector3;

namespace Minnow.Editor
{
    public sealed partial class InletArt
    {
        // Elliptical cross-sections along the spine, tapering to a narrow peduncle.
        void Body(int c,float scale)
        {
            float[] zs={-.64f,-.53f,-.34f,0,.32f,.52f,.67f,.73f};
            float[] r={.061f,.09f,.142f,.217f,.215f,.17f,.094f,.009f};
            V At(int i,int j)
            {
                float a=j*PI/7;
                return scale*P(r[i]*.84f*Cos(a),r[i]*Sin(a),zs[i]);
            }
            for(int i=0;i<7;i++)for(int j=0;j<14;j++)
                Quad(j>=8 && j<13?0xabb8b7:j>=7||j==0?0x63767d:c,At(i,j),At(i,j+1),At(i+1,j+1),At(i+1,j));
        }
        void Blade(int c,V a,V b,V tip,V thickness)
        {
            V mid=(a+b+tip)/3;
            foreach(int s in new[]{1,-1})
            {
                V p=mid+thickness*s;
                V u=s>0?a:b,v=s>0?b:a;
                Tri(c,u,v,p);Tri(c,v,tip,p);Tri(c,tip,u,p);
            }
        }
        void Animals()
        {
            for(int i=0;i<3;i++)
            {
                float k=i==2?7.8f:i==1?.91f:1.12f;
                int c=i==2?0x2c424a:0x384b56;
                int body=Begin(i==2?"Minke":"Harbour porpoise "+i,default,InletMotion.Back,i,range:i==2?660:240);
                Body(c,k);
                Blade(c,-Z*.29f*k+Y*.15f*k,Z*.045f*k+Y*.162f*k,P(0,.39f,-.24f)*k,X*.053f*k);
                foreach(int s in new[]{-1,1})
                {
                    Ball(iron,P(.126f*s,.03f,.51f)*k,new V(.021f*k),7,4);
                    Blade(c,P(.1f*s,-.1f,.34f)*k,P(.13f*s,-.07f,.13f)*k,P(.31f*s,-.26f,.01f)*k,Y*.03f*k);
                }
                Begin("Flukes",-Z*.56f*k,InletMotion.Fluke,i,body);
                Pole(c,V.Zero,-Z*.34f*k,.093f*k,8,.033f*k);
                for(int s=-1;s<=1;s+=2)
                    Blade(c,-Z*.21f*k,-Z*.45f*k,P(s*.31f,0,-.46f)*k,Y*.034f*k);
                if(i==2)
                {
                    Begin("Downwind spout",default,InletMotion.Blow,i,range:550);
                    for(int j=0;j<102;j++)
                    {
                        float h=R(0,3.2f);
                        Ball(0xdce1d9,P(R(-.18f,.18f)*h,h,R(-.14f,.14f)*h),P(.037f,.17f,.036f),5,3);
                    }
                }
            }
            for(int i=0;i<4;i++)
            {
                int c=i%2==0?0x827567:0x5f5c56;
                int seal=Begin("Harbour seal "+i,i<2?default:Inlet.Shelf+P(.9f,1.09f,i==2?2:-2.1f),
                    i<2?InletMotion.Seal:InletMotion.Rest,i,range:130);
                Ball(c,V.Zero,P(.285f,.284f,.65f),12,8);
                for(int j=0;j<17;j++)
                {
                    float t=R(-.95f,.95f),z=R(-.46f,.46f);
                    float d=.28f*Sqrt(1-z*z/.423f);
                    Ball(0x504c46,P(Sin(t)*d,Cos(t)*d,z),P(.038f,.017f,.053f),5,3);
                }
                for(int s=-1;s<=1;s+=2)
                {
                    Ball(c,P(.102f*s,0,-.66f),P(.089f,.044f,.25f));
                    Blade(c,P(s*.23f,-.06f,.31f),P(s*.21f,-.14f,.08f),P(s*.4f,-.23f,-.17f),Y*.042f);
                }
                Begin("Whiskers",P(0,.093f,.45f),InletMotion.Look,i,seal);
                Ball(c,P(0,.068f,.109f),P(.206f,.213f,.233f),12,8);
                Ball(0xb39d83,P(0,.045f,.299f),P(.138f,.097f,.094f));
                Ball(iron,P(0,.09f,.383f),P(.051f,.031f,.022f));
                for(int s=-1;s<=1;s+=2)
                {
                    Ball(0x141e23,P(s*.106f,.154f,.284f),new V(.036f));
                    Ball(white,P(s*.112f,.164f,.315f),new V(.008f));
                    for(int j=0;j<4;j++)Pole(salt,P(s*.07f,.044f,.36f),P(s*.24f,.056f-j*.022f,.39f),.004f,4);
                }
            }
            for(int i=0;i<5;i++)
            {
                Begin("Surface rings",default,InletMotion.Contact,i,range:220);
                Loop(0x90b4b2,V.Zero,X*.37f,Z*.67f,.013f,19);
            }
            for(int i=0;i<8;i++)
            {
                bool dark=i==7;
                int c=dark?0x192f34:0xedece1;
                int gull=Begin(dark?"Cormorant":"Herring gull "+i,default,InletMotion.Bird,i,range:150);
                Ball(c,V.Zero,P(.134f,.125f,.287f));
                Pole(c,P(0,.045f,.13f),P(0,dark?.32f:.149f,.21f),.073f);
                Ball(c,P(0,dark?.32f:.15f,.222f),new V(.094f));
                Pole(ochre,P(0,dark?.32f:.15f,.299f),P(0,dark?.31f:.137f,.441f),.031f,6,.006f);
                Blade(c,P(-.124f,0,-.38f),P(.124f,0,-.38f),V.Zero,Y*.027f);
                for(int s=-1;s<=1;s+=2)
                {
                    Pole(ochre,P(s*.067f,-.07f,0),P(s*.067f,-.204f,0),.013f,5);
                    Ball(iron,P(s*.067f,dark?.34f:.18f,.277f),new V(.014f));
                    Begin("Primaries",X*s*.073f,InletMotion.Wing,2*i+(s+1)/2,gull);
                    Blade(dark?iron:0xb6c2ca,P(0,0,.141f),P(0,0,-.16f),P(.52f*s,.066f,-.033f),Y*.047f);
                    Blade(iron,P(.32f*s,.04f,-.12f),P(.5f*s,.066f,.036f),P(.77f*s,-.017f,-.24f),Y*.022f);
                }
            }
            Begin("Fry under the wharf",P(-9,0,-105),InletMotion.Fry,range:32,fine:true);
            for(int i=0;i<22;i++)
            {
                V p=P(R(-.82f,.82f),R(-.42f,.23f),R(-1.53f,1.53f));
                Ball(0x6f8e8c,p,P(.022f,.034f,.12f),6,4);
                Blade(0x415e61,p-Z*.07f,p+P(0,.042f,-.166f),p+P(0,-.043f,-.166f),X*.009f);
            }
        }
    }
}
