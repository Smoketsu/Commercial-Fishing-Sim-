using static System.MathF;
using V=System.Numerics.Vector3;

namespace Minnow.Editor
{
    // Lantern Row, the pier with the bar, the casino and Madam Pearl's. LanternRow holds every wall and floor, and this only draws them.
    // Tools/Quay/row.py builds the detailed models. The simple shapes stand in for them far away and on Low graphics, where
    // people walk among them, so those are hollow too.
    public sealed partial class InletArt
    {
        const float North=-17,Deckside=.39f;              // Where the pier starts, and how far its face lies inside the edge of its boards, metres.
        const float String=3.05f;                         // Height of the lamp strings' hooks above the boards, metres.
        static V Middle(LanternRow.House h)=>P((LanternRow.Front+LanternRow.Back)/2,Plank,h.Z); // A house's own origin, from Harbor.Berth.

        // Places of lights for InletBuilder, from Harbor.Berth: the lamps over the bar's floor, and the two chandeliers.
        public static readonly V[] BarLamps={P(-26.3f,Plank+2,-24.5f),P(-26.3f,Plank+2,-21.9f),P(-23.2f,Plank+2,-24.5f),P(-23.2f,Plank+2,-21.9f)},
            Chandeliers={P(-25,Plank+2.45f,-34.5f),P(-25,Plank+2.45f,-30.7f)};

