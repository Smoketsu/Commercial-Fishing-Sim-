using System.Collections.Generic;
using UnityEngine;
using Object=UnityEngine.Object;

namespace Minnow.Heron
{
    // Draws the Blue Heron's trawl: the net or the dredge's wire astern, the cod end, also of the ring net when it comes aboard, loose fish, the barred hatch and the two pushers. Also the fish in the ring net.
    // Only draws. HeronTrawl owns the rules. Every place is in model metres, Z from the transom, like the rest of HeronView.
    // shortcut: the towed net is floats, ropes and coarse netting, until it gets a model
    sealed class TrawlView
    {
        const float rise=4,ringRise=2;      // Seconds before the end of a haul when the cod end shows at the stern, and the same for the ring net.
        readonly Transform deck,root;       // The boat model, and the parent of everything here.
        readonly Transform astern;          // Floats on the headline of the towed net. Placed in the world.
        readonly Transform[] warps=new Transform[2],tools=new Transform[2]; // Towing ropes, which also lift the cod end, and the pushers.
        const float tail=11,bunt=6;         // Length of the towed net behind its floats, and how far behind them the fish swim, metres.
        const float belly=2.9f;             // From the middle of those fish to the netting on each side of a wide open net, metres. See the rows in the constructor.
        const float least=.27f;             // The narrowest that a net with fish in it is drawn, as a share of its full width. They still fit in, see NetBall.Fit.
        readonly NettedFish water;          // Moves the fish that are still in a net, with their splashes. Null without a rod to copy those from.
        readonly Transform[] caught=new Transform[HeronTrawl.Shown]; // Their models, nose toward +X and back up.
        readonly MarketFish[] caughtKind=new MarketFish[HeronTrawl.Shown]; // The kind each of those shows now. 0 before the first.
        readonly float[] fell=new float[Minnow.Spill.SpillBed.Capacity]; // When the fish in each slot came out of the cod end, seconds.
        readonly int[] wet=new int[Minnow.Spill.SpillBed.Capacity]; // Ticks that the fish in each slot still counted as fresh in the last frame, 0 for an empty slot.
        readonly Transform bag,tie;         // The cod end, and the rope that ties it. Null in a scene without the model.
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
        bool towing,hauled;                 // The net, and the cod end, were drawn in the last frame.
        static readonly Vector3 X=Vector3.right,Y=Vector3.up,Z=Vector3.forward;
        static readonly Vector3 rest=HeronHull.CodEnd.Centre.U()+Z*HeronHull.Mid-Y*(HeronHull.CodEnd.Size.Y/2); // Middle of the cod end on deck.

        static readonly Vector3[] hoists={new Vector3(-2.95f,3.55f,1.85f),new Vector3(3.15f,4.1f,1.16f)}; // Where the lifting ropes leave the port power block and the starboard post. The dredge is towed from the post.

