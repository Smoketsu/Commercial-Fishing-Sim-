using System.Collections.Generic;
using UnityEngine;
using Object=UnityEngine.Object;

namespace Minnow.Heron
{
    // Draws the Blue Heron's trawl: the net astern, the cod end, loose fish, the barred hatch and the two pushers.
    // Only draws. HeronTrawl owns the rules. Every place is in model metres, Z from the transom, like the rest of HeronView.
    // shortcut: the nets are simple shapes and a herring is a tinted mackerel, until CodEnd and LooseHerring are approved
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
        readonly System.Func<string,Transform,Vector3,float,Transform> add; // ShipView.AddGear. Null, or a null answer, leaves that piece out.
        Material mackerel,herring;          // Paint of a loose fish. Null until the first one lies on deck.
        readonly float[] turn=new float[2]; // Way each held pusher faces now, degrees.
        readonly bool[] held=new bool[2];   // It was in somebody's hands in the last frame.
        Vector3 mouth;                      // Smoothed mouth of the net in the world.
        bool towing,hauled;                 // The net, and the cod end, were drawn in the last frame.
        static readonly Vector3 X=Vector3.right,Y=Vector3.up,Z=Vector3.forward;
        static readonly Vector3 rest=HeronHull.CodEnd.Centre.U()+Z*HeronHull.Mid-Y*(HeronHull.CodEnd.Size.Y/2); // Middle of the cod end on deck.

        // add: copies a detailed model by name, see ShipView.AddGear. deck: parent, the boat model. look: any lit material, for its shader when HDRP/Lit is missing.
        public TrawlView(Transform deck,Material look,System.Func<string,Transform,Vector3,float,Transform> add)
        {
            this.deck=deck;this.add=add;
            root=NetRigView.Group(deck,"Trawl",Vector3.zero);
            Shader lit=Shader.Find("HDRP/Lit");
            if(!lit)lit=look.shader;
            Material Paint(string name,Color tint,float metal=.1f)=>NetRigView.Paint(paints,lit,name,tint,metal);
            Material silver=Paint("Catch",new Color(.42f,.52f,.62f),.55f),twine=Paint("Twine",new Color(.045f,.24f,.21f),0),rope=Paint("Rope",new Color(.62f,.5f,.3f),0),
                orange=Paint("Float",new Color(.95f,.3f,.06f),0);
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
        }
        public void Dispose(){foreach(var m in paints)Object.Destroy(m);} // The boat model destroys the rest.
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
                    var model=add?.Invoke("LooseMackerel",made,Vector3.zero,0);
                    if(model && !mackerel)
                    {
                        mackerel=model.GetComponentInChildren<Renderer>().sharedMaterial;
                        paints.Add(herring=new Material(mackerel){name="Loose herring"});
                        herring.SetColor("_BaseColor",new Color(.72f,.86f,1));
                    }
                    fish.Add(made);small.Add(false);made.gameObject.SetActive(false);
                }
                var one=fish[f.Slot];
                bool herringNow=f.Kind==StockKind.Herring;
                if(small[f.Slot]!=herringNow)
                {
                    small[f.Slot]=herringNow;foreach(var part in one.GetComponentsInChildren<Renderer>(true))part.sharedMaterial=herringNow?herring:mackerel;
                    one.localScale=Vector3.one*(herringNow?.85f:1);
                }
                float fall=f.Fall*HeronWatch.Dt; // Seconds since it went over the hatch.
                var at=new Vector3(f.At.X,.025f-4.905f*fall*fall,f.At.Y);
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
