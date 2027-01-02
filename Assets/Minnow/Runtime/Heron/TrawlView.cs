using System.Collections.Generic;
using UnityEngine;
using Object=UnityEngine.Object;

namespace Minnow.Heron
{
    // Draws the Blue Heron's nets: the trawl or the dredge's wire astern, the ring net, the bag that comes aboard, loose fish, the barred hatch and the two pushers. Also the fish in the nets.
    // Only draws. HeronTrawl owns the rules. Every place is in model metres, Z from the transom, like the rest of HeronView.
    // HeronNets works out where every strand of the nets and the bag is, FishPour every fish in the bag and on deck, and DeckPile how everything else lies there. This only shows it.
    sealed class TrawlView
    {
        readonly Transform deck,root;       // The boat model, and the parent of everything here.
        readonly HeronNets nets=new HeronNets(); // The shape of the trawl, the shrimp net and the ring net.
        readonly CraneView crane;           // The crane that holds them.
        readonly FishPour pour=new FishPour(); // The fish in the bag, in the air and on deck.
        readonly StrandMesh twine,ropes,drops; // Their netting, their ropes, and the water that runs out of the bag and splashes off the fish.
        readonly ClothMesh folds,heart;     // Gathered netting, and the dark inside of the full bag.
        readonly Material inside;           // Of that inside.
        // The net on the drum, see HeronSpool: everything that turns with the drum, its cloth, its twine and its ropes, and the net that they show now.
        readonly Transform spool;
        readonly ClothMesh coil;
        readonly StrandMesh coilTwine,coilRopes;
        HeronSpool.Coil coiled;
        // One fish of the pour: the object that is moved, the part of it that holds the mesh, its filter and renderer, and the look it has now.
        struct Limp{public Transform Root,Part;public MeshFilter Mesh;public MeshRenderer Skin;public Look Look;}
        readonly List<Limp> limp=new List<Limp>(); // As many as were ever needed at once.
        // A kind of fish: its materials, how its mesh stands in the model, and that mesh bent in Bends steps, made as they are needed. The middle one is straight.
        sealed class Look{public Material[] Skins;public Mesh[] Bent=new Mesh[Bends];public Mesh Straight;public Vector3 At,Scale;public Quaternion Turn;public float Long;}
        const int Bends=13;
        readonly Dictionary<int,Look> looks=new Dictionary<int,Look>(); // By kind, and 256 more for the pollock of the other ocean.
        readonly List<Transform> corks=new List<Transform>(); // Their floats, made as they are needed.
        readonly Material orange;           // Of those floats.
        readonly Transform[] warps=new Transform[2],tools=new Transform[2]; // The dredge's wire, which also lifts it, and the pushers.
        readonly NettedFish water;          // Moves the fish that are still in a net, with their splashes. Null without a rod to copy those from.
        readonly Transform[] caught=new Transform[HeronTrawl.Shown]; // Their models, nose toward +X and back up.
        readonly MarketFish[] caughtKind=new MarketFish[HeronTrawl.Shown]; // The kind each of those shows now. 0 before the first.
        readonly float[] fell=new float[Minnow.Spill.SpillBed.Capacity]; // When the fish in each slot came out of the cod end, seconds.
        readonly int[] wet=new int[Minnow.Spill.SpillBed.Capacity]; // Ticks that the fish in each slot still counted as fresh in the last frame, 0 for an empty slot.
        readonly List<Transform> fish=new List<Transform>(); // One model for each slot of the deck, reused by the next bag.
        readonly List<int> kinds=new List<int>(); // What each of those models shows now: the kind of fish, and for rubble 256 times its look more. -1 before the first.
        readonly Transform[] bench=new Transform[HeronShip.PerBox]; // The fish of the next box, on the table or a bench.
        MarketFish benchKind;               // The kind those models show now. 0 before the first.
        readonly FishSights sights;
        readonly ShrimpView shrimp;         // Scoops of shrimp, and the sorting table while they lie on it.
        readonly ScallopView scallops;      // The dredge, scallops, rubble, and the same table while scallops lie on it.
        readonly MendView mend;             // The piece of net over the tub, and everybody who mends it.
        readonly bool[] placed=new bool[Minnow.Spill.SpillBed.Capacity]; // The slot held a fish in the last frame.
        readonly List<Material> paints=new List<Material>(); // Destroyed with the view.
        readonly System.Func<string,Transform,Vector3,float,Transform> add; // ShipView.AddGear. Null, or a null answer, leaves that piece out.
        readonly float[] turn=new float[2]; // Way each held pusher faces now, degrees.
        readonly bool[] held=new bool[2];   // It was in somebody's hands in the last frame.
        readonly Transform trip;            // The orange float straight above the dredge, so that the skipper can steer it between the flags of a bed.
        readonly Transform telltale;        // The orange float on the dredge's wire. It jumps when something goes in, and the skipper sees it from the wheel.
        Vector3 mouth;                      // Smoothed mouth of the net in the world.
        bool towing;                        // The net was drawn in the last frame.
        static readonly Vector3 X=Vector3.right,Y=Vector3.up,Z=Vector3.forward;
        // How far the drum has turned to bring its nets in, radians. See HeronSpool.
        public float Turned=>nets.Spool.Turned;
        readonly List<(float Up,float Lean)> lie=new List<(float,float)>(); // How each loose fish lies on the others, see DeckPile.Settle.
        readonly Vector3[] ground=new Vector3[Minnow.Spill.SpillBed.Capacity]; // Where the fish in each slot would lie on the bare deck. Runs smoothly between two packets.
        readonly Quaternion[] face=new Quaternion[Minnow.Spill.SpillBed.Capacity]; // And how it would be turned there.
        readonly Vector2[] lift=new Vector2[Minnow.Spill.SpillBed.Capacity]; // What lie says about the fish in each slot, smoothed, so that a heap sinks gently when a fish is taken out of it.