        // Colour of each solid thing's simple shape, or -1 for one that has its own.
        static int Simple(string solid)=>solid switch{
            "Bar wall"=>0x2f5f50,"Bar roof"=>-1,"Casino wall"=>0x7e2630,"Casino roof"=>-1,"Pearl wall"=>0x97483a,"Porch post"=>white,
            "Fence"=>0x3d5a57,"Counter"=>wood,"Stool"=>0x6d2a22,"Table"=>wood,"Slots"=>0x8c2028,"Wheel"=>0x1d5a41,"Cage"=>0xb08a3c,
            "Lantern post"=>0x2b4a48,
            _=>-1};                                       // The staff are crew models, see InletView.
        void Row()
        {
            // Its own part, so it stays under the detailed models too.
            Begin("Lantern Row foundation",Harbor.Berth);
            B(0x504941,(LanternRow.Front+LanternRow.Back)/2,(.65f+Deep)*.5f,(North+LanternRow.South)/2,LanternRow.Front-LanternRow.Back-.5f,.65f-Deep,North-LanternRow.South-.5f);
            int row=Begin("Lantern Row",Harbor.Berth);
            float link=(LanternRow.Edge+LanternRow.Link)/2; // Middle of the boards to the quay.
            B(wood,(LanternRow.Back+LanternRow.Edge)/2,Plank-.03f,(North+LanternRow.South)/2,LanternRow.Edge-LanternRow.Back,.06f,North-LanternRow.South);
            B(wood,link,Plank-.03f,(North+LanternRow.LinkSouth)/2,LanternRow.Link-LanternRow.Edge,.06f,North-LanternRow.LinkSouth);
            B(0x605a50,LanternRow.Edge-.3f,-.2f,(LanternRow.LinkSouth+LanternRow.South)/2,.3f,1.7f,LanternRow.LinkSouth-LanternRow.South);
            B(0x605a50,link,-.2f,LanternRow.LinkSouth+.3f,LanternRow.Link-LanternRow.Edge,1.7f,.3f);
            foreach(var solid in LanternRow.Solids)
                if(Simple(solid.Name)>=0)Box(Simple(solid.Name),solid.Centre,solid.Size);
            // The bar's gable and the casino's stepped front.
            V bar=Middle(LanternRow.Bar),casino=Middle(LanternRow.Casino),pearl=Middle(LanternRow.Pearl);
            float half=(LanternRow.Front-LanternRow.Back)/2; // Half a house's depth.
            Gable(0x454c4f,0x2f5f50,bar+Y*LanternRow.Head,half+.25f,LanternRow.Bar.Wide/2+.25f,1.6f);
            Gable(0x465358,0x97483a,pearl+Y*7.2f,half+.25f,LanternRow.Pearl.Wide/2+.25f,2.48f);
            Box(0x3b4144,casino+Y*(LanternRow.Head+.05f),P(2*half,.1f,LanternRow.Casino.Wide));
            for(int i=0;i<3;i++)Box(0x7e2630,casino+P(half-.12f,LanternRow.Head+.3f+.6f*i,0),P(.24f,.6f,9.6f-2.9f*i));
            Box(0x9a2a2c,casino+P(half+.46f,2.78f,0),P(.92f,.26f,2.9f));
            Box(teal,pearl+P(half+.95f,2.66f,0),P(1.9f,.08f,7.4f));Box(wood,pearl+P(half+.87f,.1f,0),P(1.75f,.2f,7.28f));
            Box(0xa8402e,pearl+P(half+.05f,1.25f,0),P(.06f,2.12f,1.06f)); // Her shut door.
            for(int s=-1;s<=1;s+=2)
            {
                Box(glass,bar+P(half+.03f,1.62f,s*2.45f),P(.05f,1.25f,1.5f));
                Box(glass,casino+P(half+.03f,1.68f,s*3.06f),P(.05f,1.4f,1.7f));
                for(int k=0;k<2;k++)Box(glass,pearl+P(half+.03f,1.73f+k*2.88f,s*2.08f),P(.05f,1.24f,1.02f));
            }
            RowModels(row,bar,casino,pearl);

            // Always drawn. Black wires from post to post, and from each post to the houses, with pale bulbs that glow in the evening.
            Begin("Lantern Row strings",Harbor.Berth,range:160,fine:true);
            Strings((a,b,bulb)=>{if(bulb)Ball(0xe8dcc0,a,P(.035f,.05f,.035f),6,4);else Pole(iron,a,b,.008f,4);});
            Begin("Lantern Row lamps",Harbor.Berth,InletMotion.Lamps,glow:true);
            Strings((a,b,bulb)=>{if(bulb)Ball(0xffbd63,a,P(.042f,.058f,.042f),6,4);});
            foreach(float z in LanternRow.Lanterns)Ball(0xff9a4a,P(-17.45f-.38f,Plank+2.26f,z),P(.085f,.085f,.085f));
            // Lit day and night, because the rooms have no other light.
            Begin("Lantern Row rooms",Harbor.Berth,range:90,glow:true);
            foreach(var lamp in BarLamps)Ball(0xffbd63,lamp+Y*.05f,P(.06f,.055f,.06f));
            foreach(var hub in Chandeliers)for(int i=0;i<8;i++)
                Ball(0xffbd63,hub+P(.42f*Cos(i*PI/4),.12f,.42f*Sin(i*PI/4)),P(.038f,.05f,.038f),6,4);
            for(int i=0;i<13;i++)Ball(0xffbd63,casino+P(half+.945f,2.78f,-1.32f+i*.22f),P(.03f,.036f,.036f),6,4);

            // No simple shapes, so these show at every distance and on Low graphics too.
            int signs=Begin("Lantern Row signs",Harbor.Berth);
            Put(signs,"RowNeonBar",LanternRow.Front+.05f,Plank+3.5f,LanternRow.Bar.Z);
            Put(signs,"RowNeonCasino",LanternRow.Front+.05f,Plank+4.1f,LanternRow.Casino.Z);
            Put(signs,"RowNeonPearl",LanternRow.Front+1.75f,Plank+2.98f,LanternRow.Pearl.Z); // On the edge of her porch roof.
            Put(signs,"RowGate",(LanternRow.Front-17.45f)/2,Plank+2.84f,LanternRow.Lanterns[0],90);
        }
        // A simple roof with its ridge toward the street. at: middle of its foot. x, z: half its length and width. rise: height of the ridge.
        void Gable(int roof,int wall,V at,float x,float z,float rise)
        {
            for(int s=-1;s<=1;s+=2)
            {
                V a=at+P(-x,0,s*z),b=at+P(x,0,s*z),c=at+P(x,rise,0),d=at+P(-x,rise,0);
                if(s>0)Quad(roof,a,b,c,d);else Quad(roof,b,a,d,c);
                V e=at+P(s*(x-.3f),0,-z),f=at+P(s*(x-.3f),0,z),g=at+P(s*(x-.3f),rise,0);
                if(s>0)Tri(wall,e,g,f);else Tri(wall,e,f,g);
            }
        }
        // Calls draw for every short piece of wire, from a to b, and for every bulb, at a.
        static void Strings(System.Action<V,V,bool> draw)
        {
            void Hang(V from,V to,float sag)
            {
                int n=(int)Round(V.Distance(from,to)/.8f);V last=from; // A bulb every .8 m.
                for(int i=1;i<=n;i++)
                {
                    float q=i/(float)n;
                    V next=V.Lerp(from,to,q)-Y*sag*4*q*(1-q);
                    draw(last,next,false);
                    if(i<n)draw(next-Y*.05f,default,true);
                    last=next;
                }
            }
            float[] posts=LanternRow.Lanterns;
            for(int i=0;i<posts.Length;i++)
            {
                V hook=P(-17.45f,Plank+String,posts[i]);
                if(i>0){Hang(P(-17.45f,Plank+String,posts[i-1]),hook,.42f);Hang(hook,P(LanternRow.Front+.05f,Plank+String,posts[i]),.18f);} // The first post carries the gate's board.
            }
        }
        // Stands the detailed models. row: number of their part. bar, casino, pearl: the origins of the houses.
        void RowModels(int row,V bar,V casino,V pearl)
        {
            void D(string name,V at,float yaw=0,V size=default)=>Put(row,name,at.X,at.Y,at.Z,yaw,size);
            // Lays n copies of the quay's face from a to b, at the water. yaw: which way they look.
            void Face(V a,V b,float yaw)
            {
                float run=V.Distance(a,b);int n=(int)Round(run/2.51f);
                for(int i=0;i<n;i++)D("QuayFace",V.Lerp(a,b,(i+.5f)/n),yaw,P(1,1,run/n/2.51f));
            }
            const float bay=3.4f,wide=4.98f;              // Size of a decking model.
            float edge=LanternRow.Edge,far=LanternRow.South,link=LanternRow.Link,south=LanternRow.LinkSouth; // Of the boards.
            for(int i=0;i<9;i++)
                D(i%2==0?"QuayDeckA":"QuayDeckB",P((LanternRow.Front+edge)/2,0,North-(i+.5f)*(North-far)/9),i/2%2*180,P((edge-LanternRow.Front)/wide,1,(North-far)/9/bay));
            D("QuayDeckB",P((edge+link)/2,0,(North+south)/2),0,P((link-edge)/wide,1,(North-south)/bay));
            Face(P(edge-Deckside,0,south),P(edge-Deckside,0,far),0);
            Face(P(link-Deckside,0,North),P(link-Deckside,0,south),0);
            Face(P(link,0,south+Deckside),P(edge,0,south+Deckside),90);
            Face(P(edge,0,far+Deckside),P(LanternRow.Back,0,far+Deckside),90);
            Face(P(LanternRow.Back+Deckside,0,far),P(LanternRow.Back+Deckside,0,North),180);

            D("RowBar",bar);D("RowBarRoom",bar);D("RowBarCounter",bar);
            D("RowCasino",casino);D("RowCasinoRoom",casino);
            D("HouseTallRed",pearl,0,P((LanternRow.Front-LanternRow.Back)/9,1,1)); // One of the village's, as deep as her neighbours.
            foreach(var solid in LanternRow.Solids)
            {
                V foot=P(solid.Centre.X,solid.Centre.Y-solid.Size.Y/2,solid.Centre.Z);
                switch(solid.Name)
                {
                    case "Stool":D("RowStool",foot,solid.Centre.Z*40);break; // Each turned a little differently.
                    case "Table":D("RowTable",foot,solid.Centre.Z*30);break;
                    case "Wheel":D("RowRoulette",foot);break;
                    case "Cage":D("RowCage",foot);break;
                    case "Lantern post":D("RowPost",foot);break;
                    case "Slots":for(int i=-1;i<=1;i++)D("RowSlot",foot+X*i*1.13f,90);break;
                    case "Fence":
                        bool along=solid.Size.Z>solid.Size.X; // It faces the street, or else the quay.
                        float length=Max(solid.Size.X,solid.Size.Z);int n=(int)Max(1,Round(length));
                        for(int i=0;i<n;i++)
                        {
                            float at=((i+.5f)/n-.5f)*length;  // Middle of this length from the fence's own.
                            D("RowFence",foot+(along?Z:X)*at,along?0:-90,P(1,1,length/n));
                        }
                        break;
                }
            }
        }
    }
}
