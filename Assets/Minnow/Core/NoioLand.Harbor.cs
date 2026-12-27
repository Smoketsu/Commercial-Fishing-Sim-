using System;
using System.Collections.Generic;
using System.Linq;
using static System.MathF;
using V=System.Numerics.Vector3;
using UV=System.Numerics.Vector2;

namespace Minnow
{
    // Everything built and planted round Noio Bay's pier, and the marks along the ways out. Simple shapes, all painted from one picture with a square for each color.
    // The pier's real buildings are a store and a restroom. The rest is what stands on such a pier, not a copy.
    public sealed partial class NoioLand
    {
        // A square of the picture. The order of Tints.
        enum Tone { White,Cream,Teal,Rust,Leafy,Cement,Wood,Tar,Glass,Rubber,Red,Green,Trunk,Frond,Dry,Shade,Bush,Metal,Hull,Blue,Yellow,Grey,Silver,Orange,Asphalt }
        const int Cells=5;                                    // Squares along one side of the picture.
        static readonly V[] Tints={
            new V(226,222,210),new V(214,196,158),new V(86,142,134),new V(132,66,46),new V(66,104,72),new V(150,146,136),new V(134,116,94),new V(66,56,46),
            new V(34,46,54),new V(28,28,29),new V(178,40,34),new V(28,112,62),new V(128,112,92),new V(58,94,38),new V(146,138,66),new V(26,50,24),new V(56,86,36),
            new V(150,154,158),new V(232,232,228),new V(38,84,132),new V(214,172,48),new V(158,160,158),new V(170,174,178),new V(214,96,40),new V(70,70,72)};

        // Where a lantern hangs, and the way it lights, for Floodlight.Quay. World metres.
        public readonly List<(V At,V Out)> Lamps=new List<(V At,V Out)>();
        Piece kit,glow;                                       // The piece being filled, and all lamp glass.

        // Marks along the dug ways: chart metres east and north, and whether it is red. Red stands to starboard of a boat that comes home.
        static readonly (float E,float N,bool Red)[] marks={
            (1452,444,true),(1448,356,false),(1130,484,true),(1130,396,false),(770,456,true),(772,366,false),(228,400,true),(298,340,false)};
        // Boats in the slips: chart metres, way of the bow in degrees from chart north, length in metres, and what kind.
        // Kind 0 is an open skiff, 1 a cabin boat, and 2 a wooden sampan, the old Hawaiian tuna boat.
        static readonly (float E,float N,float Bow,float Long,int Kind)[] moored={
            (34,252,180,6.2f,0),(44,253,180,7.4f,1),(54,252.5f,180,6.6f,0),(66,253.6f,180,8.6f,1),(80,252.6f,180,6.4f,0),(94,253.8f,180,9,1),
            (52,276,90,15,2),(84,276,90,13.5f,2),(74,224.5f,90,8.4f,1)};
        static readonly float[] poles={39,49,60,73,87,101};     // Piles between the slips, chart metres east. All stand on one line.
        const float PoleLine=259.5f;                            // Metres north of that line.
        // Outlines a hull or a swimmer stops at, for NoioBay.Land.
        public static V[][] Moored()=>moored.Select(b=>Box(b.E,b.N,b.Long/2,b.Long*.17f,90-b.Bow)).Concat(poles.Select(e=>Box(e,PoleLine,.15f,.15f,0))).ToArray();
        public static V[][] Marks()=>marks.Select(m=>Box(m.E,m.N,.3f,.3f,0)).ToArray();
        // Corners of a rectangle on the chart, counterclockwise. half, side: half its length and width. turn: degrees its length is turned from east to north.
        static V[] Box(float e,float n,float half,float side,float turn)
        {
            float c=Cos(turn*PI/180),s=Sin(turn*PI/180);
            V At(float x,float y)=>ChartedWater.P(e+x*c-y*s,n+x*s+y*c);
            return new[]{At(-half,-side),At(half,-side),At(half,side),At(-half,side)};
        }

        // Same pseudo random number, 0 to 1, for the same whole numbers.
        static float Dice(int a,int b){uint h=(uint)(a*374761393+b*668265263);h=(h^h>>13)*1274126177;return ((h^h>>16)&0xffffff)/16777216f;}
        static V At(float e,float n,float up)=>ChartedWater.P(e,n)+V.UnitY*up;

