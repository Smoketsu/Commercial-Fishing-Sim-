using System.Collections.Generic;
using UnityEngine;
using Object=UnityEngine.Object;

namespace Minnow.Heron
{
    // Draws the pole fishing aboard the Blue Heron in Noio Bay: five bamboo poles, the bait well, the spray along the starboard side, the
    // boiling water beside it and the fish that fly aboard. Only draws. PoleRig owns the rules. Guide: Docs/Poles.md.
    // Every place is in model metres, Z from the transom, like the rest of HeronView.
    sealed class PoleView
    {
        const float Thin=.7f,Line=2.3f;     // Length of each of a pole's four pieces, and of its line, metres.
        const int Pieces=4,Jets=8,Drops=12,Leapers=5,Bait=16; // Pieces of a pole. Nozzles, and drops in the arc of each. Fish in the boil. Drawn bait fish.
        const float Side=3.56f;             // Starboard side of the hull, metres from the middle.
        readonly Transform deck,root;       // The boat model, and the parent of everything here.
        readonly Transform[] poles=new Transform[PoleRig.Rail.Length]; // Each has its origin between the two hands and points along +Z.
        readonly Transform[][] joints=new Transform[PoleRig.Rail.Length][]; // The pieces of each pole, every one a child of the one before, so that it bends.
        readonly Transform[] lines=new Transform[PoleRig.Rail.Length],lures=new Transform[PoleRig.Rail.Length],fish=new Transform[PoleRig.Rail.Length];
        readonly float[] lift=new float[PoleRig.Rail.Length],flown=new float[PoleRig.Rail.Length],bend=new float[PoleRig.Rail.Length]; // Smoothed angle above level and bend, degrees, and share of a fish's flight.
        readonly Vector3[] swing=new Vector3[PoleRig.Rail.Length]; // Smoothed end of each line.
        readonly bool[] held=new bool[PoleRig.Rail.Length]; // It was in somebody's hands in the last frame.
        readonly Transform[] drops=new Transform[Jets*Drops],leapers=new Transform[Leapers],bait=new Transform[Bait],boil=new Transform[12];
        readonly List<Material> paints=new List<Material>(); // Destroyed with the view.
        float time;                         // Seconds, for everything that repeats.
        static readonly Vector3 X=Vector3.right,Y=Vector3.up,Z=Vector3.forward;
        static readonly Vector3 well=new Vector3(-3.03f,0,PoleRig.Well.Y+.2f); // Middle of the bait well's hatch, against the port bulwark.

