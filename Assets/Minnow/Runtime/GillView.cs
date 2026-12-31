using System.Collections.Generic;
using UnityEngine;
using Object=UnityEngine.Object;
using Q=System.Numerics.Quaternion;
using V=System.Numerics.Vector3;

namespace Minnow
{
    // Local presentation of Tin Minnow's gillnet: the hauler, the fish pen, the net bin, both markers, the net and every fish in it.
    // The solid shapes are the GillGear blocks. No colliders or rigid bodies on the delayed presentation hull. Guide: Docs/Gillnets.md.
    sealed class GillView
    {
        const int Bends=9;                    // Points in each drawn rope.
        const float Sight=-6;                 // Net and fish deeper than this are not drawn, metres. The water hides them.
        const int Across=3,Down=6;            // Diamonds in one piece of net, along it and from top to bottom.
        const int Strands=3+2*Across*Down;    // Drawn lines of one piece: both ropes, one side and the twine.
        readonly ShipView view;               // Tin Minnow's model.
        readonly Transform hull,root;         // Drawn hull, and the parent of everything here.
        readonly Transform wheel,lever,heap;  // Turning sheave, the hauler's control lever, and the net in its bin.
        readonly Transform wet,dry;           // The net in the water and the piece that hangs over the pen.
        readonly StrandMesh sea,over;         // Twine of those two.
        readonly Transform[] markers=new Transform[2],anchors=new Transform[2]; // Flag buoys and end weights, first and second.
        readonly Transform[] corks=new Transform[GillRig.Panels+1]; // One float on the top rope at each node.
        readonly LineRenderer[] ropes=new LineRenderer[2]; // From the hauler to the net, and from the far marker to its anchor.
        readonly Transform seal;              // Shown while one is at the net. Null in a scene without the model.
        readonly NettedFish water;            // Splashes at the two markers and at the net, and the bright look of fish in the sea.
        readonly System.Func<Vector3,float> level; // Height of the drawn sea at a world point.
        readonly List<Material> paints=new List<Material>(); // Destroyed with the view.
        readonly Material red,green,gold;
        readonly Renderer lamp;               // Green running, gold idle, red stopped or full.
        readonly AudioSource motor;           // The hauler's loop.
        // One drawn fish and the parts that take its colour.
        sealed class Body {public Transform At;public Renderer[] Looks;}
        readonly List<Body>[] pools={new List<Body>(),new List<Body>()}; // Reused fish of each of GillRig.Kinds.
        readonly int[] used=new int[2];       // Fish of each kind placed this frame.
        readonly MaterialPropertyBlock skin=new MaterialPropertyBlock(); // Colour of the fish being drawn.
        static readonly int BaseColour=Shader.PropertyToID("_BaseColor");
        readonly WellPile pile=new WellPile(true); // The fish in the pen. They fall, slide and come to rest on each other.
        readonly List<(MarketFish Kind,FishMark Mark)> pen=new List<(MarketFish,FishMark)>(); // The fish the host says are in it.
        readonly List<(MarketFish Kind,FishMark Mark,V Middle,Q Turn)> hung=new List<(MarketFish,FishMark,V,Q)>(); // Fish seen in the mesh in the last frame: the middle of each from GillGear.Mesh, metres, and how it was turned. Deck axes.
        readonly byte[] tugs=new byte[GillRig.RailHolds]; // Pulls left on the fish in each place over the pen in the last frame. 0 for an empty place.
        readonly float[] shaken=new float[GillRig.RailHolds]; // When each was last pulled at, seconds.
        readonly float[] hit={-99,-99};       // When each marker last dipped, seconds.
        int epoch;                            // Trial that was drawn last. A new one snaps into place.
        byte struck,bitten;                   // Counters already shown.
        float home,turn;                      // Smoothed length that has come in, and wheel travel, metres.
        static readonly Vector3 X=Vector3.right,Y=Vector3.up,Z=Vector3.forward;