        // A flat triangle that is seen from the side that face points to.
        void Tri(Tone tone,V a,V b,V c,V face)
        {
            var p=tone==(Tone)(-1)?glow:kit;
            if(V.Dot(V.Cross(b-a,c-a),face)<0)(b,c)=(c,b);
            V n=V.Cross(b-a,c-a);
            if(n.LengthSquared()<1e-10f)return;                // No area.
            n=V.Normalize(n);
            V u=Abs(n.Y)>.9f?V.UnitX:V.Normalize(V.Cross(V.UnitY,n)),v=V.Cross(n,u); // Ways the picture runs on it.
            int cell=Math.Max(0,(int)tone);
            foreach(var q in new[]{a,b,c})
            {
                p.Points.Add(q);p.Normals.Add(n);
                float x=(V.Dot(q-a,u)/6+.5f),y=(V.Dot(q-a,v)/6+.5f); // One square of the picture is 6 m.
                p.Uv.Add(new UV((cell%Cells+.04f+.92f*Math.Clamp(x,0,1))/Cells,(cell/Cells+.04f+.92f*Math.Clamp(y,0,1))/Cells));
            }
        }
        void Quad(Tone tone,V a,V b,V c,V d,V face){Tri(tone,a,b,c,face);Tri(tone,a,c,d,face);}
        const Tone Light=(Tone)(-1);                           // Lamp glass instead of paint.
        // A block. foot: middle of its underside. x, z: half its length and width as directions. tall: height.
        void Block(Tone tone,V foot,V x,V z,float tall,bool under=false)
        {
            V up=V.UnitY*tall,a=foot-x-z,b=foot+x-z,c=foot+x+z,d=foot-x+z;
            Quad(tone,a,b,b+up,a+up,-z);Quad(tone,b,c,c+up,b+up,x);Quad(tone,c,d,d+up,c+up,z);Quad(tone,d,a,a+up,d+up,-x);Quad(tone,a+up,b+up,c+up,d+up,V.UnitY);
            if(under)Quad(tone,a,b,c,d,-V.UnitY);
        }
        // A round post from a to b. r, tip: radius at each end.
        void Post(Tone tone,V a,V b,float r,float tip,int sides=7,bool cap=true)
        {
            V way=V.Normalize(b-a),u=V.Normalize(V.Cross(way,Abs(way.Y)>.9f?V.UnitX:V.UnitY)),v=V.Cross(way,u);
            for(int i=0;i<sides;i++)
            {
                V Round(int k)=>u*Cos(2*PI*k/sides)+v*Sin(2*PI*k/sides);
                V p=Round(i),q=Round(i+1);
                Quad(tone,a+p*r,a+q*r,b+q*tip,b+p*tip,p+q);
                if(cap)Tri(tone,b,b+p*tip,b+q*tip,way);
            }
        }
        // Along and across for something turned turn degrees from east to north.
        static (V X,V Z) Turned(float turn)=>(new V(Cos(turn*PI/180),0,Sin(turn*PI/180)),new V(-Sin(turn*PI/180),0,Cos(turn*PI/180)));

