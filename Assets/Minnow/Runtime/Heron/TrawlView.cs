using System.Collections.Generic;
using UnityEngine;
using Object=UnityEngine.Object;

namespace Minnow.Heron
{
    // Draws the Blue Heron's trawl: the net astern, the cod end, loose fish, the barred hatch and the two pushers.
    // Only draws. HeronTrawl owns the rules. Every place is in model metres, Z from the transom, like the rest of HeronView.
    // shortcut: fish, net and pushers are simple shapes, until detailed models are made for them
    sealed class TrawlView
    {
        const float rise=4;                 // Seconds before the end of a haul when the cod end shows at the stern.
        readonly Transform deck,root;       // The boat model, and the parent of everything here.
        readonly Transform astern;          // Floats on the headline of the towed net. Placed in the world.
        readonly Transform[] warps=new Transform[2],tools=new Transform[2]; // Towing ropes, and the pushers.
        readonly Transform bag,knot;        // The cod end, and the rope that ties it.
        readonly List<Transform> fish=new List<Transform>(); // One model for each slot of the deck, reused by the next bag.
        readonly List<bool> small=new List<bool>();          // That model is drawn as a herring.
        readonly bool[] placed=new bool[Minnow.Spill.SpillBed.Capacity]; // The slot held a fish in the last frame.
        readonly List<Material> paints=new List<Material>(); // Destroyed with the view.
        readonly Material[] mackerel,herring;                // Back and belly.
        readonly Mesh body;                 // One fish, lying on its side with the nose forward.
        readonly float[] turn=new float[2]; // Way each held pusher faces now, degrees.
        readonly bool[] held=new bool[2];   // It was in somebody's hands in the last frame.
        Vector3 mouth;                      // Smoothed mouth of the net in the world.
        bool towing,hauled;                 // The net, and the cod end, were drawn in the last frame.
        static readonly Vector3 X=Vector3.right,Y=Vector3.up,Z=Vector3.forward;
        static readonly Vector3 rest=HeronHull.CodEnd.Centre.U()+Z*HeronHull.Mid-Y*(HeronHull.CodEnd.Size.Y/2); // Middle of the cod end on deck.