        // ship: the boat it is drawn on. surface: height of the drawn sea at a world point.
        public GillView(ShipView ship,System.Func<Vector3,float> surface)
        {
            view=ship;hull=ship.hull;level=surface;
            root=NetRigView.Group(hull,"Port gillnet kit",Vector3.zero);
            Shader lit=Shader.Find("HDRP/Lit");
            if(!lit)lit=ship.panel.sharedMaterial.shader;
            Material Paint(string name,Color tint,float metal=.1f)=>NetRigView.Paint(paints,lit,name,tint,metal);
            gold=Paint("Warning",new Color(1,.64f,.075f));red=Paint("Stop",new Color(.93f,.038f,.02f));green=Paint("Running",new Color(.08f,.96f,.41f));
            var twine=Paint("Gillnet twine",new Color(.42f,.66f,.58f),0);     // Pale green, as thin nylon looks.
            var line=Paint("Rope",new Color(.86f,.8f,.55f),0);var wood=Paint("Pen boards",new Color(.33f,.42f,.36f),0);

            // The hauler stands where the longline's does and uses the same models.
            Vector3 foot=LineRig.Hauler.Centre.U();foot.y=0;
            view.AddGear("HaulerStand",root,foot,90);
            wheel=NetRigView.Group(root,"Sheave",GillGear.Guide.U()-Y*.02f);  // On the stand's axle.
            view.AddGear("HaulerSheave",wheel,-Y*.137f,90);                   // Its axle runs along the boat, .137 m above its base.
            Vector3 pivot=GillGear.Control.U();
            lever=NetRigView.Group(root,"Hauler lever",pivot);
            var stick=view.AddGear("NetLever",root,pivot-Y*.012f);            // Its mounting plate stays on the stand's slot.
            if(stick)stick.Find("Stick").SetParent(lever,true);               // The boot, shaft and grip, which swing.
            lamp=NetRigView.Part(root,PrimitiveType.Sphere,gold,pivot-Z*.12f-Y*.015f,Vector3.one*.05f).GetComponent<Renderer>();

            Crate(GillGear.Pen,wood,3);Crate(GillGear.Bin,wood,3);
            // The net in its bin: a heap of twine with corks on it, as high as the net that is aboard.
            heap=NetRigView.Group(root,"Stowed gillnet",GillGear.Bin.Centre.U()-Y*(GillGear.Bin.Size.Y/2-GillGear.Floor));
            for(int i=0;i<9;i++)                                              // Folds, spread by the golden angle.
            {
                float way=i*2.4f,far=.045f*Mathf.Sqrt(i);
                var fold=NetRigView.Part(heap,PrimitiveType.Sphere,twine,new Vector3(Mathf.Cos(way)*far,.2f+.045f*(i%4),Mathf.Sin(way)*far),new Vector3(.34f,.2f,.3f));
                fold.localRotation=Quaternion.Euler(9*(i%3),i*53,0);
                NetRigView.Part(heap,PrimitiveType.Sphere,gold,new Vector3(Mathf.Cos(way+1)*.17f,.36f+.02f*(i%3),Mathf.Sin(way+1)*.17f),new Vector3(.05f,.05f,.09f));
            }

            for(int m=0;m<2;m++)
            {
                // The model's float sits .32 m up, and its flag must point along +X.
                markers[m]=NetRigView.Group(root,m==0?"First marker":"Second marker",Vector3.zero);
                view.AddGear(m==0?"FlagBuoy":"FlagBuoyWhite",markers[m],-Y*.32f,180);
                anchors[m]=NetRigView.Group(root,m==0?"First anchor":"Second anchor",Vector3.zero);
                view.AddGear("LineWeight",anchors[m],-Y*.15f);                // The rope meets it just under the steel eye.
                var rope=ropes[m]=NetRigView.Group(root,"Rope",Vector3.zero).gameObject.AddComponent<LineRenderer>();
                rope.useWorldSpace=true;rope.positionCount=Bends;rope.sharedMaterial=line;rope.numCapVertices=2;rope.widthMultiplier=.02f;
                rope.generateLightingData=true;rope.shadowCastingMode=UnityEngine.Rendering.ShadowCastingMode.Off;
            }
            wet=NetRigView.Group(root,"Net in the water",Vector3.zero);sea=new StrandMesh(wet,twine,"Gillnet",(GillRig.Panels+1)*Strands);
            dry=NetRigView.Group(root,"Net over the pen",Vector3.zero);over=new StrandMesh(dry,twine,"Gillnet aboard",3*Strands);
            for(int i=0;i<corks.Length;i++)
                corks[i]=view.AddGear("NetFloat",wet,Vector3.zero) ?? NetRigView.Part(wet,PrimitiveType.Sphere,gold,Vector3.zero,new Vector3(.12f,.12f,.18f));
            if(view.HasGear("HarbourSeal"))
            {
                seal=view.AddGear("HarbourSeal",root,Vector3.zero);
                // The sea is so clear that the body shows through it like a seal on a rock. In the color of dark water it reads as a shadow below the head.
                var dark=new MaterialPropertyBlock();dark.SetColor("_BaseColor",new Color(.4f,.55f,.6f)); // Times the colors of the model.
                foreach(var part in seal.GetComponentsInChildren<Renderer>(true))if(part.name!="Head")part.SetPropertyBlock(dark);
            }
            water=new NettedFish(root,ship.fish.rods[0],paints,lit,4,surface);
            motor=wheel.gameObject.AddComponent<AudioSource>();
            motor.spatialBlend=1;motor.minDistance=2;motor.maxDistance=30;motor.loop=true;motor.playOnAwake=false;motor.volume=0;
            motor.clip=Resources.Load<AudioClip>("DeckAudio/WinchRun");if(motor.clip)motor.Play();
            Rods(false);
        }
        // An open box of boards on the deck. b: its outside. planks: boards on top of each other on every side.
        void Crate(Block b,Material wood,int planks)
        {
            const float Thick=.02f,Gap=.012f;                                 // Of a board, and between two of them, metres.
            Vector3 mid=b.Centre.U(),size=b.Size.U();mid.y-=size.y/2;         // Middle of its underside.
            float high=size.y/planks;
            NetRigView.Part(root,PrimitiveType.Cube,wood,mid+Y*(GillGear.Floor-Thick/2),new Vector3(size.x-.01f,Thick,size.z-.01f)); // Floor.
            for(int side=-1;side<=1;side+=2)
            {
                for(int i=0;i<planks;i++)
                {
                    float y=high*(i+.5f);
                    NetRigView.Part(root,PrimitiveType.Cube,wood,mid+new Vector3(side*(size.x-Thick)/2,y,0),new Vector3(Thick,high-Gap,size.z));
                    NetRigView.Part(root,PrimitiveType.Cube,wood,mid+new Vector3(0,y,side*(size.z-Thick)/2),new Vector3(size.x-2*Thick,high-Gap,Thick));
                }
                for(int end=-1;end<=1;end+=2)                                 // Posts in the corners hold the boards.
                    NetRigView.Part(root,PrimitiveType.Cube,wood,mid+new Vector3(side*(size.x/2-.04f),size.y/2,end*(size.z/2-.04f)),new Vector3(.04f,size.y,.04f));
            }
        }
        // The two rods behind the hauler cannot be used, so they are put away.
        void Rods(bool visible)
        {
            if(!view || !view.fish)return;
            for(int n=0;n<6;n++)
                if(LineRig.Masked(n) && view.fish.rods[n].grip.gameObject.activeSelf!=visible)view.fish.rods[n].grip.gameObject.SetActive(visible);
        }
        public Vector3 LeverGrip=>lever.TransformPoint(Y*.2f);
        public Vector3 RailGrip=>hull.TransformPoint(LineRig.Cleat.U()+Z*.05f);
        public void Hide()
        {
            if(!root || !root.gameObject.activeSelf)return;
            root.gameObject.SetActive(false);Rods(true);
        }
        public void Dispose()
        {
            Hide();
            if(root)Object.Destroy(root.gameObject);
            sea.Dispose();over.Dispose();
            foreach(var m in paints)Object.Destroy(m);
        }

