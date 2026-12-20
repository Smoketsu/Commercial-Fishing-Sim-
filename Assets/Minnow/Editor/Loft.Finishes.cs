using System;
using System.Numerics;
using System.Threading.Tasks;
using static System.MathF;
using V=System.Numerics.Vector3;

namespace Minnow.Editor
{
    // Editor-only finish bake. The offline renderer reads these same pixels, normals and UVs.
    internal static class Finishes
    {
        public const string Tub="Resin";
        public const string Shell="Skin", House="House", Decking="Tread", Paper="Chart", Livery="Livery", Print="Marks", Fender="Buoy";
        public static string Map(string key)
        {
            if(key==Shell || key==House) return "Plating";
            if(key==Tub || key==Decking || key==Paper || key==Livery || key==Print || key==Fender) return key;
            return key=="30617B" ? "" : "Hardware";
        }
        public static (int,int) Size(string map) => map switch {
            Livery=>(1024,512), "Plating"=>(4096,1024), Decking=>(1024,2048), Fender=>(1024,512), _=>(1024,1024)
        };

        // Boat-space mapping is baked at rest, including the loose and moving parts.
        public static Vector2 UV(string key,V p,V face)
        {
            V n=V.Abs(face);
            if(key==Tub)
            {
                float x=p.X-IceStation.X,z=p.Z-IceStation.Z;
                if(n.Y>n.X && n.Y>n.Z) return new Vector2(.5f+x,.5f+z*.72f);
                return new Vector2(.5f+(n.X>n.Z ? z:x)*.75f,p.Y);
            }
            if(key=="Helm") return new Vector2(.5f+p.X/.8064f,.5f+(p.Y-1.25f)/.3456f);
            if(key==Shell)
            {
                // Narrow horizontal returns on the transom need a separate projection.
                if(n.Y>.999f) return new Vector2((3.7f+p.X)/20,(p.Z+6.8f)/5);
                float u=p.Z+5.8f;
                if(p.Z>5) u+=.58f*(2.3f-Abs(p.X)); // develop the curve around the stem
                if(p.Z< -5.39f && n.Z>n.X) u=3.7f+p.X;
                return new Vector2(u/20,(p.Y+1.1f)/5);
            }
            if(key==House)
            {
                float u=n.Y>n.X && n.Y>n.Z ? p.X+17 : n.Z>n.X ? p.X+17.3f : p.Z+14.55f;
                float v=n.Y>n.X && n.Y>n.Z ? p.Z*.66f-.18f : p.Y;
                return new Vector2(u/20,(v+1.1f)/5);
            }
            if(key==Decking || key==Paper)
            {
                // Fold the chart and tread UVs over the thin edges, avoiding zero-length tangents.
                float x=p.X+(n.X>.99f ? p.Y : 0),z=p.Z+(n.Z>.99f ? p.Y : 0);
                if(key==Decking) return new Vector2((x+3)/6,(z+6)/12);
                if(n.X>.99f) x=p.X*.8f+.2f*(-.829f)+p.Y-1.065f;
                if(n.Z>.99f) z=p.Z*.8f+.2f*3.742f+p.Y-1.065f;
                return new Vector2(Sat((x+1.176f)/.694f),Sat((z-3.421f)/.642f));
            }
            Vector2 uv=n.Y>n.X && n.Y>n.Z ? new Vector2(p.X,p.Z) :
                n.X>n.Z ? new Vector2(p.Z,p.Y) : new Vector2(p.X,p.Y);
            return uv*.54f;
        }

