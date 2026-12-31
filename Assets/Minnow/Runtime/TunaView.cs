using System.Collections.Generic;
using Minnow.Icing;
using UnityEngine;
using Object=UnityEngine.Object;

namespace Minnow
{
    // Local presentation of the tuna gear: the two heavy rods, balloons, bait tub, harpoon, gaff, ropes, ice and the fish.
    // No colliders, like the rest of the presentation hull. Everything but the tub is a stand-in until its own model is ready.
    sealed class TunaView
    {
        const float Bend=9;                 // Degrees each joint of a rod bends at full strain. Trial.
        const int Pieces=16;                // Bits of bait drawn in a full slick.
        static readonly Vector3 X=Vector3.right,Y=Vector3.up,Z=Vector3.forward;
        // Middles of the packed tuna, deck metres. They lie on their side, half a metre thick. The one being worked on lies between the first two.
        static readonly Vector3[] Beds={new Vector3(1.1f,.25f,-2.9f),new Vector3(-.95f,.25f,-3.4f),new Vector3(0,.25f,-1.2f)};

        readonly ShipView view;             // Holds the detailed models and the rods.
        readonly Transform hull,root;       // Drawn hull, and the parent of everything here.
        readonly Transform fish;            // The tuna on the gear. Nose toward +Z, back up.
        readonly Transform[] packed=new Transform[TunaRig.Limit]; // Tuna under ice.
        readonly Transform[] lines=new Transform[2],balloons=new Transform[2]; // One of each for the port and the starboard rod.
        readonly Transform harpoon,gaff,rope; // rope: the harpoon's line.
        readonly Transform dart;            // The harpoon's bronze point, which stays in the fish. Null in a scene without the model, where the harpoon is a pipe.
        readonly Vector3 seat;              // Where the dart sits on the shank, metres from the after hand on the model.
        readonly Transform hook;            // The gaff's hook end, which moves out along the pole. Null in a scene without the model, where the gaff is a pipe.
        readonly Mesh pole;                 // The gaff's mesh. Destroyed with the view.
        const float Hook=2.15f;             // From the after hand to the bend of the hook on the model, metres.
        readonly Transform[] nooses=new Transform[2]; // The tail rope lying ready at the port and the starboard rail. Null without its model.
        readonly Transform[] links=new Transform[14]; // Straight pieces of the tail rope, from the fish through every hand on it.
        readonly float wide;                // Width of those pieces, metres.
        readonly TunaRodView[] heavy=new TunaRodView[2]; // The port and the starboard rod. Null in a scene without their model, where two ordinary rods stand in.
        readonly Mesh bent;                 // Their mesh. Destroyed with the view.
        readonly Transform[] bits=new Transform[Pieces],lumps=new Transform[TunaRig.Packs],loads=new Transform[6]; // Bait in the water, ice on the fish on deck, and ice in each crew slot's arms.
        readonly List<Mesh> heaps=new List<Mesh>(); // Two shapes of a load of crushed ice. Destroyed with the view.
        readonly List<Material> paints=new List<Material>(); // Destroyed with the view.
        readonly Vector3[] grips=new Vector3[2]; // Left and right hand of whoever winds, or of this player on their ice tray, the tail rope or a pole, world metres.
        const float Raised=.25f;            // How far an ordinary rod that stands in for one stands up out of its holder, metres. The reel clears the rail and the butt stays in the tube.
        readonly float[] crank=new float[2]; // Angle each rod's crank is drawn at, degrees. Eased, because turns are counted in whole quarters.
        Vector3 place;                      // Where the fish is on screen, hull metres. Eased, because guests hear of it ten times a second.
        TunaStage shown;                    // Stage drawn last.
        internal const float Throw=10;      // How fast the harpoon flies, metres a second. Trial.
        internal const float Pole=.95f;     // Half its length, metres.
        // How much of it sticks out behind the right hand, metres. mine: this player's own, which runs back past the camera. A crewmate holds
        // it near its end, or it would come out of their back or their hair.
        internal static float Behind(bool mine)=>mine?.7f:.2f;
        // How far its middle is ahead of whoever holds it, metres. .3: their right hand, see Hold.
        internal static float Ahead(bool mine)=>.3f+Pole-Behind(mine);
        // Draws a whole pole in the hands from Hold. hand: the right one. look: the way it points. up: the boat's. All in the world.
        internal static void Carry(Transform pole,Vector3 hand,Vector3 look,Vector3 up,bool mine)=>Lay(pole,hand-look*Behind(mine),hand+look*(2*Pole-Behind(mine)),up);
        bool fresh=true;                    // Nothing shown yet, so older throws are no news.
        byte throws,hits;                   // Counters shown last. A change starts a flight.
        bool hit;                           // The last throw held.
        float flown=1,back;                 // How far the harpoon has flown, and how far a missed one is pulled back, 0 to 1.
        Vector3 start,splash;               // Where the flight started, and where a miss meets the water. Middle of the harpoon, hull metres.
        Quaternion aim=Quaternion.FromToRotation(Vector3.up,new Vector3(0,-1,-.3f)); // The way it flew, and sticks in the fish. Its point is toward +Y.
        float heave;                        // Whose turn it is on the rope, 0 the left hand forward, 1 the right. Eased.
        /// <summary>The harpoon is in the air.</summary>
        public bool Aloft=>flown<1;
        public bool Bar {get;private set;}  // This player's hands are round the tail rope, the harpoon or the gaff.
        /// <summary>Way the rope or the pole runs from this player's hands, in the world.</summary>
        public Vector3 BarWay {get;private set;}
        public bool Held {get;private set;} // Somebody winds the rod.
        public bool Tray {get;private set;} // This player carries a tray of ice.
        /// <summary>Way the rod that is wound points, in the world. Its tip is toward +Z.</summary>
        public Quaternion Rod {get;private set;}
        /// <summary>Where its holder is, world metres.</summary>
        public Vector3 Holder {get;private set;}
        /// <summary>Which hand winds it. 0 left, 1 right.</summary>
        public int Crank=>heavy[0]!=null?1:0;
        /// <summary>Where a hand of the angler, the ice carrier or whoever hauls is, world metres. side: 0 left, 1 right.</summary>
        public Vector3 Grip(int side)=>grips[side];