        void Harbor()
        {
            Pieces.Add(glow=new Piece{Surface=SoundingArt.Lamp});
            Next();Berth();
            Next();
            House(26,299,12,5,3,90,Tone.Cream,Tone.Leafy,true);     // The store, with a porch over its tables.
            House(184,295.5f,4.5f,3.4f,2.7f,0,Tone.White,Tone.Rust,false); // The restroom, where the real one stands.
            House(20,214,8,4.5f,3,0,Tone.White,Tone.Teal,true);     // The harbor office.
            Shed(150,297,9,5);                                      // Open roof where the catch is landed.
            Yard();
            Next();Slips();
            Next();Planting();
            Next();foreach(var m in marks)Daymark(m.E,m.N,m.Red);
        }
        // Starts a new piece. Each corner of the harbor gets its own, so the game can skip those out of sight.
        void Next()=>Pieces.Add(kit=new Piece{Surface=Kit});
        // The crew's pier: rubbing piles and rubber along its face, bollards for the boat's lines, and lamps.
        void Berth()
        {
            void Pile(float e,float n){Post(Tone.Tar,At(e,n,-7),At(e,n,Deck+.35f),.17f,.16f);}
            for(float n=285;n<=315;n+=3.75f)Pile(213.9f,n);
            for(float e=134;e<=210;e+=6.3f){Pile(e,282.8f);if(e<166 || e>196)Pile(e,317.2f);}
            for(float e=104;e<=184;e+=8)Pile(e,325.8f);
            foreach(int end in new[]{-1,1})                         // Where ShipView ties the boat up.
            {
                V foot=At(213.24f,300+end*14,Deck);
                Block(Tone.Metal,foot,V.UnitX*.28f,V.UnitZ*.28f,.04f);Post(Tone.Yellow,foot,foot+V.UnitY*.44f,.13f,.152f,10);Post(Tone.Yellow,foot+V.UnitY*.44f,foot+V.UnitY*.52f,.2f,.17f,10);
            }
            for(float e=30;e<206;e+=.01f+5.5f)Block(Tone.Cement,At(e,283.3f,Deck),V.UnitX*1.2f,V.UnitZ*.09f,.17f); // Low curbs, with gaps for the rain.
            foreach(var (e,n,west) in new[]{(207f,287f,1),(207f,313f,1),(166f,287f,1),(118f,287f,1),(70f,287f,1),(30f,244f,-1),(104f,331f,1)})
            {
                V foot=At(e,n,Deck),head=foot+V.UnitY*6.4f,arm=V.UnitX*(west==1?1.5f:-1.5f);
                Block(Tone.Cement,foot,V.UnitX*.3f,V.UnitZ*.3f,.5f);Post(Tone.Metal,foot,head,.09f,.06f);Post(Tone.Metal,head,head+arm,.05f,.04f,5);
                Block(Tone.Grey,head+arm-V.UnitY*.06f,V.UnitX*.32f,V.UnitZ*.14f,.14f);
                V glass=head+arm-V.UnitY*.07f;Quad(Light,glass-V.UnitX*.26f-V.UnitZ*.1f,glass+V.UnitX*.26f-V.UnitZ*.1f,glass+V.UnitX*.26f+V.UnitZ*.1f,glass-V.UnitX*.26f+V.UnitZ*.1f,-V.UnitY);
                Lamps.Add((glass,arm/1.5f));
            }
        }
        // A one-storey island house with a low hip roof and wide eaves. e, n: middle. half, side: half its length and width. wall: height. porch: posts and an open front.
        void House(float e,float n,float half,float side,float wall,float turn,Tone paint,Tone roof,bool porch)
        {
            var (x,z)=Turned(turn);V m=At(e,n,Deck),y=V.UnitY;
            float back=porch?side*.35f:0;                           // How far the walls stand back from the open front.
            V core=m+z*back/2;float deep=side-back/2;
            Block(Tone.Cement,m,x*(half+.4f),z*(side+.4f),.14f);Block(paint,core+y*.14f,x*half,z*deep,wall);
            Block(Tone.Tar,core+y*.14f,x*(half+.03f),z*(deep+.03f),.35f); // Splash boards.
            float over=.9f,rise=side*.42f;V low=m+y*(wall+.14f-over*.3f);  // Eaves, and height of the ridge over them.
            V a=low-x*(half+over)-z*(side+over),b=low+x*(half+over)-z*(side+over),c=low+x*(half+over)+z*(side+over),d=low-x*(half+over)+z*(side+over);
            V p=low-x*(half-side*.8f)+y*(rise+over*.3f),q=low+x*(half-side*.8f)+y*(rise+over*.3f);
            Quad(roof,a,b,q,p,y-z);Quad(roof,c,d,p,q,y+z);Tri(roof,b,c,q,y+x);Tri(roof,d,a,p,y-x);
            Quad(Tone.White,a,b,c,d,-y);                            // The ceiling under the eaves.
            foreach(var (s,t) in new[]{(a,b),(b,c),(c,d),(d,a)})Quad(Tone.White,s-y*.16f,t-y*.16f,t,s,(s+t)/2-low); // Boards along the eaves.
            int panes=Math.Max(1,(int)(half/1.6f));                 // Windows along each long wall.
            for(int face=-1;face<=1;face+=2)for(int i=0;i<panes;i++)
            {
                V at=core+z*(deep+.02f)*face+x*(-half+(i+.5f)*2*half/panes)+y*1.15f;
                if(face<0 && i==panes/2){Door(at-y*1.01f,x,z*face);continue;}
                Pane(at,x,z*face);
            }
            foreach(int face in new[]{-1,1})Pane(core+x*(half+.02f)*face+y*1.15f,z,x*face);
            if(!porch)return;
            for(int i=0;i<=panes;i++)Post(Tone.White,m-z*(side+.2f)+x*(-half+i*2*half/panes)+y*.14f,m-z*(side+.2f)+x*(-half+i*2*half/panes)+y*wall,.09f,.09f,6,false);
            Quad(Light,low-z*(side-.2f)-x*.5f-y*.02f,low-z*(side-.2f)+x*.5f-y*.02f,low-z*(side-.5f)+x*.5f-y*.02f,low-z*(side-.5f)-x*.5f-y*.02f,-y); // The porch lamp.
        }
        // A window with its frame. at: middle of its sill, on the wall. x: along the wall. face: out of it.
        void Pane(V at,V x,V face)
        {
            x=V.Normalize(x);face=V.Normalize(face);V y=V.UnitY;
            Quad(Tone.White,at-x*.72f-y*.08f,at+x*.72f-y*.08f,at+x*.72f+y*1.13f,at-x*.72f+y*1.13f,face);
            at+=face*.02f;for(int k=0;k<2;k++)Quad(Tone.Glass,at+x*(-.64f+k*.66f),at+x*(-.02f+k*.66f),at+x*(-.02f+k*.66f)+y*1.05f,at+x*(-.64f+k*.66f)+y*1.05f,face);
        }
        void Door(V at,V x,V face)
        {
            x=V.Normalize(x);face=V.Normalize(face);V y=V.UnitY;
            Quad(Tone.White,at-x*.62f,at+x*.62f,at+x*.62f+y*2.2f,at-x*.62f+y*2.2f,face);at+=face*.02f;Quad(Tone.Teal,at-x*.5f,at+x*.5f,at+x*.5f+y*2.08f,at-x*.5f+y*2.08f,face);
        }
        // An open roof on posts, with fish boxes and a scale under it.
        void Shed(float e,float n,float half,float side)
        {
            V m=At(e,n,Deck),x=V.UnitX,z=V.UnitZ,y=V.UnitY;
            for(int i=0;i<4;i++)foreach(int s in new[]{-1,1}){V f=m+x*(-half+i*2*half/3)+z*side*s;Post(Tone.Wood,f,f+y*3.1f,.11f,.11f,6,false);}
            V l=m+y*3.1f,ridge=y*1.3f;float o=.8f;
            foreach(int s in new[]{-1,1})
            {
                V a=l-x*(half+o)+z*(side+o)*s-y*.2f,b=l+x*(half+o)+z*(side+o)*s-y*.2f;
                Quad(Tone.Rust,a,b,l+x*(half+o)+ridge,l-x*(half+o)+ridge,y+z*s);Quad(Tone.Wood,a-y*.05f,b-y*.05f,l+x*(half+o)+ridge-y*.05f,l-x*(half+o)+ridge-y*.05f,-y-z*s);
            }
            for(int i=0;i<4;i++)Block(Tone.Wood,l+x*(-half+i*2*half/3)-y*.2f,x*.07f,z*side,.18f,true);
            for(int i=0;i<9;i++)
            {
                var (u,v)=Turned(Dice(i,1)*14-7);V at=m+x*(-7+(i%5)*1.5f)+z*(i<5?2.6f:1.3f);
                Block(i%3==0?Tone.Blue:i%3==1?Tone.Hull:Tone.Orange,at,u*.55f,v*.4f,.62f);
                if(Dice(i,2)>.5f)Block(Tone.Hull,at+y*.64f,u*.55f,v*.4f,.5f);
            }
            Block(Tone.Metal,m+x*5.4f+z*2.4f,x*.6f,z*.4f,.9f);Post(Tone.Metal,m+x*5.4f+z*2.7f+y*.9f,m+x*5.4f+z*2.7f+y*1.6f,.04f,.04f,5);Block(Tone.White,m+x*5.4f+z*2.7f+y*1.6f,x*.2f,z*.05f,.26f);
            V lamp=l-y*.26f;Quad(Light,lamp-x*.6f-z*.08f,lamp+x*.6f-z*.08f,lamp+x*.6f+z*.08f,lamp-x*.6f+z*.08f,-y);Lamps.Add((lamp,-z));
        }
        // Fuel, ice, tables, trucks and gear left about, on asphalt with painted bays and grass between.
        void Yard()
        {
            V x=V.UnitX,z=V.UnitZ,y=V.UnitY;
            // A thin sheet on the slab, in tiles of 6 m so that its paint keeps its grain. Chart metres of two corners, and its height over the slab.
            void Sheet(Tone tone,float e0,float n0,float e1,float n1,float up)
            {
                int wide=Math.Max(1,(int)Ceiling((e1-e0)/6)),deep=Math.Max(1,(int)Ceiling((n1-n0)/6));float w=(e1-e0)/wide,d=(n1-n0)/deep;
                for(int i=0;i<wide;i++)for(int j=0;j<deep;j++)
                {
                    float e=e0+i*w,n=n0+j*d,h=Deck+up;
                    Quad(tone,At(e,n,h),At(e+w,n,h),At(e+w,n+d,h),At(e,n+d,h),y);
                }
            }
            Sheet(Tone.Asphalt,-6,218,3,304,.02f);Sheet(Tone.Asphalt,3,232,19,250,.02f);Sheet(Tone.Asphalt,36.5f,299,102,307.5f,.02f);Sheet(Tone.Asphalt,3,297,14,304,.02f);
            for(int i=0;i<10;i++)Sheet(Tone.White,48+i*4.6f,301,48.12f+i*4.6f,307,.03f); // Bays for the trucks.
            for(int i=0;i<5;i++)Sheet(Tone.White,4,233+i*4,10,233.12f+i*4,.03f);
            Sheet(Tone.Bush,40,284.5f,72,290,.05f);Sheet(Tone.Bush,3,285,14,296,.05f);Sheet(Tone.Bush,90,307.8f,126,311,.05f);Sheet(Tone.Bush,30,199,55,208,.05f);Sheet(Tone.Bush,64,234,146,243,.05f);
            for(int i=0;i<12;i++)                                   // Fish boxes and coils near the berth.
            {
                float e=193+Dice(i,61)*16,n=288+Dice(i,62)*24;if(Abs(n-300)<3.5f)continue; // The way to the boat stays clear.
                var (u,v)=Turned(Dice(i,63)*50-25);V f=At(e,n,Deck);
                Block(i%4==0?Tone.Orange:i%4==1?Tone.Blue:Tone.Hull,f,u*.55f,v*.4f,.6f);if(i%3==0)Block(Tone.Hull,f+y*.62f,u*.55f,v*.4f,.5f);
            }
            for(int k=0;k<9;k++){float a=Dice(k,71)*2*PI,r=1.1f*Dice(k,72);Block(k%2==0?Tone.Teal:Tone.Shade,At(203,309,Deck)+new V(Cos(a)*r,0,Sin(a)*r),x*.7f,z*.6f,.25f+.3f*Dice(k,73));} // A heap of net.
            for(int i=0;i<2;i++){V f=At(128+i*3,329,Deck);Block(Tone.Cement,f,x*.7f,z*.5f,.15f);Block(i==0?Tone.Red:Tone.Blue,f+y*.15f,x*.35f,z*.25f,1.5f);Block(Tone.Hull,f+y*1.65f,x*.4f,z*.3f,.3f);}
            V tank=At(110,340,Deck);Post(Tone.White,tank-x*3+y*1.4f,tank+x*3+y*1.4f,1.1f,1.1f,12);Post(Tone.White,tank+x*2.9f+y*1.4f,tank-x*3+y*1.4f,1.1f,1.1f,12); // The second one closes the other end.
            foreach(int s in new[]{-1,1})Block(Tone.Cement,tank+x*1.8f*s,x*.25f,z*1,.6f);
            Block(Tone.Hull,At(34.2f,309.4f,Deck),x*1.1f,z*.5f,1.9f);Block(Tone.Blue,At(34.2f,309.4f,Deck+1.9f),x*1.12f,z*.52f,.2f); // The ice chest beside the store.
            for(int i=0;i<4;i++)                                    // Tables with benches.
            {
                V f=At(39+i%2*3.6f,293+i/2*8,Deck);Block(Tone.Wood,f+y*.7f,x*.9f,z*.38f,.06f,true);
                foreach(int s in new[]{-1,1}){Block(Tone.Wood,f+z*.72f*s+y*.42f,x*.9f,z*.13f,.05f,true);Block(Tone.Wood,f+x*.6f*s,x*.05f,z*.7f,.7f);}
            }
            Truck(52,304,8,Tone.White);Truck(60,303.6f,2,Tone.Red);Truck(75,304.2f,-5,Tone.Silver);Truck(6,240,92,Tone.Blue);Truck(12,240.4f,88,Tone.Silver);
            for(int i=0;i<14;i++)                                   // Coolers, crates and coils along the pier, clear of its edge.
            {
                float e=92+Dice(i,3)*100,n=286.4f+Dice(i,4)*1.6f;var (u,v)=Turned(Dice(i,5)*40-20);V f=At(e,n,Deck);
                if(i%3==0)for(int k=0;k<3;k++)Post(i%2==0?Tone.Blue:Tone.Dry,f+y*k*.09f,f+y*(k+1)*.09f,.45f-.05f*k,.45f-.05f*k,10);
                else Block(i%3==1?Tone.Hull:Tone.Wood,f,u*.5f,v*.32f,.45f);
            }
        }
        void Truck(float e,float n,float turn,Tone paint)
        {
            var (x,z)=Turned(turn);V m=At(e,n,Deck),y=V.UnitY;
            foreach(int a in new[]{-1,1})foreach(int s in new[]{-1,1}){V hub=m+x*1.65f*a+z*.74f*s+y*.36f;Post(Tone.Rubber,hub,hub+z*.22f*s,.36f,.36f,10);Post(Tone.Metal,hub+z*.22f*s,hub+z*.23f*s,.2f,.2f,8);}
            Block(paint,m+x*1.6f+y*.42f,x*1.05f,z*.92f,.62f,true);  // Hood.
            Block(paint,m-x*.05f+y*.42f,x*.7f,z*.92f,.62f,true);Block(Tone.Glass,m-x*.05f+y*1.04f,x*.62f,z*.8f,.52f);Block(paint,m-x*.1f+y*1.56f,x*.55f,z*.78f,.08f); // Cab.
            Block(Tone.Rubber,m-x*1.75f+y*.42f,x*1,z*.92f,.12f,true);
            foreach(int s in new[]{-1,1})Block(paint,m-x*1.75f+z*.87f*s+y*.42f,x*1,z*.05f,.55f,true);Block(paint,m-x*2.7f+y*.42f,x*.05f,z*.92f,.55f,true); // Bed.
            foreach(int s in new[]{-1,1})Quad(Tone.Cream,m+x*2.66f+z*(.62f*s-.14f)+y*.66f,m+x*2.66f+z*(.62f*s+.14f)+y*.66f,m+x*2.66f+z*(.62f*s+.14f)+y*.84f,m+x*2.66f+z*(.62f*s-.14f)+y*.84f,x);
        }