        // deck: parent, the boat model. look: any lit material, for its shader when HDRP/Lit is missing.
        public TrawlView(Transform deck,Material look)
        {
            this.deck=deck;
            root=NetRigView.Group(deck,"Trawl",Vector3.zero);
            Shader lit=Shader.Find("HDRP/Lit");
            if(!lit)lit=look.shader;
            Material Paint(string name,Color tint,float metal=.1f)=>NetRigView.Paint(paints,lit,name,tint,metal);
            Material dark=Paint("Well",new Color(.012f,.02f,.026f),0),steel=Paint("Bars",new Color(.49f,.58f,.61f),.65f),
                gold=Paint("Edge",new Color(1,.64f,.075f)),blue=Paint("Pusher",new Color(.045f,.26f,.33f)),
                twine=Paint("Twine",new Color(.045f,.24f,.21f),0),rope=Paint("Rope",new Color(.62f,.5f,.3f),0),
                orange=Paint("Float",new Color(.95f,.3f,.06f),0),white=Paint("Belly",new Color(.9f,.91f,.88f),.2f);
            Material green=Paint("Mackerel",new Color(.07f,.27f,.25f),.35f),silver=Paint("Herring",new Color(.42f,.52f,.62f),.55f);
            mackerel=new[]{green,white};herring=new[]{silver,white};
            Transform Box(Transform parent,Material m,Vector3 at,Vector3 size)=>NetRigView.Part(parent,PrimitiveType.Cube,m,at,size);

            // The hatch: dark below, bars a boot can stand on, and a painted edge.
            float half=HeronTrawl.HatchHalf,middle=(HeronTrawl.HatchAft+HeronTrawl.HatchFore)/2,length=HeronTrawl.HatchFore-HeronTrawl.HatchAft;
            Box(root,dark,new Vector3(0,.016f,middle),new Vector3(2*half,.008f,length));
            for(int i=-3;i<=3;i++)Box(root,steel,new Vector3(i*half/3.5f,.026f,middle),new Vector3(.03f,.024f,length));
            foreach(int s in new[]{-1,1})
            {
                Box(root,gold,new Vector3(s*(half+.03f),.022f,middle),new Vector3(.06f,.02f,length+.12f));
                Box(root,gold,new Vector3(0,.022f,middle+s*(length/2+.03f)),new Vector3(2*half+.12f,.02f,.06f));
            }
            // Pushers. The feet of whoever holds one are at the origin, facing forward.
            for(int n=0;n<2;n++)
            {
                var tool=tools[n]=NetRigView.Group(root,"Pusher "+(n+1),Vector3.zero);
                Box(tool,blue,new Vector3(0,.112f,HeronTrawl.Arm),new Vector3(2*Minnow.Spill.Blade.Half,.224f,.062f));
                Box(tool,dark,new Vector3(0,.018f,HeronTrawl.Arm),new Vector3(2*Minnow.Spill.Blade.Half,.036f,.066f));
                NetRigView.Pipe(tool,gold,new Vector3(0,.14f,HeronTrawl.Arm),new Vector3(0,1.19f,.28f),.022f);
                NetRigView.Pipe(tool,dark,new Vector3(-.27f,1.15f,.3f),new Vector3(.27f,1.15f,.3f),.026f);
            }
            // The cod end: a bulging bag inside netting, tied off at the forward end.
            var size=HeronHull.CodEnd.Size;
            bag=NetRigView.Group(root,"Cod end",rest);
            NetRigView.Part(bag,PrimitiveType.Sphere,silver,Y*.42f,new Vector3(size.X*.97f,.84f,size.Z*.97f));
            Vector3 On(float across,float along) // A place on the netting. Both from -90 to 90 degrees.
            {
                float a=across*Mathf.Deg2Rad,b=along*Mathf.Deg2Rad;
                return new Vector3(size.X/2*Mathf.Sin(a)*Mathf.Cos(b),.42f+.45f*Mathf.Cos(a)*Mathf.Cos(b),size.Z/2*Mathf.Sin(b));
            }
            for(int i=-75;i<=75;i+=25)for(int j=-90;j<90;j+=30)
            {
                NetRigView.Pipe(bag,twine,On(i,j),On(i,j+30),.011f);
                NetRigView.Pipe(bag,twine,On(j,i),On(j+30,i),.011f);
            }
            knot=NetRigView.Part(bag,PrimitiveType.Sphere,orange,new Vector3(0,.42f,size.Z/2+.04f),Vector3.one*.17f);
            // The towed net: a line of floats, and a rope to each end of it.
            astern=NetRigView.Group(root,"Headline",Vector3.zero);
            for(int i=-4;i<=4;i++)NetRigView.Part(astern,PrimitiveType.Sphere,orange,X*(i*HeronTrawl.HalfMouth/4),Vector3.one*.42f);
            NetRigView.Pipe(astern,rope,-X*HeronTrawl.HalfMouth,X*HeronTrawl.HalfMouth,.025f);
            for(int n=0;n<2;n++)warps[n]=NetRigView.Part(root,PrimitiveType.Cylinder,rope,Vector3.zero,Vector3.one);
            body=Fish();
        }
        // A tapered body 31 cm long. Submesh 0 is the back, 1 the belly.
        static Mesh Fish()
        {
            float[] z={-.165f,-.115f,-.06f,.016f,.09f,.135f,.15f};    // Rings from the tail to the nose, metres.
            float[] width={.055f,.012f,.034f,.058f,.045f,.022f,.003f}; // Half the height of the fish at each ring.
            const int sides=10;                                        // Corners of a ring.
            var points=new List<Vector3>();
            var skin=new[]{new List<int>(),new List<int>()};           // Triangles of the back and of the belly.
            for(int j=0;j<z.Length;j++)
                for(int i=0;i<sides;i++)
                {
                    float a=i*2*Mathf.PI/sides,x=Mathf.Cos(a);
                    points.Add(new Vector3(x*width[j],Mathf.Sin(a)*(j==0?.004f:width[j]*.68f),z[j]+(j==0?.032f*(1-Mathf.Abs(x)):0)));
                    if(j==0)continue;
                    int u=j*sides+i,v=j*sides+(i+1)%sides;             // This corner and the next one.
                    skin[Mathf.Cos(a+Mathf.PI/sides)<-.2f?1:0].AddRange(new[]{u-sides,v-sides,u,u,v-sides,v});
                }
            var mesh=new Mesh{name="Loose fish",subMeshCount=2};
            mesh.SetVertices(points);
            for(int n=0;n<2;n++)mesh.SetTriangles(skin[n],n);
            mesh.RecalculateNormals();mesh.RecalculateBounds();mesh.UploadMeshData(true);
            return mesh;
        }
        public void Dispose(){Object.Destroy(body);foreach(var m in paints)Object.Destroy(m);} // The boat model destroys the rest.
        static void Stretch(Transform rod,Vector3 a,Vector3 b,float radius) // From a to b in the parent's metres.
        {
            rod.localPosition=(a+b)/2;rod.localRotation=Quaternion.FromToRotation(Y,b-a);
            rod.localScale=new Vector3(2*radius,(b-a).magnitude/2,2*radius);
        }
        // True when crew slot seat holds a pusher. way: how it is turned now.
        public bool Grip(HeronTrawl t,int seat,out Quaternion way)
        {
            for(int n=0;n<2;n++)if(t.Pushers[n].Seat==seat){way=Quaternion.Euler(0,turn[n],0);return true;}
            way=Quaternion.identity;return false;
        }

