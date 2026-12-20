using System;
using static System.MathF;
using V=System.Numerics.Vector3;
using M=Minnow.RodMotion;

namespace Minnow.Editor
{
    internal sealed partial class Loft
    {
        internal static System.Numerics.Vector2 GearInk(System.Numerics.Vector2 p)
            =>new System.Numerics.Vector2(p.X*4-3,p.Y*4);
        internal const float GearUVScale=.5f;
        const string Carbon="182831",Eva="232629",Brass="E7AA46",Chrome="BCCCD1",
            Azure="16A4AA",Lime="CADE76",Gum="ED7032",Palm="AF3B20",Oilskin="EFA72A";
        public static (float metal,float gloss) GearFinish(string key)=>key switch
        {
            Chrome or Brass => (.92f,.79f), Carbon => (.53f,.67f), Eva => (0,.22f),
            Gum or Palm or Oilskin => (0,.42f), Azure => (.35f,.67f),
            Silver => (.26f,.62f), Flank or Pearl or Scale or Ink or Jade => (.47f,.77f), _ => (.06f,.54f)
        };
        Loft(Action<Loft> build)
        {
            build(this);
            foreach(var g in Parts.Values) g.Prepare();
        }
        public static Loft Tackle()=>new Loft(g=>{
            g.RodHardware();
            g.DeckGloves();
            g.Mackerel();
            g.FloatAndSpray();
            g.FeedingKit();
            g.Tray();
            for(int n=0;n<6;n++) g.Locker(n);

        });

        // A flush lid over a below-deck hold. Leave a real gap for a recessed bail.
        void Locker(int index)
        {
            Start("Hold "+(index+1));
            Bevel(Eva,0,-.005f,0,.597f,.015f,.597f,.006f);
            foreach(int s in Sides)
            {
                Bevel(Jade,0,.005f,s*.171f,.566f,.019f,.225f,.007f);
                Bevel(Jade,s*.209f,.005f,0,.148f,.019f,.119f,.006f);
                Pipe(Chrome,P(s*.108f,.007f,-.01f),P(s*.147f,.007f,-.01f),.007f,6);
                Bevel(Carbon,.232f*s,.015f,-.228f,.069f,.009f,.082f,.004f);
                Box(Brass,.232f*s,.02f,-.228f,.043f,.007f,.021f);
                Pipe(Chrome,P(.172f*s,.014f,.259f),P(.248f*s,.014f,.259f),.01f,8);
                for(int i=0;i<3;i++) Box(Scale,s*(.159f+i*.041f),.015f,.143f,.012f,.004f,.128f);
            }
            Pipe(Chrome,P(-.113f,.01f,-.01f),P(.113f,.01f,-.01f),.011f,10);
            Bevel(Ink,0,.016f,.166f,.179f,.005f,.147f,.002f);
            InkFace(Ink,P(0,.0185f,.166f),X*.0875f,Z*.0715f,772+42*index,388,34,32);
            InkFace(Jade,P(0,.0145f,-.171f),X*.276f,Z*.1055f,772,428,110,42);
        }