        public TunaView(ShipView ship)
        {
            view=ship;hull=ship.hull;
            root=NetRigView.Group(hull,"Tuna gear",Vector3.zero);
            Shader lit=Shader.Find("HDRP/Lit");
            if(!lit)lit=ship.panel.sharedMaterial.shader;
            Material Paint(string name,Color tint,float metal=.1f)=>NetRigView.Paint(paints,lit,name,tint,metal);
            Material cord=Paint("Tuna line",new Color(.8f,.85f,.8f),0),twine=Paint("Tail rope",new Color(.82f,.68f,.3f),0),
                steel=Paint("Harpoon",new Color(.55f,.6f,.62f),.7f),rubber=Paint("Balloon",new Color(.95f,.25f,.08f),0),
                bait=Paint("Cut herring",new Color(.7f,.62f,.6f),0),ice=Paint("Broken ice",new Color(.76f,.85f,.9f),0);
            for(int i=0;i<2;i++)heaps.Add(Heap(i));
            view.AddGear("LineTub",root,TunaRig.Tub.U());
            fish=Body("Tuna");
            for(int i=0;i<packed.Length;i++)
            {
                packed[i]=NetRigView.Group(root,"Packed tuna "+(i+1),Beds[i]);
                var body=Body("Tuna");body.SetParent(packed[i],false);body.localRotation=Quaternion.Euler(0,0,90); // On its side.
                for(int k=0;k<4;k++)BoatIceView.Shape(packed[i],heaps[k%2],ice).localPosition=new Vector3(.05f*(k%2),.05f,-.7f+.45f*k);
            }
            for(int k=0;k<2;k++)
            {
                lines[k]=NetRigView.Part(root,PrimitiveType.Cylinder,cord,Vector3.zero,Vector3.one);
                balloons[k]=NetRigView.Part(root,PrimitiveType.Sphere,rubber,Vector3.zero,Vector3.one*.32f);
                if(ship.HasGear("TunaRod"))heavy[k]=new TunaRodView(ship,root,cord,ref bent);
            }
            if(ship.HasGear("TunaHarpoon"))
            {
                harpoon=Harpoon(ship,root);
                dart=harpoon.GetChild(0).Find("Dart");seat=dart.localPosition;
            }
            else harpoon=NetRigView.Pipe(root,steel,-Z,Z,.016f);
            if(ship.HasGear("Gaff"))
            {
                gaff=ship.AddGear("Gaff",root,Vector3.zero);
                hook=NetRigView.Group(gaff,"Hook end",Vector3.zero);
                // shortcut: only the bare wood between the forward grip and the lashing gets longer, about twice for a usual reach. Order a longer gaff if its grain looks drawn out
                TunaRodView.Skin(gaff,new[]{gaff,hook},ref pole,z=>(z-.95f)/.855f,new Bounds(Z*2.4f,new Vector3(.4f,.4f,5.4f)));
            }
            else gaff=NetRigView.Pipe(root,steel,-Z,Z,.014f);
            bool looped=ship.HasGear("TailRope");               // The tail rope has its model, and the drawn pieces take its colour and width.
            if(looped)for(int k=0;k<2;k++)nooses[k]=ship.AddGear("TailRope",root,new Vector3(k==0?-1.93f:1.93f,.006f,-3.98f));
            Material tail=looped?Paint("Tail rope, worn",new Color(.36f,.38f,.375f),0):twine;wide=looped?.014f:.024f;
            rope=NetRigView.Part(root,PrimitiveType.Cylinder,dart?Paint("Tarred line",new Color(.2f,.17f,.13f),0):twine,Vector3.zero,Vector3.one);
            for(int i=0;i<links.Length;i++)links[i]=NetRigView.Part(root,PrimitiveType.Cylinder,tail,Vector3.zero,Vector3.one);
            for(int i=0;i<bits.Length;i++)bits[i]=NetRigView.Part(root,PrimitiveType.Cube,bait,Vector3.zero,new Vector3(.07f,.03f,.05f));
            for(int i=0;i<lumps.Length;i++){lumps[i]=BoatIceView.Shape(root,heaps[i%2],ice);lumps[i].localPosition=TunaRig.Bed.U()+new Vector3(0,.3f,-.7f+.45f*i);}
            for(int i=0;i<6;i++)loads[i]=IceTray();
        }
        // The harpoon's model in a frame that Lay can place. Only when the scene has the model.
        internal static Transform Harpoon(ShipView ship,Transform root)
        {
            var frame=NetRigView.Group(root,"Harpoon",Vector3.zero);frame.localScale=new Vector3(1,Pole,1); // As Lay leaves it, for a guest who first sees it in the fish.
            var model=ship.AddGear("TunaHarpoon",frame,-Y*(.25f/Pole)); // Its origin is the after hand, .25 m behind the middle, and its line runs along the lower side.
            model.localRotation=Quaternion.FromToRotation(Z,Y);model.localScale=new Vector3(1,1,1/Pole); // Lay makes a pole Pole times as long as it is.
            return frame;
        }
        // A copy of the fish tray with its ice, without its lid and its fish.
        Transform IceTray()
        {
            var from=view.fish.crate;                           // The tray of the rod fishing.
            var t=Object.Instantiate(from.gameObject,root).transform;t.name="Tray of ice";
            t.GetChild(view.fish.ice.GetSiblingIndex()).gameObject.SetActive(true);
            t.GetChild(view.fish.contents.GetSiblingIndex()).gameObject.SetActive(false);
            foreach(var x in view.fish.batch)t.GetChild(x.GetSiblingIndex()).gameObject.SetActive(false);
            return t;
        }
        // One load of crushed ice over the back of a fish: broken pieces in an arch across it. seed: which of the shapes.
        static Mesh Heap(int seed)
        {
            const int count=160;                                // Pieces.
            var dice=new System.Random(300+seed);
            float R()=>(float)dice.NextDouble();
            var points=new List<Vector3>();
            for(int i=0;i<count;i++)
            {
                float round=(-20+220*R())*Mathf.Deg2Rad,far=.9f+.25f*R(),size=.06f+.07f*R(); // Place on the arch, how far out, and metres across.
                var at=new Vector3(.38f*far*Mathf.Cos(round),.24f*far*Mathf.Sin(round),.6f*(R()-.5f));
                var turn=Quaternion.Euler(360*R(),360*R(),360*R());
                foreach(var p in IceCrust.Shard(i%5))points.Add(at+turn*p.U()*size);
            }
            var ids=new int[points.Count];
            for(int i=0;i<ids.Length;i++)ids[i]=i;
            var mesh=new Mesh{name="Crushed ice"};
            mesh.SetVertices(points);mesh.triangles=ids;mesh.RecalculateNormals();mesh.RecalculateBounds();
            return mesh;
        }
        // One tuna in a group of its own. LooseTuna lies on its side with its back toward -X, PackingMackerel with its back toward +X.
        Transform Body(string name)
        {
            var t=NetRigView.Group(root,name,Vector3.zero);
            bool made=view.HasGear("LooseTuna"); // Not in a scene from before it had a model.
            var body=view.AddGear(made?"LooseTuna":"PackingMackerel",t,Vector3.zero);
            if(!body)return t;
            body.localRotation=Quaternion.Euler(0,0,made?-90:90);
            if(!made)body.localScale=Vector3.one*6;
            return t;
        }
        void Rods(bool all)
        {
            if(!view || !view.fish)return;
            for(int n=0;n<6;n++){var rod=view.fish.rods[n];if(rod!=null && rod.grip)rod.grip.gameObject.SetActive(all || heavy[0]==null && TunaRig.IsRod(n));}
        }
        public void Dispose()
        {
            Rods(true);
            if(root)Object.Destroy(root.gameObject);
            foreach(var m in paints)Object.Destroy(m);
            foreach(var m in heaps)Object.Destroy(m);
            Object.Destroy(bent);Object.Destroy(pole);
        }
        static void On(Transform t,bool on){if(t.gameObject.activeSelf!=on)t.gameObject.SetActive(on);}
        // Lays a cylinder between two world points. thick: its width, metres.
        internal static void Stretch(Transform t,Vector3 a,Vector3 b,float thick)
        {
            t.position=(a+b)*.5f;t.rotation=Quaternion.FromToRotation(Y,b-a);t.localScale=new Vector3(thick,(b-a).magnitude*.5f,thick);
        }

