using static System.MathF;
using V=System.Numerics.Vector3;

namespace Minnow.Editor
{
    public sealed partial class InletArt
    {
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
            // Detailed models, drawn at every distance. Each part's pivot is the middle of the body, which Core/Inlet.cs moves.
            for(int i=0;i<3;i++)                          // i: 0 and 1 are the porpoises, 2 the whale.
            {
                int body=Begin(i==2?"Minke":"Harbour porpoise "+i,default,InletMotion.Back,i,range:i==2?660:240);
                Put(body,i==2?"MinkeWhale":"HarbourPorpoise",0,0,0);
                Begin("Flukes",default,InletMotion.Fluke,i,body);
                mesh.Bone="Flukes";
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
            for(int i=0;i<4;i++)                          // i: 0 and 1 swim, 2 and 3 stay on the bank.
            {
                int seal=Begin("Harbour seal "+i,i<2?default:Inlet.Shelf+(i==2?P(.86f,1.31f,2):P(.86f,1.365f,-2.1f)),
                    i<2?InletMotion.Seal:InletMotion.Rest,i,range:130);
                Put(seal,"HarbourSeal",0,-Inlet.SealMiddle,0);
                Begin("Head",default,InletMotion.Look,i,seal);
                mesh.Bone="Head";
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