        // Boats in their slips, tied to piles.
        void Slips()
        {
            for(int i=0;i<moored.Length;i++)
            {
                var b=moored[i];var (x,z)=Turned(90-b.Bow);
                Hull(At(b.E,b.N,0),x,z,b.Long,b.Kind,i);
            }
            foreach(float e in poles)Post(Tone.Tar,At(e,PoleLine,-4),At(e,PoleLine,2.1f),.14f,.12f);
        }
        // m: middle at the waterline. x: way of the bow. length: metres. kind: as in moored. id: another number for each.
        void Hull(V m,V x,V z,float length,int kind,int id)
        {
            V y=V.UnitY;float beam=length*(kind==2?.13f:.165f),side=kind==2?1.15f:.62f+length*.02f; // Half the width, and height of the side amidships, metres.
            const int cuts=9;                                       // Cross sections from stern to bow.
            var paint=kind==2?(id%2==0?Tone.White:Tone.Blue):id%3==0?Tone.Hull:id%3==1?Tone.Blue:Tone.White;
            (float Along,float Half,float Rail) Cut(int i)
            {
                float t=i/(cuts-1f),fore=Max(0,(t-.45f)/.55f);      // 0 amidships to 1 at the bow.
                return ((t-.5f)*length,beam*(1-Pow(fore,2.4f))*(.86f+.14f*Min(1,t*3)),side*(1+(kind==2?1.05f:.5f)*fore*fore));
            }
            float Chine(int i)=>.82f-.12f*i/(cuts-1);               // Width at the waterline, as a share of the width at the rail. Finer towards the bow.
            float Keel(int i)=>-.45f+.05f*i/(cuts-1);               // Height of the keel, metres.
            for(int i=0;i+1<cuts;i++)
            {
                var a=Cut(i);var b=Cut(i+1);
                foreach(int s in new[]{-1,1})
                {
                    V Rail((float Along,float Half,float Rail) c,float share,float up)=>m+x*(c.Along+(share<1?0:0))+z*c.Half*share*s+y*up;
                    V r0=Rail(a,1,a.Rail),r1=Rail(b,1,b.Rail),c0=Rail(a,Chine(i),-.02f),c1=Rail(b,Chine(i+1),-.02f),k0=Rail(a,0,Keel(i)),k1=Rail(b,0,Keel(i+1));
                    V w0=Rail(a,1,a.Rail-.14f),w1=Rail(b,1,b.Rail-.14f); // Under the rubbing strake.
                    Quad(kind==2?Tone.Teal:Tone.Grey,r0,r1,w1,w0,z*s);Quad(paint,w0,w1,c1,c0,z*s);Quad(Tone.Rust,c0,c1,k1,k0,z*s-y);
                    float floor=kind==2?.55f:.2f;V i0=Rail(a,.88f,a.Rail),i1=Rail(b,.88f,b.Rail),f0=Rail(a,.8f,Min(a.Rail-.1f,floor*a.Rail/side)),f1=Rail(b,.8f,Min(b.Rail-.1f,floor*b.Rail/side));
                    Quad(Tone.Hull,r0,r1,i1,i0,y);Quad(Tone.Grey,i0,i1,f1,f0,-z*s);
                    Quad(kind==2?Tone.Wood:Tone.Grey,f0,f1,m+x*b.Along+y*Min(b.Rail-.1f,floor*b.Rail/side),m+x*a.Along+y*Min(a.Rail-.1f,floor*a.Rail/side),y);
                }
            }
            var stern=Cut(0);V back=m+x*stern.Along;
            Quad(paint,back-z*stern.Half+y*stern.Rail,back+z*stern.Half+y*stern.Rail,back+z*stern.Half*.82f,back-z*stern.Half*.82f,-x);
            Quad(Tone.Grey,back+x*.06f-z*stern.Half*.88f+y*stern.Rail,back+x*.06f+z*stern.Half*.88f+y*stern.Rail,back+x*.06f+z*stern.Half*.8f+y*.2f,back+x*.06f-z*stern.Half*.8f+y*.2f,x);
            Tri(Tone.Rust,back-z*stern.Half*.82f,back+z*stern.Half*.82f,back-y*.45f,-x);
            if(kind<2){V motor=back-x*.22f+y*.3f;Block(Tone.Rubber,motor+y*.35f,x*.24f,z*.17f,.42f);Block(Tone.Grey,motor-y*.7f,x*.1f,z*.06f,1.1f);}
            if(kind==0){for(int k=0;k<2;k++)Block(Tone.Hull,m+x*(-length*.18f+k*length*.24f)+y*.3f,x*.14f,z*beam*.8f,.12f,true);return;}
            // The cabin: walls, a band of glass and a roof with an overhang. A sampan's is long and stands forward, to leave the stern free for the poles.
            float half=length*(kind==2?.17f:.14f),wide=beam*.68f,deck=kind==2?.55f:.2f,tall=kind==2?1.05f:.95f;V cab=m+x*length*(kind==2?.1f:.06f)+y*deck;
            Block(Tone.White,cab,x*half,z*wide,tall);Block(Tone.Glass,cab+y*tall,x*(half-.05f),z*(wide-.05f),.55f);Block(kind==2?Tone.Teal:Tone.White,cab+y*(tall+.55f),x*(half+.25f),z*(wide+.12f),.09f,true);
            foreach(int a in new[]{-1,0,1})foreach(int s in new[]{-1,1})Post(Tone.White,cab+x*(half-.05f)*a+z*(wide-.04f)*s+y*tall,cab+x*(half-.05f)*a+z*(wide-.04f)*s+y*(tall+.55f),.04f,.04f,4,false);
            V mast=cab+y*(tall+.6f);Post(Tone.Metal,mast,mast+y*(kind==2?3.2f:1.5f),.05f,.03f,5);
            if(kind<2)return;
            for(int k=0;k<4;k++)Post(Tone.Dry,cab+x*(-half+.2f)+z*(-.3f+k*.2f)+y*(tall+.75f),cab-x*(half+2.6f)+z*(-.3f+k*.2f)+y*(tall+.95f),.03f,.02f,4,false); // Bamboo poles on the roof.
            Block(Tone.Wood,m-x*length*.24f+y*.55f,x*length*.07f,z*beam*.5f,.55f); // The bait well.
        }