        // w: machines and crew. me: this player's crew slot. yaw: way their camera looks, degrees. sea: height of the drawn sea at a world point.
        public void Show(HeronWatch w,int me,float yaw,System.Func<Vector3,float> sea)
        {
            var t=w.Trawl;
            float near=1-Mathf.Exp(-16*Time.deltaTime); // Share of the way to a new place in this frame.
            Net(w,t,sea);Bag(w,t,near);Deck(t,near);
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
            if(!show){towing=false;return;}
            var at=t.Mouth.U();
            mouth=towing && (mouth-at).magnitude<8?Vector3.Lerp(mouth,at,1-Mathf.Exp(-6*Time.deltaTime)):at;
            towing=true;
            Vector3 stern=deck.TransformPoint(0,.85f,0),pull=stern-mouth;pull.y=0; // From the net to the boat.
            if(pull.sqrMagnitude<.01f)pull=Z;
            astern.rotation=Quaternion.LookRotation(pull);
            astern.localScale=new Vector3(Mathf.Clamp(pull.magnitude/HeronTrawl.Warp,.05f,1)*(t.Shut?.5f:1),1,1); // It opens as it goes out.
            var middle=mouth;middle.y=sea!=null?sea(mouth):0;astern.position=middle;
            for(int n=0;n<2;n++)
                Stretch(warps[n],new Vector3(n==0?-.5f:.5f,.85f,.05f),
                    root.InverseTransformPoint(astern.TransformPoint((n==0?-1:1)*HeronTrawl.HalfMouth,0,0)),.018f);
        }
        void Bag(HeronWatch w,HeronTrawl t,float near)
        {
            bool coming=t.On && w.NetPhase==3 && w.NetTime<=rise && t.Bag>0,show=coming || t.Landed;
            bag.gameObject.SetActive(show);
            if(!show){hauled=false;return;}
            var at=rest;
            if(coming)
            {
                // Up from the water, over the transom, and it hangs above the deck until the winch lets go.
                float u=Mathf.InverseLerp(rise,.1f,w.NetTime);
                Vector3 a=new Vector3(rest.x,-2.2f,-2.4f),b=new Vector3(rest.x,2.9f,-1.4f),c=rest+Y*1.25f; // Start, bend and end of the path.
                at=Vector3.Lerp(Vector3.Lerp(a,b,u),Vector3.Lerp(b,c,u),u);
            }
            bag.localPosition=hauled?Vector3.Lerp(bag.localPosition,at,near):at;
            float full=Mathf.Lerp(.3f,1,t.Bag/32f);  // Sinks as the fish run out.
            bag.localScale=new Vector3(Mathf.Lerp(.8f,1,full),full,1);
            knot.gameObject.SetActive(!t.Open);
            hauled=true;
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
                    made.gameObject.AddComponent<MeshFilter>().sharedMesh=body;
                    made.gameObject.AddComponent<MeshRenderer>().sharedMaterials=mackerel;
                    fish.Add(made);small.Add(false);made.gameObject.SetActive(false);
                }
                var one=fish[f.Slot];
                bool herringNow=f.Kind==StockKind.Herring;
                if(small[f.Slot]!=herringNow)
                {
                    small[f.Slot]=herringNow;one.GetComponent<MeshRenderer>().sharedMaterials=herringNow?herring:mackerel;
                    one.localScale=Vector3.one*(herringNow?.85f:1);
                }
                float fall=f.Fall*HeronWatch.Dt; // Seconds since it went over the hatch.
                var at=new Vector3(f.At.X,.045f-4.905f*fall*fall,f.At.Y);
                var way=Quaternion.Euler(130*fall,f.Yaw*Mathf.Rad2Deg,0);
                // The next bag uses the slots again. A fish that is suddenly elsewhere is another fish.
                float a=placed[f.Slot] && (one.localPosition-at).sqrMagnitude<1?near:1;
                one.localPosition=Vector3.Lerp(one.localPosition,at,a);one.localRotation=Quaternion.Slerp(one.localRotation,way,a);
                one.gameObject.SetActive(true);seen.Add(f.Slot);
            }
            for(int i=0;i<placed.Length;i++)placed[i]=seen.Contains(i);
        }
    }
}