        // deck: parent, the boat model. look: any lit material, for its shader when HDRP/Lit is missing. add: copies a detailed model by name, see ShipView.AddGear.
        public PoleView(Transform deck,Material look,System.Func<string,Transform,Vector3,float,Transform> add)
        {
            this.deck=deck;
            root=NetRigView.Group(deck,"Poles",Vector3.zero);
            Shader lit=Shader.Find("HDRP/Lit");
            if(!lit)lit=look.shader;
            Material Paint(string name,Color tint,float metal=0)=>NetRigView.Paint(paints,lit,name,tint,metal);
            Material bamboo=Paint("Bamboo",new Color(.62f,.45f,.2f)),knot=Paint("Bamboo knot",new Color(.36f,.24f,.1f)),cord=Paint("Line",new Color(.8f,.82f,.8f)),
                feather=Paint("Lure",new Color(.95f,.95f,.9f)),steel=Paint("Pipe",new Color(.55f,.6f,.62f),.7f),wet=Paint("Water",new Color(.85f,.93f,.97f)),
                deep=Paint("Bait well",new Color(.02f,.09f,.1f)),silver=Paint("Nehu",new Color(.75f,.82f,.85f),.6f),rim=Paint("Coaming",new Color(.82f,.84f,.8f));
            for(int n=0;n<poles.Length;n++)
            {
                var pole=poles[n]=NetRigView.Group(root,"Pole "+(n+1),Vector3.zero);
                joints[n]=new Transform[Pieces];
                for(int k=0;k<Pieces;k++)
                {
                    var piece=joints[n][k]=NetRigView.Group(k==0?pole:joints[n][k-1],"Piece "+k,Z*(k==0?-.35f:Thin));
                    float thick=.019f-.004f*k; // Half its thickness, metres.
                    NetRigView.Pipe(piece,bamboo,Vector3.zero,Z*Thin,thick);
                    NetRigView.Pipe(piece,knot,Z*(Thin-.008f),Z*(Thin+.008f),thick*1.15f);
                }
                NetRigView.Part(root,PrimitiveType.Cylinder,steel,new Vector3(3.2f,.45f,PoleRig.Rail[n].Y),new Vector3(.09f,.22f,.09f)); // The tube it stands in.
                lines[n]=NetRigView.Part(root,PrimitiveType.Cylinder,cord,Vector3.zero,Vector3.one);
                lures[n]=NetRigView.Part(root,PrimitiveType.Sphere,feather,Vector3.zero,new Vector3(.02f,.07f,.02f));
                fish[n]=Skipjack(add,"Flying fish");
            }
            // The spray pipe on the starboard bulwark.
            NetRigView.Pipe(root,steel,new Vector3(Side,.8f,2.9f),new Vector3(Side,.8f,10),.03f);
            for(int i=0;i<drops.Length;i++)drops[i]=NetRigView.Part(root,PrimitiveType.Sphere,wet,Vector3.zero,Vector3.zero);
            for(int i=0;i<boil.Length;i++)boil[i]=NetRigView.Part(root,PrimitiveType.Sphere,wet,Vector3.zero,Vector3.zero);
            for(int i=0;i<Leapers;i++)leapers[i]=Skipjack(add,"Feeding fish");
            // The bait well: a hatch in the deck with a low edge round it.
            NetRigView.Part(root,PrimitiveType.Cube,deep,well+Y*.03f,new Vector3(.38f,.04f,1.3f));
            foreach(int side in new[]{-1,1})
            {
                NetRigView.Part(root,PrimitiveType.Cube,rim,well+new Vector3(.21f*side,.05f,0),new Vector3(.04f,.1f,1.38f));
                NetRigView.Part(root,PrimitiveType.Cube,rim,well+new Vector3(0,.05f,.67f*side),new Vector3(.38f,.1f,.04f));
            }
            for(int i=0;i<Bait;i++)bait[i]=NetRigView.Part(root,PrimitiveType.Sphere,silver,Vector3.zero,new Vector3(.012f,.008f,.06f));
        }
        public void Dispose(){foreach(var m in paints)Object.Destroy(m);} // The boat model destroys the rest.
        public void Visible(bool on)=>root.gameObject.SetActive(on); // Off when she sails elsewhere.
        Transform Skipjack(System.Func<string,Transform,Vector3,float,Transform> add,string name)
        {
            var one=NetRigView.Group(root,name,Vector3.zero);
            if(!add?.Invoke("LooseSkipjack",one,Vector3.zero,0))add?.Invoke("LooseMackerel",one,Vector3.zero,0); // In a scene from before it had a model.
            one.gameObject.SetActive(false);
            return one;
        }
        /// <summary>Middle of a hand on a pole, in the pole's own metres. sign: -1 left, 1 right.</summary>
        public static Vector3 Grip(int sign)=>Z*(-.17f*sign);
        /// <summary>The pole that crew slot seat holds, as Show last placed it, or null. It points along its +Z.</summary>
        public Transform Held(PoleRig rig,int seat)
        {
            int n=rig.Held(seat);
            return n>=0 && held[n]?poles[n]:null;
        }

        // w: machines and crew. me: this player's crew slot. yaw: way their camera looks, degrees. sea: height of the drawn sea at a world point.
        public void Show(HeronWatch w,int me,float yaw,System.Func<Vector3,float> sea)
        {
            time+=Time.deltaTime;
            float Level(Vector3 at)=>sea==null?-HeronHull.Float:root.InverseTransformPoint(Surface(at,sea)).y; // Height of the sea beside the deck at a place, deck metres.
            for(int n=0;n<poles.Length;n++)Pole(w,n,me,yaw,Level);
            Water(w,Level);
            int alive=(w.Poles.Bait*Bait+PoleRig.Tank-1)/PoleRig.Tank; // At least one while there is any.
            for(int i=0;i<Bait;i++)
            {
                bait[i].gameObject.SetActive(i<alive);
                float a=time*(1.1f+.05f*(i%5))+i*2.4f;  // They circle the well, as bait does.
                bait[i].localPosition=well+new Vector3((.07f+.006f*(i%6))*Mathf.Cos(a),.052f,(.2f+.07f*(i%6))*Mathf.Sin(a));
                bait[i].localRotation=Quaternion.LookRotation(new Vector3(-.1f*Mathf.Sin(a),0,.5f*Mathf.Cos(a)));
            }
        }
        // The drawn sea straight above or below a place on the boat, world metres. at: deck metres.
        Vector3 Surface(Vector3 at,System.Func<Vector3,float> sea){var p=root.TransformPoint(at);p.y=sea(p);return p;}