        // c is authored in sRGB byte values, h is relief in millimetres.
        struct Coat
        {
            public V c;
            public float h,metal,smooth,ao;
            public Coat(V colour,float m,float s,float relief)
            { c=colour;metal=m;smooth=s;h=relief;ao=1; }
            public void Layer(float coverage,V tint,float m,float s,float relief=0)
            {
                float a=Sat(coverage);
                c=V.Lerp(c,tint,a);
                metal+=(m-metal)*a; smooth+=(s-smooth)*a; h+=relief*a;
            }
        }
        static float Sat(float a)=>Max(0,Min(1,a));
        static float Ramp(float a,float b,float x) {float t=Sat((x-a)/(b-a));return t*t*(3-2*t);}
        static float Hash(int x,int y)
        {
            unchecked
            {
                uint k=(uint)x*0x8da6b343u^(uint)y*0xd8163841u;
                k^=k>>16;k*=0x7feb352du;k^=k>>15;k*=0x846ca68bu;k^=k>>16;
                return (k>>8)*(1f/16777216);
            }
        }
        static float Noise(float u,float v)
        {
            int x=(int)Floor(u),y=(int)Floor(v);
            u-=x;v-=y;u*=u*(3-2*u);v*=v*(3-2*v);
            return (Hash(x,y)*(1-u)+Hash(x+1,y)*u)*(1-v)+(Hash(x,y+1)*(1-u)+Hash(x+1,y+1)*u)*v;
        }
        static float Field(float x,float y)=>Noise(x,y)*.46f+Noise(2.1f*x+19,2.1f*y)*.27f+
            Noise(4.34f*x,4.34f*y-31)*.17f+Noise(9*x,9*y)*.1f;
        static float Gap(float p,float pitch)=>Abs(p-pitch*Round(p/pitch));
        static float Sq(float x)=>x*x;
        static readonly V Salt=new V(224,223,211),Oxide=new V(94,61,38),Tar=new V(37,39,35);
        static Coat Plating(float u,float y)
        {
            bool cabin=u>15;
            float x=u-5.8f;
            float grain=Noise(u*207,y*205)-.5f;
            float sheet=Field(x*1.45f,y*2.5f)-.5f;
            float patina=Field(18*x,18*y)-.5f;
            float brush=Noise(4*x,193*y)-.5f;
            float drift=(Noise(x*6,y*8)-.5f)*.014f;
            float streak=Field(x*22+drift,y*1.3f)-.5f;
            float wear=patina+sheet*.64f+grain*.42f;
            float shade=sheet*103+patina*81+grain*40+brush*32+streak*92;
            var a=new Coat((cabin ? new V(173,175,171) : new V(142,149,150))+V.One*shade,
                .77f+patina*.4f,.58f+wear*.43f,grain*.27f+brush*.19f+patina*.65f+sheet*6);
            float seam=Gap(x,.9083333f);
            float sheer=.56f+.39f*Sat((x-1)/6.32f);
            float upper=cabin ? 2.42f : sheer;
            float belt=-.37f+.37f*Sq(Sat((x-1)/6.32f));
            if(!cabin)
            {
                // Broken stripe, dock abrasion and anti-foul band.
                float strip=Abs(y-belt-.059f);
                float scrape=Field(x*2,y*87)+grain*.21f;
                float enamel=Ramp(.061f,.055f,strip)*Ramp(-.36f,-.14f,wear-.13f*strip/.06f);
                a.Layer(enamel,new V(220,78,24)+V.One*(shade*.69f),.085f,.45f,.26f);
                a.Layer(Ramp(-.7f,-.738f,y+wear*.08f),new V(37,47,47)+V.One*shade*.52f,.2f,.58f);
                float water=y+.681f+sheet*.253f+patina*.15f+grain*.071f;
                a.Layer(Ramp(.179f,.012f,Abs(water))*.88f,new V(81,77,51)+V.One*shade,.24f,.67f,.68f);
                a.Layer(Ramp(.055f,0,Abs(water-.066f))*Ramp(-.18f,.14f,wear),Salt,.13f,.32f,.45f);
                float fender=Min(Abs(x+4.15f),Abs(x-.71f));
                float black=Ramp(.32f,.04f,fender+wear*.15f)*Ramp(.61f,.22f,Abs(y+.14f));
                a.Layer(black*(.65f+brush),Tar,.09f,.46f);
                float hit=Ramp(.67f,.82f,scrape)*Ramp(.54f,.14f,Abs(y+.19f));
                a.Layer(hit,new V(188,185,172)+V.One*shade,.76f,.72f,-.53f);
                // Vertical weld beads and burnish to either side.
                a.Layer(Ramp(.032f,.006f,seam)*.56f,new V(82,83,80),.61f,.54f);
                // Overlapping weld ripples follow the actual frame pitch. The narrow
                // ground shoulders stay brighter than the surrounding sheet.
                float ripple=.5f+.5f*Cos((y+seam*.55f)*314+1.7f*patina);
                float bead=Ramp(.012f,.004f,seam+grain*.003f-ripple*.002f);
                a.Layer(bead,new V(175,175,165)+V.One*(shade*.52f+34*ripple),.76f,.67f,1.55f+ripple*.96f);
                float weld=Abs(y-belt-.217f);
                a.Layer(Ramp(.016f,.004f,weld+patina*.012f),new V(154,155,149)+V.One*shade,.74f,.61f,1.14f);
            }
            // Mineral veil and narrow runs below the cap, window sill and dissimilar fixings.
            float drop=cabin && y<1.09f ? 1.09f-y : upper-y;
            float tracks=Field((x+drift*.48f)*54,y*2.74f);
            float chalk=wear*.37f+tracks*.64f+streak*.33f+.29f*Ramp(.89f,0,drop);
            a.Layer(Ramp(.51f,.83f,chalk)*.89f,Salt,.04f,.25f,.39f);
            float dist=cabin ? Gap(x-.26f,1.17333f) : seam;
            float run=Abs(dist+drift+.009f*patina);
            float age=Hash((int)Round(cabin ? (x-.26f)/1.17333f : x/.908333f),17);
            float depth=Ramp(.33f+age*1.02f,.02f,drop+patina*.38f)*(.25f+.69f*age);
            float drip=Ramp(.098f,.004f,run+wear*.076f)*depth;
            a.Layer(drip*(.57f+tracks),Oxide+V.One*shade*.45f,.07f,.26f,.52f);
            a.Layer(Ramp(.023f,.003f,run)*depth*1.35f,new V(142,78,37)+V.One*shade,.12f,.32f,.33f);
            if(!cabin)
            {
                // Drainage follows the physical mouths rather than an unrelated repeat.
                float port=10;
                for(int i=0;i<Loft.Drains;i++) port=Min(port,Abs(x-Loft.Ports[i]));
                float drops=Ramp(.028f,-.014f,y)*Ramp(-.66f,-.14f,y+wear*.24f);
                float wet=drops*Ramp(.197f,.132f,port+drift+wear*.047f);
                a.Layer(wet*.67f,a.c*.61f,.42f,.85f);
                float tail=Abs(port-.147f+drift);
                a.Layer(drops*Ramp(.048f,.004f,tail+patina*.04f),Oxide+V.One*shade,.09f,.37f,.25f);
                a.Layer(drops*Ramp(.011f,.002f,Abs(port-.187f)+drift)*.58f,Salt,.05f,.25f,.28f);
            }
            a.Layer(Ramp(.35f,.53f,wear)*.66f,Salt,.25f,.32f,.29f);
            a.Layer(Ramp(-.33f,-.58f,wear)*.71f,Oxide,.13f,.28f,-.48f);
            a.ao=1-.39f*Ramp(.095f,.016f,Abs(drop))-.14f*drip;
            a.c*=a.ao;
            return a;
        }

