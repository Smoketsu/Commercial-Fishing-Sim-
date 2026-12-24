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
            Livery=>(1024,512), "Plating"=>(4096,2048), Decking=>(2048,4096), Fender=>(1024,512), _=>(1024,1024)
        };

        // The plating sheet, in metres. The hull's side lies along the top, y -1.1 to 1.0. The wheelhouse lies under it.
        // Wide, High: size of the sheet. Low: its lowest y. HouseLow: where the wheelhouse's deck level lies.
        // SideAt: z at the left edge of its side walls. AftAt, FrontAt, RoofAt: middle of those faces. RoofFit: how much the roof is shortened to fit.
        const float Wide=14.6f,High=4.85f,Low=-3.85f,HouseLow=-3.8f,SideAt=.68f,AftAt=5.7f,FrontAt=8.8f,RoofAt=11.95f,RoofFit=.6f;
        const float DeckWide=4.8f,DeckLong=13.1f,DeckMid=.95f;         // The deck sheet, metres, and the z of its middle. It reaches the foredeck.
        static Vector2 Sheet(float u,float y)=>new Vector2(u/Wide,(y-Low)/High);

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
                if(n.Y>.999f) return Sheet(3.7f+p.X,p.Z+5.7f);
                float u=p.Z+5.8f;
                if(p.Z>5) u+=.58f*(2.3f-Abs(p.X)); // develop the curve around the stem
                if(p.Z< -5.39f && n.Z>n.X) u=3.7f+p.X;
                return Sheet(u,p.Y);
            }
            if(key==House)
            {
                // Sides, aft wall, windshield wall and roof each have their own part of the sheet, so none repeats another's stains.
                if(n.Y>n.X && n.Y>n.Z) return Sheet(RoofAt+p.X,HouseLow+.04f+(p.Z-.5f)*RoofFit);
                if(n.Z>n.X) return Sheet((p.Z<2 ? AftAt : FrontAt)+p.X,HouseLow+p.Y);
                return Sheet(p.Z-SideAt,HouseLow+p.Y);
            }
            if(key==Decking || key==Paper)
            {
                // Fold the chart and tread UVs over the thin edges, avoiding zero-length tangents.
                float x=p.X+(n.X>.99f ? p.Y : 0),z=p.Z+(n.Z>.99f ? p.Y : 0);
                if(key==Decking) return new Vector2((x+DeckWide/2)/DeckWide,(z-DeckMid)/DeckLong+.5f);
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
        const float Grime=.6f;                                        // See Plating.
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
        // One texel of the welded aluminium. u, y: metres on the plating sheet, see Sheet.
        // It is bare metal: broad cloudy oxide, a fine horizontal grain, thin dirt under every ledge and a few rust runs from steel fixings.
        static Coat Plating(float u,float y)
        {
            bool cabin=y<-1.15f,roof=cabin && u>FrontAt+1.52f;
            bool aft=cabin && !roof && u<AftAt+1.5f && u>AftAt-1.5f,front=cabin && !roof && !aft && u>FrontAt-1.6f;
            // x: metres along the wall. Along z from amidships on the hull and sides, athwartships on the other faces.
            float x=!cabin ? u-5.8f : roof ? u-RoofAt : aft ? u-AftAt : front ? u-FrontAt : u+SideAt;
            if(cabin) y-=HouseLow;
            float grain=Noise(u*283,y*283)-.5f;
            float cloud=Field(u*.9f+3,y*1.1f)-.5f;
            float bloom=Field(u*5.3f,y*6.1f+7)-.5f;
            float speck=Field(u*41,y*41)-.5f;
            float brush=Noise(u*7,y*260)-.5f;
            float wear=bloom*.7f+speck*.5f+cloud*.35f;
            float shade=cloud*38+bloom*34+speck*24+grain*13+brush*13;
            var a=new Coat((cabin ? new V(186,189,186) : new V(163,170,172))+new V(shade,shade,shade*.96f),
                .50f+bloom*.3f+speck*.2f,.52f+cloud*.2f-bloom*.22f+speck*.24f+grain*.1f,brush*.10f+speck*.22f+cloud*3.2f);
            // Dark pits and long shallow scratches.
            a.Layer(Ramp(.29f,.38f,speck+bloom*.25f)*.5f,new V(92,95,92),.45f,.3f,-.12f);
            float scratch=Ramp(.79f,.86f,Field(u*2.1f,y*97)+grain*.05f)*Ramp(-.05f,.25f,bloom);
            a.Layer(scratch*.55f,new V(205,208,204),.9f,.66f,-.10f);

            float sheer=.56f+.39f*Sat((x-1)/6.32f);
            float upper=cabin ? 2.42f : sheer;
            float belt=-.37f+.37f*Sq(Sat((x-1)/6.32f));
            float drop=roof ? 9 : cabin && y<1.09f ? 1.09f-y : upper-y;     // metres under the ledge that water drips from
            if(!cabin)
            {
                Weld(ref a,Gap(x,.9083333f),y,shade,speck,.85f);
                Weld(ref a,Abs(y-belt-.217f),x,shade,speck,.6f);
                // Painted stripe with chipped edges, then boot top and anti-fouling.
                float strip=Abs(y-belt-.059f);
                float chip=Ramp(.17f,.24f,wear+.10f*strip/.06f);
                float enamel=Ramp(.0605f,.0585f,strip)*(1-chip);
                a.Layer(enamel,new V(206,76,30)+V.One*(shade*.55f),.03f,.46f,.16f);
                a.Layer(Ramp(-.7f,-.712f,y+speck*.02f),new V(38,47,49)+V.One*shade*.6f,.05f,.34f,.1f);
                float water=y+.681f+cloud*.16f+bloom*.10f;
                a.Layer(Ramp(.17f,.02f,Abs(water)+speck*.05f)*.8f,new V(77,75,50)+V.One*shade*.9f,.06f,.42f,.4f);
                a.Layer(Ramp(.045f,0,Abs(water-.10f)+speck*.05f)*Ramp(-.1f,.2f,bloom)*.7f,Salt,.05f,.3f,.25f);
                float fender=Min(Abs(x+4.15f),Abs(x-.71f));
                float black=Ramp(.36f,.05f,fender+bloom*.2f)*Ramp(.55f,.2f,Abs(y+.14f));
                a.Layer(black*(.42f+brush*.5f+bloom*.4f),Tar,.09f,.4f);
                // Dock rash along the bilge: bright, level scores.
                float rash=Ramp(.63f,.74f,Field(u*1.7f,y*71)+grain*.09f)*Ramp(.42f,.12f,Abs(y+.13f));
                a.Layer(rash*.8f,new V(190,193,190)+V.One*shade*.4f,.86f,.64f,-.3f);
            }
            else if(roof) Weld(ref a,Gap(x,1.05f),y,shade,speck,.5f);
            else
            {
                Weld(ref a,Abs(y-1.03f),x,shade,speck,.45f);                 // the coaming's top edge
                if(!aft && !front) Weld(ref a,Gap(x-.42f,1.1733f),y,shade,speck,y<1.09f ? .5f:0);
            }

            if(!roof)
            {
                // Grime: how dirty the walls look as a whole, 0 clean to 1 neglected. The layers below scale with it.
                // smear: soft upright streaks, a hand wide. fine: thinner ones inside them. fall: fades them out down the wall.
                float smear=Field(u*4.6f,y*.55f+11)-.5f,fine=Field(u*19,y*1.3f+23)-.5f;
                float fall=Ramp(cabin ? 1.25f:1.5f,.05f,drop);
                a.Layer(Ramp(-.07f,.17f,smear+fine*.55f+bloom*.25f)*fall*.80f*Grime,new V(84,82,72)+V.One*shade*.5f,.25f,.30f,.05f);
                a.Layer(Ramp(.06f,.22f,fine-smear*.6f+speck*.35f)*fall*.75f*Grime,Salt,.06f,.24f,.12f);
                a.Layer(Ramp(.02f,.26f,smear*.7f+cloud+bloom*.4f)*.30f*Grime,new V(112,84,62)+V.One*shade*.5f,.2f,.28f);
            }
            // Thin grey runs of dirt and chalk below the ledge, each with its own length.
            float lane=u*23+(Noise(u*3,y*5)-.5f)*.7f;
            int id=(int)Floor(lane);
            float side=Abs(lane-id-.5f)*2,own=Hash(id,cabin ? 5:3);
            float length=(.12f+.75f*own*own)*(cabin ? .9f:.75f);
            float run=Ramp(1,.1f,side)*Ramp(length,length*.15f,drop)*Ramp(.18f,.85f,own)*Ramp(-.3f,.12f,bloom+cloud)*Ramp(-.01f,.015f,drop);
            a.Layer(run*.62f,own>.55f ? new V(88,87,78) : Salt,.3f,.34f,.05f);
            a.Layer(Ramp(.11f,0,drop)*Ramp(-.02f,.004f,drop)*(.45f+speck),new V(86,87,80),.3f,.3f);

            // Rust starts at steel fixings: near the hull's frames, and at the window corners on the house. Few of them, no two alike.
            // pitch: metres between fixings. from: where the first one is. age: 0 new, 1 rusty. reach: length of its run.
            // Each run is three threads that wander and thin out, so it never looks ruled.
            float pitch=!cabin ? .9083333f : aft ? .8f : front ? .94667f : 1.17333f;
            float from=!cabin ? .11f : aft ? .21f : front ? .47334f : 1.01f;
            int fixing=(int)Round((x-from)/pitch),kind=cabin ? aft ? 43 : front ? 29 : 71 : 17;
            float age=Hash(fixing,kind),far=x-from-pitch*fixing-(Hash(fixing,kind+1)-.5f)*(cabin ? .05f:.5f);
            float drip=0;
            // A broad brown bloom round each rusty fixing, thinning downward.
            float halo=roof ? 0 : Ramp(.10f,.0f,Abs(far)+bloom*.06f)*Ramp(.5f*age,.0f,drop+speck*.1f)*Ramp(-.01f,.005f,drop)*Ramp(.35f,.9f,age);
            a.Layer(halo*.6f,new V(132,104,76)+V.One*shade*.6f,.2f,.32f);
            if(!roof && age>.15f)
                for(int i=0;i<3;i++)
                {
                    float h=Hash(fixing*3+i,kind+2),reach=(.10f+.80f*(age-.15f))*(i==0 ? 1.2f : .3f+.7f*h);
                    float thread=Abs(far-(i==0 ? 0 : (h-.5f)*.05f)-(Noise(i*9+fixing,drop*7)-.5f)*.02f*Sat(drop*6));
                    float thin=(i==0 ? .010f:.005f)*(1-.6f*Sat(drop/reach));
                    drip=Max(drip,Ramp(thin*1.9f,thin*.4f,thread+speck*.006f)*Ramp(reach,reach*.25f,drop+bloom*.16f)*Ramp(-.01f,.005f,drop)*(i==0 ? 1:.65f));
                }
            a.Layer(drip*.8f,new V(134,88,54)+V.One*shade*.5f,.12f,.3f,.1f);
            a.Layer(drip*drip*Ramp(.3f,0,drop)*.6f,new V(98,58,34),.1f,.26f,.1f);

            if(!cabin)
            {
                // Drainage follows the physical mouths rather than an unrelated repeat.
                float port=10;
                for(int i=0;i<Loft.Drains;i++) port=Min(port,Abs(x-Loft.Ports[i]));
                float below=Ramp(.02f,-.02f,y)*Ramp(-.68f,-.2f,y+bloom*.2f);
                float wet=below*Ramp(.19f,.13f,port+bloom*.06f);
                a.Layer(wet*.5f,a.c*.68f,.5f,.8f);
                a.Layer(below*Ramp(.022f,.002f,Abs(port-.15f-(Noise(u*5,y*11)-.5f)*.03f)+speck*.02f)*Ramp(-.6f,-.05f,y+bloom*.5f)*.5f,new V(120,80,52)+V.One*shade*.5f,.1f,.35f,.15f);
            }
            if(roof)
            {
                // Rain dries in flat grey patches and gulls leave their mark.
                a.Layer(Ramp(-.02f,.22f,cloud+bloom*.5f)*.4f,new V(120,124,118),.4f,.28f,.05f);
                a.Layer(Ramp(.71f,.76f,Field(u*3.1f+50,y*3.4f))*Ramp(-.2f,.1f,speck)*.8f,new V(222,222,210),0,.2f,.3f);
            }
            a.ao=1-.42f*Ramp(.075f,.0f,Abs(drop))-.12f*run;
            a.c*=a.ao;
            return a;
        }
        // A weld bead with its scorched edges. off: metres from its middle. along: metres along it. strong: how much it shows, 0 to 1.
        static void Weld(ref Coat a,float off,float along,float shade,float speck,float strong)
        {
            if(off>.05f || strong<=0) return;
            a.Layer(Ramp(.045f,.010f,off+speck*.012f)*.42f*strong,new V(104,100,92)+V.One*shade*.5f,.6f,.44f);
            float ripple=.5f+.5f*Cos((along+off*.6f)*560);               // one scale of the bead every 11 mm
            float bead=Ramp(.0085f,.0055f,off);
            a.Layer(bead*strong,new V(158,161,158)+V.One*(shade*.4f+26*ripple-10),.8f,.56f,(1.1f+ripple*.5f)*strong);
        }

        // One texel of the chequer-plate deck. x, z: metres from amidships.
        // Raised lozenges, worn bright where people walk, over dark grime. Plates meet in welds.
        static Coat Deck(float x,float z)
        {
            float grit=Noise(283*x,281*z)-.5f;
            float fleck=Field(31*x,31*z)-.5f;
            float patch=Field(1.7f*x+9,1.7f*z)-.5f;
            float bloom=Field(6*x,6*z+5)-.5f;
            float wear=patch*.8f+bloom*.7f+fleck*.4f;
            // walked: 1 on the paths down the middle and through the door, 0 along the bulwarks.
            float walked=Sat(Ramp(1.75f,.35f,Abs(x)+patch*.9f)*(.75f+bloom));
            float joint=Min(Gap(z+.24f,1.37f),Gap(x+.58f,1.16f));
            float edge=Min(2.19f-Abs(x),z+5.39f);
            float hatch=Abs(Max(Abs(x)-.52f,Abs(z+3.33f)-.50f));
            float muck=Ramp(.26f,.0f,Min(edge,hatch)+wear*.3f);
            float wet=Ramp(.05f,.16f,patch*.7f+bloom*.35f-walked*.08f);
            float value=grit*15+fleck*26+bloom*30+patch*38-20*muck;
            var a=new Coat(new V(86,94,95)+V.One*value,.42f,.34f+fleck*.2f+wet*.2f,grit*.2f+fleck*.25f);
            // Lozenges 34 by 11 mm, alternately along either diagonal, 1.6 mm high.
            const float cell=.0305f;
            int i=(int)Floor(x/cell),j=(int)Floor(z/cell);
            float px=x-(i+.5f)*cell,pz=z-(j+.5f)*cell;
            float turn=((i+j)&1)==0 ? .70710678f:-.70710678f;
            float along=(px+pz*Sign(turn))*.70710678f,across=(pz-px*Sign(turn))*.70710678f;
            float body=Sq(along/.0168f)+Sq(across/.0058f);
            float rise=Ramp(1,.45f,body);
            float polish=rise*Sat(.28f+.72f*walked+fleck*.7f+bloom*.5f);
            a.h+=rise*1.6f;
            a.Layer(rise*.35f,new V(122,129,129)+V.One*value*.5f,.6f,.45f);
            a.Layer(polish*.7f,new V(178,184,183)+V.One*value*.4f,.86f,.63f);
            a.Layer((1-rise)*Ramp(2.6f,1.05f,body)*(.35f+.2f*muck),new V(48,52,50),.2f,.25f);       // dirt packed round each lozenge
            a.Layer(muck*Ramp(-.05f,.2f,bloom+fleck*.5f)*.45f,new V(92,76,55)+V.One*value*.5f,.1f,.22f,.2f);
            a.Layer(Ramp(.055f,.012f,joint+fleck*.03f)*.34f,new V(98,84,68)+V.One*value*.4f,.3f,.35f);
            Weld(ref a,joint,x+z,value,fleck,.45f);
            float scrape=Ramp(.75f,.82f,Field(53*x+13*z,2*z)+grit*.08f);
            a.Layer(scrape*(.25f+rise*.5f),new V(190,194,192),.9f,.66f,-.1f);
            a.ao=1-.28f*muck-.12f*(1-rise)*Ramp(2.6f,1.05f,body);
            a.c*=a.ao;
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
                            "Plating"=>Plating(Wide*u,High*v+Low),
                            Decking=>Deck(DeckWide*(u-.5f),DeckMid+DeckLong*(v-.5f)), Paper=>Chart(u,v),
                            Fender=>RubberFloat(u,v), Tub=>Resin(u,v), _=>Hardware(u,v)
                        };
                        int pixel=i+j*Width;
                        relief[pixel]=a.h;
                        Write(Colour,pixel,a.c,255);
                        Write(Mask,pixel,new V(a.metal,a.ao,1)*255,a.smooth*255);
                    }
                });
                float span=key=="Plating" ? Wide : key==Decking ? DeckWide : 1.85f;
                float tall=key=="Plating" ? High : DeckLong;             // Metres from the sheet's bottom to its top.
                float slope=Width/(2000*span),rise=key=="Plating" || key==Decking ? Height/(2000*tall) : slope; // Relief in mm to steepness, across and up.
                Parallel.For(0,Height,j=>{
                    for(int i=0;i<Width;i++)
                    {
                        int k=i+j*Width;
                        float dx=relief[Math.Max(k-1,j*Width)]-relief[Math.Min(k+1,(j+1)*Width-1)];
                        float dy=relief[i+Math.Max(j-1,0)*Width]-relief[i+Math.Min(j+1,Height-1)*Width];
                        Write(Normal,k,(V.Normalize(new V(dx*slope,dy*rise,1))+V.One)*127.5f,255);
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