        // sights: where drawn fish are listed for the label over them, or null. rod: see water. sea: height of the drawn sea at a world point, or null. add: copies a detailed model by name, see ShipView.AddGear. deck: parent, the boat model. look: any lit material, for its shader when HDRP/Lit is missing.
        public TrawlView(Transform deck,Material look,System.Func<string,Transform,Vector3,float,Transform> add,FishSights sights=null,FishView.Rig rod=null,System.Func<Vector3,float> sea=null)
        {
            this.deck=deck;this.add=add;this.sights=sights;
            root=NetRigView.Group(deck,"Trawl",Vector3.zero);
            Shader lit=Shader.Find("HDRP/Lit");
            if(!lit)lit=look.shader;
            Material Paint(string name,Color tint,float metal=.1f)=>NetRigView.Paint(paints,lit,name,tint,metal);
            Material rope=Paint("Rope",new Color(.62f,.5f,.3f),0);orange=Paint("Float",new Color(.95f,.3f,.06f),0);
            var bands=new[]{Paint("Band 1",new Color(1,.64f,.075f)),Paint("Band 2",new Color(.05f,.45f,.75f))};
            // The ship's own deck plate rises 1.3 cm here. Any lower, it would show between the bars instead of the dark.
            add?.Invoke("FishHatch",root,new Vector3(0,.011f,(HeronTrawl.HatchAft+HeronTrawl.HatchFore)/2),0);
            // Pushers. The feet of whoever holds one are at the origin, facing forward. A coloured band tells them apart.
            for(int n=0;n<2;n++)
            {
                var tool=tools[n]=NetRigView.Group(root,"Pusher "+(n+1),Vector3.zero);
                add?.Invoke("DeckPusher",tool,Vector3.zero,0);
                NetRigView.Part(tool,PrimitiveType.Cube,bands[n],new Vector3(0,.2f,HeronTrawl.Arm),new Vector3(2*Minnow.Spill.Blade.Half+.004f,.045f,.068f));
            }
            // The strands of the nets and of the bag.
            StrandMesh Strands(string name,Material look_,int most)=>new StrandMesh(NetRigView.Group(root,name,Vector3.zero),look_,name,most);
            var twine_=Paint("Twine",new Color(.045f,.24f,.21f),0);
            twine=Strands("Netting",twine_,3600);ropes=Strands("Net ropes",rope,600);
            var clear=Paint("Running water",new Color(.75f,.85f,.88f),0);clear.SetFloat("_Smoothness",.9f);
            drops=Strands("Dripping water",clear,180);
            var wet_=Paint("Wet netting",new Color(.03f,.15f,.125f),0);wet_.SetFloat("_Smoothness",.5f);
            inside=Paint("Inside of the bag",dark,0);inside.SetFloat("_Smoothness",.15f);
            folds=new ClothMesh(NetRigView.Group(root,"Gathered netting",Vector3.zero),wet_,"Gathered netting");
            heart=new ClothMesh(NetRigView.Group(root,"Inside of the bag",Vector3.zero),inside,"Inside of the bag");
            var hub_=HeronSpool.Hub.U();        // Middle of the drum.
            spool=NetRigView.Group(root,"Net on the drum",Vector3.zero);
            NetRigView.Part(spool,PrimitiveType.Cylinder,Paint("Drum barrel",new Color(.16f,.2f,.24f),.6f),hub_,new Vector3(.84f,.85f,.84f)).localRotation=Quaternion.Euler(0,0,90); // The steel under the net. The model only has a thin axle there.
            coil=new ClothMesh(NetRigView.Group(spool,"Coils",Vector3.zero),wet_,"Coils");
            StrandMesh Wound(string name,Material look_,int most)=>new StrandMesh(NetRigView.Group(spool,name,Vector3.zero),look_,name,most);
            coilTwine=Wound("Twine of the coils",twine_,3800);coilRopes=Wound("Ropes of the coils",rope,1000);
            if(rod!=null && sea!=null)water=new NettedFish(root,rod,paints,lit,HeronTrawl.Shown,sea);
            for(int n=0;n<2;n++)warps[n]=NetRigView.Part(root,PrimitiveType.Cylinder,rope,Vector3.zero,Vector3.one);
            telltale=NetRigView.Part(root,PrimitiveType.Sphere,orange,Vector3.zero,Vector3.one*.36f);
            trip=NetRigView.Part(root,PrimitiveType.Sphere,orange,Vector3.zero,Vector3.one*.9f);
            shrimp=new ShrimpView(root,Paint,add);scallops=new ScallopView(root,Paint,add);mend=new MendView(root,Paint);
            crane=new CraneView(nets.Crane,deck,Paint("Crane beam",new Color(.6f,.48f,.32f)),Paint("Crane rod",new Color(.2f,.24f,.33f),.9f));
        }
        static readonly Color dark=new Color(.03f,.04f,.045f),pink=new Color(.42f,.15f,.09f); // Behind fish, and a bag full of shrimp.
        public void Dispose()
        {
            folds.Dispose();heart.Dispose();coil.Dispose();coilTwine.Dispose();coilRopes.Dispose();
            foreach(var l in looks.Values)if(l!=null)foreach(var m in l.Bent)if(m!=l.Straight)Object.Destroy(m);
            twine.Dispose();ropes.Dispose();drops.Dispose();shrimp.Dispose();scallops.Dispose();mend.Dispose();crane.Dispose();foreach(var m in paints)Object.Destroy(m);
        } // The boat model destroys the rest.
        internal static void Stretch(Transform rod,Vector3 a,Vector3 b,float radius) // From a to b in the parent's metres.
        {
            rod.localPosition=(a+b)/2;rod.localRotation=Quaternion.FromToRotation(Y,b-a);
            rod.localScale=new Vector3(2*radius,(b-a).magnitude/2,2*radius);
        }
        // Middle of a hand on the grip bar of a pusher, in the pusher's own metres. sign: -1 left, 1 right.
        public static Vector3 Grip(int sign)=>new Vector3(sign*.2f,1.16f,.3f);
        // The pusher that crew slot seat holds, as Show last placed it, or null. Its origin is between the feet, higher while the blade is lifted.
        public Transform Held(HeronTrawl t,int seat)
        {
            for(int n=0;n<2;n++)if(held[n]&&t.Pushers[n].Seat==seat)return tools[n];
            return null;
        }

