using System;
using static System.MathF;
using V=System.Numerics.Vector3;

namespace Minnow.Editor
{
    public sealed partial class InletArt
    {
        // The tidal band follows the physics radius. All lean starts above it.
        void Island(int id,float h,float drift,float taper)
        {
            var shore=InletShore.Land[id];
            int n=id==3?42:23;
            var prev=new V[n];
            for(int j=0;j<7;j++)
            {
                V[] ring=new V[n];
                for(int i=0;i<n;i++)
                {
                    float t=2*PI*i/n;
                    float y=j==0?-6:j==1?.17f:j==2?.42f:j==3?.74f:j==4?h*.54f:j==5?h*.9f:h;
                    float k=j<=3?1:1-taper*(j-3)/3;
                    if(j>3){y*=R(.91f,1.07f);k*=R(.87f,1.03f);}
                    float r=shore.X*k;
                    ring[i]=P(r*Cos(t)+drift*Max(0,(y-.8f)/h),y,r*Sin(t));
                }
                for(int i=0;i<n;i++)
                {
                    int k=(i+1)%n;
                    int c=j==1?0x394849:j==2?0xcac4aa:j==3?0x716e63:id==3?0xb5a182:0x686c69;
                    if(j>0)
                    {
                        Tri(Shade(c,R(.68f,1.08f)),prev[i],ring[i],ring[k]);
                        Tri(Shade(c,R(.76f,1.14f)),ring[k],prev[k],prev[i]);
                    }
                    if(j==6)Tri(Shade(id==0||id==3?0x78804c:0x988e71,R(.89f,1.04f)),ring[k],ring[i],Y*h);
                }
                prev=ring;
            }
        }
        void Coast()
        {
            Begin("Needle Point",Inlet.Light);
            Island(0,2.55f,0,.19f);
            Pole(white,Y*2,Y*12,2.1f,18,1.36f);
            Pole(iron,Y*11.95f,Y*12.33f,1.96f,18);
            Pole(iron,Y*12,Y*13.9f,1.13f,12);
            Pole(iron,Y*13.82f,Y*14.78f,1.55f,16,.16f);
            Pole(iron,Y*14.6f,Y*15.5f,.065f);
            for(int i=0;i<16;i++)
            {
                float u=PI*i/8;
                V p=P(Cos(u),0,Sin(u));
                Pole(iron,Y*12.2f+p*1.88f,Y*13.2f+p*1.88f,.042f,5);
                if(i%4==0)
                {
                    for(int j=0;j<3;j++)Box(glass,Y*(5+2.4f*j)+p*(1.89f-.18f*j),P(.52f,.88f,.2f),
                        System.Numerics.Quaternion.CreateFromAxisAngle(Y,PI/2-u));
                }
            }
            Loop(iron,Y*13.2f,X*1.88f,Z*1.88f,.054f,16);
            B(iron,2,3.45f,0,.24f,2.16f,1.18f);
            Shed(P(-2,2.16f,5.35f),5.3f,7,3.3f,red,red,true);
            for(int i=0;i<6;i++)Fir(P(-7,2,-3+i*1.5f),R(3,6));
            Begin("Needle • single flash",Inlet.Light+Y*13.23f,InletMotion.Flash,glow:true);
            Pole(0xffdc91,-Y*.48f,Y*.48f,1.17f,12);
            Begin("Sisters • inshore",Inlet.Short);Island(1,10,-2.4f,.54f);
            Begin("Sisters • offshore",Inlet.Tall);Island(2,15,3.3f,.57f);
            Begin("Kettle • beach",InletShore.Land[3].Center);
            Island(3,3.2f,4,.43f);
            for(int i=0;i<58;i++)
            {
                float a=R(0,PI*2),d=R(0,12);
                Fir(P(5+d*Cos(a),1.9f,d*Sin(a)),R(5,15));
            }
            // A hauled cedar dory with paired strakes, thwarts and a broken oar.
            shift=P(-13.5f,1.57f,6);angle=.34f;
            B(teal,0,0,0,1.23f,.38f,3.8f);
            for(int s=-1;s<=1;s+=2)
            {
                B(teal,s*.69f,.26f,0,.16f,.57f,3.9f);
                B(white,s*.69f,.56f,0,.17f,.08f,4);
                Pole(salt,P(s*.68f,.54f,1.9f),P(0,.7f,2.67f),.09f);
                Tri(teal,P(0,.7f,2.67f),P(s*.68f,0,1.9f),P(s*.68f,.54f,1.9f));
                B(wood,0,.42f,s*.86f,1.4f,.08f,.32f);
            }
            Pole(wood,P(-.24f,.54f,-1),P(.63f,.65f,1.3f),.042f);
            Begin("Kettle • tide pool",Inlet.Shelf);
            Rock(P(1.17f,0,.12f),1.72f,.95f,3.82f);
            Begin("Kettle • wrack",InletShore.Land[3].Center,range:110,fine:true);
            for(int i=0;i<52;i++)
            {
                float a=R(2.43f,3.9f);
                Ball(Shade(wood,R(.5f,1)),P(18.4f*Cos(a),1.08f,18.4f*Sin(a)),P(.25f,.15f,.41f),6,3);
            }
            Begin("Net Loft Row • granite wall",P(-30,0,-96));
            B(0x64665d,-53.5f,-1.28f,-13.5f,107,5,97);
            for(int k=0;k<3;k++)
            for(int i=0;i<48;i++) B(Shade(0x867f70,R(.72f,1.19f)),0,.03f+k*.46f,i*2-61,.18f,.42f,1.94f);
            for(int row=0;row<4;row++)
            {
                float x=-11-row*13,y=1.2f+row*3.45f;
                if(row>0)B(0x727654,-(107-x-6)/2,y*.5f-.24f,-13.5f,107+x+6,y,95-row*2);
                for(int i=0;i<8;i++)
                {
                    if(row==1 && i==4) continue;
                    float z=-52+i*11.1f+R(-.8f,.8f);
                    int[] walls={0xd8d6c5,0x9c4936,0xd2b677,0x61777a,0xb6ad96,0xdddccf};
                    Shed(P(x+R(-1,1),y-.38f,z),R(6.6f,9),R(8,10),row==0?4.4f:R(5.8f,8.2f),
                        walls[(i+row*3)%6],(i+row)%5==0?rust:0x374651,row==0);
                }
            }
            for(int i=0;i<190;i++)
            {
                float x=R(-99,-57),z=R(-58,30);
                Fir(P(x,9,z),R(8,22));
            }
            for(int i=0;i<30;i++)Fir(P(R(-52,-15),2+(i%3)*2,R(-54,27)),R(9,17));
            for(int i=0;i<3;i++)for(int j=0;j<7;j++)
                Fir(P(-20-i*13,1+i*3.44f,29-j*1.3f),R(7,13));
            // Expose the granite cut and break the long utility wall up
            // with scrub, boulders and firs at both ends of the settlement.
            for(int side=-1;side<=1;side+=2)
            for(int i=0;i<26;i++)
            {
                float x=-3.2f-3.98f*i;
                float h=Min(12,2.6f+Max(0,-x-13)*.225f);
                float z=side==1?31:-58;
                Rock(P(x,0,z),2.85f,h,3.45f,0,7);
                Fir(P(x,h*.86f,z),R(3.2f,9));
            }
            Begin("Municipal tank",Inlet.Tank);
            for(int i=0;i<6;i++)
            {
                V p=P(Cos(i*PI/3),0,Sin(i*PI/3));
                Pole(iron,p*3,p*2.4f+Y*12,.17f);
                Pole(iron,p*3+Y*3,-p*2.4f+Y*11,.09f);
            }
            Pole(teal,Y*11,Y*16,3.12f,18);
            Pole(iron,Y*16,Y*17.45f,3.46f,18,.12f);
            for(int i=0;i<4;i++)Loop(salt,Y*(11.2f+i*1.5f),X*3.13f,Z*3.13f,.065f,18);
            Begin("Shore power",P(-30,0,-96),range:195,fine:true);
            for(int i=0;i<7;i++)
            {
                V p=P(-2,0,-55+i*14);
                Pole(wood,p,p+Y*9,.14f);
                Box(wood,p+Y*8.4f,P(2,.18f,.2f));
                if(i==6)break;
                for(int j=0;j<8;j++)foreach(int s in new[]{-1,1})
                {
                    V Wire(int k)=>p+P(s*.78f,8.55f-.78f*Sin(k*PI/8),k*1.75f);
                    Pole(iron,Wire(j),Wire(j+1),.023f,4);
                }
            }
        }
    }
}
