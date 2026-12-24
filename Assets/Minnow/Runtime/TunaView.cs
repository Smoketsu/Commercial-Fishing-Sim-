using System.Collections.Generic;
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
        // Where packed tuna lie, deck metres. The one being worked on lies between the first two.
        static readonly Vector3[] Beds={new Vector3(1.1f,.05f,-2.9f),new Vector3(-.95f,.05f,-3.4f),new Vector3(0,.05f,-1.2f)};

        readonly ShipView view;             // Holds the detailed models and the rods.
        readonly Transform hull,root;       // Drawn hull, and the parent of everything here.
        readonly Transform fish;            // The tuna on the gear. Nose toward +Z, back up.
        readonly Transform[] packed=new Transform[TunaRig.Limit]; // Tuna under ice.
        readonly Transform[] lines=new Transform[2],balloons=new Transform[2]; // One of each for the port and the starboard rod.
        readonly Transform harpoon,gaff,rope; // rope: harpoon line first, tail rope later.
        readonly Transform[] bits=new Transform[Pieces],lumps=new Transform[TunaRig.Packs],loads=new Transform[6]; // Bait in the water, ice on the fish on deck, and ice in each crew slot's arms.
        readonly List<Material> paints=new List<Material>(); // Destroyed with the view.
        readonly Vector3[] grips=new Vector3[2]; // Left and right hand of whoever winds, world metres.
        Vector3 place;                      // Where the fish is on screen, hull metres. Eased, because guests hear of it ten times a second.
        TunaStage shown;                    // Stage drawn last.
        public bool Held {get;private set;} // Somebody winds the rod.
        /// <summary>Where a hand of the angler is, world metres. side: 0 left, 1 right.</summary>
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
                bait=Paint("Cut herring",new Color(.7f,.62f,.6f),0),white=Paint("Ice",new Color(.86f,.93f,.97f),0);
            view.AddGear("LineTub",root,TunaRig.Tub.U());
            fish=Body("Tuna");
            for(int i=0;i<packed.Length;i++)
            {
                packed[i]=NetRigView.Group(root,"Packed tuna "+(i+1),Beds[i]);
                var body=Body("Tuna");body.SetParent(packed[i],false);body.localRotation=Quaternion.Euler(0,0,90); // On its side.
                for(int k=0;k<4;k++)NetRigView.Part(packed[i],PrimitiveType.Sphere,white,new Vector3(.05f*(k%2),.2f,-.75f+.5f*k),new Vector3(.62f,.3f,.6f));
            }
            for(int k=0;k<2;k++)
            {
                lines[k]=NetRigView.Part(root,PrimitiveType.Cylinder,cord,Vector3.zero,Vector3.one);
                balloons[k]=NetRigView.Part(root,PrimitiveType.Sphere,rubber,Vector3.zero,Vector3.one*.32f);
            }
            harpoon=NetRigView.Pipe(root,steel,-Z,Z,.016f);gaff=NetRigView.Pipe(root,steel,-Z,Z,.014f);
            rope=NetRigView.Part(root,PrimitiveType.Cylinder,twine,Vector3.zero,Vector3.one);
            for(int i=0;i<bits.Length;i++)bits[i]=NetRigView.Part(root,PrimitiveType.Cube,bait,Vector3.zero,new Vector3(.07f,.03f,.05f));
            for(int i=0;i<lumps.Length;i++)lumps[i]=NetRigView.Part(root,PrimitiveType.Sphere,white,TunaRig.Bed.U()+new Vector3(0,.25f,-.75f+.5f*i),new Vector3(.62f,.3f,.6f));
            for(int i=0;i<6;i++)loads[i]=NetRigView.Part(root,PrimitiveType.Cube,white,Vector3.zero,new Vector3(.38f,.2f,.3f));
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
            for(int n=0;n<6;n++){var rod=view.fish.rods[n];if(rod!=null && rod.grip)rod.grip.gameObject.SetActive(all || TunaRig.IsRod(n));}
        }
        public void Dispose()
        {
            Rods(true);
            if(root)Object.Destroy(root.gameObject);
            foreach(var m in paints)Object.Destroy(m);
        }
        static void On(Transform t,bool on){if(t.gameObject.activeSelf!=on)t.gameObject.SetActive(on);}
        // Lays a cylinder between two world points. thick: its width, metres.
        static void Stretch(Transform t,Vector3 a,Vector3 b,float thick)
        {
            t.position=(a+b)*.5f;t.rotation=Quaternion.FromToRotation(Y,b-a);t.localScale=new Vector3(thick,(b-a).magnitude*.5f,thick);
        }

        // s: gear state. world: blended crew. me: this player's id. eye: their camera. ocean: the drawn sea.
        public void Show(TunaState s,in Snapshot world,ulong me,Transform eye,Ocean ocean)
        {
            Rods(false);Held=false;
            float Sea(Vector3 at)=>ocean.DisplayHeight(at.N()); // Height of the water at a world place.
            float side=s.Corner==0?-1:1;                        // Side of the boat the fish is on.
            bool alongside=s.Stage>TunaStage.Circle;
            // The fish. Far off it is too deep to see.
            On(fish,s.Stage>=TunaStage.Circle);
            float up=s.Need==0?0:s.Pulls/(float)s.Need;         // How far it has been hauled in.
            Vector3 to=s.Stage switch
            {
                TunaStage.Circle=>new Vector3(side*1.6f+3.2f*Mathf.Cos(Time.time*1.05f),-1-s.Deep,-5+3.2f*Mathf.Sin(Time.time*1.05f)),
                TunaStage.Roped when s.Pulls>0=>Vector3.Lerp(new Vector3(0,-1,-7.6f),new Vector3(0,.25f,-5),up),
                TunaStage.Deck=>TunaRig.Bed.U()+Y*.25f,
                _=>s.At.U()
            };
            place=shown==TunaStage.Fight || shown==TunaStage.None?to:Vector3.Lerp(place,to,1-Mathf.Exp(-8*Time.deltaTime));
            shown=s.Stage;
            var turn=s.Stage switch                             // How it lies, hull axes.
            {
                TunaStage.Circle=>Quaternion.Euler(0,-Time.time*1.05f*Mathf.Rad2Deg,0),
                TunaStage.Dart or TunaStage.Gaffed=>Quaternion.Euler(0,0,-side*50), // Rolled on its side at the rail.
                TunaStage.Roped when s.Pulls>0=>Quaternion.Euler(-20*(1-up),180,90),  // Tail first through the gate.
                TunaStage.Deck=>Quaternion.Euler(0,0,90),
                TunaStage.Roped=>Quaternion.Euler(0,180,0),
                _=>Quaternion.Euler(0,5*Mathf.Sin(Time.time*5),0)
            };
            fish.localPosition=place;fish.localRotation=turn;
            for(int i=0;i<packed.Length;i++)On(packed[i],i<s.Landed);
            for(int i=0;i<lumps.Length;i++)On(lumps[i],s.Stage==TunaStage.Deck && i<s.Packs);

            for(int k=0;k<2;k++)
            {
                int n=k==0?TunaRig.First:TunaRig.Second;float outer=k==0?-1:1; // Socket, and its side of the boat.
                var rig=view.fish.rods[n];
                bool on=s.Use[k]==RodUse.Fish && s.Stage<=TunaStage.Side && s.Stage!=TunaStage.None,soak=s.Use[k]==RodUse.Soak;
                On(lines[k],on || soak);On(balloons[k],soak);
                if(rig==null || !rig.grip || !on && !soak)continue;
                Vector3 far=hull.TransformPoint(new Vector3(outer*6,0,-13-6*k));                   // The balloon, one farther off than the other.
                far.y=Sea(far)+.08f;
                Vector3 end=soak?far:s.Stage==TunaStage.Fight?new Vector3(s.At.X,-s.Deep,s.At.Z):fish.position;
                var socket=hull.TransformPoint(Deck.Socket(n).U());
                var way=Vector3.ProjectOnPlane(end-socket,hull.up);
                if(way.sqrMagnitude<.5f)way=hull.right*outer;
                float strain=on?Mathf.Clamp(s.Strain,0,1.6f):.1f;
                rig.grip.SetPositionAndRotation(socket,Quaternion.LookRotation(way,hull.up)*Quaternion.Euler(-50+6*(s.Stage==TunaStage.Circle && s.Lifting?-1:0),0,0));
                for(int j=0;j<rig.blank.Length;j++)rig.blank[j].localRotation=Quaternion.Euler(Bend*strain,0,0);
                if(on)rig.crank.localRotation=Quaternion.Euler(s.Turns*90,0,0);
                int last=rig.blank.Length-1;
                Stretch(lines[k],rig.blank[last].TransformPoint(RodMotion.Eye(last).U()),end,.008f);
                balloons[k].position=far;
                if(!on || s.Owner[k]==0)continue;
                Held=true;grips[0]=rig.grip.TransformPoint(new Vector3(0,.02f,.3f));grips[1]=rig.grip.TransformPoint(new Vector3(0,.02f,-.02f));
                if(world.At(s.Owner[k]-1).Id!=me)view.ReachRod(s.Owner[k]-1,grips[0],grips[1]);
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
            // The harpoon hangs by the door, lies in a hand, or floats beside the fish on its rope.
            Vector3 tip=fish.position+hull.up*.15f;                   // Where it holds.
            Vector3 hand;                                             // Whoever holds the harpoon or the gaff.
            On(harpoon,s.Stage!=TunaStage.Dart && s.Stage!=TunaStage.Gaffed);
            if(s.Harpooner==0)Lay(harpoon,hull.TransformPoint(TunaRig.Rack.U()+Y*.95f),hull.TransformPoint(TunaRig.Rack.U()-Y*.95f));
            else if(s.Flying){var w=hull.TransformPoint(new Vector3(side*3.3f,0,-3));w.y=Sea(w);Lay(harpoon,w-hull.forward,w+hull.forward);}
            else if(Hand(world,s.Harpooner-1,me,eye,out hand,out var aim))Lay(harpoon,hand-aim*.7f,hand+aim*1.2f);
            On(gaff,s.Gaffer!=0);
            if(s.Gaffer!=0 && Hand(world,s.Gaffer-1,me,eye,out hand,out _))Lay(gaff,hand,fish.TransformPoint(new Vector3(0,0,.95f)));
            bool tied=s.Stage is TunaStage.Dart or TunaStage.Gaffed or TunaStage.Roped;
            On(rope,tied || s.Flying);
            if(tied || s.Flying)
            {
                var cleat=hull.TransformPoint(s.Stage==TunaStage.Roped && s.Pulls>0?new Vector3(0,.9f,-4.4f):new Vector3(side*2.2f,1,-3.6f)); // Where it is made fast.
                Stretch(rope,cleat,s.Flying?harpoon.position:s.Stage==TunaStage.Roped?fish.TransformPoint(-Z*.95f):tip,.02f);
            }
            for(int seat=0;seat<6;seat++)
            {
                bool full=s.HasIce(seat) && world.At(seat).Id!=0;On(loads[seat],full);
                if(!full)continue;
                if(world.At(seat).Id==me)loads[seat].SetPositionAndRotation(eye.TransformPoint(new Vector3(0,-.45f,.7f)),eye.rotation);
                else loads[seat].SetPositionAndRotation(hull.TransformPoint(world.At(seat).Pos.U())+hull.rotation*Quaternion.Euler(0,world.At(seat).Yaw,0)*new Vector3(0,1.02f,.42f),hull.rotation*Quaternion.Euler(0,world.At(seat).Yaw,0));
            }
        }
        // Where a crew slot holds a pole, and the way it points. World metres. False when nobody is there.
        bool Hand(in Snapshot world,int slot,ulong me,Transform eye,out Vector3 at,out Vector3 aim)
        {
            var who=world.At(slot);at=aim=default;
            if(who.Id==0)return false;
            if(who.Id==me){at=eye.TransformPoint(new Vector3(.3f,-.22f,.45f));aim=eye.forward;return true;}
            var facing=hull.rotation*Quaternion.Euler(who.Pitch,who.Yaw,0);
            at=hull.TransformPoint(who.Pos.U()+Y*1.3f)+facing*new Vector3(.3f,0,.3f);aim=facing*Z;
            view.ReachRod(slot,at+aim*.3f,at);
            return true;
        }
        // Puts a pole between two world points and keeps its width.
        static void Lay(Transform t,Vector3 a,Vector3 b)
        {
            var size=t.localScale;
            t.position=(a+b)*.5f;t.rotation=Quaternion.FromToRotation(Y,b-a);t.localScale=new Vector3(size.x,(b-a).magnitude*.5f,size.z);
        }
    }
}