        // The needle that crew slot seat mends with, see MendView.Held.
        public Transform Needle(HeronTrawl t,int seat)=>mend.Held(t,seat);
        // w: machines and crew. me: this player's crew slot. yaw, pitch: way their camera looks, degrees. sea: height of the drawn sea at a world point.
        public void Show(HeronWatch w,int me,float yaw,float pitch,System.Func<Vector3,float> sea)
        {
            var t=w.Trawl;
            float near=1-Mathf.Exp(-16*Time.deltaTime); // Share of the way to a new place in this frame.
            Net(w,t,sea);crane.Show();pour.Step(w,nets,Time.deltaTime);Catch(w,t);Hoist(w,t);Cloth();Pour();Deck(t,near);Bench(w,t);shrimp.Show(w,me,near);scallops.Show(w,me,near);scallops.Flags(t,sea);mend.Show(w);
            for(int n=0;n<2;n++)
            {
                var p=t.Pushers[n];var tool=tools[n];
                // Until the next packet a guest may still know a holder who has just fallen over the side.
                if(p.Seat<0 || !w.Crew[p.Seat].Active)
                {
                    // Upright against the starboard bulwark, one in front of the other, clear of the rope coil forward of them.
                    tool.localPosition=new Vector3(2.35f-.12f*n,.4f,HeronTrawl.Rack.Y-.05f);
                    tool.localRotation=Quaternion.Euler(0,90,0)*Quaternion.Euler(27.6f,0,0);
                    held[n]=false;continue;
                }
                var h=w.Crew[p.Seat];
                // Turns as slowly as the host turns it, so that your own does not wait for the host's answer.
                float want=p.Seat==me?yaw:h.Yaw;
                turn[n]=held[n]?Mathf.MoveTowardsAngle(turn[n],want,(p.Down?120:298)*Time.deltaTime):p.Yaw*Mathf.Rad2Deg;
                float lift=held[n]?Mathf.MoveTowards(tool.localPosition.y-h.Pos.Y,p.Down?0:.24f,2*Time.deltaTime):.24f; // Blade above the deck, metres.
                held[n]=true;
                tool.localPosition=new Vector3(h.Pos.X,h.Pos.Y+lift,h.Pos.Z);tool.localRotation=Quaternion.Euler(0,turn[n],0);
            }
        }
        void Net(HeronWatch w,HeronTrawl t,System.Func<Vector3,float> sea)
        {
            bool show=t.On && w.NetPhase!=0 && !(t.Dredging && w.NetPhase==3 && w.NetTime<=HeronTrawl.Hang); // At the end the dredge itself takes its place.
            foreach(var rod in warps)rod.gameObject.SetActive(show && t.Dredging);
            telltale.gameObject.SetActive(show && t.Dredging);trip.gameObject.SetActive(show && t.Dredging && w.NetPhase==2);
            if(show)
            {
                var at=t.Mouth.U();
                mouth=towing && (mouth-at).magnitude<8?Vector3.Lerp(mouth,at,1-Mathf.Exp(-6*Time.deltaTime)):at;
            }
            towing=show;
            Vector3 Afloat(Vector3 p){p.y=sea!=null?sea(p):0;return p;} // The place on the sea at p, both in the world.
            nets.Step(w,root.InverseTransformPoint(mouth).N(),p=>root.InverseTransformPoint(Afloat(root.TransformPoint(p.U()))).N(),Time.deltaTime);
            if(!show || !t.Dredging)return;
            // One wire, from the crane's block, which waits where neither the frame between the after windows nor the canopy hides it from the wheel. It bends at the float.
            var middle=Afloat(mouth);
            const float along=3.1f;              // Metres of wire from the block to the float, which is then behind the transom at the height of the horizon.
            Vector3 end=root.InverseTransformPoint(middle-Y*t.Deep),from=nets.Crane.Hub.U()-Y*HeronCrane.Groove,knee=Vector3.MoveTowards(from,end,along)+scallops.Shake(t); // The dredge itself works out of sight.
            Stretch(warps[0],from,knee,.016f);Stretch(warps[1],knee,end,.016f);
            telltale.localPosition=knee;trip.position=middle; // On the surface.
        }
        // Shows what HeronNets worked out: netting, ropes, floats and running water.
        void Cloth()
        {
            void Draw(StrandMesh mesh,List<HeronNets.Strand> strands)
            {
                mesh.Begin();foreach(var s in strands)mesh.Thread(s.A.U(),s.B.U(),s.Radius);
                if(mesh==ropes && crane.Moves)for(int i=1;i<nets.Crane.Cable.Count;i++)mesh.Thread(nets.Crane.Cable[i-1].U(),nets.Crane.Cable[i].U(),.008f); // The crane's cable.
                mesh.Show();
            }
            Draw(twine,nets.Twine);Draw(ropes,nets.Rope);
            drops.Begin();
            foreach(var s in nets.Drops)drops.Thread(s.A.U(),s.B.U(),s.Radius);
            foreach(var (at,speed) in pour.Spray)drops.Thread(at.U(),(at-speed*.02f).U(),.006f);
            drops.Show();
            folds.Show(nets.Folds);heart.Show(nets.Heart);inside.SetColor("_BaseColor",nets.Kind==ShrimpGround.Kind?pink:dark);
            // The coils are built once for each net. After that they only turn, and as many of them are seen as are on the drum.
            var reel=nets.Spool;
            if(coiled!=reel.Net){coiled=reel.Net;coil.Show(coiled.Cloth);Draw(coilTwine,coiled.Twine);Draw(coilRopes,coiled.Rope);}
            coil.Cut(reel.Rings);coilTwine.Cut(reel.Threads);coilRopes.Cut(2*reel.Bits);
            var hub=HeronSpool.Hub.U();spool.localRotation=Quaternion.Euler(reel.Turned*Mathf.Rad2Deg,0,0);spool.localPosition=hub-spool.localRotation*hub;
            while(corks.Count<nets.Corks.Count)corks.Add(NetRigView.Part(root,PrimitiveType.Sphere,orange,Vector3.zero,Vector3.one));
            for(int i=0;i<corks.Count;i++)
            {
                bool on=i<nets.Corks.Count;corks[i].gameObject.SetActive(on);
                if(on){corks[i].localPosition=nets.Corks[i].At.U();corks[i].localScale=Vector3.one*nets.Corks[i].Size;}
            }
        }
        // The fish in the towed trawl, and in the ring net while it is hauled. The first ones that go in are seen, the count on screen has them all.
        void Catch(HeronWatch w,HeronTrawl t)
        {
            bool ring=!t.On && w.NetPhase==3;
            float open=ring?nets.Room/HeronShip.RingRadius:Mathf.Clamp01((deck.TransformPoint(0,0,0)-mouth).magnitude/HeronTrawl.Warp); // 1 with the net all the way out, 0 when it is in.
            var middle=root.TransformPoint(nets.Shoal.U());
            float room=NetBall.Fit(nets.Room,open); // Radius of the ball they swim in, metres. 0 at the end, when they are in the bag.
            int n=water!=null && room>0 && (ring || towing) && pour.Packed==0?t.Within.Count:0; // Fish to draw. None once they are seen in the bag.
            float spread=ring?open:1.5f*open;                        // The trawl is twice as far from the crew as any other net.
            for(int i=0;i<caught.Length;i++)
            {
                if(caught[i])caught[i].gameObject.SetActive(i<n);
                if(i>=n)continue;
                if(!caught[i])NetRigView.Group(caught[i]=NetRigView.Group(root,"Caught fish "+i,Vector3.zero),"Model",Vector3.zero).localRotation=Quaternion.LookRotation(X,-Z); // The models lie on their side with the back toward -X.
                var one=caught[i];var fish=t.Within[i];
                if(caughtKind[i]!=fish.Kind)
                {
                    caughtKind[i]=fish.Kind;Shape(one.GetChild(0),(StockKind)(byte)fish.Kind);
                    water.Forget(new[]{one}); // The new model has no silver yet.
                }
                water.Shine(one,true);
                water.Swim(i,middle,room,spread,out var at,out var way);
                one.SetPositionAndRotation(at,way);
                one.localScale=Vector3.one*(fish.Mark.Scale*NettedFish.Grow(fish.Kind,spread)*((StockKind)(byte)fish.Kind==PoleRig.Nehu?.4f:1)); // Bait is a small anchovy.
            }
            water?.Rest(n);
            if(n==0 && nets.Bag && nets.Wet<3)water?.Splash(0,root.TransformPoint(nets.Broke.U()),nets.Wet,2.2f); // The bag breaks the surface.
        }
        // The wire of the dredge on its way aboard, from the crane's block.
        void Hoist(HeronWatch w,HeronTrawl t)
        {
            if(scallops.Dredge(w,t) is Vector3 ring)
            {
                bool aloft=w.NetPhase==3;                // It hangs from the crane on its way aboard.
                if(aloft){warps[0].gameObject.SetActive(true);Stretch(warps[0],nets.Crane.Hub.U()-Y*HeronCrane.Groove,ring,.018f);}
            }
        }
        // Every fish that FishPour has: packed in the bag, falling, or in the heap.
        void Pour()
        {
            for(int i=0;i<pour.Shown.Count || i<limp.Count;i++)
            {
                if(i>=pour.Shown.Count){limp[i].Root.gameObject.SetActive(false);continue;}
                if(i==limp.Count)
                {
                    var made=NetRigView.Group(root,"Limp fish "+i,Vector3.zero);var part=NetRigView.Group(made,"Model",Vector3.zero);
                    limp.Add(new Limp{Root=made,Part=part,Mesh=part.gameObject.AddComponent<MeshFilter>(),Skin=part.gameObject.AddComponent<MeshRenderer>()});
                }
                var f=pour.Shown[i];var one=limp[i];var look=LookOf(f.Kind);
                one.Root.gameObject.SetActive(look!=null);
                if(look==null)continue;
                if(one.Look!=look)
                {
                    one.Look=look;one.Skin.sharedMaterials=look.Skins;limp[i]=one;
                    one.Part.localPosition=look.At;one.Part.localRotation=look.Turn;one.Part.localScale=look.Scale;
                }
                int step=Mathf.Clamp(Mathf.RoundToInt(f.Bend/.2f*(Bends/2)),-(Bends/2),Bends/2)+Bends/2; // .2: as far as FishPour bends one.
                one.Mesh.sharedMesh=look.Bent[step]?look.Bent[step]:look.Bent[step]=Bend(look,(step-Bends/2)*.2f/(Bends/2));
                one.Root.localPosition=f.At.U();one.Root.localRotation=f.Turn.U();one.Root.localScale=Vector3.one*f.Mark.Scale;
                if(i>=pour.Packed)Note(one.Root,f.Kind,f.Mark);
            }
        }
        // The look of a kind, taken from its model. Null in a scene without it.
        Look LookOf(StockKind kind)
        {
            int key=(byte)kind+(Region.Now.Rod==MarketFish.Pollock?256:0);
            if(looks.TryGetValue(key,out var look))return look;
            var model=NetRigView.Group(root,"Model of a limp fish",Vector3.zero);Shape(model,kind);
            var parts=model.GetComponentsInChildren<MeshFilter>(true);
            if(parts.Length>0)
            {
                // shortcut: of a model with a fine and a simple shape only the simple one, the last, is used, because there may be 220 fish. Add the fine one for those at arm's length when anybody misses it.
                var from=parts[parts.Length-1];
                float whole=model.lossyScale.x;  // Size of the boat model in the world. The fish's own is measured against it.
                var turn=Quaternion.Inverse(model.rotation);
                look=new Look{Straight=from.sharedMesh,Skins=from.GetComponent<MeshRenderer>().sharedMaterials,Long=Long(kind),
                    At=model.InverseTransformPoint(from.transform.position),Turn=turn*from.transform.rotation,Scale=from.transform.lossyScale/whole};
            }
            Object.Destroy(model.gameObject);
            return looks[key]=look;
        }
        // The mesh of a look, bent. A mesh that the game may not read stays straight, see AstraModels.
        static Mesh Bend(Look look,float bend)
        {
            if(bend==0 || !look.Straight.isReadable)return look.Straight;
            var mesh=Object.Instantiate(look.Straight);mesh.name=look.Straight.name+" bent";
            var points=mesh.vertices;var facing=mesh.normals;
            var way=Matrix4x4.TRS(look.At,look.Turn,look.Scale);var back=way.inverse; // From the mesh to the model with its nose toward +Z, and back.
            for(int i=0;i<points.Length;i++)
            {
                var at=way.MultiplyPoint3x4(points[i]).N();var normal=(look.Turn*(facing.Length>0?facing[i]:Y)).N();
                FishPour.Curl(ref at,ref normal,look.Long,bend);
                points[i]=back.MultiplyPoint3x4(at.U());if(facing.Length>0)facing[i]=Quaternion.Inverse(look.Turn)*normal.U();
            }
            mesh.vertices=points;mesh.normals=facing;mesh.RecalculateBounds();mesh.UploadMeshData(true);
            return mesh;
        }
        // Fills one with the model of a dead fish on its side, its middle at the origin and its nose toward +Z. Whatever was in it goes.
        // mark: tells what a piece of rubble is.
        void Shape(Transform one,StockKind kind,FishMark mark=default)
        {
            foreach(Transform old in one)Object.Destroy(old.gameObject);
            if(kind==ScallopGround.Kind || kind==Rubble.Kind)scallops.Piece(one,kind,mark);
            else if(kind==ShrimpGround.Kind)shrimp.Scoop(one);
            else if(kind==PoleRig.Skipjack && add?.Invoke("LooseSkipjack",one,Vector3.zero,0)){}
            else if(kind==salmon && add?.Invoke("LooseSalmon",one,Vector3.zero,0)){}
            else if(kind!=StockKind.Pollock || !add?.Invoke(Region.Now.Rod==MarketFish.Pollock?"LooseAlaskaPollock":"LoosePollock",one,Vector3.zero,0))
                add?.Invoke(kind==StockKind.Herring || kind==PoleRig.Nehu?"LooseHerring":"LooseMackerel",one,Vector3.zero,0); // Also a pollock, in a scene from before it had a model.
        }
        const StockKind salmon=(StockKind)(byte)MarketFish.Salmon;
        static float Long(StockKind kind)=>DeckPile.Long(kind);
        static float Thick(StockKind kind)=>DeckPile.Thick(kind);
        // Lists a fish that has just been placed, so that looking at it shows its size and freshness.
        void Note(Transform one,StockKind kind,FishMark mark)
        {
            if(kind!=ShrimpGround.Kind && kind!=Rubble.Kind)sights?.Add(one.TransformPoint(Z*(Long(kind)/2)),one.TransformPoint(-Z*(Long(kind)/2)),(MarketFish)(byte)kind,mark);
        }
        // The four fish of the next box, where HeronView would put its heap: on the sorting table, then the gutting bench, then the icing bench.
        void Bench(HeronWatch w,HeronTrawl t)
        {
            var kind=(StockKind)(byte)t.BenchKind;
            bool fresh=t.Bench.Count>0 && benchKind!=t.BenchKind && kind!=ShrimpGround.Kind; // Another kind than the last box.
            if(fresh)benchKind=t.BenchKind;
            for(int i=0;i<bench.Length;i++)
            {
                if(!bench[i]){bench[i]=NetRigView.Group(root,"Bench fish "+i,Vector3.zero);bench[i].gameObject.SetActive(false);}
                var one=bench[i];
                bool scallop=kind==ScallopGround.Kind;   // On the table ScallopView draws them. On the benches only the meat is left.
                if(fresh && !scallop)Shape(one,kind);
                else if(fresh){foreach(Transform old in one)Object.Destroy(old.gameObject);scallops.Meat(one);}
                bool sort=w.Raw>0 && !t.Shuck.Busy; // They lie on the sorting table. While ScallopView has shells there, these are the next box on the benches.
                bool show=i<t.Bench.Count && kind!=ShrimpGround.Kind && (!t.Shuck.Busy || w.Sorted+w.Cut>0);
                one.gameObject.SetActive(show);
                if(!show)continue;
                float size=t.Bench[i].Scale,up=Thick(kind)*size; // up: from the plate to its middle, metres.
                float bed=w.Sorted>0?6.67f:8.17f;       // Middle of the gutting bench, or of the icing bench.
                // Side by side on the wide table. On the narrow edge of a bench two lie on two, and round scallop meat lies in one row, clear of the front edge.
                one.localPosition=sort?new Vector3(-2.6f+.15f*i,.95f+up,5.1f+.03f*(i%2)):
                    scallop?new Vector3(-2.08f,.92f,bed+.18f*(i-1.5f)):
                    new Vector3(-2.15f+.14f*(i%2),.92f+up+(i<2?0:Thick(kind)*(t.Bench[i-2].Scale+.3f)),bed+(i<2?-.12f:.12f));
                one.localRotation=Quaternion.Euler(0,i%2*8-4,0);one.localScale=Vector3.one*size;
                Note(one,kind,t.Bench[i]);
            }
        }
        void Deck(HeronTrawl t,float near)
        {
            for(int i=0;i<fish.Count;i++)fish[i].gameObject.SetActive(false);
            var seen=new HashSet<int>(); // Slots with a fish in this frame.
            DeckPile.Settle(t.Loose,lie);
            for(int i=0;i<t.Loose.Count;i++)
            {
                var f=t.Loose[i];
                if(FishPour.Soft(f.Kind))continue; // See Pour.
                while(fish.Count<=f.Slot)
                {
                    var made=NetRigView.Group(root,"Loose fish "+fish.Count,Vector3.zero);
                    fish.Add(made);kinds.Add(-1);made.gameObject.SetActive(false);
                }
                var one=fish[f.Slot];
                int look=(byte)f.Kind+(f.Kind==Rubble.Kind?256*(int)Rubble.Look(f.Mark):0);
                if(kinds[f.Slot]!=look)
                {
                    kinds[f.Slot]=look;Shape(one,f.Kind,f.Mark);
                }
                float fall=f.Fall*HeronWatch.Dt; // Seconds since it went over the hatch.
                float size=f.Kind==ShrimpGround.Kind?1:f.Mark.Scale; // A scoop of shrimp is always the same.
                var at=new Vector3(f.At.X,Thick(f.Kind)*size-4.905f*fall*fall,f.At.Y);
                if(f.Kind==Rubble.Kind && f.Fall>0)at=ScallopView.Over(new Vector3(f.At.X,0,f.At.Y),fall); // It went over the side, not down the hatch.
                var way=Quaternion.Euler(130*fall,f.Yaw*Mathf.Rad2Deg,0);
                // The next bag uses the slots again. A fish that is suddenly elsewhere is another fish.
                float a=placed[f.Slot] && (ground[f.Slot]-at).sqrMagnitude<1?near:1;
                int left=DeckFish.Fresh-f.Out; // Ticks that it still counts as fresh. Stands still between two packets, and only goes down for the same fish.
                if(left>wet[f.Slot])fell[f.Slot]=Time.time-f.Out*HeronWatch.Dt; // Another fish than the slot had before. From here its fall runs by itself.
                else if(!placed[f.Slot])fell[f.Slot]=-99; // It has lain there for long.
                wet[f.Slot]=left;
                var moved=placed[f.Slot] && a<1?(at-ground[f.Slot])*a:Vector3.zero; // Its way in this frame.
                ground[f.Slot]=a<1?ground[f.Slot]+moved:at;face[f.Slot]=Quaternion.Slerp(face[f.Slot],way,a);
                one.localPosition=ground[f.Slot];one.localRotation=face[f.Slot];one.localScale=Vector3.one*size;
                if(f.Kind==Rubble.Kind && Rubble.Look(f.Mark)==RubbleLook.Rock)scallops.Roll(f.Slot,one,moved);
                if(f.Fall==0)
                {
                    // Out of a hanging bag, or out of the dredge that lies on deck.
                    lift[f.Slot]=Vector2.Lerp(lift[f.Slot],new Vector2(lie[i].Up,lie[i].Lean),a);
                    DeckPile.Pose(f.Slot,f.Kind,Time.time-fell[f.Slot],(lift[f.Slot].x,lift[f.Slot].y),t.Dredging?.3f:HeronTrawl.High,out float up,out var turn);
                    one.localPosition+=Y*up;one.localRotation*=turn.U();
                    Note(one,f.Kind,f.Mark);
                }
                one.gameObject.SetActive(true);seen.Add(f.Slot);
            }
            for(int i=0;i<placed.Length;i++)if(!(placed[i]=seen.Contains(i)))wet[i]=0;
        }
    }
}
