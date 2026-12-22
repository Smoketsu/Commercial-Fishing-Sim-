using System.Collections.Generic;
using UnityEngine;
using Object=UnityEngine.Object;

namespace Minnow
{
    // Local presentation of the net's catch: fish alongside, the scoop, the well, fish in hands and closed boxes.
    // NetRigView draws the winch, davit, well and net. No colliders, like the rest of the presentation hull.
    // shortcut: herring, scoop and boxes are simple shapes, until detailed models are made for them.
    sealed class NetCatchView
    {
        readonly ShipView view;             // Holds the detailed models.
        readonly Transform hull,root;       // Drawn hull, and the parent of everything here.
        readonly Transform scoop,fall;      // Hoop with its bag, and the rope from the davit.
        readonly List<Transform> mackerel=new List<Transform>(),herring=new List<Transform>(); // Reused fish models of each kind.
        readonly Transform[] boxes=new Transform[NetHaul.MaxBoxes]; // Closed boxes on the deck pads.
        readonly List<Material> paints=new List<Material>();        // Destroyed with the view.
        readonly Material blue,gold,silver,white,twine;
        int usedMackerel,usedHerring;       // Fish models placed this frame.
        float lift;                         // Smoothed scoop progress in ticks.
        static readonly Vector3 X=Vector3.right,Y=Vector3.up,Z=Vector3.forward;
        static readonly Vector3 Tip=new Vector3(-1.78f,2.05f,-3.49f);    // Bottom of the davit's hook, deck metres.
        static readonly Vector3 Dip=new Vector3(-2.95f,.1f,-4.5f);       // Where the scoop leaves the water.

