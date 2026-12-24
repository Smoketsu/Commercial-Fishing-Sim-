using System.Collections.Generic;
using UnityEngine;
using Object=UnityEngine.Object;

namespace Minnow
{
    // Draws the rod, the line, the lure, the fish behind it, the catch and the bucket of whoever trails a lure. Presentation only.
    // Simple shapes built in code stand in for every detailed model that the scene lacks.
    sealed class TrailView
    {
        const int Joints=5,Pieces=8,Tails=5;                // Straight pieces of a rod and of a line, and most tails that stick out of a bucket.
        const float Large=2,Fin=3.8f;                       // Times its size that the flamingo is drawn 15 m away, and the follower when it is a shark.
        const float Aside=6;                                // Degrees that the player's own rod points to the right, clear of what it trails.
        const float Length=1.9f,Heel=.25f;                  // Of the rod, metres, and how much of it is behind the lower hand.
        sealed class Set                                    // What one crew place needs.
        {
            public Transform Root,Lure,Flamingo,Fish,Bucket;
            public bool Whole;                              // Rod holds the five parts of the detailed model, which keep their own size.
            public readonly Transform[] Rod=new Transform[Joints],Line=new Transform[Pieces],Tail=new Transform[Tails],Haul=new Transform[5],Foam=new Transform[3];
            public System.Numerics.Vector3 At,Nose;         // Lure and fish as drawn, deck metres, eased between two ticks.
            public byte Stage=255;                          // Trail stage in the last frame, 255 for none.
            public ushort Turn;                             // Number of the fish in the last frame.
        }
        readonly ShipView ship;
        readonly Transform root;                            // Parent of it all.
        readonly List<Material> paints=new List<Material>();// Destroyed with the view.
        readonly Material cane,line,red,pink,white,back,belly,rubber,zinc,cloth;
        readonly Set[] sets=new Set[6];                     // One for each crew place, built when first used.

