using System.Collections.Generic;
using UnityEngine;
using Object=UnityEngine.Object;

namespace Minnow
{
    // Local presentation of the net's catch: fish alongside, the scoop, the well, fish in hands and in the ice chest.
    // NetRigView draws the winch, davit, well and net. No colliders, like the rest of the presentation hull.
    sealed class NetCatchView
    {
        readonly ShipView view;             // Holds the detailed models.
        readonly Transform hull,root;       // Drawn hull, and the parent of everything here.
        readonly Transform scoop,fall;      // Middle of the hoop with its bag, and the rope from the davit.
        readonly List<Transform> big=new List<Transform>(),herring=new List<Transform>(); // Reused fish models of each kind. big: NetHaul.Large, mackerel or salmon.
        readonly NettedFish water;          // Moves the fish that are still in the net, with their splashes.
        readonly List<Material> paints=new List<Material>();        // Destroyed with the view.
        readonly Material twine;
        int usedBig,usedHerring;            // Fish models placed this frame.
        MarketFish drawn;                   // The kind that the models in big show now.
        float lift;                         // Smoothed scoop progress in ticks.
        float sway;                         // Scoop's distance from the middle of the well when it was last full, metres.
        float open;                         // Until this time the emptied scoop still hangs over the well, seconds.
        readonly WellPile pile=new WellPile(); // The fish in the well.
        readonly List<(MarketFish Kind,FishMark Mark)> well=new List<(MarketFish,FishMark)>(); // The fish the host says are in it.
        readonly List<(MarketFish Kind,FishMark Mark,System.Numerics.Vector3 Middle,System.Numerics.Quaternion Turn)> hung=new List<(MarketFish,FishMark,System.Numerics.Vector3,System.Numerics.Quaternion)>(); // The fish seen in the scoop in the last frame: the middle of each from the middle of the hoop, metres, and how it was turned. Deck axes.
        const float Ring=.35f;               // Top of the scoop's lifting ring above its hoop, metres.
        static readonly Vector3 X=Vector3.right,Y=Vector3.up,Z=Vector3.forward;
        static readonly Vector3 Tip=new Vector3(-1.78f,2.05f,-3.49f);    // Bottom of the davit's hook, deck metres.
        static readonly Vector3 Dip=new Vector3(-2.95f,.1f,-4.5f);       // Where the scoop leaves the water.

        // ship: the boat it is drawn on. sea: height of the drawn sea at a world point.
        public NetCatchView(ShipView ship,System.Func<Vector3,float> sea)
        {
            view=ship;hull=ship.hull;
            root=NetRigView.Group(hull,"Net catch",Vector3.zero);
            Shader lit=Shader.Find("HDRP/Lit");
            if(!lit)lit=ship.panel.sharedMaterial.shader;
            Material Paint(string name,Color tint,float metal=.1f)=>NetRigView.Paint(paints,lit,name,tint,metal);
            twine=Paint("Twine",new Color(.045f,.24f,.21f),0);
            scoop=NetRigView.Group(root,"Scoop",Dip);
            view.AddGear("BrailScoop",scoop,-Y*.42f);          // Its hoop is this far above the bottom of the bag.
            fall=NetRigView.Part(root,PrimitiveType.Cylinder,twine,Tip,Vector3.one);
            water=new NettedFish(root,ship.fish.rods[0],paints,lit,NetHaul.MostFish,sea);
        }
        // Places one fish. mark: its size and freshness. at, way: its middle and how it is turned, in the world. mine: this player holds it.
        // lies: it rests on something below at. at is right for a fish of the usual size, so a thicker one moves up. read: looking at it shows its size. grow: how many times larger than life it is drawn. shine: it wears silver.
        void Put(MarketFish kind,FishMark mark,Vector3 at,Quaternion way,bool lies=false,bool mine=false,bool read=true,float grow=1,bool shine=false)
        {
            var t=Next(kind);
            water.Shine(t,shine);
            float half=FishMark.Length(kind)*.005f*mark.Scale; // Half its length, metres.
            if(lies)at+=hull.up*((kind==MarketFish.Herring?.013f:kind==MarketFish.Salmon?.045f:.0235f)*(mark.Scale-1));
            t.SetPositionAndRotation(at,way);t.localScale=Vector3.one*(mark.Scale*grow);
            if(read)view.Sights.Add(at+way*X*half,at-way*X*half,kind,mark,mine);
        }
        // Nose points along +X. Mackerel are longer than herring, and salmon longer still.
        Transform Next(MarketFish kind)
        {
            bool small=kind==MarketFish.Herring;
            var pool=small?herring:big;
            int n=small?usedHerring++:usedBig++; // Which model of this kind to use.
            if(n==pool.Count)
            {
                var t=NetRigView.Group(root,kind.ToString(),Vector3.zero);
                // Moved down by half the fish's thickness, so it sits on the middle.
                bool salmon=kind==MarketFish.Salmon && view.HasGear("LooseSalmon"); // Not in a scene from before it had a model.
                var body=view.AddGear(salmon?"LooseSalmon":small?"PackingHerring":"PackingMackerel",t,-Z*(small?.013f:salmon?0:.0235f));
                if(salmon)body.localRotation=Quaternion.LookRotation(X,-Z); // Modelled round its middle, lying down with its back toward -X.
                else if(body)body.localRotation=Quaternion.LookRotation(X,Z); // Modelled lying down with its back toward +X: nose to +X, back up.
                pool.Add(t);
            }
            pool[n].gameObject.SetActive(true);
            return pool[n];
        }
        public void Hide(){if(root)root.gameObject.SetActive(false);}
        public void Dispose()
        {
            Hide();
            if(root)Object.Destroy(root.gameObject);
            foreach(var m in paints)Object.Destroy(m);
        }