        public NetCatchView(ShipView ship)
        {
            view=ship;hull=ship.hull;
            root=NetRigView.Group(hull,"Net catch",Vector3.zero);
            Shader lit=Shader.Find("HDRP/Lit");
            if(!lit)lit=ship.panel.sharedMaterial.shader;
            Material Paint(string name,Color tint,float metal=.1f)=>NetRigView.Paint(paints,lit,name,tint,metal);
            blue=Paint("Enamel",new Color(.045f,.26f,.33f));gold=Paint("Hoop",new Color(1,.64f,.075f));
            silver=Paint("Herring",new Color(.55f,.64f,.72f),.55f);
            white=Paint("Belly",new Color(.9f,.91f,.88f),.2f);twine=Paint("Twine",new Color(.045f,.24f,.21f),0);
            scoop=NetRigView.Group(root,"Scoop",Dip);
            for(int i=0;i<8;i++)
            {
                Vector3 a=Quaternion.AngleAxis(i*45,Y)*X*.3f,b=Quaternion.AngleAxis(i*45+45,Y)*X*.3f; // Two points on the hoop.
                NetRigView.Pipe(scoop,gold,a,b,.018f);
                NetRigView.Pipe(scoop,twine,a,a*.35f-Y*.42f,.008f);
                NetRigView.Pipe(scoop,twine,a*.72f-Y*.2f,b*.72f-Y*.2f,.008f);
            }
            fall=NetRigView.Part(root,PrimitiveType.Cylinder,twine,Tip,Vector3.one);
            for(int i=0;i<boxes.Length;i++)
            {
                boxes[i]=NetRigView.Group(root,"Net box "+(i+1),Deck.Pad(5-i).U());
                NetRigView.Part(boxes[i],PrimitiveType.Cube,blue,Y*.15f,new Vector3(.62f,.3f,.4f));
                NetRigView.Part(boxes[i],PrimitiveType.Cube,white,Y*.315f,new Vector3(.64f,.03f,.42f));
            }
        }
        // Nose points along +X. Mackerel are longer than herring.
        Transform Next(MarketFish kind)
        {
            bool small=kind==MarketFish.Herring;
            var pool=small?herring:mackerel;
            int n=small?usedHerring++:usedMackerel++; // Which model of this kind to use.
            if(n==pool.Count)
            {
                var t=NetRigView.Group(root,kind.ToString(),Vector3.zero);
                if(small)
                {
                    const float size=.26f;            // Length in metres.
                    NetRigView.Part(t,PrimitiveType.Sphere,silver,Vector3.zero,new Vector3(size*.85f,size*.23f,size*.17f));
                    NetRigView.Part(t,PrimitiveType.Sphere,white,-Y*(size*.03f),new Vector3(size*.78f,size*.2f,size*.16f));
                    NetRigView.Part(t,PrimitiveType.Cube,silver,-X*(size*.46f),new Vector3(size*.13f,size*.13f,.01f)).localRotation=Quaternion.Euler(0,0,45);
                }
                else
                {
                    var body=view.AddGear("PackingMackerel",t,Z*.0235f); // Half the fish's thickness, so it sits on the middle.
                    if(body)body.localRotation=Quaternion.Euler(-90,0,0)*Quaternion.Euler(0,90,0); // Modelled lying down: nose to +X, then back up.
                }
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

        // s: catch state. world: blended crew. me: this player's id. eye: their camera. alongside: middle of the net pocket, world metres.
        public void Show(HaulState s,in Snapshot world,ulong me,Transform eye,Vector3 alongside)
        {
            root.gameObject.SetActive(true);
            usedMackerel=usedHerring=0;
            var flat=hull.rotation*Quaternion.Euler(90,0,0); // A fish lying on its side.
            // Fish swimming tight circles in the pocket, just under the surface.
            for(int i=0;i<s.Pocket;i++)
            {
                float turn=Time.time*(70+i%3*22)+i*137;      // Degrees round the pocket.
                var way=Quaternion.Euler(0,turn,0);
                Next(MarketFish.Herring).SetPositionAndRotation(alongside+way*Z*(.25f+.09f*(i%5))-Y*(.12f+.07f*(i%3)),way);
            }
            // The scoop rises from the water, then swings inboard over the well.
            bool working=s.Scoop>0;
            scoop.gameObject.SetActive(working);fall.gameObject.SetActive(working);
            if(!working)lift=0;
            else
            {
                lift=s.Lift<lift-20?s.Lift:Mathf.MoveTowards(lift,s.Lift,Time.deltaTime*70);
                float u=lift/NetHaul.LiftTicks,up=Mathf.SmoothStep(0,1,u*1.6f),over=Mathf.SmoothStep(0,1,u*1.8f-.8f); // Shares of the climb and the swing.
                var hang=new Vector3(NetHaul.Well.X+(s.Lift>=NetHaul.LiftTicks?s.Sway:0),1.45f,NetHaul.Well.Z);        // Place over the well.
                scoop.localPosition=new Vector3(Mathf.Lerp(Dip.x,hang.x,over),Mathf.Lerp(Dip.y,hang.y,up),Mathf.Lerp(Dip.z,hang.z,over));
                Vector3 line=Tip-scoop.localPosition;
                fall.localPosition=Tip-line*.5f;fall.localRotation=Quaternion.FromToRotation(Y,line);
                fall.localScale=new Vector3(.02f,line.magnitude*.5f,.02f);
                for(int i=0;i<s.Scoop;i++)
                    Next(i<s.ScoopHerring?MarketFish.Herring:MarketFish.Mackerel).SetPositionAndRotation(
                        scoop.TransformPoint(new Vector3(.05f*(i%2)-.02f,-.3f+.07f*i,.06f*(i%3)-.05f)),scoop.rotation*Quaternion.Euler(20*i,75*i,40));
            }
            for(int i=0;i<s.InWell;i++)
                Next(i<s.Herring?MarketFish.Herring:MarketFish.Mackerel).SetPositionAndRotation(
                    hull.TransformPoint(NetHaul.Well.U()+new Vector3(.13f*(i%3)-.13f,-.3f+.06f*(i/3),.18f*(i%2)-.09f)),flat*Quaternion.Euler(0,0,53*i));
            for(int i=0;i<s.OnDeck.Count;i++)
                Next(s.OnDeck[i].Kind).SetPositionAndRotation(hull.TransformPoint(s.OnDeck[i].Spot.U()+Y*.04f),flat*Quaternion.Euler(0,0,71*i));
            for(int seat=0;seat<6;seat++)
            {
                var who=world.At(seat); // Crew member who may be carrying fish.
                if(who.Id==0)continue;
                var facing=hull.rotation*Quaternion.Euler(0,who.Yaw,0);
                for(int i=0;i<s.Held[seat];i++)
                {
                    var stack=new Vector3(.05f*(i%2)-.02f,.05f*i,.03f*i); // Fish piled across the arms.
                    if(who.Id==me)Next(s.HeldKind[seat]).SetPositionAndRotation(eye.TransformPoint(new Vector3(0,-.42f,.72f)+stack),eye.rotation*Quaternion.Euler(-18,6*i,0));
                    else Next(s.HeldKind[seat]).SetPositionAndRotation(hull.TransformPoint(who.Pos.U())+facing*(new Vector3(0,1.02f,.42f)+stack),facing*Quaternion.Euler(0,6*i,0));
                }
            }
            for(int i=usedMackerel;i<mackerel.Count;i++)mackerel[i].gameObject.SetActive(false);
            for(int i=usedHerring;i<herring.Count;i++)herring[i].gameObject.SetActive(false);
            for(int i=0;i<boxes.Length;i++)boxes[i].gameObject.SetActive(i<s.Boxes);
        }
    }
}