        static Coat Deck(float x,float z)
        {
            float grit=Noise(162*x,163*z)-.5f;
            float fleck=Field(25*x,25*z)-.5f;
            float patch=Field(2*x,2*z)-.5f;
            float wear=patch+fleck*.81f+grit*.41f;
            float lane=Ramp(.93f,.15f,Abs(x)+patch*.75f);
            float joint=Min(Gap(z+.24f,1.37f),Gap(x+.58f,1.16f));
            float edge=Min(2.19f-Abs(x),z+5.39f);
            float hatch=Abs(Max(Abs(x)-.52f,Abs(z+3.33f)-.50f));
            float muck=Ramp(.4f,.06f,Min(edge,hatch)+wear*.23f);
            float wet=Ramp(.11f,.26f,wear*.4f+patch*.57f+edge*(-.06f)+.12f);
            float scrape=Ramp(.7f,.83f,Field(67*x+17*z,2*z)+grit*.18f);
            float value=29*lane+65*grit+96*fleck+141*patch-36*muck-32*wet;
            var a=new Coat(new V(78,91,89)+V.One*value,.23f,.34f+wet*.52f+.19f*lane+fleck*.5f,grit*1.31f+fleck*.96f);
            float grip=Max(0,1-Min(Sq(Gap(x+z,.102f)/.014f)+Sq(Gap(x-z,.102f)/.043f),
                Sq(Gap(x+z+.051f,.102f)/.043f)+Sq(Gap(x-z+.051f,.102f)/.014f)));
            a.Layer(grip*.78f,new V(153,157,151)+V.One*value*.5f,.72f,.59f,1.65f);
            a.Layer(scrape*.81f,new V(145,150,144),.68f,.63f,-.61f);
            a.Layer(Ramp(.051f,.007f,joint+fleck*.045f)*.67f,Oxide,.22f,.42f);
            a.Layer(Ramp(.012f,.004f,joint),Tar,.08f,.43f,-2);
            a.Layer(Ramp(-.18f,-.48f,wear)*muck,Oxide,.18f,.51f);
            a.ao=1-.36f*muck;
            return a;
        }
        static Coat RubberFloat(float u,float v)
        {
            // Worn red elastomer with a chalked shoulder, dark neck and dock transfer.
            float grain=Noise(906*u,440*v)-.5f;
            float bloom=Field(u*16,v*7)-.5f;
            float grit=Field(u*101,v*42)-.5f;
            float drag=Field(u*11+v*4,v*166)+grain*.19f;
            float rub=Ramp(.32f,.045f,Abs(u-.51f)+bloom*.24f)*Ramp(.41f,.12f,Abs(v-.43f));
            float low=Ramp(.21f,.05f,v+grit*.12f+bloom*.14f);
            var a=new Coat(new V(203,63,32)+V.One*(bloom*57+grit*35+grain*28),.016f,
                .44f+.18f*bloom+.22f*grit,grain*.24f+grit*.31f);
            a.Layer(.34f*Ramp(.1f,.73f,v)*Ramp(-.32f,.32f,bloom+.31f*grain),new V(238,162,112),.01f,.27f);
            a.Layer(rub*Ramp(.51f,.72f,drag+bloom*.32f),Tar,.014f,.34f,-.36f);
            a.Layer(rub*Ramp(.67f,.79f,drag),Salt,.016f,.28f,-.48f);
            a.Layer(low*.68f,new V(67,54,29)+V.One*(grit*80),.01f,.59f);
            a.Layer(Ramp(.81f,.43f,v)*.53f,a.c*.82f,.01f,.77f);
            a.Layer(Ramp(.898f,.905f,v),new V(29,41,51)+V.One*(grit*48+grain*22),.025f,.38f);
            return a;
        }

