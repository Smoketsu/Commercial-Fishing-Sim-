using UnityEngine;
using Object=UnityEngine.Object;

namespace Minnow.Heron
{
    // Draws the next box at each of the Blue Heron's three benches, and the games there: fish and rubbish on the sorting table, the line
    // along a belly, and ice over a box. Only draws. BenchGames.cs owns the rules. ShrimpView and ScallopView draw the sorting table while
    // shrimp or scallops lie on it. Every place is in model metres, Z from the transom.
    sealed class BenchView
    {
        const int per=HeronShip.PerBox;          // Fish in a box.
        const float plate=.95f,belt=.947f;       // Height of the sorting table's rollers, and of the belt's edges beside the benches, metres. Measured on the boat's model.
        const float middle=-1.84f;               // Middle of that belt, across the boat.
        const float gap=.69f;                    // From the middle of the gutting board to the fish that wait on the belt aft of it, and to those that are done, forward of it, metres.
        const float longest=.5f;                 // A longer fish is drawn this long in the box of ice, metres, so that it fits.
        const int dots=15,chips=14;              // Most marks along the line, and pieces of ice on one part of a box.
        readonly System.Action<Transform,StockKind> shape; // Puts the model of a fish under a parent, see TrawlView.Shape.
        readonly System.Action<Transform> meat,scoop;      // The same for the meat of a scallop, and for a scoop of shrimp.
        readonly System.Action<Transform,StockKind,FishMark> note; // Lists a drawn fish for the label over it, see TrawlView.Note.
        readonly Transform root;
        readonly Transform[] fish=new Transform[3*per];   // Four for each bench.
        readonly MarketFish[] kinds=new MarketFish[3];    // What those of each bench show now. 0 before the first.
        readonly Transform[] shrimp=new Transform[3];     // A box of shrimp on the second and on the third bench.
        readonly Transform[] junk=new Transform[FishTable.Most-per]; // The can and the crab.
        readonly bool[] seen=new bool[FishTable.Most];    // That piece lay on the sorting table in the last frame.
        readonly Transform[] line=new Transform[dots];
        readonly Renderer[] lineLook=new Renderer[dots];
        readonly Transform start;                         // The ring where the knife goes in.
        readonly Transform tray;                          // The box that gets iced. It is there while fish lie at that bench.
        readonly Transform[] ice=new Transform[IceBench.Cells]; // The ice on each part of it.
        readonly Transform[] rings=new Transform[6],knives=new Transform[6],scoops=new Transform[6]; // For each crew slot: where its hand is, and its tool.
        readonly Renderer[] ringLook=new Renderer[6];
        readonly Transform[] full=new Transform[6],falling=new Transform[6]; // The ice in each scoop, and what falls out of it.
        readonly int[] had=new int[6];           // Ice in each scoop in the last frame.
        readonly float[] shaken={-9,-9,-9,-9,-9,-9}; // When some last fell out of each, seconds.
        readonly Material free,hurt,todo,cut;    // Colours of a hand's ring, and of the line before and after the knife.
        readonly Mesh circle;