        // The next unused model of a kind of fish. Nose along +X, back up.
        Body Next(MarketFish kind)
        {
            bool cod=kind==MarketFish.Cod;
            int k=cod?0:1,n=used[k]++;                                        // Pool of this kind, and the place in it.
            if(n==pools[k].Count)
            {
                var t=NetRigView.Group(root,kind.ToString(),Vector3.zero);
                string pollock=Region.Now.Rod==MarketFish.Pollock?"LooseAlaskaPollock":"LoosePollock"; // The pollock of this water.
                bool loose=!cod && view.HasGear(pollock);                     // Not in a scene from before it had a model.
                // LineCod and PackingMackerel lie on the ground, so they move down by half their thickness to sit on the middle. A loose pollock is modelled round its middle.
                var body=view.AddGear(cod?"LineCod":loose?pollock:"PackingMackerel",t,-Z*(cod?.068f:loose?0:.0235f));
                if(body)body.localRotation=Quaternion.LookRotation(X,loose?-Z:Z); // Modelled lying down with its back toward +X, the loose one toward -X.
                pools[k].Add(new Body{At=t,Looks=t.GetComponentsInChildren<Renderer>(true)});
            }
            return pools[k][n];
        }
        // Places one fish. mark: its size and freshness. at, way: its middle and how it is turned, in the world. mine: this player holds it.
        // read: looking at it shows its size. grow: how many times larger than life it is drawn. shine: it wears silver, for fish under water.
        // head: only the head is left. shortcut: that is the whole fish drawn very short and red. Give it a model when one is made.
        void Put(MarketFish kind,FishMark mark,Vector3 at,Quaternion way,bool mine=false,bool read=true,float grow=1,bool shine=false,bool head=false)
        {
            var body=Next(kind);var t=body.At;
            t.gameObject.SetActive(true);
            water.Shine(t,shine);
            if(!shine)
            {
                skin.SetVector(BaseColour,head?new Vector4(.75f,.3f,.26f,1):(Vector4)mark.Tint(kind,Region.Now.Id).U());
                foreach(var part in body.Looks)part.SetPropertyBlock(skin);
            }
            float size=mark.Scale*grow;
            t.SetPositionAndRotation(at,way);t.localScale=head?new Vector3(.32f,.8f,.8f)*size:Vector3.one*size;
            float half=FishMark.Length(kind)*.005f*size;                      // Half its length, metres.
            if(read && !head)view.Sights.Add(at+way*X*half,at-way*X*half,kind,mark,mine);
        }
        // How a fish is turned whose nose points along nose, a level direction in the world, with its back up.
        static Quaternion Facing(Vector3 nose)=>Quaternion.LookRotation(Vector3.Cross(nose,Y),Y);
        // Puts one piece of net into a mesh. a, b: upper and lower corner of one end. c, d: of the other.
        static void Piece(StrandMesh to,Vector3 a,Vector3 b,Vector3 c,Vector3 d)
        {
            to.Thread(a,c,.012f);to.Thread(b,d,.014f);to.Thread(a,b,.006f);   // Float rope, lead line and one side.
            to.Web(a,b,c,d,Across,Down,.004f);
        }
        void Span(int rope,bool on,Vector3 from,Vector3 to)
        {
            ropes[rope].enabled=on;
            if(on)for(int i=0;i<Bends;i++)ropes[rope].SetPosition(i,Vector3.Lerp(from,to,i/(Bends-1f)));
        }