        // Vertical UV is height in metres. Wear follows the mouldings and
        // stays localized under the latch plates, lip and corner rails.
        static Coat Resin(float u,float v)
        {
            float grain=Noise(382*u,431*v)-.5f, cloud=Field(u*11,v*13)-.5f;
            float z=Abs(u-.5f)/.75f;
            var a=new Coat(new V(15,106,107)+V.One*(grain*23+cloud*57),.015f,.32f,.14f*grain);
            float exposed=Ramp(.43f,.76f,v+cloud*.12f);
            a.Layer(.48f*exposed,new V(105,173,166),0,.23f);
            float wear=Ramp(.41f,.59f,z)+Ramp(.03f,0,Abs(v-.506f));
            float streak=Field(u*82,v*210+u*42);
            a.Layer(wear*Ramp(.54f,.81f,streak+grain*.2f),new V(165,199,180),0,.53f,-.21f);
            float salt=Ramp(.03f,.001f,Min(Abs(v-.553f),Abs(v-.121f))+grain*.018f);
            a.Layer(salt*Ramp(.27f,.74f,streak),Salt,0,.17f,.19f);
            float dirt=Ramp(.102f,.024f,Abs(z-.379f))*Ramp(.4f,.62f,v+cloud*.06f);
            a.Layer(dirt*.75f,new V(30,49,42),.03f,.45f);
            a.ao=1-.33f*dirt;
            return a;
        }
        static Coat Hardware(float u,float v)
        {
            float p=Field(u*6,v*6)-.5f,n=Field(u*58,v*58)-.5f;
            float grit=Noise(u*491,v*503)-.5f;
            float score=Ramp(.74f,.88f,Field(8*u,269*v)+grit*.19f);
            float hue=213+p*52+n*76+grit*37+score*37;
            return new Coat(new V(hue,hue-3,hue-7),.69f+.65f*n+.36f*p,.49f+.26f*p+.31f*n+.28f*score,
                .14f*grit+.23f*n-.24f*score+.52f*p);
        }
        static Coat Chart(float u,float v)
        {
            float sea=Field(u*3.25f,v*3.25f)+.23f*(u-v);
            V tint=sea>.60f ? new V(207,185,123) : sea>.53f ? new V(134,180,174) : new V(228,224,195);
            if(Gap(sea,.071f)<.002f) tint*=.62f;
            if(Min(Gap(u,.125f),Gap(v,.125f))<.0014f) tint*=.67f;
            if(Noise(u*93,v*103)>.953f) tint*=.52f;
            float d=Sqrt(Sq(u-.71f)+Sq(v-.32f));
            if(Abs(d-.143f)<.002f || Abs(d-.116f)<.001f || (d<.144f && Gap(Atan2(u-.71f,v-.32f),PI/24)<.008f)) tint=new V(110,56,54);
            return new Coat(tint,0,.24f,0);
        }