        // sights: where drawn fish are listed for the label over them, or null. rod: see water. sea: height of the drawn sea at a world point, or null. add: copies a detailed model by name, see ShipView.AddGear. deck: parent, the boat model. look: any lit material, for its shader when HDRP/Lit is missing.
        public TrawlView(Transform deck,Material look,System.Func<string,Transform,Vector3,float,Transform> add,FishSights sights=null,FishView.Rig rod=null,System.Func<Vector3,float> sea=null)
        {
            this.deck=deck;this.add=add;this.sights=sights;
            root=NetRigView.Group(deck,"Trawl",Vector3.zero);
            Shader lit=Shader.Find("HDRP/Lit");
            if(!lit)lit=look.shader;
            Material Paint(string name,Color tint,float metal=.1f)=>NetRigView.Paint(paints,lit,name,tint,metal);
            Material rope=Paint("Rope",new Color(.62f,.5f,.3f),0),orange=Paint("Float",new Color(.95f,.3f,.06f),0);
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
            // The cod end, the size of HeronHull.CodEnd, tied off at the forward end.
            bag=NetRigView.Group(root,"Cod end",rest);
            var net=add?.Invoke("CodEnd",bag,Vector3.zero,0);
            if(net)tie=net.Find("Tie");
            // The towed net: a line of floats, and a rope to each end of it.
            astern=NetRigView.Group(root,"Headline",Vector3.zero);
            for(int i=-4;i<=4;i++)NetRigView.Part(astern,PrimitiveType.Sphere,orange,X*(i*HeronTrawl.HalfMouth/4),Vector3.one*.42f);
            NetRigView.Pipe(astern,rope,-X*HeronTrawl.HalfMouth,X*HeronTrawl.HalfMouth,.025f);
            // Its netting narrows behind them to the cod end, which has a float of its own.
            var twine=Paint("Twine",new Color(.045f,.24f,.21f),0);
            float[] back={0,2.5f,5,8,tail},half={HeronTrawl.HalfMouth,5,3.8f,2.2f,.2f}; // Rows of the netting: metres behind the floats, and half their width there.
            for(int row=1;row<back.Length;row++)
            {
                NetRigView.Pipe(astern,twine,new Vector3(-half[row],0,-back[row]),new Vector3(half[row],0,-back[row]),.02f);
                for(int i=-2;i<=2;i++)NetRigView.Pipe(astern,twine,new Vector3(half[row-1]*i/2,0,-back[row-1]),new Vector3(half[row]*i/2,0,-back[row]),.02f);
            }
            NetRigView.Part(astern,PrimitiveType.Sphere,orange,Z*-tail,Vector3.one*.55f);
            if(rod!=null && sea!=null)water=new NettedFish(root,rod,paints,lit,HeronTrawl.Shown,sea);
            for(int n=0;n<2;n++)warps[n]=NetRigView.Part(root,PrimitiveType.Cylinder,rope,Vector3.zero,Vector3.one);
            telltale=NetRigView.Part(root,PrimitiveType.Sphere,orange,Vector3.zero,Vector3.one*.36f);
            trip=NetRigView.Part(root,PrimitiveType.Sphere,orange,Vector3.zero,Vector3.one*.9f);
            shrimp=new ShrimpView(root,Paint,add);scallops=new ScallopView(root,Paint,add);mend=new MendView(root,Paint);
        }
        public void Dispose(){shrimp.Dispose();scallops.Dispose();mend.Dispose();foreach(var m in paints)Object.Destroy(m);} // The boat model destroys the rest.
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
            Net(w,t,sea);Catch(w,t);Bag(w,t);Deck(t,near);Bench(w,t);shrimp.Show(w,me,near);scallops.Show(w,me,near);scallops.Flags(t,sea);mend.Show(w);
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
            bool show=t.On && w.NetPhase!=0 && !(w.NetPhase==3 && w.NetTime<=rise); // At the end the cod end takes its place.
            astern.gameObject.SetActive(show);
            foreach(var rod in warps)rod.gameObject.SetActive(show);
            telltale.gameObject.SetActive(show && t.Dredging);trip.gameObject.SetActive(show && t.Dredging && w.NetPhase==2);
            if(!show){towing=false;return;}
            astern.gameObject.SetActive(!t.Dredging); // The dredge works out of sight.
            var at=t.Mouth.U();
            mouth=towing && (mouth-at).magnitude<8?Vector3.Lerp(mouth,at,1-Mathf.Exp(-6*Time.deltaTime)):at;
            towing=true;
            Vector3 stern=deck.TransformPoint(0,.85f,0),pull=stern-mouth;pull.y=0; // From the net to the boat.
            if(pull.sqrMagnitude<.01f)pull=Z;
            astern.localScale=new Vector3(Mathf.Max(t.Within.Count>0?least:.05f,Mathf.Clamp01(pull.magnitude/HeronTrawl.Warp)*(t.Shut?.5f:1))*t.Half/HeronTrawl.HalfMouth,1,1); // It opens as it goes out.
            Vector3 Afloat(Vector3 p){p.y=(sea!=null?sea(p):0)-(t.Shrimping || t.Dredging?t.Deep:0);return p;} // The shrimp net and the dredge sink out of sight.
            var middle=Afloat(mouth);
            astern.position=middle;astern.rotation=Quaternion.LookRotation(middle-Afloat(mouth-pull.normalized*tail)); // It lies on the swell.
            if(t.Dredging)
            {
                // One wire, from the starboard post, where neither the frame between the after windows nor the canopy hides it from the wheel. It bends at the float.
                const float along=3.1f;          // Metres of wire from the post to the float, which is then behind the transom at the height of the horizon.
                Vector3 end=root.InverseTransformPoint(middle),knee=Vector3.MoveTowards(hoists[1],end,along)+scallops.Shake(t);
                Stretch(warps[0],hoists[1],knee,.016f);Stretch(warps[1],knee,end,.016f);
                telltale.localPosition=knee;trip.position=middle+Y*t.Deep; // On the surface.
                return;
            }
            for(int n=0;n<2;n++)
                Stretch(warps[n],new Vector3(n==0?-.5f:.5f,.85f,.05f),
                    root.InverseTransformPoint(astern.TransformPoint((n==0?-1:1)*HeronTrawl.HalfMouth,0,0)),.018f);
        }
        // The fish in the towed trawl, and in the ring net while it is hauled. The first ones that go in are seen, the count on screen has them all.
        void Catch(HeronWatch w,HeronTrawl t)
        {
            bool ring=!t.On && w.NetPhase==3;
            float open=ring?w.NetTime/6:Mathf.Clamp01((deck.TransformPoint(0,0,0)-mouth).magnitude/HeronTrawl.Warp); // 1 with the net all the way out, 0 when it is in. 6: seconds of the ring's haul, see HeronView.Gear.
            var middle=ring?deck.TransformPoint(-10,0,2):astern.TransformPoint(0,0,-bunt);
            float room=NetBall.Fit(ring?HeronShip.RingRadius*open:belly*astern.localScale.x,open); // Radius of the ball they swim in, metres. 0 in the last moments of the ring, when they are out of the water.
            int n=water!=null && room>0 && (ring || towing)?t.Within.Count:0; // Fish to draw.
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
        }
        void Bag(HeronWatch w,HeronTrawl t)
        {
            if(scallops.Dredge(w,t) is Vector3 ring)
            {
                bool aloft=w.NetPhase==3;                // It hangs from both hoists on its way aboard.
                for(int n=0;n<2;n++)
                    if(aloft){warps[n].gameObject.SetActive(true);Stretch(warps[n],hoists[n],ring,.018f);}
            }
            bool bait=t.Within.Count>0 && t.Within[0].Kind==(MarketFish)(byte)PoleRig.Nehu; // It goes into the tank, not on deck.
            float start=t.On?rise:ringRise;
            // On its way aboard. The ring net also stays up there, upside down, until all its fish have dropped on deck.
            bool coming=!t.Dredging && (w.NetPhase==3 && w.NetTime<=start && t.Bag>0 && !bait || t.Open && !t.Landed),show=coming || t.Landed && !t.Dredging;
            bag.gameObject.SetActive(show);
            if(!show){hauled=false;return;}
            var at=rest;var way=Quaternion.identity; // Where it lies, and how it is turned.
            if(coming)
            {
                // Up from the water with the tied end down, over the transom beside the life ring's post, and it hangs above the deck until the winch lets go.
                float u=Mathf.InverseLerp(start,.1f,w.NetTime); // Share of the path.
                Vector3 a=new Vector3(-.5f,-2.2f,-2.85f),b=new Vector3(-.5f,3.8f,-1.85f),c=rest+new Vector3(0,1.6f,-.45f); // Start, bend and end of the path.
                way=Quaternion.Euler(90,0,0);
                at=Vector3.Lerp(Vector3.Lerp(a,b,u),Vector3.Lerp(b,c,u),u);
            }
            at+=Y*.01f; // The ship's deck rises up to 9 mm here, which would hide the strands that lie flat.
            float near=hauled?1-Mathf.Exp((coming?-16:-6)*Time.deltaTime):1; // Share of the way in this frame. Slow enough to see it drop and lie down.
            bag.localPosition=Vector3.Lerp(bag.localPosition,at,near);bag.localRotation=Quaternion.Slerp(bag.localRotation,way,near);
            float full=Mathf.Lerp(.3f,1,t.Bag/32f);  // Sinks as the fish run out.
            bag.localScale=new Vector3(Mathf.Lerp(.8f,1,full),full,1);
            if(coming)for(int n=0;n<2;n++)
            {
                warps[n].gameObject.SetActive(true);
                Stretch(warps[n],hoists[n],root.InverseTransformPoint(bag.TransformPoint(0,.35f,-.9f)),.018f); // To the lacing at the bag's aft end.
            }
            if(tie)tie.gameObject.SetActive(!t.Open);
            hauled=true;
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
        static float Long(StockKind kind)=>kind==ScallopGround.Kind?.17f:kind==PoleRig.Skipjack || kind==salmon?.6f:kind==StockKind.Pollock?.48f:kind==StockKind.Herring?.26f:.31f; // Length of those models, metres.
        static float Thick(StockKind kind)=>kind==ScallopGround.Kind || kind==Rubble.Kind?0:kind==PoleRig.Skipjack?.06f:kind==salmon?.045f:kind==StockKind.Pollock?.036f:kind==StockKind.Herring?.018f:.025f; // Height of their middle above what they lie on, metres.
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
        // Lifts and turns a fish that has just been placed where it will lie, while it still falls. i: any number of its own. age: seconds since it fell.
        static void Tumble(Transform one,int i,float age)
        {
            var (up,turn)=NetBall.Drop(age);
            one.localPosition+=Y*up;one.localRotation*=Quaternion.Euler((i%3-1)*.4f*turn,0,i%2==0?turn:-turn);
        }
        void Deck(HeronTrawl t,float near)
        {
            for(int i=0;i<fish.Count;i++)fish[i].gameObject.SetActive(false);
            var seen=new HashSet<int>(); // Slots with a fish in this frame.
            foreach(var f in t.Loose)
            {
                while(fish.Count<=f.Slot)
                {
                    var made=NetRigView.Group(root,"Loose fish "+fish.Count,Vector3.zero);
                    fish.Add(made);kinds.Add(-1);made.gameObject.SetActive(false);
                }
                var one=fish[f.Slot];
                int looks=(byte)f.Kind+(f.Kind==Rubble.Kind?256*(int)Rubble.Look(f.Mark):0);
                if(kinds[f.Slot]!=looks)
                {
                    kinds[f.Slot]=looks;Shape(one,f.Kind,f.Mark);
                }
                float fall=f.Fall*HeronWatch.Dt; // Seconds since it went over the hatch.
                float size=f.Kind==ShrimpGround.Kind?1:f.Mark.Scale; // A scoop of shrimp is always the same.
                var at=new Vector3(f.At.X,Thick(f.Kind)*size-4.905f*fall*fall,f.At.Y);
                if(f.Kind==Rubble.Kind && f.Fall>0)at=ScallopView.Over(new Vector3(f.At.X,0,f.At.Y),fall); // It went over the side, not down the hatch.
                var way=Quaternion.Euler(130*fall,f.Yaw*Mathf.Rad2Deg,0);
                // The next bag uses the slots again. A fish that is suddenly elsewhere is another fish.
                float a=placed[f.Slot] && (one.localPosition-at).sqrMagnitude<1?near:1;
                int left=DeckFish.Fresh-f.Out; // Ticks that it still counts as fresh. Stands still between two packets, and only goes down for the same fish.
                if(left>wet[f.Slot])fell[f.Slot]=Time.time-f.Out*HeronWatch.Dt; // Another fish than the slot had before. From here its fall runs by itself.
                else if(!placed[f.Slot])fell[f.Slot]=-9;
                wet[f.Slot]=left;
                float age=Time.time-fell[f.Slot];
                var to=Vector3.Lerp(one.localPosition,at,a);
                bool drops=age<1;            // Its slide along the deck is smoothed, but not its fall, which starts from its place on deck again in each frame.
                if(drops)to.y=at.y;
                var moved=placed[f.Slot] && a<1?to-one.localPosition:Vector3.zero; // Its way in this frame.
                one.localPosition=to;one.localRotation=drops?way:Quaternion.Slerp(one.localRotation,way,a);one.localScale=Vector3.one*size;
                if(f.Kind==Rubble.Kind && Rubble.Look(f.Mark)==RubbleLook.Rock)scallops.Roll(f.Slot,one,moved);
                if(f.Fall==0){Tumble(one,f.Slot,age);Note(one,f.Kind,f.Mark);}
                one.gameObject.SetActive(true);seen.Add(f.Slot);
            }
            for(int i=0;i<placed.Length;i++)if(!(placed[i]=seen.Contains(i)))wet[i]=0;
        }
    }
}