        // Places one pole with its line and fish. n: its number. level: height of the sea at a place, deck metres.
        void Pole(HeronWatch w,int n,int me,float yaw,System.Func<Vector3,float> level)
        {
            var p=w.Poles.Poles[n];var rail=PoleRig.Rail[n];var pole=poles[n];
            bool taken=p.Seat>=0 && w.Crew[p.Seat].Active,fresh=taken!=held[n]; // fresh: just taken or hung up, so nothing moves smoothly from there.
            float near=fresh?1:1-Mathf.Exp(-14*Time.deltaTime); // Share of the way to a new place in this frame.
            held[n]=taken;
            bool flying=p.Phase==PolePhase.Fly,bite=p.Phase==PolePhase.Bite;
            flown[n]=!flying?0:Mathf.Clamp(flown[n]+Time.deltaTime/(PoleRig.FlyTicks*HeronWatch.Dt),1-p.Timer/(float)PoleRig.FlyTicks,1); // Guests hear the timer only now and then.
            float u=flown[n];
            // Above level: over the water, pulled down by a bite, back over the shoulder with a fish, or raised to wait.
            float up=!taken?66:flying?Mathf.Lerp(20,112,Mathf.Clamp01(u*1.7f)):bite?6+3*Mathf.Sin(time*31+n):p.Phase==PolePhase.Down?16+2*Mathf.Sin(time*2+n):48;
            lift[n]=Mathf.Lerp(lift[n],up,near);
            bend[n]=Mathf.Lerp(bend[n],bite?-9:flying?-10*(1-u):-1.2f,near); // At each joint.
            if(taken)
            {
                var h=w.Crew[p.Seat];
                float way=90+Mathf.Clamp(Mathf.DeltaAngle(90,p.Seat==me?yaw:h.Yaw),-50,50); // Never across the deck, however they look.
                pole.localRotation=Quaternion.Euler(0,way,0)*Quaternion.Euler(-lift[n],0,0);
                pole.localPosition=new Vector3(h.Pos.X,h.Pos.Y+(h.Duck?.75f:1.12f),h.Pos.Z)+Quaternion.Euler(0,way,0)*new Vector3(.08f,0,.4f);
            }
            else
            {
                pole.localRotation=Quaternion.Euler(0,90,0)*Quaternion.Euler(-lift[n],0,0);
                pole.localPosition=new Vector3(3.2f,.55f,rail.Y); // In its tube at the bulwark.
            }
            for(int k=1;k<Pieces;k++)joints[n][k].localRotation=Quaternion.Euler(-bend[n],0,0);
            var tip=root.InverseTransformPoint(joints[n][Pieces-1].TransformPoint(Z*Thin));
            Vector3 end;                      // Where the hook is.
            fish[n].gameObject.SetActive(flying || bite);
            if(flying)
            {
                var (land,lies)=PoleRig.Drop(n,p.Landed);
                Vector3 from=new Vector3(rail.X+3.3f,0,rail.Y),top=new Vector3(rail.X-.2f,6.4f,rail.Y),to=new Vector3(land.X,.2f,land.Y);
                from.y=level(from);
                end=Vector3.Lerp(Vector3.Lerp(from,top,u),Vector3.Lerp(top,to,u),u);
                var along=Vector3.Lerp(top-from,to-top,u);
                // Head first up out of the water, then it turns over and comes down the way it will lie.
                fish[n].localRotation=Quaternion.Slerp(Quaternion.LookRotation(along)*Quaternion.Euler(0,0,30*Mathf.Sin(u*20)),Quaternion.Euler(0,lies*Mathf.Rad2Deg,0),Mathf.InverseLerp(.75f,1,u));
                fish[n].localPosition=end;
            }
            else
            {
                end=tip-Y*Line;
                if(taken && (bite || p.Phase==PolePhase.Down))
                {
                    float top=level(end);
                    end.y=top-(bite?.12f:.02f);
                    if(bite)
                    {
                        end+=new Vector3(.22f*Mathf.Sin(time*13+n),0,.3f*Mathf.Cos(time*11+n)); // It pulls the line about.
                        fish[n].localPosition=end+Y*(.09f*Mathf.Sin(time*17));
                        fish[n].localRotation=Quaternion.Euler(-15+20*Mathf.Sin(time*15),time*190%360,-70); // On its edge, so that its back is up.
                    }
                }
                else if(!taken)end=pole.localPosition+pole.localRotation*new Vector3(0,.03f,.2f); // Hooked on near the butt.
                end=Vector3.Lerp(swing[n],end,near);
            }
            swing[n]=end;
            lures[n].localPosition=end;
            lures[n].gameObject.SetActive(!flying && !bite);
            Stretch(lines[n],tip,end,.004f);
        }
        static void Stretch(Transform rod,Vector3 a,Vector3 b,float radius) // From a to b in the parent's metres.
        {
            rod.localPosition=(a+b)/2;rod.localRotation=Quaternion.FromToRotation(Y,b-a);
            rod.localScale=new Vector3(2*radius,(b-a).magnitude/2,2*radius);
        }
        // The spray, and the school feeding beneath it.
        void Water(HeronWatch w,System.Func<Vector3,float> level)
        {
            bool spray=w.Poles.Spray && w.Power;
            float sea=level(new Vector3(5,0,6.4f));
            for(int i=0;i<drops.Length;i++)
            {
                drops[i].gameObject.SetActive(spray);
                if(!spray)continue;
                float u=Mathf.Repeat(time*1.5f+i%Drops/(float)Drops+i/Drops*.31f,1); // Share of the arc from the pipe to the water.
                float fan=.12f*(i%5-2);       // The jet spreads, metres along the boat at the water.
                drops[i].localPosition=new Vector3(Side+2.1f*u,Mathf.Lerp(.82f,sea,u*u)+.8f*u*(1-u),3+.95f*(i/Drops)+fan*u);
                drops[i].localRotation=Quaternion.LookRotation(new Vector3(2.1f,.8f+2*u*(sea-1.62f),fan)); // Along the arc.
                drops[i].localScale=new Vector3(.014f+.012f*u,.014f+.012f*u,.17f);
            }
            float wild=w.Poles.Frenzy;        // How many of them are at the top.
            for(int i=0;i<boil.Length;i++)
            {
                float beat=time*1.4f+i*.37f,u=Mathf.Repeat(beat,1);int turn=Mathf.FloorToInt(beat); // u: share of this splash. turn: number of it, for a new place.
                bool show=i<Mathf.CeilToInt(wild*boil.Length);
                boil[i].gameObject.SetActive(show);
                if(!show)continue;
                var at=new Vector3(4.4f+3.4f*Mathf.Repeat(turn*.618f+i*.271f,1),0,2.4f+8*Mathf.Repeat(turn*.414f+i*.733f,1));
                at.y=level(at)+.02f;
                float size=.5f*Mathf.Sin(u*Mathf.PI);
                boil[i].localPosition=at;boil[i].localScale=new Vector3(size,size*.14f,size);
            }
            for(int i=0;i<Leapers;i++)
            {
                float beat=time*.8f+i*.43f,u=Mathf.Repeat(beat,1)*1.6f;int turn=Mathf.FloorToInt(beat); // The fish is out of sight for the last part of u.
                bool show=wild>.15f && i<1+wild*(Leapers-1) && u<1;
                leapers[i].gameObject.SetActive(show);
                if(!show)continue;
                float way=360*Mathf.Repeat(turn*.618f+i*.37f,1);
                var at=new Vector3(4.6f+2.8f*Mathf.Repeat(turn*.755f+i*.29f,1),0,2.8f+7.4f*Mathf.Repeat(turn*.57f+i*.61f,1));
                at+=Quaternion.Euler(0,way,0)*Z*(1.1f*(u-.5f));
                at.y=level(at)-.18f+1.3f*u*(1-u);
                leapers[i].localPosition=at;
                leapers[i].localRotation=Quaternion.Euler(Mathf.Lerp(-40,40,u),way,0)*Quaternion.Euler(0,0,-90); // The model lies on its side, its back toward -X.
            }
        }
    }
}