        public TrailView(ShipView ship)
        {
            this.ship=ship;
            root=NetRigView.Group(ship.hull,"Trailed lures",Vector3.zero);
            Shader lit=Shader.Find("HDRP/Lit");
            if(!lit)lit=ship.panel.sharedMaterial.shader;
            Material Paint(string name,Color tint,float metal=0)=>NetRigView.Paint(paints,lit,name,tint,metal);
            cane=Paint("Rod",new Color(.38f,.2f,.08f));line=Paint("Line",new Color(.85f,.9f,.9f));
            red=Paint("Lure",new Color(.95f,.16f,.05f));white=Paint("Lure foam",new Color(.93f,.97f,.98f));
            pink=Paint("Flamingo",new Color(.98f,.32f,.5f));
            back=Paint("Fish back",new Color(.05f,.16f,.22f),.3f);belly=Paint("Fish belly",new Color(.78f,.85f,.86f),.5f);
            rubber=Paint("Boot",new Color(.1f,.19f,.09f));zinc=Paint("Bucket",new Color(.6f,.64f,.66f),.7f);cloth=Paint("Underpants",new Color(.94f,.9f,.95f));
        }
        Set Build(int i)
        {
            var s=new Set{Root=NetRigView.Group(root,"Lure "+(i+1),Vector3.zero)};
            // The detailed rod has its first part, with the reel, on its own, and four children Joint1 to Joint4 that follow it.
            s.Whole=ship.HasGear("TrollingRod");
            if(s.Whole)
            {
                var rod=ship.AddGear("TrollingRod",s.Root,Vector3.zero);
                for(int k=0;k<Joints;k++)
                {
                    s.Rod[k]=NetRigView.Group(s.Root,"Rod "+k,Vector3.forward*(k*Length/Joints-Heel)); // Turns about its lower end, whatever the model's own axes.
                    var part=k==0?rod:rod.Find("Joint"+k);
                    if(part && k>0)part.SetParent(s.Rod[k],true);
                }
                rod.SetParent(s.Rod[0],true);
            }
            else for(int k=0;k<Joints;k++)s.Rod[k]=NetRigView.Part(s.Root,PrimitiveType.Cube,cane,Vector3.zero,Vector3.one);
            for(int k=0;k<Pieces;k++)s.Line[k]=NetRigView.Part(s.Root,PrimitiveType.Cube,line,Vector3.zero,Vector3.one);
            for(int k=0;k<3;k++)s.Foam[k]=NetRigView.Part(s.Root,PrimitiveType.Sphere,white,Vector3.zero,Vector3.one);
            s.Lure=NetRigView.Group(s.Root,"Lure",Vector3.zero); // Large, so it reads 15 m behind the boat.
            if(!Detailed("TrollingLure",s.Lure))
            {
                NetRigView.Part(s.Lure,PrimitiveType.Sphere,red,Vector3.zero,new Vector3(.22f,.2f,.42f));
                NetRigView.Part(s.Lure,PrimitiveType.Sphere,white,new Vector3(0,.03f,-.13f),new Vector3(.2f,.17f,.22f));
            }
            s.Flamingo=NetRigView.Group(s.Root,"Flamingo lure",Vector3.zero); // Stands on its origin, 0.9 m tall.
            if(!Detailed("JunkFlamingo",s.Flamingo))
            {
                foreach(int k in new[]{-1,1})NetRigView.Pipe(s.Flamingo,back,new Vector3(k*.07f,0,0),new Vector3(k*.07f,.45f,0),.012f);
                NetRigView.Part(s.Flamingo,PrimitiveType.Sphere,pink,new Vector3(0,.55f,-.03f),new Vector3(.27f,.28f,.48f));
                NetRigView.Pipe(s.Flamingo,pink,new Vector3(0,.6f,.17f),new Vector3(0,.86f,.27f),.035f);
                NetRigView.Part(s.Flamingo,PrimitiveType.Sphere,pink,new Vector3(0,.9f,.3f),new Vector3(.14f,.14f,.24f));
            }
            // The follower: a dark back just under the water and a fin above it.
            s.Fish=NetRigView.Group(s.Root,"Follower",Vector3.zero);
            NetRigView.Part(s.Fish,PrimitiveType.Sphere,back,new Vector3(0,-.12f,-.5f),new Vector3(.34f,.3f,1.1f));
            NetRigView.Part(s.Fish,PrimitiveType.Cube,back,new Vector3(0,.13f,-.55f),new Vector3(.035f,.3f,.26f)).localRotation=Quaternion.Euler(-38,0,0);
            NetRigView.Part(s.Fish,PrimitiveType.Cube,back,new Vector3(0,.02f,-1.1f),new Vector3(.03f,.24f,.14f)).localRotation=Quaternion.Euler(-30,0,0);
            foreach(int k in new[]{-1,1})
                NetRigView.Part(s.Fish,PrimitiveType.Cube,white,new Vector3(k*.24f,.03f,-.6f),new Vector3(.05f,.03f,.8f)).localRotation=Quaternion.Euler(0,-k*16,0);

            for(int k=0;k<s.Haul.Length;k++)s.Haul[k]=NetRigView.Group(s.Root,((Haul)k).ToString(),Vector3.zero); // Each hangs from its origin.
            Mackerel(s.Haul[0],1);Mackerel(s.Haul[1],.4f);
            var boot=s.Haul[2];
            if(!Detailed("SeaBoot",boot))
            {
                NetRigView.Part(boot,PrimitiveType.Cylinder,rubber,new Vector3(0,-.2f,0),new Vector3(.14f,.17f,.15f));
                NetRigView.Part(boot,PrimitiveType.Sphere,rubber,new Vector3(0,-.38f,.09f),new Vector3(.14f,.13f,.34f));
                NetRigView.Part(boot,PrimitiveType.Cube,back,new Vector3(0,-.44f,.08f),new Vector3(.13f,.03f,.32f));
            }
            var pants=s.Haul[3];
            if(!Detailed("Underpants",pants))
            {
                NetRigView.Part(pants,PrimitiveType.Cube,cloth,new Vector3(0,-.12f,0),new Vector3(.44f,.16f,.08f));
                NetRigView.Part(pants,PrimitiveType.Cube,red,new Vector3(0,-.05f,0),new Vector3(.46f,.04f,.09f));
                foreach(int k in new[]{-1,1})NetRigView.Part(pants,PrimitiveType.Cube,cloth,new Vector3(k*.12f,-.24f,0),new Vector3(.19f,.16f,.08f)).localRotation=Quaternion.Euler(0,0,k*10);
            }
            var shark=s.Haul[4];
            if(ship.HasGear("Porbeagle"))                   // 3 m long with its nose at +Z. Here it is a young one of 2.25 m and hangs by the mouth.
            {
                var hung=NetRigView.Group(shark,"Porbeagle",Vector3.down*1.05f);hung.localRotation=Quaternion.Euler(-90,0,0);hung.localScale=Vector3.one*.75f;
                ship.AddGear("Porbeagle",hung,Vector3.down*.432f);
            }
            else Mackerel(shark,3.4f);

            s.Bucket=NetRigView.Group(s.Root,"Bucket",Vector3.zero);
            if(Detailed("CatchBucket",s.Bucket))
            {
                var grip=s.Bucket.Find("CatchBucket/Handle");  // It stands up on the model. Here it has fallen over the rim, clear of the tails.
                if(grip)grip.localRotation=Quaternion.Euler(105,0,0)*grip.localRotation;
            }
            else NetRigView.Part(s.Bucket,PrimitiveType.Cylinder,zinc,new Vector3(0,.16f,0),new Vector3(.32f,.16f,.32f));
            for(int k=0;k<Tails;k++)
            {
                var t=s.Tail[k]=NetRigView.Group(s.Bucket,"Tail",new Vector3(Mathf.Sin(k*2.5f),0,Mathf.Cos(k*2.5f))*.08f+Vector3.up*.3f);
                t.localRotation=Quaternion.Euler(12*Mathf.Cos(k*2.5f),0,-12*Mathf.Sin(k*2.5f))*Quaternion.Euler(0,k*70,0); // Leans out over the rim, and each is turned its own way.
                NetRigView.Part(t,PrimitiveType.Sphere,back,new Vector3(0,-.055f,0),new Vector3(.06f,.45f,.09f)); // The whole fish, because the detailed bucket is hollow.
                foreach(int q in new[]{-1,1})NetRigView.Part(t,PrimitiveType.Cube,back,new Vector3(0,.19f,q*.04f),new Vector3(.015f,.13f,.045f)).localRotation=Quaternion.Euler(q*32,0,0);
            }
            return s;
        }
        // Puts the detailed model on a group when the scene has it.
        bool Detailed(string model,Transform on){if(!ship.HasGear(model))return false;ship.AddGear(model,on,Vector3.zero);return true;}
        // Hangs head up from its mouth. size: 1 for 0.55 m.
        void Mackerel(Transform parent,float size)
        {
            NetRigView.Part(parent,PrimitiveType.Sphere,back,new Vector3(0,-.24f,-.012f)*size,new Vector3(.12f,.48f,.15f)*size);
            NetRigView.Part(parent,PrimitiveType.Sphere,belly,new Vector3(0,-.23f,.018f)*size,new Vector3(.112f,.44f,.13f)*size);
            foreach(int k in new[]{-1,1})
                NetRigView.Part(parent,PrimitiveType.Cube,back,new Vector3(0,-.51f,k*.045f)*size,new Vector3(.02f,.14f,.05f)*size).localRotation=Quaternion.Euler(-k*35,0,0);
        }