        // A pile with its board: a red triangle or a green square, as on the real bay's ways.
        void Daymark(float e,float n,bool red)
        {
            V foot=At(e,n,0),y=V.UnitY,top=foot+y*3.6f;Tone paint=red?Tone.Red:Tone.Green;
            Post(Tone.Tar,foot-y*Max(8,NoioBay.Map.Bed(foot)+1),top,.2f,.17f,9);
            foreach(int s in new[]{-1,1})foreach(var (u,f) in new[]{(V.UnitX,V.UnitZ*s),(V.UnitZ,V.UnitX*s)}) // One board each way, seen from all sides.
            {
                V m=top-y*.5f+f*.2f;
                if(red){Tri(Tone.White,m-u*.86f-y*.58f,m+u*.86f-y*.58f,m+y*.92f,f);m+=f*.01f;Tri(paint,m-u*.68f-y*.47f,m+u*.68f-y*.47f,m+y*.7f,f);}
                else{Quad(Tone.White,m-u*.62f-y*.55f,m+u*.62f-y*.55f,m+u*.62f+y*.69f,m-u*.62f+y*.69f,f);m+=f*.01f;Quad(paint,m-u*.5f-y*.43f,m+u*.5f-y*.43f,m+u*.5f+y*.57f,m-u*.5f+y*.57f,f);}
            }
        }

