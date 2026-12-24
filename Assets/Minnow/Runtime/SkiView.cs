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
        const float Eye=.28f;                               // From the bar of the detailed handle to its eye, metres.
        const int Pieces=8;                                 // Straight pieces of each rope.
        const float Giant=1.5f;                             // Times its size on the roof that the duck is ridden at, so that somebody fits on it.
        const float Draft=.3f,Ahead=.28f;                   // Metres that the duck sits in the water, and that its middle is in front of its rider.
        public const float Seat=.13f;                       // Metres that a crouching body is raised to sit on its back.
        public static readonly Vector3 Low=new Vector3(0,-.2f,.52f); // The handle from the eyes of a rider in the water, metres.
        sealed class Set                                    // What one crew place needs.
        {
            public Transform Root,Board,Duck,Handle,Fish,Prize; // Everything, the cover, the rubber duck, the rope's handle, the leaping fish and a grabbed one.
            public readonly Transform[] Rope=new Transform[Pieces];
            public float Slope;                             // Tilt of the board along the wave as drawn, degrees.
        }
        readonly ShipView ship;
        readonly Transform root;                            // Parent of it all.
        readonly List<Material> paints=new List<Material>();// Destroyed with the view.
        readonly Material wood,iron,line,back,belly,rubber;
        readonly Set[] sets=new Set[6];                     // One for each crew place, built when first used.

        public SkiView(ShipView ship)
        {
            this.ship=ship;
            root=NetRigView.Group(ship.hull,"Water skiing",Vector3.zero);
            Shader lit=Shader.Find("HDRP/Lit");
            if(!lit)lit=ship.panel.sharedMaterial.shader;
            Material Paint(string name,Color tint,float metal=0)=>NetRigView.Paint(paints,lit,name,tint,metal);
            wood=Paint("Hatch cover",new Color(.42f,.22f,.09f));iron=Paint("Cover straps",new Color(.16f,.18f,.19f),.6f);
            line=Paint("Tow rope",new Color(.9f,.62f,.16f));rubber=Paint("Rubber duck",new Color(1,.76f,.04f));
            back=Paint("Fish back",new Color(.07f,.27f,.38f),.4f);belly=Paint("Fish belly",new Color(.78f,.85f,.86f),.5f);
        }
        Set Build(int i)
        {
            var s=new Set{Root=NetRigView.Group(root,"Skier "+(i+1),Vector3.zero)};
            s.Board=NetRigView.Group(s.Root,"Hatch cover",Vector3.zero);
            if(ship.HasGear("HatchCover"))ship.AddGear("HatchCover",s.Board,Vector3.zero);
            else for(int k=-1;k<=1;k++)NetRigView.Part(s.Board,PrimitiveType.Cube,wood,new Vector3(k*.25f,-.04f,0),new Vector3(.235f,.06f,1.25f));
            if(!ship.HasGear("HatchCover"))foreach(float z in new[]{-.42f,.42f})NetRigView.Part(s.Board,PrimitiveType.Cube,iron,new Vector3(0,-.005f,z),new Vector3(.76f,.025f,.08f));
            s.Duck=NetRigView.Group(s.Root,"Rubber duck",Vector3.zero);
            if(ship.HasGear("JunkDuck"))ship.AddGear("JunkDuck",s.Duck,Vector3.zero).localScale*=Giant;
            else
            {
                NetRigView.Part(s.Duck,PrimitiveType.Sphere,rubber,new Vector3(0,.38f,0),new Vector3(.93f,.75f,1.25f));
                NetRigView.Part(s.Duck,PrimitiveType.Sphere,rubber,new Vector3(0,1,.3f),Vector3.one*.62f);
                NetRigView.Part(s.Duck,PrimitiveType.Sphere,line,new Vector3(0,.94f,.62f),new Vector3(.34f,.13f,.32f));
            }
            s.Handle=NetRigView.Group(s.Root,"Handle",Vector3.zero);
            if(ship.HasGear("TowHandle"))ship.AddGear("TowHandle",s.Handle,Vector3.zero);
            else NetRigView.Part(s.Handle,PrimitiveType.Cylinder,wood,Vector3.zero,new Vector3(.035f,.2f,.035f)).localRotation=Quaternion.Euler(0,0,90);
            for(int k=0;k<Pieces;k++)s.Rope[k]=NetRigView.Part(s.Root,PrimitiveType.Cube,line,Vector3.zero,Vector3.one);
            s.Fish=BuildFish(s.Root);s.Prize=BuildFish(s.Root);
            return s;
        }
        // Shows a fish that BuildFish made, as the one that lives here. on: whether it is seen at all.
        static void Show(Transform fish,bool on)
        {
            fish.gameObject.SetActive(on);
            if(!on || fish.childCount!=2)return;            // The plain one has more parts.
            bool pollock=Region.Now.Rod==MarketFish.Pollock;
            fish.GetChild(0).gameObject.SetActive(!pollock);fish.GetChild(1).gameObject.SetActive(pollock);
        }
        // Swims along +Z. Half a metre long, so it reads from the boat.
        Transform BuildFish(Transform parent)
        {
            var f=NetRigView.Group(parent,"Leaping fish",Vector3.zero);
            if(ship.HasGear("LiveMackerel"))                // Its nose is at its origin, and it is 0.42 m long.
            {
                ship.AddGear("LiveMackerel",f,Vector3.forward*.2f).localScale*=1.2f;
                if(ship.HasGear("LooseAlaskaPollock"))      // The second child, for the waters without mackerel. It lies on its side, so stand it up.
                    ship.AddGear("LooseAlaskaPollock",f,Vector3.zero).localRotation=Quaternion.Euler(0,0,-90);
                return f;
            }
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
        // How far the duck and its rider tip forward (x) and to the side (z), degrees. It never sits still.
        static Vector3 Rock(Sailor s,Frame hull)=>new Vector3(Mathf.Clamp(-6-3*s.Velocity.Y,-34,30)+4*Mathf.Sin(Time.time*5.1f),0,Lean(s,hull)+6*Mathf.Sin(Time.time*7.3f));
        // How ShipView stands a skier. yaw: from the bow. pitch: + is forward. Degrees.
        public static void Pose(Sailor s,Frame hull,out float yaw,out float pitch,out float roll,out float arms)
        {
            yaw=Facing(s,hull).eulerAngles.y-hull.Heading;arms=82;
            if(!Ski.Down(s) && s.Duck!=0){var tilt=Rock(s,hull);roll=tilt.z;pitch=tilt.x;return;}
            if(!Ski.Down(s)){roll=Lean(s,hull);pitch=s.Velocity.Y!=0?14:-11;return;} // Tucked in the air, leaning back on the water.
            pitch=76+7*Mathf.Sin(Time.time*7);              // On their belly, bouncing along behind the rope.
            roll=24*Mathf.Sin(Time.time*4.3f);
        }

        public void Hide()
        {
            if(!root.gameObject.activeSelf)return;
            root.gameObject.SetActive(false);
            foreach(var s in sets)s?.Root.gameObject.SetActive(false);
        }
        // i: crew place. s: the rider as drawn, already on this screen's waves. eye: the camera when it is this player's own
        // ride seen from inside, else null. prize: they hold up a fish. slope: rise of the water toward the nose of the board, degrees.
        public void Rider(int i,bool rides,Sailor s,Frame hull,Transform eye,bool prize,float slope)
        {
            if(!rides){if(sets[i]!=null)sets[i].Root.gameObject.SetActive(false);return;}
            bool fresh=sets[i]==null || !sets[i].Root.gameObject.activeSelf; // A new ride starts at its own tilt.
            root.gameObject.SetActive(true);
            var set=sets[i]??=Build(i);
            set.Root.gameObject.SetActive(true);
            bool down=Ski.Down(s);
            var feet=s.World(hull).U();var facing=Facing(s,hull);
            set.Slope=Mathf.MoveTowards(fresh?slope:set.Slope,slope,90*Time.deltaTime); // Eased, so the board does not snap as a jump begins or ends.
            bool duck=s.Duck!=0;
            set.Board.gameObject.SetActive(!duck);set.Duck.gameObject.SetActive(duck);
            if(duck)                                        // Under the rider, or without them, where it looks as if nothing happened.
            {
                var tilt=down?Quaternion.Euler(5*Mathf.Sin(Time.time*3),25,6*Mathf.Sin(Time.time*3.7f)):Quaternion.Euler(Rock(s,hull));
                set.Duck.SetPositionAndRotation(feet+facing*(down?new Vector3(1.2f,.98f-Draft,-.3f):tilt*new Vector3(0,-Draft,Ahead)),facing*tilt);
            }
            else if(down)                                   // The cover bobs upside down beside them.
                set.Board.SetPositionAndRotation(feet+facing*new Vector3(1,1.02f,-.3f),facing*Quaternion.Euler(12*Mathf.Sin(Time.time*5),25,180+15*Mathf.Sin(Time.time*3.7f)));
            else set.Board.SetPositionAndRotation(feet,facing*Quaternion.Euler(-7-2.5f*s.Velocity.Y-set.Slope,0,Lean(s,hull)));

            Vector3 grip;                                   // Middle of the handle.
            if(eye)grip=eye.position+facing*(down?Low:new Vector3(0,duck?-.24f:-.37f,duck?.6f:.52f));
            else
            {
                var body=ship.sailors[i];
                grip=down?body.TransformPoint(0,1.28f,0)+facing*new Vector3(0,.05f,.5f):body.TransformPoint(0,duck?1.36f:1.12f,duck?.62f:.52f); // On the duck, over its head. Lying, an arm's length ahead of the shoulders.
                var across=facing*Vector3.right*.13f;
                ship.Reach(i,0,grip-across);
                ship.Reach(i,1,prize?body.TransformPoint(.42f,1.75f,.1f):grip+across);
            }
            // The rope sags while it is slack.
            var post=hull.World(Ski.Cleat).U();
            var pull=Quaternion.LookRotation(post-grip);    // The handle points along the rope.
            set.Handle.SetPositionAndRotation(grip,pull);
            if(ship.HasGear("TowHandle"))grip+=pull*Vector3.forward*Eye; // The rope is tied to the eye in front of the bar.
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
            Show(set.Prize,prize);
            if(prize)
            {
                var hand=eye?eye.position+facing*new Vector3(.24f,.01f,.58f):ship.sailors[i].TransformPoint(.42f,1.95f,.12f);
                set.Prize.SetPositionAndRotation(hand,facing*Quaternion.Euler(-80,40*Mathf.Sin(Time.time*22),0)*Quaternion.Euler(0,0,90)); // Nose up, its side to the rider.
                set.Prize.localScale=Vector3.one*(eye?.6f:1); // Smaller up close, so all of it fits in view.
            }
        }
        // The fish of the rider in place i. sea: the water under it. high: its height above that, metres.
        public void Fish(int i,bool leaping,Vector3 sea,float high,Sailor s,Frame hull)
        {
            var set=sets[i];
            Show(set.Fish,leaping);
            if(leaping)
            {
                float t=(s.SignalTicks%Ski.Gap)*Motor.Dt-Ski.Leap; // Seconds from the top of the leap.
                set.Fish.SetPositionAndRotation(sea+Vector3.up*high,Quaternion.Euler(85*t,hull.Heading,20*Mathf.Sin(Time.time*25)));
            }
        }
        public void Dispose()
        {
            if(root)Object.Destroy(root.gameObject);
            foreach(var p in paints)Object.Destroy(p);
        }
    }
}