        public sealed class Maps
        {
            public readonly int Width,Height;
            public readonly byte[] Colour,Mask,Normal;
            public Maps(string key)
            {
                (Width,Height)=Size(key);
                int count=Width*Height;
                Colour=new byte[count*4]; Mask=new byte[count*4]; Normal=new byte[count*4];
                float[] relief=new float[count];
                Parallel.For(0,Height,j=>{
                    float v=(j+.5f)/Height;
                    for(int i=0;i<Width;i++)
                    {
                        float u=(i+.5f)/Width;
                        Coat a=key switch {
                            "Plating"=>Plating(20*u,5*v-1.1f),
                            Decking=>Deck(6*u-3,12*v-6), Paper=>Chart(u,v),
                            Fender=>RubberFloat(u,v), Tub=>Resin(u,v), _=>Hardware(u,v)
                        };
                        int pixel=i+j*Width;
                        relief[pixel]=a.h;
                        Write(Colour,pixel,a.c,255);
                        Write(Mask,pixel,new V(a.metal,a.ao,1)*255,a.smooth*255);
                    }
                });
                float span=key=="Plating" ? 20 : key==Decking ? 6 : 1.85f;
                float slope=Width/(2000*span);
                Parallel.For(0,Height,j=>{
                    for(int i=0;i<Width;i++)
                    {
                        int k=i+j*Width;
                        float dx=relief[Math.Max(k-1,j*Width)]-relief[Math.Min(k+1,(j+1)*Width-1)];
                        float dy=relief[Math.Max(k-Width,0)]-relief[Math.Min(k+Width,count-1)];
                        Write(Normal,k,(V.Normalize(new V(dx*slope,dy*slope,1))+V.One)*127.5f,255);
                    }
                });
            }
            static byte Byte(float x)=>(byte)Max(0,Min(255,x+.5f));
            static void Write(byte[] data,int k,V value,float alpha)
            {
                data[4*k]=Byte(value.X);data[4*k+1]=Byte(value.Y);
                data[4*k+2]=Byte(value.Z);data[4*k+3]=Byte(alpha);
            }
        }
    }
}