        // Palms and bushes on the harbor ground and along the shore beside it.
        void Planting()
        {
            foreach(var (e,n) in new[]{(4f,306f),(14f,307f),(44f,287f),(66f,288f),(96f,308f),(120f,309f),(8f,288f),(36f,208f),(50f,214f),(4f,206f),(56f,238f),(110f,239f),(140f,238f)})Palm(e,n,Deck);
            for(int i=0;i<460;i++)
            {
                if(i%160==0)Next();
                float e=-150+Dice(i,11)*440,n=-60+Dice(i,12)*430,up=Up(e,n); // Chart metres, and height of the ground there.
                if(NoioBay.Docks.Any(d=>BellWater.Gap(At(e,n,0),d)<3) || up<.7f || up>16)continue;
                float shore=NoioBay.Coast.Min(c=>Abs(BellWater.Gap(At(e,n,0),c)));    // Metres from the water. Growth is thickest there.
                if(e>=0 && n>=0 && shore>30 && Dice(i,13)<.6f)continue;
                if(Dice(i,14)<.2f)Palm(e,n,up);else Bush(e,n,up,1.6f+Dice(i,15)*2.6f,i);
            }
        }
        // A coconut palm: a trunk that leans and bends up again, and fronds that droop.
        void Palm(float e,float n,float up)
        {
            int id=(int)(e*7+n*131);V foot=At(e,n,up-.2f),y=V.UnitY;
            float tall=6.5f+Dice(id,1)*4.5f,way=Dice(id,2)*2*PI,lean=.6f+Dice(id,3)*1.6f; // Metres high, direction it leans, and how far, metres.
            V side=new V(Cos(way),0,Sin(way)),last=foot;
            for(int k=1;k<=5;k++){float t=k/5f;V next=foot+y*tall*t+side*lean*t*(2-t);Post(Tone.Trunk,last,next,.19f-.02f*k+.02f,.19f-.02f*k,6,false);last=next;}
            for(int k=0;k<3;k++)Block(Tone.Dry,last-y*.35f+new V(Cos(k*2.1f+way),0,Sin(k*2.1f+way))*.2f,V.UnitX*.1f,V.UnitZ*.1f,.22f,true); // Nuts.
            const int fronds=13;
            for(int k=0;k<fronds;k++)
            {
                float a=way+2*PI*k/fronds+(Dice(id,k+20)-.5f)*.3f,rise=.75f-1.1f*Dice(id,k+40),size=2.7f+Dice(id,k+60)*.9f; // Turn, how far it starts upward, and length.
                V o=new V(Cos(a),0,Sin(a)),w=new V(-o.Z,0,o.X),from=last;Tone tone=rise<-.2f?Tone.Dry:Tone.Frond;
                for(int s=1;s<=4;s++)
                {
                    float t=s/4f,b=(s-1)/4f;V to=last+o*size*t*(1-.12f*t)+y*size*(rise*t-.75f*t*t);
                    float w0=.42f*Sin(PI*(.12f+.85f*b)),w1=.42f*Sin(PI*(.12f+.85f*t)); // Half its width at both ends.
                    foreach(int g in new[]{-1,1})
                    {
                        V d0=from+w*w0*g-y*w0*.55f,d1=to+w*w1*g-y*w1*.55f; // The leaflets hang from the rib.
                        Quad(tone,from,to,d1,d0,y+w*g*.5f);Quad(Tone.Shade,from,to,d1,d0,-y-w*g*.5f);
                    }
                    from=to;
                }
            }
        }
        // A round bush or a low tree. wide: metres across its middle, about.
        void Bush(float e,float n,float up,float wide,int id)
        {
            V m=At(e,n,up+wide*.32f);Tone tone=Dice(id,31)<.6f?Tone.Bush:Tone.Shade;
            const int round=7,rows=3;                               // Corners round it and rings from foot to top.
            V Spot(int i,int j)
            {
                float a=2*PI*(i%round+.5f*(j%2))/round,b=-.7f+j*(PI/2+.7f)/rows,r=wide*(.42f+.16f*Dice(id*9+i%round,j+50)); // Angle round, angle up, radius.
                return j==rows?m+V.UnitY*wide*.5f:m+new V(Cos(a)*Cos(b),Sin(b)*.85f,Sin(a)*Cos(b))*r;
            }
            for(int j=0;j<rows;j++)for(int i=0;i<round;i++)
            {
                V a=Spot(i,j),b=Spot(i+1,j),c=Spot(i+1,j+1),d=Spot(i,j+1);
                Tri(tone,a,b,d,(a+b+d)/3-m);if(j+1<rows)Tri(tone,b,c,d,(b+c+d)/3-m);
            }
        }
    }
}