        // s: the net. world: blended crew. me: this player's id. eye: their camera. volume: of the gear, 0 to 1.
        public void Show(GillState s,in Snapshot world,ulong me,Transform eye,float volume)
        {
            if(!root.gameObject.activeSelf){root.gameObject.SetActive(true);if(motor.clip)motor.Play();}
            Rods(false);
            used[0]=used[1]=0;
            bool fresh=epoch!=s.Sea+1;                                        // First frame of this trip.
            float now=Time.time;
            if(fresh){epoch=s.Sea+1;struck=s.Struck;bitten=s.Bitten;home=s.Hauled;hit[0]=hit[1]=-99;}
            int nodes=s.Nodes.Length;
            bool hauls=s.Stage==GillStage.Hauling,runs=s.Stage==GillStage.Running;
            home=fresh || !hauls || Mathf.Abs(s.Hauled-home)>1.5f?s.Hauled:Mathf.Lerp(home,s.Hauled,1-Mathf.Exp(-12*Time.deltaTime));

            // Hauler.
            bool moving=hauls && s.Speed>0;
            if(moving)turn+=s.Speed*Time.deltaTime;
            wheel.localRotation=Quaternion.AngleAxis(turn/.137f*Mathf.Rad2Deg,Z);
            lever.localRotation=Quaternion.AngleAxis(moving?-28:0,Z);
            lamp.sharedMaterial=!s.Powered || s.Jammed || s.Overboard?red:moving?green:gold;
            motor.volume=Mathf.MoveTowards(motor.volume,moving?volume*.7f:0,Time.deltaTime*4);
            motor.pitch=.75f+.4f*s.Speed-s.Load*.00005f;
            float length=Mathf.Max(1,(nodes-1)*GillRig.Pitch);                // Of the net that is out, metres.
            float stowed=s.Stage==GillStage.Aboard?1:hauls?Mathf.Clamp01((home-s.Lead)/length):Mathf.Clamp01(1-nodes/(GillRig.Panels+1f)); // Share of it in the bin.
            heap.localScale=new Vector3(1,.12f+.88f*stowed,1);

            Markers(s,nodes,runs,hauls,now);
            Vector3 guide=hull.TransformPoint(GillGear.Guide.U());
            Net(s,nodes,guide,now);
            Aboard(s,world,me,eye,now,runs || hauls && home>s.Lead);
            var tub=world.Fishing.Hold;       // The tub in the ice chest or in somebody's arms, shared with the rods.
            for(int k=0;k<FishView.NetFish(tub);k++)
            {
                var at=view.fish.NetFish(tub,k,out var way,out float grow);
                Put(tub.Net,tub.Mark(k),at,way,read:world.Ice!=0 || tub.Carrier!=0,grow:grow); // Nobody can read a fish through the lid.
            }
            view.fish.NetBoxes(s.Boxes,hull);
            for(int k=0;k<2;k++)for(int i=used[k];i<pools[k].Count;i++)pools[k][i].At.gameObject.SetActive(false);
        }
        // Both markers. In the water they show what the net does: the nearer one dips and splashes for each fish that swims into it, and a net with fish in it keeps them restless.
        void Markers(GillState s,int nodes,bool runs,bool hauls,float now)
        {
            if(s.Struck!=struck || s.Bitten!=bitten)
            {
                struck=s.Struck;bitten=s.Bitten;
                hit[s.Last>(nodes-1)*GillRig.Pitch/2?1:0]=now;
            }
            var upright=Quaternion.Euler(0,hull.eulerAngles.y,0);
            for(int end=0;end<2;end++)                                        // Ends of the net as the host counts them.
            {
                int m=s.Turned?1-end:end;                                     // The marker that is there. Both keep their colours when the second one is hooked.
                bool afloat=nodes>0 && (end==0?!hauls:!runs);                   // In the water. The hooked one is aboard, and the last one goes over with the end of the net.
                float age=now-hit[end];                                       // Seconds since it was last pulled.
                if(!afloat)
                {
                    var stow=hull.TransformPoint(new Vector3(-2.52f,.72f,-3.45f-.7f*m)); // Outside the port rail, where the longline's hang.
                    markers[m].SetPositionAndRotation(stow,hull.rotation);
                    anchors[m].SetPositionAndRotation(stow-hull.up*.45f,hull.rotation);
                    anchors[m].gameObject.SetActive(true);
                    water.Splash(end,default,99,0);
                    if(end==1)Span(1,false,default,default);
                    continue;
                }
                Vector3 node=s.Nodes[end==0?0:nodes-1].U(),at=node;at.y=level(at);
                Vector3 top=at;                                               // Where it floats.
                float busy=.05f*Mathf.Clamp01(s.InNet/(float)GillRig.MostFish);
                float dip=age<2.5f?.42f*Mathf.Exp(-1.3f*age)*Mathf.Abs(Mathf.Sin(5*age)):0; // Three bobs, each smaller, metres.
                at.y-=dip+busy*(1+Mathf.Sin(now*5+end*2));
                markers[m].SetPositionAndRotation(at,upright*Quaternion.Euler(6*Mathf.Sin(now*1.3f+end)+60*dip,0,5*Mathf.Sin(now*1.7f+end*2)));
                water.Splash(end,top+Y*.035f,age,1.6f);                       // Wide enough to see from the wheel.
                anchors[m].gameObject.SetActive(node.y>Sight);
                anchors[m].SetPositionAndRotation(node,upright);
                if(end==1)Span(1,true,at-Y*.1f,node.y<Sight?at+(node-at)*Mathf.Min(1,(at.y-Sight)/Mathf.Max(.1f,at.y-node.y)):node);
            }
            if(!seal)return;
            seal.gameObject.SetActive(s.Seal && nodes>1);
            if(!s.Seal || nodes<2){water.Splash(3,default,99,0);return;}
            // It swims to and fro over the middle of the net. Its head and the top of its back are out, and the body slopes down into the water.
            Vector3 a=s.Nodes[0].U(),b=s.Nodes[nodes-1].U();float where=.5f+.2f*Mathf.Sin(now*.23f);
            Vector3 spot=Vector3.Lerp(a,b,where),ahead=(b-a)*(Mathf.Cos(now*.23f)>=0?1:-1);ahead.y=0;ahead.Normalize();
            Vector3 neck=spot+ahead*.4f;neck.y=level(neck);                   // Where the water goes round its neck.
            spot.y=neck.y-.47f+.04f*Mathf.Sin(now*1.1f);                      // The belly under its middle, metres below the sea.
            seal.position=spot;
            if(ahead!=Vector3.zero)seal.rotation=Quaternion.LookRotation(ahead)*Quaternion.Euler(-28,0,0); // Nose up, degrees.
            water.Splash(3,neck+Y*.035f,Mathf.Repeat(now*.45f,1.15f),.2f,false); // A small ring of foam every two and a half seconds.
        }
        // The net between the boat and the bottom, as far as the water lets it show, with the fish that hang in it. guide: the roller, world metres.
        void Net(GillState s,int nodes,Vector3 guide,float now)
        {
            bool led=s.Stage==GillStage.Running || s.Stage==GillStage.Hauling; // An end leads to the boat.
            wet.gameObject.SetActive(led && nodes>0);
            Span(0,s.Stage==GillStage.Hauling && home<s.Lead,guide,s.Stage==GillStage.Hauling && nodes>0?s.Place(0,guide.N(),home).U():guide);
            if(!led || nodes==0){water.Splash(2,default,99,0);return;}
            Vector3 origin=hull.position;                                     // The mesh is built round here, because floats get coarse far from the world's middle.
            wet.SetPositionAndRotation(origin,Quaternion.identity);
            // The upper edge stands over the lower one, and comes together at the roller.
            Vector3 Top(Vector3 low){return low+Y*Mathf.Min(GillRig.High,.12f+.35f*Vector3.Distance(low,guide));}
            sea.Begin();
            // Running: the last piece leads from the newest node to the boat. Hauling: what is left of the net.
            float end=s.Stage==GillStage.Running?nodes*GillRig.Pitch:(nodes-1)*GillRig.Pitch;
            Vector3 was=default,wasTop=default;                               // The node before this one.
            for(int i=0;i<corks.Length;i++)
            {
                float arc=i*GillRig.Pitch;bool on=arc<=end;
                Vector3 low=on?i==nodes && s.Stage==GillStage.Running?guide:s.Place(arc,guide.N(),home).U():default,top=on?Top(low):default;
                if(on && s.Stage==GillStage.Hauling && home>s.Lead+arc)low=top=guide; // Aboard.
                if(i>0 && on && (top.y>Sight || wasTop.y>Sight) && low!=was)Piece(sea,wasTop-origin,was-origin,top-origin,low-origin);
                corks[i].gameObject.SetActive(on && top.y>Sight && low!=guide);
                if(on){corks[i].position=top;corks[i].rotation=Facing(Along(was,low,i));}
                was=low;wasTop=top;
            }
            sea.Show();
            // Every fish hangs where it swam in, its head through the mesh. It fights, so that the crew sees the catch coming up.
            float rise=99;Vector3 broke=default;                              // Least metres that a fish is from the surface, and where that is.
            foreach(var f in s.Caught)
            {
                if(f.At!=Berth.Pocket || s.Stage!=GillStage.Hauling)continue;
                Vector3 low=s.Place(f.Arc,guide.N(),home).U(),top=Top(low);
                float part=.2f+.6f*Mathf.Repeat(f.Arc*.731f,1);               // Its share of the way up. The same on every screen.
                var at=Vector3.Lerp(low,top,part);
                if(at.y<Sight+1)continue;
                float surface=level(at);bool under=at.y<surface;
                Vector3 along=s.Place(f.Arc+.5f,guide.N(),home).U()-low;along.y=0;
                if(along.sqrMagnitude<1e-4f)along=hull.forward;
                var nose=Vector3.Cross(Y,along.normalized)*(f.Tugs%2==0?1:-1); // Fish come from both sides.
                float beat=f.Head?0:Mathf.Sin(now*(under?11:15)+f.Arc)*(under?16:9)*Mathf.Clamp01(.35f+Mathf.Sin(now*.9f+f.Arc*3)); // They fight, then hang still for a while.
                Put(f.Kind,f.Mark,at,Facing(nose)*Quaternion.Euler(0,beat,under?0:50),read:!under,grow:under?1.25f:1,shine:under && !f.Head,head:f.Head);
                float gap=Mathf.Abs(at.y-surface);
                if(gap<rise){rise=gap;broke=at;broke.y=surface+.035f;}
            }
            water.Splash(2,broke,rise<.35f?Mathf.Repeat(now,.9f):99,.35f);    // It thrashes at the surface.
        }
        // Way along the net at node i, level and one metre long.
        Vector3 Along(Vector3 was,Vector3 low,int i)
        {
            Vector3 way=low-was;way.y=0;
            return i==0 || way.sqrMagnitude<1e-4f?hull.forward:way.normalized;
        }
        // The net over the pen, the fish in its mesh, the pen and everyone's arms. led: net runs over the pen now.
        void Aboard(GillState s,in Snapshot world,ulong me,Transform eye,float now,bool led)
        {
            float shake=0;                                                    // Of the net, from the last pull, 1 at first.
            foreach(var f in s.Caught)
                if(f.At==Berth.Scoop && f.Seat<tugs.Length && tugs[f.Seat]>f.Tugs)shaken[f.Seat]=now;
            System.Array.Clear(tugs,0,tugs.Length);
            foreach(float t in shaken)shake=Mathf.Max(shake,1-(now-t)*3);
            // Before the hanging fish are drawn below, because the one that came free is still in the list of the last frame.
            pen.Clear();
            foreach(var f in s.Caught)if(f.At==Berth.Well)pen.Add((f.Kind,f.Mark));
            pile.Hold(pen,hung,0);
            pile.Move(hull.InverseTransformDirection(Vector3.down).N(),Time.deltaTime);
            for(int i=0;i<pile.Count;i++)
                Put(pile[i].Kind,pile[i].Mark,hull.TransformPoint(pile[i].Middle.U()),hull.rotation*pile[i].Turn.U());
            hung.Clear();
            foreach(var f in s.Caught)
            {
                if(f.At!=Berth.Scoop || f.Seat>=tugs.Length)continue;
                tugs[f.Seat]=f.Tugs;led=true;
                float pull=Mathf.Clamp01(1-(now-shaken[f.Seat])*2.5f);        // Someone is pulling at this one.
                float flap=f.Head?0:12*Mathf.Sin(now*13+f.Seat*2)*Mathf.Clamp01(Mathf.Sin(now*1.7f+f.Seat*1.9f)); // It slaps about now and then.
                var at=GillGear.Hung(f.Seat).U()+new Vector3(.09f*pull,-.05f*pull+.03f*pull*Mathf.Sin(now*45),0);
                var way=Quaternion.Euler(0,f.Seat*35-50+flap,78+18*pull*Mathf.Sin(now*32)); // Hangs by the gills, head up.
                Put(f.Kind,f.Mark,hull.TransformPoint(at),hull.rotation*way,head:f.Head);
                if(!f.Head)hung.Add((f.Kind,f.Mark,at.N()-GillGear.Mesh,new Q(way.x,way.y,way.z,way.w)));
            }
            dry.gameObject.SetActive(led);
            over.Begin();
            if(led)
            {
                Vector3 mid=GillGear.Mesh.U()+Y*.22f+X*(.05f*Mathf.Max(0,shake)*Mathf.Sin(now*38)); // Top rope over the middle of the pen.
                Vector3 a=GillGear.Guide.U()+Y*.12f,b=mid+Z*.5f,c=mid-Z*.5f,d=GillGear.Bin.Centre.U()+Y*.32f;
                Piece(over,a,a-Y*.05f,b,b-Y*.5f);Piece(over,b,b-Y*.5f,c,c-Y*.5f);Piece(over,c,c-Y*.5f,d,d-Y*.08f);
            }
            over.Show();
            for(int seat=0;seat<6;seat++)
            {
                var who=world.At(seat);                                       // Crew member who may be carrying fish.
                if(who.Id==0)continue;
                var facing=hull.rotation*Quaternion.Euler(0,who.Yaw,0);
                int n=0;                                                      // Fish in these arms so far. Two lie side by side, the next two on top.
                foreach(var f in s.Caught)
                {
                    if(f.At!=Berth.Held || f.Seat!=seat)continue;
                    var stack=new Vector3(.04f*(n%2),.12f*(n/2),.13f*(n%2)-.03f);
                    if(who.Id==me)Put(f.Kind,f.Mark,eye.TransformPoint(new Vector3(0,-.46f,.72f)+stack),eye.rotation*Quaternion.Euler(-18,5*n,0),mine:true);
                    else Put(f.Kind,f.Mark,hull.TransformPoint(who.Pos.U())+facing*(new Vector3(0,1,.42f)+stack),facing*Quaternion.Euler(0,5*n,0));
                    n++;
                }
            }
        }
    }
}