        // parent: on the boat model. paint: makes a material from a name, a colour and how metallic it is. add: ShipView.AddGear. The others: see the fields.
        public BenchView(Transform parent,System.Func<string,Color,float,Material> paint,System.Func<string,Transform,Vector3,float,Transform> add,
            System.Action<Transform,StockKind> shape,System.Action<Transform> meat,System.Action<Transform> scoop,System.Action<Transform,StockKind,FishMark> note)
        {
            this.shape=shape;this.meat=meat;this.scoop=scoop;this.note=note;
            root=NetRigView.Group(parent,"Benches",Vector3.zero);
            Material blue=paint("Fish box",new Color(.05f,.2f,.42f),0),white=paint("Crushed ice",new Color(.86f,.93f,.97f),0),steel=paint("Scoop",new Color(.7f,.72f,.74f),.9f);
            free=paint("Bench hand",new Color(1,.8f,.2f),0);hurt=paint("Bench hand hurt",new Color(.9f,.1f,.05f),0);
            todo=paint("Line to cut",new Color(1,.9f,.1f),0);cut=paint("Line cut",new Color(.5f,.03f,.03f),0);
            white.SetFloat("_Smoothness",.75f);
            circle=ShrimpView.Shape.Ring();
            for(int i=0;i<fish.Length;i++)fish[i]=Hidden("Bench fish "+i);
            for(int k=0;k<junk.Length;k++)junk[k]=Hidden("Rubbish "+k);
            var can=add?.Invoke("BeerCan",junk[0],Vector3.up*.033f,0);if(can)can.localRotation=Quaternion.Euler(90,0,0);
            add?.Invoke("TableCrab",junk[1],Vector3.zero,0);
            for(int i=0;i<dots;i++)
            {
                line[i]=NetRigView.Part(root,PrimitiveType.Sphere,todo,Vector3.zero,Vector3.one);line[i].gameObject.SetActive(false);lineLook[i]=line[i].GetComponent<Renderer>();
            }
            start=Ring("Start of the cut",todo);
            tray=Hidden("Box to ice");
            Vector3 half=new Vector3(IceBench.Wide+.005f,.045f,1.5f*IceBench.Long+.005f); // Half the size of the box, metres.
            tray.localPosition=new Vector3(IceBench.X,belt+half.y,IceBench.Z);
            NetRigView.Part(tray,PrimitiveType.Cube,blue,Vector3.down*(half.y-.005f),new Vector3(2*half.x,.01f,2*half.z));
            for(int side=-1;side<2;side+=2)
            {
                NetRigView.Part(tray,PrimitiveType.Cube,blue,new Vector3(side*half.x,0,0),new Vector3(.012f,2*half.y,2*half.z+.012f));
                NetRigView.Part(tray,PrimitiveType.Cube,blue,new Vector3(0,0,side*half.z),new Vector3(2*half.x,2*half.y,.012f));
            }
            for(int n=0;n<ice.Length;n++)
            {
                var at=IceBench.Cell(n);
                ice[n]=Hidden("Ice "+n);ice[n].localPosition=new Vector3(at.X,IceBench.Top+.005f,at.Y);
                Chips(ice[n],white,chips,n,new Vector3(IceBench.Wide*.45f,.012f,IceBench.Long*.45f),.036f);
            }
            for(int b=1;b<3;b++) // Two rows on the open edge of the gutting bench, or three short ones in the box.
            {
                shrimp[b]=Hidden("Shrimp at bench "+b);
                shrimp[b].localPosition=b==1?new Vector3(-2.08f,GutBench.Plate,GutBench.Z):new Vector3(IceBench.X,belt+.03f,IceBench.Z);
                for(int i=0;i<(b==1?14:6);i++)
                    scoop(NetRigView.Group(shrimp[b],"Heap",b==1?new Vector3(.165f*(i%2-.5f),0,.165f*(i/2-3)):new Vector3(.1f*(i%2-.5f),0,.15f*(i/2-1))));
            }
            for(int i=0;i<6;i++)
            {
                rings[i]=Ring("Hand",free);ringLook[i]=rings[i].GetComponent<Renderer>();
                knives[i]=Hidden("Knife");add?.Invoke("FilletKnife",knives[i],new Vector3(0,0,-.11f),0); // Its point is at the hand's place.
                // A scoop: the mouth is at the hand's place, the handle behind it.
                scoops[i]=Hidden("Ice scoop");
                NetRigView.Part(scoops[i],PrimitiveType.Cube,steel,new Vector3(0,-.02f,0),new Vector3(.11f,.004f,.15f));
                for(int side=-1;side<2;side+=2)NetRigView.Part(scoops[i],PrimitiveType.Cube,steel,new Vector3(side*.055f,0,0),new Vector3(.004f,.044f,.15f));
                NetRigView.Part(scoops[i],PrimitiveType.Cube,steel,new Vector3(0,0,-.075f),new Vector3(.11f,.044f,.004f));
                NetRigView.Part(scoops[i],PrimitiveType.Cylinder,steel,new Vector3(0,.01f,-.14f),new Vector3(.024f,.065f,.024f)).localRotation=Quaternion.Euler(80,0,0);
                full[i]=NetRigView.Group(scoops[i],"Ice in it",Vector3.zero);Chips(full[i],white,8,i,new Vector3(.035f,.008f,.05f),.04f);
                falling[i]=Hidden("Falling ice");Chips(falling[i],white,6,i,new Vector3(.04f,.05f,.05f),.02f);
            }
        }
        public void Dispose()=>Object.Destroy(circle);
        Transform Hidden(string name){var t=NetRigView.Group(root,name,Vector3.zero);t.gameObject.SetActive(false);return t;}
        Transform Ring(string name,Material look)
        {
            var t=Hidden(name);
            t.gameObject.AddComponent<MeshFilter>().sharedMesh=circle;t.gameObject.AddComponent<MeshRenderer>().sharedMaterial=look;
            return t;
        }
        // Loose pieces of ice under a parent. mix: any number, spreads them differently. spread: how far from its middle they lie. size: of the largest, metres.
        static void Chips(Transform parent,Material white,int count,int mix,Vector3 spread,float size)
        {
            float Any(int k){float a=Mathf.Sin(mix*78.233f+k*12.9898f)*43758.5453f;return 2*(a-Mathf.Floor(a))-1;} // -1 to 1.
            for(int i=0;i<count;i++)
                NetRigView.Part(parent,PrimitiveType.Cube,white,new Vector3(spread.x*Any(5*i),spread.y*Any(5*i+1),spread.z*Any(5*i+2)),
                    Vector3.one*(size*(.75f+.25f*Any(5*i+3)))).localRotation=Quaternion.Euler(180*Any(5*i+4),90*Any(5*i+5),0);
        }

