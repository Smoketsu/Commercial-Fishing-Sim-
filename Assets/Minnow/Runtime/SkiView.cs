using System.Collections.Generic;
using UnityEngine;
using Object=UnityEngine.Object;
using V=System.Numerics.Vector3;

namespace Minnow
{
    // Draws the hatch cover under each skier, the rope to the boat and the fish that leap by. Presentation only.
    // shortcut: simple shapes built in code. Swap in detailed models when some are made.
    sealed class SkiView
    {
        const int Pieces=8,Bubbles=5;                       // Straight pieces of each rope, and bubbles over each fish.
        sealed class Set                                    // What one crew place needs.
        {
            public Transform Root,Board,Handle,Fish,Prize;  // Everything, the cover, the rope's handle, the leaping fish and a grabbed one.
            public readonly Transform[] Rope=new Transform[Pieces],Foam=new Transform[Bubbles];
        }
        readonly ShipView ship;
        readonly Transform root;                            // Parent of it all.
        readonly List<Material> paints=new List<Material>();// Destroyed with the view.
        readonly Material wood,iron,line,back,belly,white;
        readonly Set[] sets=new Set[6];                     // One for each crew place, built when first used.

        public SkiView(ShipView ship)
        {
            this.ship=ship;
            root=NetRigView.Group(ship.hull,"Water skiing",Vector3.zero);
            Shader lit=Shader.Find("HDRP/Lit");
            if(!lit)lit=ship.panel.sharedMaterial.shader;
            Material Paint(string name,Color tint,float metal=0)=>NetRigView.Paint(paints,lit,name,tint,metal);
            wood=Paint("Hatch cover",new Color(.42f,.22f,.09f));iron=Paint("Cover straps",new Color(.16f,.18f,.19f),.6f);
            line=Paint("Tow rope",new Color(.9f,.62f,.16f));
            back=Paint("Fish back",new Color(.07f,.27f,.38f),.4f);belly=Paint("Fish belly",new Color(.78f,.85f,.86f),.5f);
            white=Paint("Bubbles",new Color(.93f,.97f,.98f));
        }
        Set Build(int i)
        {
            var s=new Set{Root=NetRigView.Group(root,"Skier "+(i+1),Vector3.zero)};
            s.Board=NetRigView.Group(s.Root,"Hatch cover",Vector3.zero);
            for(int k=-1;k<=1;k++)NetRigView.Part(s.Board,PrimitiveType.Cube,wood,new Vector3(k*.25f,-.04f,0),new Vector3(.235f,.06f,1.25f));
            foreach(float z in new[]{-.42f,.42f})NetRigView.Part(s.Board,PrimitiveType.Cube,iron,new Vector3(0,-.005f,z),new Vector3(.76f,.025f,.08f));
            s.Handle=NetRigView.Group(s.Root,"Handle",Vector3.zero);
            NetRigView.Part(s.Handle,PrimitiveType.Cylinder,wood,Vector3.zero,new Vector3(.035f,.2f,.035f)).localRotation=Quaternion.Euler(0,0,90);
            for(int k=0;k<Pieces;k++)s.Rope[k]=NetRigView.Part(s.Root,PrimitiveType.Cube,line,Vector3.zero,Vector3.one);
            for(int k=0;k<Bubbles;k++)s.Foam[k]=NetRigView.Part(s.Root,PrimitiveType.Sphere,white,Vector3.zero,Vector3.one);
            s.Fish=BuildFish(s.Root);s.Prize=BuildFish(s.Root);
            return s;
        }
        // Swims along +Z. Half a metre long, so it reads from the boat.
        Transform BuildFish(Transform parent)
        {
            var f=NetRigView.Group(parent,"Leaping fish",Vector3.zero);
            NetRigView.Part(f,PrimitiveType.Sphere,back,Vector3.up*.02f,new Vector3(.12f,.17f,.5f));
            NetRigView.Part(f,PrimitiveType.Sphere,belly,Vector3.down*.02f,new Vector3(.115f,.15f,.46f));
            foreach(int k in new[]{-1,1})
                NetRigView.Part(f,PrimitiveType.Cube,back,new Vector3(0,k*.055f,-.29f),new Vector3(.02f,.06f,.15f)).localRotation=Quaternion.Euler(k*35,0,0);
            return f;
        }

        // Turn of a skier's body: level, facing where the rope goes.
        public static Quaternion Facing(Sailor s,Frame hull)
        {
            var rope=Ski.Cleat-s.Pos;                       // In a skier's own coordinates.
            return Quaternion.Euler(0,hull.Heading+Mathf.Atan2(rope.X,rope.Z)*Mathf.Rad2Deg,0);
        }
        // Roll in a carve, degrees: into the direction they slide.
        public static float Lean(Sailor s,Frame hull)
        {
            float slide=Vector3.Dot(s.Velocity.U(),Facing(s,hull)*Vector3.right); // Sideways speed across the rope, m/s.
            return -Mathf.Clamp(slide*4.2f,-32,32)*(s.Velocity.Y!=0?.5f:1);
        }
        // How ShipView stands a skier. yaw: from the bow. pitch: + is forward. Degrees.
        public static void Pose(Sailor s,Frame hull,out float yaw,out float pitch,out float roll,out float arms)
        {
            yaw=Facing(s,hull).eulerAngles.y-hull.Heading;arms=82;
            if(!Ski.Down(s)){roll=Lean(s,hull);pitch=s.Velocity.Y!=0?14:-11;return;} // Tucked in the air, leaning back on the water.
            pitch=76+7*Mathf.Sin(Time.time*7);              // On their belly, bouncing along behind the rope.
            roll=24*Mathf.Sin(Time.time*4.3f);
        }