        // s: gear state. world: blended crew. me: this player's id. eye: their camera. ocean: the drawn sea.
        public void Show(TunaState s,in Snapshot world,ulong me,Transform eye,Ocean ocean)
        {
            Rods(false);Held=Tray=Bar=false;
            float Sea(Vector3 at)=>ocean.DisplayHeight(at.N()); // Height of the water at a world place.
            Vector3 Afloat(Vector3 at,float under=TunaRig.Under){var w=hull.TransformPoint(at);w.y=Sea(w)-under;return hull.InverseTransformPoint(w);} // Just below the drawn surface, as the host has it. at: hull metres. under: metres below it.
            float side=s.Corner==0?-1:1;                        // Side of the boat the fish is on.
            bool alongside=s.Stage>TunaStage.Circle;
            // A new throw starts where the harpoon was drawn last. A miss flies on to the water.
            if(!fresh && (byte)(s.Throws-throws)==1)
            {
                flown=back=0;hit=s.Hits!=hits;start=harpoon.localPosition;aim=harpoon.localRotation;
                Vector3 o=harpoon.position,d=harpoon.up;
                splash=hull.InverseTransformPoint(o+d*(d.y<-.05f?Mathf.Clamp((Sea(o+d*4)-o.y)/d.y,2,8):8)); // Afloat below puts it on the water, also for a level pole.
            }
            fresh=false;throws=s.Throws;hits=s.Hits;
            bool wait=Aloft && hit;                             // The fish stays where it was until the harpoon is there.
            // The fish. Far off it is too deep to see.
            On(fish,s.Stage>=TunaStage.Circle);
            float up=s.Need==0?0:s.Pulls/(float)s.Need;         // How far it has been hauled in.
            var slide=TunaRig.Slide(up,out float tilt).U();     // Its middle on the way in, and how far its nose hangs down.
            Vector3 to=s.Stage switch
            {
                TunaStage.Circle=>new Vector3(side*1.6f+3.2f*Mathf.Cos(Time.time*1.05f),-1-s.Deep,-5+3.2f*Mathf.Sin(Time.time*1.05f)),
                TunaStage.Roped when s.Pulls>0=>Mathf.Abs(place.x)>.9f && place.z>-6?new Vector3(side*3.4f,-.9f,-7):slide, // Round the stern corner first.
                TunaStage.Roped=>TunaRig.Hang(s.Socket,out _).U(),
                TunaStage.Deck=>TunaRig.Bed.U()+Y*.25f,
                TunaStage.Side or TunaStage.Dart or TunaStage.Gaffed=>Afloat(s.At.U()),
                _=>s.At.U()
            };
            float ease=1-Mathf.Exp(-8*Time.deltaTime);
            bool sudden=shown==TunaStage.Fight || shown==TunaStage.None || s.Stage==TunaStage.Side && shown!=TunaStage.Side; // It was not on screen yet, or it just came up beside the boat, where a throw already counts.
            if(sudden)place=to;
            else if(!wait)place=Vector3.MoveTowards(place,Vector3.Lerp(place,to,ease),(s.Stage==TunaStage.Dart?2:6)*Time.deltaTime); // A harpooned one is pulled in at 2 m/s.
            shown=s.Stage;
            TunaRig.Hang(s.Socket,out var nose);
            var turn=s.Stage switch                             // How it lies, hull axes.
            {
                TunaStage.Circle=>Quaternion.Euler(0,-Time.time*1.05f*Mathf.Rad2Deg,0),
                TunaStage.Dart or TunaStage.Gaffed=>Quaternion.Euler(0,0,-side*50), // Rolled on its side at the rail.
                TunaStage.Roped when s.Pulls>0=>Quaternion.Euler(tilt,180,0), // Tail first and back up, so it fits between the posts.
                TunaStage.Deck=>Quaternion.Euler(0,0,90),
                TunaStage.Roped=>Quaternion.LookRotation(nose.U(),Y),
                _=>Quaternion.Euler(0,5*Mathf.Sin(Time.time*5),0)
            };
            fish.localPosition=place;
            if(!wait)fish.localRotation=sudden?turn:Quaternion.Slerp(fish.localRotation,turn,ease);
            for(int i=0;i<packed.Length;i++)On(packed[i],i<s.Landed);
            for(int i=0;i<lumps.Length;i++)On(lumps[i],s.Stage==TunaStage.Deck && i<s.Packs);

            for(int k=0;k<2;k++)
            {
                int n=k==0?TunaRig.First:TunaRig.Second;float outer=k==0?-1:1; // Socket, and its side of the boat.
                var own=heavy[k];var rig=view.fish.rods[n];         // The tuna rod, or the ordinary one that stands in for it.
                bool on=s.Use[k]==RodUse.Fish && s.Stage<=TunaStage.Side && s.Stage!=TunaStage.None,soak=s.Use[k]==RodUse.Soak;
                On(lines[k],on || soak);On(balloons[k],soak);
                if(own==null && (rig==null || !rig.grip || !on && !soak))continue;
                Vector3 far=hull.TransformPoint(new Vector3(outer*6,0,-13-6*k));                   // The balloon, one farther off than the other.
                far.y=Sea(far)+.08f;
                Vector3 end=soak?far:s.Stage==TunaStage.Fight?new Vector3(s.At.X,-s.Deep,s.At.Z):fish.position;
                var socket=hull.TransformPoint(Deck.Socket(n).U());
                var way=on || soak?Vector3.ProjectOnPlane(end-socket,hull.up):hull.right*outer-hull.forward; // Without a bait it leans out over the corner.
                if(way.sqrMagnitude<.5f)way=hull.right*outer;
                float strain=on?Mathf.Clamp(s.Strain,0,1.6f):soak?.1f:0;
                var lean=Quaternion.LookRotation(way,hull.up)*Quaternion.Euler(-50+6*(s.Stage==TunaStage.Circle && s.Lifting?-1:0),0,0); // Way the rod points.
                if(on)crank[k]=Mathf.LerpAngle(crank[k],s.Turns*90,1-Mathf.Exp(-12*Time.deltaTime));
                Vector3 top,left,right;                             // The last eye or roller, and what each hand holds.
                if(own!=null){top=own.Show(socket,lean,strain,crank[k],on || soak);left=own.Left;right=own.Right;}
                else
                {
                    rig.grip.SetPositionAndRotation(socket+lean*Z*Raised,lean);
                    for(int j=0;j<rig.blank.Length;j++)rig.blank[j].localRotation=Quaternion.Euler(Bend*strain,0,0);
                    if(on)rig.crank.localRotation=Quaternion.Euler(crank[k],0,0);
                    int last=rig.blank.Length-1;
                    top=rig.blank[last].TransformPoint(RodMotion.Eye(last).U());
                    left=rig.crank.TransformPoint(RodMotion.Handle.U());right=rig.grip.TransformPoint(new Vector3(0,0,-.09f)); // The right hand is between the reel and the holder.
                }
                if(!on && !soak)continue;
                Stretch(lines[k],top,end,.008f);
                balloons[k].position=far;
                if(!on || s.Owner[k]==0)continue;
                bool mine=world.At(s.Owner[k]-1).Id==me;            // This player winds it.
                if(mine){Held=true;Rod=lean;Holder=socket;grips[0]=left;grips[1]=right;}
                else view.HoldRod(s.Owner[k]-1,lean,left,right,Crank);
            }
            // Bait drifts from the tub along the side and astern.
            for(int i=0;i<bits.Length;i++)
            {
                bool seen=s.Stage==TunaStage.None && i<s.Slick*Pieces;On(bits[i],seen);
                if(!seen)continue;
                float gone=Mathf.Repeat(Time.time*.45f+i*1.31f,21);   // Metres astern of the tub.
                var at=hull.TransformPoint(new Vector3(-2.9f-.06f*gone+.4f*Mathf.Sin(i*2.4f),0,-1.5f-gone));
                at.y=Sea(at)-.05f-.03f*gone;
                bits[i].SetPositionAndRotation(at,Quaternion.Euler(0,i*77,20*Mathf.Sin(Time.time+i)));
            }
            // The harpoon hangs by the door, lies in a hand, flies, sticks in the fish until it is gaffed, or is pulled back in on its rope.
            Vector3 tip=TunaRig.Shoulder(place.N()).U();              // Where it holds, hull metres.
            Vector3 hand,look;                                        // Right hand of whoever holds the harpoon or the gaff, and the way the pole points.
            Vector3 stuck=tip-aim*Y*(Pole-.1f);                       // Middle of the harpoon in the fish, .1 m deep.
            if(Aloft)
            {
                if(!hit)splash=Afloat(splash,0);                      // The boat rolls and the waves move while it flies.
                var end=hit?stuck:splash;
                flown=Mathf.Min(1,flown+Time.deltaTime*Throw/Mathf.Max(1,Vector3.Distance(start,end)));
                harpoon.localPosition=Vector3.Lerp(start,end,flown)+Y*(.15f*Mathf.Sin(flown*Mathf.PI));harpoon.localRotation=aim;
            }
            else if(s.Stage==TunaStage.Dart){harpoon.localPosition=stuck;harpoon.localRotation=aim;}
            else if(s.Flying)
            {
                back=Mathf.Min(1,back+Time.deltaTime*.5f);
                var w=hull.TransformPoint(Vector3.Lerp(splash,new Vector3(side*3.4f,0,splash.z),back));w.y=Sea(w);
                Lay(harpoon,w-hull.right*side*Pole,w+hull.right*side*Pole,hull.up);
            }
            else if(s.Harpooner==0)Lay(harpoon,hull.TransformPoint(TunaRig.Rack.U()+Y*.95f),hull.TransformPoint(TunaRig.Rack.U()-Y*.95f),hull.forward); // Its line is on the side away from the wall. Clear of the spare line and the gaff.
            else if(Hand(world,s.Harpooner-1,me,eye,null,out hand,out look))Carry(harpoon,hand,look,hull.up,world.At(s.Harpooner-1).Id==me);
            On(gaff,s.Gaffer!=0 || hook);
            var head=fish.TransformPoint(new Vector3(0,0,.95f))+(hook?hull.up*.16f:Vector3.zero); // Where the gaff ends. The model's hook hangs .1 m lower, in the head.
            if(s.Gaffer!=0 && Hand(world,s.Gaffer-1,me,eye,head,out hand,out look))
            {
                if(hook){gaff.SetPositionAndRotation(hand,Quaternion.LookRotation(look,hull.up));hook.localPosition=Z*(Vector3.Distance(hand,head)-Hook);}
                else Lay(gaff,hand-look*Mathf.Min(.4f,Behind(world.At(s.Gaffer-1).Id==me)),head,hull.up);
            }
            else if(hook)                                             // It stands beside the harpoon, with its hook up.
            {
                gaff.localPosition=new Vector3(1.32f,.27f,.74f);gaff.localRotation=Quaternion.LookRotation(Y,-X);hook.localPosition=Z*-.06f; // Clear of the spare line on the wall, and a little shorter to stay under the roof.
            }
            for(int k=0;k<2;k++)if(nooses[k])On(nooses[k],s.Stage!=TunaStage.Roped || s.Corner!=k); // The one on this side is on the fish.
            // Once the fish is gaffed, the pole hangs by the door again without its dart, which stays in the fish as it went in.
            bool off=s.Stage==TunaStage.Gaffed && !Aloft;
            if(dart)
            {
                dart.localPosition=seat;dart.localRotation=Quaternion.identity;
                if(off)dart.SetPositionAndRotation(hull.TransformPoint(tip+aim*Y*(seat.z-1.1f)),hull.rotation*aim*Quaternion.FromToRotation(Z,Y)); // Its point is 1.2 m from the after hand, and .1 m deep.
            }
            // The harpoon's line, from the rail to its butt, or to the fish once the pole is off.
            bool darted=s.Stage is TunaStage.Dart or TunaStage.Gaffed;
            var cleat=hull.TransformPoint(new Vector3(side*2.2f,1,-3.6f)); // Where both ropes are made fast.
            On(rope,darted || s.Flying || Aloft);
            if(rope.gameObject.activeSelf)Stretch(rope,cleat,off?hull.TransformPoint(tip):harpoon.position-harpoon.up*Pole+harpoon.forward*(dart?.024f:0),dart?.012f:.02f); // The model's own line ends .024 m below the middle of its butt.
            HaulRope(s,world,me,eye,cleat);
            for(int seat=0;seat<6;seat++)
            {
                bool full=s.HasIce(seat) && world.At(seat).Id!=0;On(loads[seat],full);
                if(!full)continue;
                var who=world.At(seat);bool mine=who.Id==me;
                var facing=mine?Quaternion.LookRotation(Vector3.ProjectOnPlane(eye.forward,hull.up),hull.up):hull.rotation*Quaternion.Euler(0,who.Yaw,0);
                // Others hold it at the waist like a tray of fish. This player's own is a little higher, or it is out of view.
                loads[seat].SetPositionAndRotation(mine?eye.position+facing*new Vector3(0,-.5f,.75f):hull.TransformPoint(who.Pos.U())+facing*new Vector3(0,who.Height-.73f,.56f),facing);
                Vector3 left=loads[seat].TransformPoint(new Vector3(-.33f,.06f,-.1f)),right=loads[seat].TransformPoint(new Vector3(.33f,.06f,-.1f)); // Hands on its sides.
                if(mine){Tray=true;grips[0]=left;grips[1]=right;}
                else view.ReachRod(seat,left,right);
            }
        }
        // The tail rope, from the fish through the hands of everyone who hauls, the nearest first, and down to the deck. Tied to the cleat when nobody does. cleat: world metres.
        void HaulRope(TunaState s,in Snapshot world,ulong me,Transform eye,Vector3 cleat)
        {
            int used=0;                                         // Pieces drawn.
            void Link(Vector3 a,Vector3 b){On(links[used],true);Stretch(links[used++],a,b,wide);}
            if(s.Stage==TunaStage.Roped)
            {
                heave=Mathf.MoveTowards(heave,s.Pulls&1,Time.deltaTime*6);
                var last=fish.TransformPoint(-Z*.82f);          // End of the rope drawn so far. First round the thin part before the tail fin.
                int left=0;                                     // One bit for each hauler who still has to be drawn.
                for(int i=0;i<6;i++)if(s.Hauls(i) && world.At(i).Id!=0)left|=1<<i;
                if(left==0)Link(last,cleat);
                while(left!=0)
                {
                    int next=0;float least=float.MaxValue;      // The nearest one, and how far off.
                    for(int i=0;i<6;i++)
                    {
                        if((left&1<<i)==0)continue;
                        float d=(hull.TransformPoint(world.At(i).Pos.U())-last).sqrMagnitude;
                        if(d<least){least=d;next=i;}
                    }
                    left&=~(1<<next);
                    var who=world.At(next);bool mine=who.Id==me;
                    var chest=mine?eye.position-hull.up*.5f:hull.TransformPoint(who.Pos.U()+Y*(who.Height-.62f));
                    var way=(last-chest).normalized;            // From this one's chest along the rope.
                    var across=Vector3.Cross(hull.up,way).normalized*.03f; // The hands lie a little beside each other.
                    Vector3 a=chest+way*(.55f-.25f*heave)-across,b=chest+way*(.3f+.25f*heave)+across; // Left and right hand. They take turns in front.
                    bool lead=heave<.5f;                        // The left hand is in front.
                    Link(last,lead?a:b);Link(a,b);last=lead?b:a;
                    if(mine){Bar=true;BarWay=way;grips[0]=a;grips[1]=b;}
                    else view.HoldRope(next,a,b,way);
                    if(left==0){var end=hull.InverseTransformPoint(last-way*.5f);end.y=.03f;Link(last,hull.TransformPoint(end));}
                }
            }
            for(int i=used;i<links.Length;i++)On(links[i],false);
        }
        // Puts a pole in both hands of a crew slot. at: middle of the right hand. aim: the way it points, length 1. World metres. False when nobody is there.
        // target: what the point must be at, world metres, or null for whatever they look at.
        bool Hand(in Snapshot world,int slot,ulong me,Transform eye,Vector3? target,out Vector3 at,out Vector3 aim)
        {
            if(!Hold(view,world,slot,me,eye,target,grips,out at,out aim))return false;
            if(world.At(slot).Id==me){Bar=true;BarWay=aim;}
            return true;
        }
        // The same for any pole. ship: whose crew it is. grips: gets the left and the right hand when it is this player, world metres.
        internal static bool Hold(ShipView ship,in Snapshot world,int slot,ulong me,Transform eye,Vector3? target,Vector3[] grips,out Vector3 at,out Vector3 aim)
        {
            var who=world.At(slot);var hull=ship.hull;at=aim=default;
            if(who.Id==0)return false;
            bool mine=who.Id==me;
            var figure=ship.Figure(slot);
            float low=figure?figure.Crouch:who.Height<1.5f?1:0; // How far down a crewmate is drawn in a crouch, 0 to 1.
            // Height of a crewmate's hands, metres: just below their own shoulders, so that the pole is not in a short body's face. The same limits as on a rod, and lower in a crouch, with the body.
            float chest=(figure?Mathf.Clamp(figure.Shoulder-.05f,1.02f,1.22f):1.22f)*Mathf.Lerp(1,1.16f/1.78f,low);
            var from=mine?eye.position:hull.TransformPoint(who.Pos.U()+Y*chest); // Their eyes, or a crewmate's chest.
            var facing=target.HasValue?Quaternion.LookRotation(target.Value-from,hull.up):mine?eye.rotation:hull.rotation*Quaternion.Euler(who.Pitch,who.Yaw,0);
            var to=target??from+facing*Z*5;                     // Where the pole points. 5 m is about how far off the fish is.
            float ahead=.3f,reach=target.HasValue?5:2*Pole-Behind(mine); // How far the right hand is before them, and how much of the pole is ahead of it, metres.
            bool tip=!mine && !target.HasValue;                 // A crewmate's pole tips to clear the boat, and their hands go with it.
            at=from+facing*(mine?new Vector3(.27f,-.2f,ahead):new Vector3(.3f,0,tip?0:ahead));aim=(to-at).normalized;
            var spot=hull.InverseTransformPoint(at).N();var way=hull.InverseTransformDirection(aim).N(); // Both in the hull.
            if(tip){aim=hull.TransformDirection(TunaRig.Shallow(ref spot,way,ahead+reach,low).U());at=hull.TransformPoint(spot.U())+aim*ahead;}
            else{at+=hull.up*TunaRig.Lift(spot,way,reach);aim=(to-at).normalized;}
            var front=at+aim*.32f;                              // The left hand.
            if(mine){grips[0]=front;grips[1]=at;}
            else ship.HoldRope(slot,front,at,aim);
            return true;
        }
        // Puts a pole between two world points, butt and point, and keeps its width. up: the way its upper side faces.
        internal static void Lay(Transform t,Vector3 a,Vector3 b,Vector3 up)
        {
            var size=t.localScale;
            t.position=(a+b)*.5f;t.rotation=Quaternion.LookRotation(b-a,up)*Quaternion.FromToRotation(Y,Z);t.localScale=new Vector3(size.x,(b-a).magnitude*.5f,size.z);
        }
    }
}