        // Degrees that the rod points above where its holder looks. It dips with the bite, and bends back in the yank.
        static float Lift(Sailor s)
        {
            float t=s.SignalTicks*Motor.Dt;                 // Seconds in this stage.
            return s.MissingGrip==Trail.Dip?-6+5*Mathf.Sin(t*38):s.MissingGrip==Trail.Home?Mathf.Lerp(62,26,t*1.4f):
                s.MissingGrip==Trail.Out && s.Velocity.Z<4?22+2*Mathf.Sin(t*21):26; // It trembles while the fish is close.
        }
        // A point on the rod seen by whoever holds it, metres from their eyes. along: metres up from the lower hand.
        public static Vector3 Grip(Sailor s,float along)=>new Vector3(.17f,-.34f,.36f)+Quaternion.Euler(-Lift(s),Aside,0)*Vector3.forward*along;

        public void Hide(){if(root.gameObject.activeSelf)root.gameObject.SetActive(false);}
        public Vector3 Lure(int i)=>sets[i]!=null?sets[i].Lure.position:root.position;

        static void Stretch(Transform part,Vector3 a,Vector3 b,float thick)
        {
            part.SetPositionAndRotation((a+b)*.5f,(b-a).sqrMagnitude<1e-6f?Quaternion.identity:Quaternion.LookRotation(b-a));
            part.localScale=new Vector3(thick,thick,(b-a).magnitude+.005f);
        }
        // i: crew place. s: them as drawn. eye: the camera when these are this player's own hands, else null.
        public void Show(int i,bool on,Sailor s,Frame hull,Ocean ocean,Transform eye)
        {
            var set=sets[i];
            if(!on){if(set!=null){set.Root.gameObject.SetActive(false);set.Stage=255;}return;}
            root.gameObject.SetActive(true);
            set=sets[i]??=Build(i);set.Root.gameObject.SetActive(true);
            bool fresh=set.Stage!=s.MissingGrip || set.Turn!=s.Recovery;
            set.Stage=s.MissingGrip;set.Turn=s.Recovery;
            float ease=fresh?1:1-Mathf.Exp(-22*Time.deltaTime); // Share of the way to the last tick's place in this frame.
            set.At=System.Numerics.Vector3.Lerp(set.At,Trail.Lure(s),ease);set.Nose=System.Numerics.Vector3.Lerp(set.Nose,Trail.Fish(s),ease);
            // On the water of this screen. p: deck metres.
            Vector3 Wet(System.Numerics.Vector3 p){var w=Ski.World(hull,p);return new Vector3(w.X,ocean.DisplayHeight(w),w.Z);}

            // The rod, thinner towards its tip and bent by the pull.
            Vector3 low;Quaternion aim;                     // Where the lower hand holds it, and which way it points.
            var body=ship.sailors[i];
            if(eye){low=eye.TransformPoint(Grip(s,0));aim=eye.rotation*Quaternion.Euler(-Lift(s),Aside,0);}
            else
            {
                low=body.TransformPoint(.1f,1.12f,.4f);aim=body.rotation*Quaternion.Euler(-Lift(s)-8,0,0);
                ship.ReachRod(i,low+aim*Vector3.forward*.32f,low);
            }
            float bend=s.MissingGrip==Trail.Dip?13:s.MissingGrip==Trail.Home && s.SignalTicks<Trail.Fly?9:2.5f; // Degrees at each joint.
            var tip=low-aim*Vector3.forward*Heel;
            for(int k=0;k<Joints;k++)
            {
                var next=tip+aim*Vector3.forward*(Length/Joints);
                if(set.Whole)set.Rod[k].SetPositionAndRotation(tip,aim);
                else Stretch(set.Rod[k],tip,next,.034f-.0055f*k);
                tip=next;aim*=Quaternion.Euler(bend,0,0);
            }

            bool pinkOn=Trail.Pink(s),jaws=pinkOn && Trail.Prize(s)==Haul.Shark; // The flamingo is on the line, and a shark is after it.
            var hand=eye?eye.TransformPoint(jaws?.1f:-.04f,jaws?.45f:.2f,jaws?1.5f:.8f):body.TransformPoint(0,jaws?2.1f:1.75f,jaws?.85f:.62f); // Where a catch hangs. A shark needs more room.
            float u=s.MissingGrip==Trail.Home?Mathf.Clamp01(s.SignalTicks/(float)Trail.Fly):0; // How far the catch has flown.
            float cast=s.MissingGrip==Trail.Out?s.Progress/Trail.Far:1;                       // How far the lure has flown.
            bool wet=(s.MissingGrip==Trail.Out || s.MissingGrip==Trail.Dip) && cast>=1;
            Vector3 end;                                    // Where the line ends.
            if(s.MissingGrip==Trail.Ready)end=tip+Vector3.down*(.45f+.04f*Mathf.Sin(Time.time*3));
            else if(s.MissingGrip==Trail.Home)
            {
                var from=set.At;from.Z=Deck.Ladder.Z-Trail.Far;
                end=Vector3.Lerp(Wet(from),hand,u)+Vector3.up*(14*u*(1-u));
            }
            else if(!wet)
            {
                var to=set.At;to.Z=Deck.Ladder.Z-Trail.Far;
                end=Vector3.Lerp(tip,Wet(to),cast)+Vector3.up*(9*cast*(1-cast));
            }
            else end=Wet(set.At)+Vector3.up*(s.MissingGrip==Trail.Dip?-.3f:.06f+.03f*Mathf.Sin(Time.time*17));
            float heading=hull.Heading;
            set.Lure.gameObject.SetActive(s.MissingGrip!=Trail.Home && !pinkOn);
            set.Flamingo.gameObject.SetActive(pinkOn);
            set.Lure.SetPositionAndRotation(end,wet?Quaternion.Euler(-8,heading+12*Mathf.Sin(Time.time*11),0):Quaternion.Euler(-80,heading+Time.time*60,0));

            // It skips over the water upright, looking where it goes. In the air it hangs by the neck, and a shark never lets go of it.
            float grown=wet?Large:s.MissingGrip==Trail.Home?Mathf.Lerp(Large,1,u):s.MissingGrip==Trail.Out?Mathf.Lerp(1,Large,cast):1; // Its size. In the hand it is itself again.
            set.Flamingo.localScale=Vector3.one*grown;
            if(pinkOn && wet)set.Flamingo.SetPositionAndRotation(end+Vector3.up*(s.MissingGrip==Trail.Dip?-1:-.4f+.25f*Mathf.Abs(Mathf.Sin(Time.time*7))),
                Quaternion.Euler(-14+8*Mathf.Sin(Time.time*7),heading,9*Mathf.Sin(Time.time*5)));
            else if(pinkOn)set.Flamingo.SetPositionAndRotation(end+Vector3.down*(.8f*grown),Quaternion.Euler(0,heading+Time.time*50,8*Mathf.Sin(Time.time*3)));
            float slack=wet?.5f:.15f;                       // Metres the line hangs in the middle.
            var a=tip;
            for(int k=0;k<Pieces;k++)
            {
                float v=(k+1f)/Pieces;                      // Share of the way to the lure.
                var b=Vector3.Lerp(tip,end,v)+Vector3.down*(4*v*(1-v)*slack);
                Stretch(set.Line[k],a,b,.012f+.018f*v*(wet?1:0)); // Thicker far off, so it still shows.
                a=b;
            }
            for(int k=0;k<3;k++)                            // White water behind the lure, a lot of it where the fish took it.
            {
                set.Foam[k].gameObject.SetActive(wet);
                if(!wet)continue;
                bool dip=s.MissingGrip==Trail.Dip;
                float beat=.5f+.5f*Mathf.Sin(Time.time*(dip?31:14)+k*2.1f),wide=dip?.55f:.13f;
                set.Foam[k].position=Wet(set.At)+Quaternion.Euler(0,heading,0)*new Vector3((k-1)*wide,.03f,dip?(k&1)*.4f:-.35f-.14f*k);
                set.Foam[k].localScale=new Vector3(1,.5f,1.3f)*((dip?.5f:.12f)*(.5f+beat));
            }
            bool follows=wet && s.MissingGrip==Trail.Out;
            set.Fish.gameObject.SetActive(follows);set.Fish.localScale=Vector3.one*(jaws?Fin:1); // That fin means business.
            if(follows)
            {
                float deep=Mathf.Clamp01((s.Velocity.Z-Trail.Start+.4f)/(Trail.Lost-Trail.Start))*.6f; // It comes up from below, and sinks away when it gives up.
                set.Fish.SetPositionAndRotation(Wet(set.Nose)+Vector3.down*deep,Quaternion.Euler(0,heading+14*Mathf.Sin(Time.time*6),0));
            }
            for(int k=0;k<set.Haul.Length;k++)
            {
                bool shown=s.MissingGrip==Trail.Home && (int)Trail.Prize(s)==k;
                set.Haul[k].gameObject.SetActive(shown);
                if(shown)set.Haul[k].SetPositionAndRotation(end,u<1?Quaternion.Euler(u*700,heading,u*400):
                    Quaternion.Euler(0,(eye?eye.eulerAngles.y+180:body.eulerAngles.y)+35*Mathf.Sin(Time.time*2.4f),(k<2?14:5)*Mathf.Sin(Time.time*(k<2?23:4))));
            }
            set.Bucket.SetPositionAndRotation(ship.hull.TransformPoint(s.Pos.U()+new Vector3(Trail.LaneOf(s)==0?-.42f:.42f,0,-.1f)),ship.hull.rotation);
            for(int k=0;k<Tails;k++)set.Tail[k].gameObject.SetActive(k<s.Lift-(s.MissingGrip==Trail.Home && Trail.Prize(s) is Haul.Fish or Haul.Shark?1:0)); // Not the one that still hangs on the line.
        }
        public void Dispose()
        {
            if(root)Object.Destroy(root.gameObject);
            foreach(var p in paints)Object.Destroy(p);
        }
    }
}