        public void Hide(){if(root.gameObject.activeSelf)root.gameObject.SetActive(false);}
        // i: crew place. s: the rider as drawn, already on this screen's waves. eye: the camera when it is this player's own
        // ride seen from inside, else null. prize: they hold up a fish.
        public void Rider(int i,bool rides,Sailor s,Frame hull,Transform eye,bool prize)
        {
            if(!rides){if(sets[i]!=null)sets[i].Root.gameObject.SetActive(false);return;}
            root.gameObject.SetActive(true);
            var set=sets[i]??=Build(i);
            set.Root.gameObject.SetActive(true);
            bool down=Ski.Down(s);
            var feet=s.World(hull).U();var facing=Facing(s,hull);
            if(down)                                        // The cover bobs upside down beside them.
                set.Board.SetPositionAndRotation(feet+facing*new Vector3(1,1.02f,-.3f),facing*Quaternion.Euler(12*Mathf.Sin(Time.time*5),25,180+15*Mathf.Sin(Time.time*3.7f)));
            else set.Board.SetPositionAndRotation(feet,facing*Quaternion.Euler(-7-2.5f*s.Velocity.Y,0,Lean(s,hull)));

            Vector3 grip;                                   // Middle of the handle.
            if(eye)grip=eye.position+facing*new Vector3(0,down?-.12f:-.37f,.52f);
            else
            {
                var body=ship.sailors[i];
                grip=down?feet+facing*new Vector3(0,1.1f,1.3f):body.TransformPoint(0,1.12f,.52f);
                var across=facing*Vector3.right*.13f;
                ship.Reach(i,0,grip-across);
                ship.Reach(i,1,prize?body.TransformPoint(.42f,1.75f,.1f):grip+across);
            }
            set.Handle.SetPositionAndRotation(grip,facing);
            // The rope sags while it is slack.
            var post=hull.World(Ski.Cleat).U();
            float sag=Mathf.Clamp((s.Progress+.6f-(post-grip).magnitude)*.45f,.05f,1); // Metres it hangs in the middle.
            var from=grip;
            for(int k=0;k<Pieces;k++)
            {
                float u=(k+1f)/Pieces;                      // Share of the way to the boat.
                var to=Vector3.Lerp(grip,post,u)+Vector3.down*(4*u*(1-u)*sag);
                set.Rope[k].SetPositionAndRotation((from+to)*.5f,to==from?Quaternion.identity:Quaternion.LookRotation(to-from));
                set.Rope[k].localScale=new Vector3(.035f,.035f,(to-from).magnitude+.01f);
                from=to;
            }
            set.Prize.gameObject.SetActive(prize);
            if(prize)
            {
                var hand=eye?eye.position+facing*new Vector3(.3f,.1f,.46f):ship.sailors[i].TransformPoint(.42f,1.95f,.12f);
                set.Prize.SetPositionAndRotation(hand,facing*Quaternion.Euler(-80,40*Mathf.Sin(Time.time*22),0));
            }
        }
        // The fish of the rider in place i. sea: the water under it. high: its height above that, metres. hint: 0 to 1, how close the leap is.
        public void Fish(int i,bool leaping,float hint,Vector3 sea,float high,Sailor s,Frame hull)
        {
            var set=sets[i];
            set.Fish.gameObject.SetActive(leaping);
            if(leaping)
            {
                float t=(s.SignalTicks%Ski.Gap)*Motor.Dt-Ski.Leap; // Seconds from the top of the leap.
                set.Fish.SetPositionAndRotation(sea+Vector3.up*high,Quaternion.Euler(85*t,hull.Heading,20*Mathf.Sin(Time.time*25)));
            }
            for(int k=0;k<Bubbles;k++)
            {
                bool on=hint>0;set.Foam[k].gameObject.SetActive(on);
                if(!on)continue;
                float a=k*1.257f+Time.time*3,beat=.5f+.5f*Mathf.Sin(Time.time*13+k*2); // Place round the ring, and how big it is now.
                set.Foam[k].position=sea+new Vector3(Mathf.Sin(a),0,Mathf.Cos(a))*(.75f-.45f*hint);
                set.Foam[k].localScale=new Vector3(1,.45f,1)*((.12f+.2f*hint)*(.5f+beat));
            }
        }
        public void Dispose()
        {
            if(root)Object.Destroy(root.gameObject);
            foreach(var p in paints)Object.Destroy(p);
        }
    }
}