        void Tray()
        {
            Start("Tray");
            Bevel(Ink,0,-.051f,0,.56f,.019f,.68f,.008f);
            foreach(int s in Sides)
            {
                Bevel(Scale,.27f*s,-.004f,0,.02f,.094f,.68f,.009f);
                Bevel(Scale,0,-.004f,.33f*s,.55f,.094f,.02f,.009f);
                Bevel(Jade,.271f*s,.041f,0,.03f,.014f,.69f,.006f);
                Bevel(Jade,0,.041f,.331f*s,.54f,.014f,.03f,.006f);
                for(int j=-3;j<=3;j++)
                    Bevel(Ink,.282f*s,-.004f,j*.083f,.012f,.08f,.025f,.005f);
            }
            // Fold-flat lifting ears on the two short ends. Handle centres stay
            // inside the two ice wells and below the closed lid.
            foreach(int s in Sides)
            {
                Bevel(Ink,0,.006f,s*.346f,.24f,.058f,.012f,.005f);
                Pipe(Chrome,P(-.098f,.014f,s*.363f),P(.098f,.014f,s*.363f),.009f,8);
                foreach(int j in Sides)
                    Pipe(Jade,P(j*.099f,.014f,s*.34f),P(j*.099f,.014f,s*.365f),.014f,8);
                for(int j=-2;j<=2;j++) Box(Scale,.087f*j,-.041f,0,.009f,.002f,.604f);
            }
            Start("TrayCap");
            Bevel(Scale,0,.049f,0,.566f,.012f,.689f,.005f);
            foreach(int s in Sides)
            {
                for(int i=1;i<=3;i++) Bevel(Jade,0,.055f,s*i*.084f,.472f,.007f,.026f,.003f);
                Box(Brass,s*.281f,.022f,0,.014f,.067f,.091f);
            }
            InkFace(Scale,P(0,.055f,0),X*.278f,Z*.3395f,891,428,84,60);
            Start("Flakes");
            var rng=new System.Random(447);
            float R()=>(float)rng.NextDouble();
            for(int i=0;i<147;i++)
            {
                float a=R()*PI;
                V u=P(Cos(a),0,Sin(a));
                Beam(i%3==0 ? White:Pearl,P(.446f*(R()-.5f),-.026f+.023f*R(),.566f*(R()-.5f)),
                    u*.017f+Y*.008f,Y*.017f-u*.008f,V.Cross(u,Y)*.023f);
            }
        }

