using static System.MathF;
using V=System.Numerics.Vector3;
using Q=System.Numerics.Quaternion;

namespace Minnow.Editor
{
    public sealed partial class InletArt
    {
        void Tote(V p)
        {
            Box(blue,p+Y*.18f,P(.56f,.36f,.73f));
            Box(0x1c4a64,p+Y*.36f,P(.5f,.025f,.67f));
            Box(0x439ac2,p+Y*.32f,P(.63f,.065f,.8f));
            Box(white,p+Y*.2f+X*.285f,P(.02f,.085f,.22f));
            for(int s=-1;s<=1;s+=2)Box(iron,p+P(.285f,.26f,s*.22f),P(.02f,.046f,.126f));
        }
        void Lettering(string text,V start,float a)
        {
            // Five by seven painted stencil, reading right along +Z from offshore.
            string chars="GUL INETFCSO-P";
            string[] glyphs={"0e11101711110e","1111111111110e","1010101010101f","00000000000000",
                "0e04040404040e","11191915131311","1f10101e10101f","1f040404040404","1f10101e101010",
                "0f10101010100f","0f10100e01011e","0e11111111110e","0000001f000000","1e11111e101010"};
            foreach(char ch in text)
            {
                string mask=glyphs[chars.IndexOf(ch)];
                for(int j=0;j<7;j++)
                {
                    int bits=System.Convert.ToInt32(mask.Substring(j*2,2),16);
                    for(int i=0;i<5;i++)if((bits&(16>>i))!=0)
                        Box(white,start+P(0,-j*a,i*a),P(.037f,a*1.015f,a*1.015f));
                }
                start+=Z*6*a;
            }
        }
        void Wharf()
        {
            Begin("Co-op • pack house",Harbor.Berth);
            B(0x504941,-23.25f,-1.85f,0,13.5f,5,34);
            for(int i=0;i<3;i++) Shed(P(-23.2f,.64f,(i-1)*9.5f),9.3f,11.5f,5.5f,
                i==0?0x796b5d:i==1?0x917e64:0x8d8f80,teal,true);
            B(0x183335,-17.1f,2.47f,0,.46f,3.75f,5.1f);
            B(teal,-16.84f,5.21f,0,.24f,1.72f,13.1f);
            B(white,-16.71f,6,0,.05f,.064f,13);
            Lettering("GULL INLET CO-OP",P(-16.69f,5.6f,-5.86f),.124f);
            B(iron,-16.81f,3.9f,0,.22f,.17f,5.65f);
            for(int i=0;i<8;i++)B(0x605a50,-16.56f,-.16f,i*4.4f-15.4f,.3f,2.7f,.4f);
            Begin("Cold store • shutter",P(-16.76f,.67f,-96),InletMotion.Door);
            for(int i=0;i<19;i++)B(Shade(0x879493,R(.91f,1)),0,.09f+i*.17f,0,.12f,.164f,4.8f);
            Begin("Yard lamps",Harbor.Berth,InletMotion.Lamps,glow:true);
            for(int i=-2;i<=2;i++)Ball(0xffbd63,P(-16.55f,3.76f,i*5),P(.22f,.13f,.24f));
            int dock=Begin("Buyer • landing",Harbor.Berth,InletMotion.Buyer,range:350);
            for(int i=0;i<144;i++)B(Shade(wood,R(.77f,1.19f)),-14,.68f,-16.88f+i*.236f,4.98f,.044f,.225f);
            for(int i=-6;i<=6;i++)
            {
                float z=i*2.51f;
                Pole(wood,P(-11.76f,-1,z),P(-11.76f,1.38f,z),.206f,10);
                Pole(iron,P(-11.76f,.34f,z),P(-11.76f,.73f,z),.215f,10);
                Pole(salt,P(-11.76f,1.36f,z),P(-11.76f,1.4f,z),.209f,10);
                if(i%2==0)Loop(iron,P(-11.48f,.57f,z),Z*.38f,Y*.38f,.109f);
            }
            B(ochre,-14.1f,1.45f,8,1.38f,1.5f,1.6f);
            Pole(ochre,P(-14,1,8),P(-14,6.4f,8),.35f,10,.22f);
            Pole(ochre,P(-14,5,8),P(-11.97f,9.55f,4),.24f,8,.144f);
            Pole(iron,P(-14,6.4f,8),P(-11.97f,9.55f,4),.043f);
            Pole(iron,P(-14,2.3f,8),P(-12.88f,7.6f,5.8f),.12f);
            Pole(iron,P(-11.97f,9.55f,4),P(-11.97f,7,4),.025f);
            Ball(ochre,P(-11.97f,6.9f,4),P(.19f,.27f,.18f));
            Begin("Tag line",P(-11.97f,6.9f,4),InletMotion.Cable,parent:dock);
            Pole(iron,V.Zero,-Y*2.64f,.02f);
            Loop(ochre,-Y*2.84f,Z*.14f,Y*.2f,.047f);
            Begin("Scale and ice",default,parent:dock,range:125);
            B(iron,-14.4f,.81f,2.15f,1.56f,.2f,1.21f);
            B(0xadb2a8,-14.4f,.958f,2.15f,1.55f,.096f,1.2f);
            Pole(iron,P(-15,.7f,2.7f),P(-15,2.04f,2.7f),.063f);
            B(white,-15,2,2.7f,.23f,.41f,.6f);
            B(iron,-14.876f,2,2.7f,.036f,.29f,.43f);
            Pole(0x879999,P(-17.1f,3.54f,3.75f),P(-15.41f,1.74f,3.75f),.315f,9);
            for(int i=0;i<3;i++)
            {
                B(salt,-15,.75f,-6+i*.43f,1.88f,.14f,.12f);
                if(i==0)for(int k=0;k<5;k++)B(wood,-15.78f+k*.39f,.86f,-5.64f,.3f,.1f,1.36f);
            }
            for(int i=0;i<5;i++)
            {
                for(int j=0;j<2;j++)Tote(P(-15.42f+j*.74f,.91f+i*.33f,-5.6f));
                Pole(white,P(-16.42f,1.61f,5+i*.39f),P(-16.42f,2.06f,5+i*.39f),.135f);
                Pole(red,P(-16.42f,2,5+i*.39f),P(-16.42f,2.26f,5+i*.39f),.14f,8,.074f);
            }
            Begin("Hose • ropes • fasteners",default,parent:dock,range:58,fine:true);
            for(int i=0;i<6;i++)
            {
                Loop(0x305454,P(-16.43f+i*.044f,1.8f,-3),Y*.48f,Z*.37f,.034f);
                Loop(salt,P(-12.6f,.75f+i*.056f,10),X*.36f,Z*.46f,.037f);
            }
            Ball(0x584740,P(-15,.706f,-3.2f),P(1.28f,.009f,.59f));
            for(int i=-4;i<=4;i++)for(int s=-1;s<=1;s+=2)
            {
                float z=i*3.65f+s*.12f;
                B(rust,-11.49f,.48f,z,.032f,.39f,.05f);
                Pole(iron,P(-11.56f,.62f,z),P(-11.41f,.62f,z),.044f);
            }
            for(int i=0;i<3;i++)
            {
                Begin("Empty stack "+i,P(-13,.72f,-5.5f-i),InletMotion.Stack,i,dock,100);
                for(int j=0;j<4;j++)Tote(Y*j*.33f);
            }
            Worker(0,dock);Worker(1,dock);
            Begin("Pennant",P(-14,6.4f,8),InletMotion.Flag,parent:dock);
            Tri(red,V.Zero,-Y*.44f,P(1.22f,-.26f,0));Tri(red,-Y*.44f,V.Zero,P(1.22f,-.26f,0));
            Boat();
        }
        void Boat()
        {
            int boat=Begin("Moss • coasting seiner",Inlet.Slip,InletMotion.Boat);
            for(int j=0;j<11;j++)
            {
                float z=-4.7f+j*.934f;
                float beam=Min(1.98f,2-.09f*Max(0,z-1)*Max(0,z-1));
                float y=Max(0,z-2)*.19f;
                B(0x18554d,0,.25f+y*.5f,z,beam*2,1.57f+y,.94f);
                B(white,0,.84f+y,z,beam*2+.03f,.13f,.95f);
                B(0x152834,0,1.09f+y,z,beam*2+.1f,.19f,.96f);
                B(wood,0,1.2f+y,z,beam*2-.27f,.055f,.96f);
            }
            B(white,0,2.18f,1.06f,3.24f,2.02f,3.23f);
            B(teal,0,3.27f,1.06f,3.56f,.24f,3.66f);
            for(int i=-1;i<=1;i++)
            {
                B(glass,1.64f,2.53f,1.06f+i,.06f,.89f,.87f);
                B(glass,i,2.53f,2.69f,.86f,.89f,.07f);
                B(glass,i,2.53f,-.58f,.86f,.89f,.07f);
            }
            B(0xb0b296,1.64f,1.64f,1.05f,.07f,.55f,1.7f);
            Pole(iron,P(0,3,1),P(0,7.8f,1),.11f,7,.055f);
            Pole(iron,P(-1.71f,6,1),P(1.71f,6,1),.078f);
            for(int s=-1;s<=1;s+=2)
            {
                Pole(iron,P(0,7.28f,1),P(1.72f*s,1.18f,-4.83f),.025f);
                Pole(iron,P(0,7.25f,1),P(0,1.71f,5),.022f);
                Loop(iron,P(1.96f,.81f,s*2.5f),Y*.4f,Z*.4f,.116f);
                Pole(salt,P(-1.82f,1.2f,s*4),P(-2.35f,1.38f,s*5.8f),.044f);
            }
            Pole(ochre,P(-1.53f,1.26f,-2.6f),P(-1.53f,4.55f,-2.6f),.1f);
            Pole(ochre,P(-1.53f,4.55f,-2.6f),P(0,4.55f,-2.6f),.1f);
            Begin("Moss • offload",default,InletMotion.Unload,parent:boat,range:140);
            Pole(iron,P(0,1.91f,-2.6f),P(0,4.55f,-2.6f),.022f);
            for(int side=-1;side<=1;side+=2)
                Pole(salt,P(0,2.38f,-2.6f),P(1.3f*side,1.61f,-2.6f),.028f);
            for(int i=0;i<4;i++)for(int j=0;j<2;j++)Tote(P(-1+i*.68f,1.23f+j*.34f,-2.6f));
        }
        void Worker(int id,int dock)
        {
            V p=id==0?P(-13.53f,.71f,-1):P(-13,.71f,10.85f);
            int bib=id==0?0xf2ae29:0x28435a,skin=id==0?0xc08159:0x835139;
            int legs=Begin(id==0?"Sol • weigh-in":"Mac • line tender",p,InletMotion.Worker,id,dock,100);
            for(int s=-1;s<=1;s+=2)
            {
                V foot=P(s*.17f,.15f,s*.105f);
                Box(iron,foot+Z*.08f,P(.21f,.26f,.4f));
                Pole(bib,foot,P(s*.145f,.86f,0),.136f,8,.155f);
            }
            int chest=Begin("Oilskin",Y*.79f,InletMotion.Lean,id,legs);
            Pole(bib,V.Zero,Y*.57f,.275f,9,.254f);
            Pole(iron,Y*.49f,Y*.61f,.24f);
            Ball(skin,P(0,.75f,.025f),P(.202f,.24f,.19f));
            Ball(0x53382b,P(0,.676f,.085f),P(.193f,.151f,.161f));
            Ball(skin,P(0,.763f,.204f),P(.054f,.058f,.079f));
            for(int s=-1;s<=1;s+=2)
            {
                B(iron,s*.081f,.81f,.202f,.043f,.043f,.023f);
                B(white,s*.135f,.36f,.22f,.064f,.32f,.032f);
            }
            Ball(id==0?rust:ochre,Y*.944f,P(.222f,.16f,.217f));
            Pole(id==0?rust:ochre,Y*.886f,Y*.965f,.23f,12);
            for(int s=-1;s<=1;s+=2)
            {
                Begin("Sleeve",P(s*.24f,1.24f,0),InletMotion.Sleeve,id*2+(s+1)/2,legs);
                Pole(bib,V.Zero,Z*.83f,.103f,8,.088f);
                Ball(iron,Z*.96f,P(.097f,.102f,.103f));
            }
            Begin(id==0?"Blue tote":"Working line",V.Zero,InletMotion.Load,id,legs);
            if(id==0)Tote(-Y*.32f);
            else
            {
                Pole(salt,-X*.44f,X*.44f,.038f);
                Loop(salt,-Y*.23f,X*.28f,Y*.255f,.036f);
                Loop(salt,-Y*.25f+Z*.048f,X*.24f,Y*.235f,.034f);
            }
        }
    }
}