        // w: machines and crew, with this player looking the way their camera does. me: this player's crew slot. near: share of the way to a new place in this frame.
        public void Show(HeronWatch w,int me,float near)
        {
            var t=w.Trawl;
            for(int b=0;b<3;b++)
            {
                var box=t.Benches[b];
                bool shrimps=box.Kind==MarketFish.Shrimp;
                if(b>0)shrimp[b].gameObject.SetActive(shrimps);
                if(box.Fish.Count==0 || kinds[b]==box.Kind)continue;
                kinds[b]=box.Kind;                   // Another kind than the last box.
                for(int i=0;i<per;i++)
                {
                    var one=fish[b*per+i];
                    if(box.Kind!=MarketFish.Scallop){shape(one,(StockKind)(byte)box.Kind);continue;}
                    foreach(Transform old in one)Object.Destroy(old.gameObject);
                    meat(one);
                }
            }
            for(int i=0;i<6;i++)
            {
                rings[i].gameObject.SetActive(false);knives[i].gameObject.SetActive(false);scoops[i].gameObject.SetActive(false);falling[i].gameObject.SetActive(false);
            }
            Sort(w,t,me,near);Gut(w,t);Ice(w,t,near);
        }
        // Where the hand of crew slot seat is at a bench that is worked now, as drawn in this frame, or null.
        static System.Numerics.Vector2? Hand(HeronWatch w,int seat,int bench)
        {
            var h=w.Crew[seat];
            return ShrimpTable.At(h,bench) && !w.Trawl.Holds(seat)?SortTable.Aim(h.Pos,h.Yaw+h.Input.HandYaw,h.Pitch+h.Input.HandPitch,w.Trawl.Height(bench)):null;
        }
        // Shows the ring of a hand that is near its bench. Away from it there is nothing to do.
        bool Pointing(int seat,int bench,Vector3 at,bool pinched)
        {
            float z=5.17f+1.5f*bench;            // Middle of the bench.
            if(at.x<-3.6f || at.x>-1.5f || Mathf.Abs(at.z-z)>.85f)return false;
            rings[seat].gameObject.SetActive(true);rings[seat].localPosition=at;ringLook[seat].sharedMaterial=pinched?hurt:free;
            return true;
        }
        static Vector3 At(System.Numerics.Vector2 p,float y)=>new Vector3(p.X,y,p.Y);
        void Sort(HeronWatch w,HeronTrawl t,int me,float near)
        {
            var table=t.Fish;var box=t.Benches[0];
            for(int i=0;i<6 && table.Busy;i++)
                if(Hand(w,i,0) is System.Numerics.Vector2 hand)
                {
                    int held=i==me?-1:System.Array.FindIndex(table.Strays,s=>s.On && s.Seat==i); // The others' rings are on what they hold, see ShrimpView.
                    Pointing(i,0,At(held>=0?table.Strays[held].At:hand,ShrimpTable.Top+SortTable.Over),table.Hurt(i));
                }
            for(int k=0;k<FishTable.Most;k++)
            {
                var s=table.Strays[k];var one=FishTable.Fish(k)?fish[k]:junk[k-per];
                bool show=table.Busy && s.On && (!FishTable.Fish(k) || k<box.Fish.Count);
                one.gameObject.SetActive(show);
                if(!show){seen[k]=false;continue;}
                var kind=(StockKind)(byte)box.Kind;
                float size=FishTable.Fish(k)?box.Fish[k].Scale:1,up=FishTable.Fish(k)?DeckPile.Thick(kind)*size:0; // up: from the rollers to its middle, metres.
                var spot=s.Seat==me && me>=0 && Hand(w,me,0) is System.Numerics.Vector2 mine?mine:s.At;
                var at=At(spot,plate+up+(s.Seat>=0?.1f:s.Air>0?.22f:0)); // In a hand, in flight, or on the table.
                var way=Quaternion.Euler(0,s.Yaw*Mathf.Rad2Deg,0);
                bool jump=!seen[k] || (one.localPosition-at).sqrMagnitude>1; // Another box, so another fish.
                one.localPosition=jump?at:Vector3.Lerp(one.localPosition,at,near);
                one.localRotation=jump?way:Quaternion.Slerp(one.localRotation,way,near);
                one.localScale=Vector3.one*size;seen[k]=true;
                if(FishTable.Fish(k))note(one,kind,box.Fish[k]);
            }
        }
        void Gut(HeronWatch w,HeronTrawl t)
        {
            var gut=t.Gut;var box=t.Benches[1];var kind=(StockKind)(byte)box.Kind;
            float y=gut.Top+SortTable.Over;      // Height of the line.
            bool works=gut.Busy && gut.Left>0;   // A fish lies under the knife.
            for(int i=0;i<per;i++)
            {
                var one=fish[per+i];
                one.gameObject.SetActive(i<box.Fish.Count);
                if(i>=box.Fish.Count)continue;
                float size=box.Fish[i].Scale,up=DeckPile.Thick(kind)*size,length=DeckPile.Long(kind)*size;
                int n=i<gut.Now?i:i-gut.Now-1;   // Its place among those that are done, or that wait.
                one.localPosition=kind==ScallopGround.Kind?new Vector3(-2.08f,GutBench.Plate,GutBench.Z+.18f*(i-1.5f)): // Round meat lies in one row, clear of the front edge.
                    i==gut.Now?new Vector3(GutBench.X-.1f*length,GutBench.Plate+up,GutBench.Z):
                    new Vector3(middle+length*.1f*(n%2*2-1),belt+up*(1+2*(n/2)),GutBench.Z+(i<gut.Now?gap:-gap));
                // The belly has to face the player. Two of the models lie on their other side.
                one.localRotation=Quaternion.Euler(0,i==gut.Now?0:n*7-7,kind is StockKind.Mackerel or StockKind.Herring?180:0);one.localScale=Vector3.one*size;
                note(one,kind,box.Fish[i]);
            }
            float l=works?(gut.Line(1)-gut.Line(0)).Y:0; // Length of the line, metres.
            int marks=Mathf.Clamp(Mathf.RoundToInt(l/.02f)+1,2,dots); // About one every 2 cm, so that a small fish shows between them.
            for(int i=0;i<dots;i++)
            {
                line[i].gameObject.SetActive(works && i<marks);
                if(!works || i>=marks)continue;
                float u=i/(marks-1f),step=l/(marks-1); // step: from one mark to the next, metres.
                line[i].localPosition=At(gut.Line(u),y);line[i].localScale=Vector3.one*(step*(u<=gut.Cut?.36f:.5f));
                lineLook[i].sharedMaterial=u<gut.Cut?cut:todo;
            }
            start.gameObject.SetActive(works && gut.Seat<0);
            if(works){start.localPosition=At(gut.Line(gut.Cut),y);start.localScale=Vector3.one*(Mathf.Min(.45f,3*l)*(1+.22f*Mathf.Sin(Time.time*7)));}
            for(int i=0;i<6 && gut.Busy;i++)
            {
                if(!(Hand(w,i,1) is System.Numerics.Vector2 hand) || !Pointing(i,1,At(hand,y),gut.Hurt(i)))continue;
                bool cuts=gut.Seat==i;           // The knife is in a fish.
                rings[i].gameObject.SetActive(!cuts); // It would hide the line.
                knives[i].gameObject.SetActive(true);
                knives[i].localPosition=At(hand,y-(cuts?.01f:0));
                knives[i].localRotation=Quaternion.Euler(cuts?25:40,w.Crew[i].Yaw,0); // Away from the body, flatter while it cuts.
            }
        }
        void Ice(HeronWatch w,HeronTrawl t,float near)
        {
            var bench=t.Icing;var box=t.Benches[2];var kind=(StockKind)(byte)box.Kind;
            tray.gameObject.SetActive(box.Kind!=0);
            for(int i=0;i<per;i++)
            {
                var one=fish[2*per+i];
                one.gameObject.SetActive(i<box.Fish.Count);
                if(i>=box.Fish.Count)continue;
                bool scallop=kind==ScallopGround.Kind;
                float size=Mathf.Min(box.Fish[i].Scale,longest/DeckPile.Long(kind)),up=scallop?0:DeckPile.Thick(kind)*size;
                one.localPosition=new Vector3(IceBench.X+.06f*(i%2*2-1),belt+.012f+up*(1+2*(i/2)),IceBench.Z+(scallop?.11f*(i/2*2-1):.03f*(i/2*2-1)));
                one.localRotation=Quaternion.Euler(0,i%2*180+i*3-4,0);one.localScale=Vector3.one*size; // Head to tail.
                note(one,kind,box.Fish[i]);
            }
            for(int n=0;n<ice.Length;n++)
            {
                bool on=box.Kind!=0 && (bench.Cover>>n&1)!=0;
                if(on && !ice[n].gameObject.activeSelf)ice[n].localScale=Vector3.one*.3f; // It grows while it lands.
                ice[n].gameObject.SetActive(on);
                if(on)ice[n].localScale=Vector3.Lerp(ice[n].localScale,Vector3.one,near);
            }
            for(int i=0;i<6;i++)
            {
                if(!bench.Busy || !(Hand(w,i,2) is System.Numerics.Vector2 hand)){had[i]=0;continue;} // The scoop is put down empty, and nothing fell out of it.
                var at=At(hand,IceBench.Top+SortTable.Over);
                if(!Pointing(i,2,at,false))continue;
                int load=bench.Scoop(i);         // Ice in it, 0 to IceBench.Full.
                bool over=Mathf.Abs(hand.X-IceBench.X)<IceBench.Wide && Mathf.Abs(hand.Y-IceBench.Z)<1.5f*IceBench.Long;
                if(load<had[i] && over)shaken[i]=Time.time;
                had[i]=load;
                bool shakes=Time.time-shaken[i]<.15f; // Ice falls out now.
                float shake=shakes?Mathf.Sin(Time.time*45):0;
                scoops[i].gameObject.SetActive(true);
                scoops[i].localPosition=at+new Vector3(.012f*shake,.05f,0);
                scoops[i].localRotation=Quaternion.Euler(shakes?28:IceBench.Heap(hand)?20:-5,w.Crew[i].Yaw,14*shake);
                full[i].gameObject.SetActive(load>0);full[i].localScale=Vector3.one*(.5f+.5f*load/IceBench.Full);
                falling[i].gameObject.SetActive(shakes);
                falling[i].localPosition=at+Vector3.down*(.07f*Mathf.Repeat(Time.time*6+i,1));
            }
        }
    }
}