        void RodHardware()
        {
            Start("Seat");
            void Collar(string colour,float z,float end,float r,float top=-1)
                =>Pipe(colour,Z*z,Z*end,r,20,top);
            Collar(Carbon,-.333f,M.Fore,.012f,.0105f);
            Collar(Eva,-.335f,-.226f,.022f,.018f);
            Collar(Brass,-.23f,-.225f,.019f);
            Collar(Eva,-.135f,.047f,.021f,.017f);
            Collar(Brass,-.141f,-.135f,.021f);
            Collar(Carbon,.046f,.117f,.019f,.016f);
            Collar(Chrome,.102f,.115f,.019f);
            Collar(Eva,.117f,.269f,.021f,.018f);
            Collar(Brass,.265f,.274f,.019f);
            Collar(Azure,.277f,.298f,.012f);
            for(int i=0;i<8;i++)
                Collar(i==6 ? Brass:Eva,.065f+i*.004f,.067f+i*.004f,.019f);
            for(int i=0;i<11;i++)
                Hoop(Carbon,Z*(.126f+.012f*i),X,Y,.0207f-.00023f*i,.00065f,16);
            // Swept foot, gearbox, spindle, drag stack and exposed braid.
            Pipe(Carbon,P(0,-.01f,.051f),P(0,-.066f,.034f),.01f,12,.013f);
            Pipe(Chrome,P(-.008f,-.013f,.051f),P(-.008f,-.066f,.034f),.004f);
            Pipe(Carbon,P(0,-.088f,.009f),P(0,-.087f,.105f),.012f,16,.031f);
            V hub=M.Axle-X*M.Axle.X;
            Pipe(Carbon,hub-X*.029f,hub+X*.029f,.029f,20);
            foreach(int s in Sides)
            {
                Hoop(Brass,hub+X*(.029f*s),Y,Z,.022f,.0018f);
                Pipe(Chrome,hub+X*(.03f*s),hub+X*(.038f*s),.014f,16,.009f);
                Pipe(Eva,hub+X*(.037f*s),hub+X*(.044f*s),.009f,12,.007f);
            }
            void Disc(string c,float z,float d,float r)=>Pipe(c,M.Drum+Z*z,M.Drum+Z*(z+d),r,28);
            Disc(Carbon,-.033f,.033f,.033f);
            Disc(Brass,-.003f,.008f,.036f);
            Disc(Azure,.005f,.036f,.031f);
            for(int i=0;i<10;i++) Disc(i%3==0 ? Lime:Chrome,.006f+i*.0034f,.00078f,.0314f);
            Disc(Brass,.041f,.004f,.035f);
            Disc(Carbon,.045f,.006f,.03f);
            Disc(Chrome,.051f,.005f,.021f);
            Disc(Eva,.056f,.008f,.012f);
            Pipe(Lime,M.Drum+Z*.063f,Z*M.Fore-Y*M.Guide(0),.0012f,6);
            Start("Rotor");
            Hoop(Chrome,-Z*.021f,X,Y,.036f,.0026f);
            foreach(int s in Sides)
            {
                Pipe(Carbon,P(.035f*s,0,-.021f),P(.045f*s,0,.035f),.006f,10,.004f);
                Pipe(Brass,P(.04f*s,0,.035f),P(.049f*s,0,.035f),.008f,12);
            }
            V Bail(int i)=>P(.045f*Cos(PI*i/16),-.026f*Sin(PI*i/16),.035f+.045f*Sin(PI*i/16));
            for(int i=0;i<16;i++) Pipe(Chrome,Bail(i),Bail(i+1),.0019f,8);
            Start("Crank");
            V elbow=P(-.045f,.05f,0);
            Pipe(Brass,V.Zero,elbow,.009f,10,.006f);
            Pipe(Chrome,elbow,M.Handle-X*.024f,.005f);
            Pipe(Eva,M.Handle+X*.022f,M.Handle-X*.024f,.013f,12,.016f);
            Pipe(Brass,M.Handle-X*.024f,M.Handle-X*.028f,.011f);
            for(int i=0;i<M.Sections;i++)
            {
                Start("Blank"+i);
                float r=.0105f-.0008f*i, len=M.Section;
                Collar(i==1 || i==8 ? Azure:Carbon,-.001f,len+.001f,r,r-.0008f);
                Collar(i==9 ? Stripe:Brass,len-.024f,len-.019f,r+.0005f);
                Collar(Carbon,len-.018f,len,r+.0004f);
                V eye=M.Eye(i);
                float radius=.004f+.008f*Pow(1-i*.1f,2);
                Hoop(Chrome,eye,X,Y,radius,.00145f,14);
                foreach(int s in Sides)
                    Pipe(Chrome,Z*(len-.017f)-Y*(r*.72f),eye+X*radius*s,.00135f,6);
                Pipe(Lime,-Y*M.Guide(i),eye,.00098f,6);
            }
        }

        // Palm pads and separate curled digits. The forearms articulate clear of the reel.
        void DeckGloves()
        {
            Start("Right");
            Bevel(Gum,.035f,-.007f,-.01f,.057f,.079f,.116f,.021f);
            for(int j=0;j<4;j++)
            {
                float z=.026f-.024f*j;
                V a=P(.039f,-.021f,z),b=P(.003f,-.036f,z),c=P(-.029f,-.018f,z),d=P(-.029f,.009f,z);
                Pipe(Gum,a,b,.015f,8,.013f);
                Pipe(Gum,b,c,.014f,8,.012f);
                Pipe(Palm,c,d,.012f,8,.010f);
            }
            Pipe(Gum,P(.043f,.013f,-.034f),P(.006f,.039f,-.006f),.023f,9,.018f);
            Pipe(Gum,P(.008f,.039f,-.007f),P(-.024f,.026f,.028f),.018f,9,.014f);
            Start("Left");
            Bevel(Gum,-.038f,-.006f,-.004f,.067f,.083f,.088f,.022f);
            for(int j=0;j<4;j++)
            {
                float x=.026f-.021f*j;
                Pipe(Gum,P(x-.023f,-.017f,-.016f),P(x,-.027f,.018f),.013f,9,.012f);
                Pipe(Palm,P(x,-.027f,.018f),P(x,.008f,.027f),.012f,9,.011f);
            }
            Pipe(Gum,P(-.032f,.017f,-.017f),P(.006f,.026f,-.014f),.02f,9,.016f);
            Pipe(Gum,P(.006f,.026f,-.014f),P(.014f,.02f,.013f),.016f,9,.014f);
            Start("Sleeve");
            Pipe(Gum,V.Zero,Z*.093f,.041f,12,.054f);
            Pipe(Palm,Z*.084f,Z*.099f,.057f,12);
            Pipe(Eva,Z*.098f,Z*.14f,.053f,12,.059f);
            Pipe(Oilskin,Z*.127f,Z*.56f,.069f,12,.096f);
            Pipe(White,Z*.165f,Z*.19f,.074f,12,.076f);
            Pipe(Oilskin,Z*.208f,Z*.255f,.082f,12,.078f);
        }