        // s: catch state. world: blended crew. me: this player's id. eye: their camera. net, room: middle of the closed net in world metres, and the radius of its ball of fish. See NetBall. No fish are drawn there while room is 0.
        public void Show(HaulState s,in Snapshot world,ulong me,Transform eye,Vector3 net,float room)
        {
            root.gameObject.SetActive(true);
            usedBig=usedHerring=0;
            if(drawn!=NetHaul.Large) // Another water, so another fish.
            {
                drawn=NetHaul.Large;
                water.Forget(big);
                foreach(var t in big)Object.Destroy(t.gameObject);
                big.Clear();
            }
            var flat=hull.rotation*Quaternion.Euler(90,0,0); // A fish lying on its side.
            // Fish circling in the closed net, at the surface. The circles get tighter as the net comes in.
            float spread=NetBall.Open(room);
            int inside=room>0?Mathf.Min(s.Pocket,NetHaul.MostFish):0; // Fish to draw there.
            for(int i=0;i<inside;i++)
            {
                var kind=i<s.PocketHerring?MarketFish.Herring:drawn;
                water.Swim(i,net,room,spread,out var at,out var way);
                Put(kind,s.Mark(Berth.Pocket,i),at,way,read:false,grow:NettedFish.Grow(kind,spread),shine:true);
            }
            water.Rest(inside);
            // Fish in the well tumble in from the scoop and come to rest on each other. See WellPile.
            well.Clear();
            for(int i=0;i<s.InWell;i++)well.Add((i<s.Herring?MarketFish.Herring:drawn,s.Mark(Berth.Well,i)));
            // Before the scoop is drawn below, because the next load may already be in it. A scoop that was tipped hangs over the well, wherever it was last drawn.
            if(pile.Hold(well,hung,sway) && s.Scoop==0){lift=NetHaul.LiftTicks;open=Time.time+.8f;}
            pile.Move(hull.InverseTransformDirection(Vector3.down).N(),Time.deltaTime);
            for(int i=0;i<pile.Count;i++)
                Put(pile[i].Kind,pile[i].Mark,hull.TransformPoint(pile[i].Middle.U()),hull.rotation*pile[i].Turn.U());
            hung.Clear();
            // The scoop rises from the water, then swings inboard over the well.
            if(s.Scoop>0)
            {
                lift=Mathf.Abs(s.Lift-lift)>20?s.Lift:Mathf.MoveTowards(lift,s.Lift,Time.deltaTime*70); // Far off means another scoop, or that this player just joined.
                sway=s.Lift>=NetHaul.LiftTicks?s.Sway:0;
                open=s.Lift>=NetHaul.LiftTicks?Time.time+.8f:0;
            }
            bool working=s.Scoop>0 || Time.time<open; // It opens at the bottom, so it hangs there a moment longer while the fish fall.
            scoop.gameObject.SetActive(working);fall.gameObject.SetActive(working);
            if(!working)lift=0;
            else
            {
                float u=lift/NetHaul.LiftTicks,up=Mathf.SmoothStep(0,1,u*1.6f),over=Mathf.SmoothStep(0,1,u*1.8f-.8f); // Shares of the climb and the swing.
                var hang=WellPile.Hang(sway).U(); // Place over the well.
                scoop.localPosition=new Vector3(Mathf.Lerp(Dip.x,hang.x,over),Mathf.Lerp(Dip.y,hang.y,up),Mathf.Lerp(Dip.z,hang.z,over));
                Vector3 line=Tip-scoop.localPosition-Y*Ring; // From the scoop's ring to the davit's hook.
                fall.localPosition=Tip-line*.5f;fall.localRotation=Quaternion.FromToRotation(Y,line);
                fall.localScale=new Vector3(.02f,line.magnitude*.5f,.02f);
                for(int i=0;i<s.Scoop;i++)
                {
                    var kind=i<s.ScoopHerring?MarketFish.Herring:drawn;var mark=s.Mark(Berth.Scoop,i);
                    float length=FishMark.Length(kind)*.01f*mark.Scale; // Metres.
                    bool stands=length>.5f; // Longer than the bag is wide, so its nose is at the bottom and its tail sticks out.
                    var at=new Vector3(.05f*(i%2)-.02f,stands?-.4f+length*.47f:-.33f+.055f*i,.06f*(i%3)-.05f); // Its middle, from the middle of the hoop.
                    var way=stands?Quaternion.Euler(0,95*i,-72):Quaternion.Euler(20*i,75*i,40);
                    Put(kind,mark,scoop.TransformPoint(at),scoop.rotation*way);
                    hung.Add((kind,mark,at.N(),new System.Numerics.Quaternion(way.x,way.y,way.z,way.w)));
                }
            }
            for(int i=0;i<s.OnDeck.Count;i++)
                Put(s.OnDeck[i].Kind,s.OnDeck[i].Mark,hull.TransformPoint(s.OnDeck[i].Spot.U()+Y*.04f),flat*Quaternion.Euler(0,0,71*i),true);
            for(int seat=0;seat<6;seat++)
            {
                var who=world.At(seat); // Crew member who may be carrying fish.
                if(who.Id==0)continue;
                var facing=hull.rotation*Quaternion.Euler(0,who.Yaw,0);
                float pile=0; // Height of the fish in these arms so far, metres.
                for(int i=0;i<s.Held[seat];i++)
                {
                    var mark=s.Mark(Berth.Held,i,seat);
                    var stack=new Vector3(.05f*(i%2)-.02f,pile,.03f*i); // Fish piled across the arms.
                    pile+=.05f*mark.Scale;
                    if(who.Id==me)Put(s.HeldKind[seat],mark,eye.TransformPoint(new Vector3(0,-.42f,.72f)+stack),eye.rotation*Quaternion.Euler(-18,6*i,0),mine:true);
                    else Put(s.HeldKind[seat],mark,hull.TransformPoint(who.Pos.U())+facing*(new Vector3(0,1.02f,.42f)+stack),facing*Quaternion.Euler(0,6*i,0));
                }
            }
            var tub=world.Fishing.Hold;       // The tub in the ice chest or in somebody's arms, shared with the rods.
            for(int k=0;k<FishView.NetFish(tub);k++)
            {
                var at=view.fish.NetFish(tub,k,out var way,out float grow);
                Put(tub.Net,tub.Mark(k),at,way,read:world.Ice!=0 || tub.Carrier!=0,grow:grow); // Nobody can read a fish through the lid.
            }
            view.fish.NetBoxes(s.Boxes,hull);
            for(int i=usedBig;i<big.Count;i++)big[i].gameObject.SetActive(false);
            for(int i=usedHerring;i<herring.Count;i++)herring[i].gameObject.SetActive(false);
        }
    }
}