        const string Silver="DCF5F6",Flank="99C9CC",Pearl="E4E9DC",Scale="427D94",Ink="123350",Jade="389D9E";
        // Nose at zero. Lofts meet at the tail stock, with a narrow overlap for yaw.
        void Mackerel()
        {
            float[] length={0,.014f,.033f,.055f,.082f,.11f,.14f,.175f,.207f,M.TailJoint,
                .264f,.295f,.324f,M.FinJoint,.354f};
            float[] depth={.003f,.012f,.022f,.031f,.038f,.043f,.045f,.044f,.04f,.034f,
                .027f,.019f,.010f,.006f,.005f};
            float Radius(float u)
            {
                for(int j=1;j<length.Length;j++)
                    if(u<=length[j]) return depth[j-1]+(depth[j]-depth[j-1])*(u-length[j-1])/(length[j]-length[j-1]);
                return .005f;
            }
            V Skin(float u,float a,float bias=0)
            {
                float r=Radius(u)+bias;
                return P(r*.73f*Sin(a),r*Cos(a)-.004f+u*.012f,-u);
            }
            void PartOfFish(int first,int last)
            {
                for(int k=first;k<last;k++)
                for(int j=-16;j<16;j++)
                {
                    float a=j*PI/16,b=(j+1)*PI/16,h=Cos((a+b)/2);
                    string colour=h>.81f ? Ink:h>.56f ? Scale:h>.36f ? Jade:h>.30f ? Flank:h>-.29f ? Silver:Pearl;
                    float u=length[k],v=length[k+1];
                    Panel(colour,P(Sin(a),h,0),Skin(u,a),Skin(v,a),Skin(v,b),Skin(u,b));
                    if(k==first) Tri(colour,Z,-Z*u,Skin(u,a),Skin(u,b));
                    if(k+1==last) Tri(colour,-Z,-Z*v,Skin(v,a),Skin(v,b));
                }
                foreach(int s in Sides)
                {
                    // Dark broken bars sweep aft over the shoulders, stopping above the lateral line.
                    for(int j=0;j<18;j++)
                    {
                        float u=.085f+.0133f*j;
                        if(u<length[first] || u>=length[last]) continue;
                        V StripePoint(int k,int edge)
                        {
                            float t=k/12f;
                            float d=u+.004f*Sin(t*8+j*1.19f)+t*.004f+edge*(.006f-.004f*t);
                            return Skin(d,s*t*(1.25f+.14f*Sin(j*4)),.00085f);
                        }
                        for(int k=0;k<12;k++)
                            Panel(Ink,Y+X*s,StripePoint(k,0),StripePoint(k,1),StripePoint(k+1,1),StripePoint(k+1,0));
                    }
                }
            }
            void Blade(V a,V b,V c)
            {
                foreach(int s in Sides) Tri(Scale,X*s,a,b,c);
                Pipe(Ink,a,b,.0017f,6,.00038f);
                Pipe(Jade,c,b,.0012f,6,.00032f);
            }
            Start("Mackerel");
            PartOfFish(0,9);
            // Round off the joint inside the rear section so a hard flick cannot expose a slit.
            for(int j=-16;j<16;j++)
            {
                float a=j*PI/16,b=(j+1)*PI/16;
                string c=Cos(a)>.4f ? Scale:Cos(a)>-.29f ? Silver:Pearl;
                Panel(c,P(Sin(a),Cos(a),0),Skin(M.TailJoint,a),Skin(.255f,a,-.001f),
                    Skin(.255f,b,-.001f),Skin(M.TailJoint,b));
            }
            Blade(P(0,.035f,-.107f),P(0,.068f,-.154f),P(0,.038f,-.167f));
            foreach(int s in Sides)
            {
                V eye=P(s*.017f,.002f,-.04f);
                Pipe(Ink,eye-X*s*.005f,eye+X*s*.004f,.0108f,20);
                Pipe(Brass,eye+X*s*.004f,eye+X*s*.0047f,.0092f,20);
                Pipe(Eva,eye+X*s*.0047f,eye+X*s*.0055f,.0068f,16);
                Pipe(White,eye+Y*.003f+X*s*.0055f,eye+Y*.003f+X*s*.006f,.002f,8);
                for(int i=0;i<10;i++)
                {
                    V Gill(int j)=>Skin(.073f+.007f*Sin(.31f*j),s*(.82f+.168f*j),.00065f);
                    Pipe(Scale,Gill(i),Gill(i+1),.00128f,7);
                }
                Pipe(Ink,P(0,-.005f,.0004f),P(.016f*s,-.011f,-.034f),.00115f,7);
                Blade(P(.027f*s,-.003f,-.082f),P(.045f*s,-.023f,-.148f),P(.026f*s,-.016f,-.089f));
            }
            Start("Peduncle",-Z*M.TailJoint);
            PartOfFish(9,14);
            foreach(int s in Sides)
            {
                Blade(P(0,.022f*s,-.252f),P(0,.038f*s,-.284f),P(0,.015f*s,-.299f));
                for(int i=0;i<5;i++)
                {
                    float u=.296f+i*.009f;
                    Blade(P(0,Radius(u)*s,-u),P(0,(Radius(u)+.004f)*s,-u-.008f),P(0,Radius(u+.009f)*s,-u-.009f));
                }
            }
            Start("Fork",-Z*M.FinJoint);
            foreach(int s in Sides)
            {
                V tip=P(0,s*.052f,-.409f);
                Blade(-Z*.333f,tip,-Z*.373f);
                for(int i=1;i<=4;i++)
                    Pipe(Jade,-Z*.348f,V.Lerp(-Z*.373f,tip,i/5f),.0011f,6,.00035f);
            }
        }
        void FloatAndSpray()
        {
            Start("Float");
            Pipe(Eva,-Y*.136f,Y*.151f,.007f);
            Pipe(White,-Y*.091f,Y*.01f,.016f,16,.052f);
            Pipe(Stripe,Y*.01f,Y*.083f,.052f,16,.016f);
            Pipe(Lime,Y*.085f,Y*.159f,.011f);
            Pipe(Stripe,Y*.16f,Y*.21f,.015f);
            Start("Foam");
            StartSpray(false);
            Start("Spray");
            StartSpray(true);
        }
        void StartSpray(bool drops)
        {
            for(int i=0;i<28;i++)
            {
                float a=i*2.4f;
                V d=X*Cos(a)+Z*Sin(a),t=Z*Cos(a)-X*Sin(a);
                V p=d*(.53f+.29f*Sin(4.82f*i));
                if(drops)
                {
                    p+=Y*(.3f+.24f*Sin(i*1.7f));
                    Pipe(i%3==0 ? Flank:White,p,p+.025f*d+.046f*Y,.015f,5,.004f);
                }
                else
                {
                    p=d*(.89f+.08f*Cos(4.8f*i));
                    Pipe(i%4==0 ? Flank:White,p-.08f*t,p+.10f*t,.024f,6,.011f);
                }
            }
        }
    }
}
