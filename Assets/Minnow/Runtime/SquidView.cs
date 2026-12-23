using System.Collections.Generic;
using UnityEngine;
using Object=UnityEngine.Object;

namespace Minnow
{
    // Local presentation of the jigging gear: lamps over the cabin, lines, baskets, squid and closed boxes.
    // No colliders, like the rest of the presentation hull.
    sealed class SquidView
    {
        const float Glow=4000;              // Light of one lamp where it points, lux. The deck floods give 9,000. Trial.
        const float BoxLux=1500;            // Light on the lamp box, lux. Trial.
        const float LeanDegrees=15;         // How far the lamps swing at full lean.
        const float Hands=.42f;             // Where a held line starts, metres above the rod socket.
        const float Arm=.45f;               // It is drawn in to the holder when they stand farther from it than this, metres.
        const float JigGap=.2f;             // Between two jigs on a line, metres.
        const float TurnsPerMetre=1;        // How fast a reel turns with its line. A real one turns faster, which would only blur. Trial.
        static readonly int[] Order={1,2,0,3}; // Lamps in the order they are lit, from the middle out.
        static readonly Vector3 X=Vector3.right,Y=Vector3.up,Z=Vector3.forward;

        readonly ShipView view;             // Holds the fish box and the rods.
        readonly Transform hull,root;       // Drawn hull, and the parent of everything here.
        readonly Transform[] lamps=new Transform[SquidRig.Lamps]; // Swing with the lean.
        readonly GameObject[] beams=new GameObject[SquidRig.Lamps]; // Light and bright glass of each lamp. Off when it is out.
        readonly Transform[] lines=new Transform[6],baskets=new Transform[6],jigs=new Transform[6],drums=new Transform[6],leads=new Transform[6]; // One at each rod socket. leads: the line from the reel to the hands. jigs: the string on the line's end. drums: the turning part of the reels.
        readonly Quaternion[] rest=new Quaternion[6]; // How each drum stands in its reel before it turns.
        readonly float[] wound=new float[6]; // Turn of each drum on screen, degrees. Eased toward the length of its line.
        readonly Transform[] boxes=new Transform[SquidRig.MaxBoxes]; // Closed boxes on the deck pads.
        readonly List<Transform> near=new List<Transform>(),far=new List<Transform>(); // Reused squid models: detailed for this player's own, light for all others.
        readonly List<Material> paints=new List<Material>();  // Destroyed with the view.
        readonly Vector3[] grips=new Vector3[12]; // Where the left and the right hand hold each line, world metres.
        readonly bool[] held=new bool[6];   // Someone has the line in hand and it is out.
        bool started;                       // The drums have been set to their lines once.
        int usedNear,usedFar;               // Models of each list placed this frame.
        float lean;                         // Lean on screen, eased toward the real one. -1 left, 1 right.

        public SquidView(ShipView ship)
        {
            view=ship;hull=ship.hull;
            root=NetRigView.Group(hull,"Squid gear",Vector3.zero);
            Shader lit=Shader.Find("HDRP/Lit");
            if(!lit)lit=ship.panel.sharedMaterial.shader;
            Material Paint(string name,Color tint,float metal=.1f)=>NetRigView.Paint(paints,lit,name,tint,metal);
            var steel=Paint("Lamp steel",new Color(.42f,.46f,.48f),.7f);
            var orange=Paint("Lamp switch",new Color(.72f,.36f,.08f),0);
            var cord=Paint("Jig line",new Color(.75f,.8f,.78f),0);
            var glass=Paint("Lamp glass",Color.white,0);
            glass.SetColor("_EmissiveColor",new Color(1,.95f,.85f)*30000); // Nits.

            // A bar across the aft edge of the cabin roof, with two lamps toward each side.
            const float high=2.95f,back=.35f; // Height and place of the bar, deck metres.
            NetRigView.Pipe(root,steel,new Vector3(-1.35f,high,back),new Vector3(1.35f,high,back),.03f);
            foreach(int side in new[]{-1,1})NetRigView.Pipe(root,steel,new Vector3(1.2f*side,high-.55f,back),new Vector3(1.2f*side,high,back),.025f);
            for(int i=0;i<lamps.Length;i++)
            {
                int side=i<2?-1:1;
                lamps[i]=NetRigView.Group(root,"Squid lamp "+(i+1),new Vector3(-1.2f+.8f*i,high,back));
                view.AddGear("SquidLamp",lamps[i],Vector3.zero); // Its clamp holds the bar, and its bulb hangs .24 m below.
                beams[i]=NetRigView.Group(lamps[i],"Beam",Vector3.zero).gameObject;
                NetRigView.Part(beams[i].transform,PrimitiveType.Sphere,glass,Y*-.24f,new Vector3(.16f,.16f,.16f));
                // Down at the water beside the boat, one lamp forward and one aft on each side.
                Floodlight.Hang(beams[i].transform,Y*-.42f,new Vector3(4.4f*side,-high-.3f,i==0 || i==3?-1.2f:-4.6f),Glow);
            }
            // The box the lamp hand stands at.
            NetRigView.Part(root,PrimitiveType.Cube,steel,SquidRig.Box.U(),new Vector3(.34f,.42f,.14f));
            // A small lamp over it, always on, so it is found before any squid lamp is lit.
            var over=SquidRig.Box.U()+new Vector3(0,.5f,-.3f);  // Where that lamp hangs.
            NetRigView.Part(root,PrimitiveType.Sphere,glass,over,Vector3.one*.05f);
            Floodlight.Hang(root,over,SquidRig.Box.U(),BoxLux);
            for(int i=0;i<SquidRig.Lamps;i++)NetRigView.Part(root,PrimitiveType.Cube,orange,SquidRig.Box.U()+new Vector3(-.105f+.07f*i,.05f,-.08f),new Vector3(.03f,.08f,.03f));
            for(int n=0;n<6;n++)
            {
                var at=Deck.Socket(n).U();float side=Mathf.Sign(at.x);
                lines[n]=NetRigView.Part(root,PrimitiveType.Cylinder,cord,at,Vector3.one);
                baskets[n]=NetRigView.Group(root,"Squid basket "+(n+1),new Vector3(1.86f*side,0,at.z+.5f));
                view.AddGear("SquidBasket",baskets[n],Vector3.zero);
                leads[n]=NetRigView.Part(root,PrimitiveType.Cylinder,cord,at,Vector3.one);
                jigs[n]=NetRigView.Group(root,"Squid jigs "+(n+1),at);
                for(int i=0;i<SquidRig.MostOnLine;i++)view.AddGear("SquidJig",jigs[n],Y*(JigGap*i)); // The lowest is at the line's end.
                var reel=view.AddGear("JigReel",root,at,90*side); // Its guide wheel points outboard.
                drums[n]=System.Array.Find(reel.GetComponentsInChildren<Transform>(),t=>t.name=="Drum");
                rest[n]=drums[n].localRotation;
            }
            for(int i=0;i<boxes.Length;i++)
            {
                boxes[i]=NetRigView.Group(root,"Squid box "+(i+1),Deck.Pad(5-i).U());
                view.AddGear("FishBox",boxes[i],Vector3.zero);
            }
        }
        // The next free squid. The point of its body faces +Z and its arms trail behind. close: the detailed model.
        Transform Next(bool close)
        {
            var pool=close?near:far;int n=close?usedNear++:usedFar++; // Where to take it from, and its place there.
            if(n==pool.Count)
            {
                var t=NetRigView.Group(root,"Squid",Vector3.zero);
                view.AddGear(close?"Squid":"SquidFar",t,Vector3.zero);
                pool.Add(t);
            }
            pool[n].gameObject.SetActive(true);pool[n].localScale=Vector3.one; // It may have lain smaller in a basket.
            return pool[n];
        }
        // Hides the models of a list that this frame did not use.
        static void Rest(List<Transform> pool,int used){for(int i=used;i<pool.Count;i++)pool[i].gameObject.SetActive(false);}
        // Lays a piece of line between two points of the hull.
        static void Stretch(Transform cord,Vector3 a,Vector3 b)
        {
            cord.localPosition=(a+b)*.5f;cord.localRotation=Quaternion.FromToRotation(Y,b-a);
            cord.localScale=new Vector3(.008f,(b-a).magnitude*.5f,.008f);
        }
        /// <summary>Whether somebody holds the line at socket n while it is out.</summary>
        public bool Held(int n)=>held[n];
        /// <summary>Where a hand holds the line at socket n, world metres. side: 0 left, 1 right.</summary>
        public Vector3 Grip(int n,int side)=>grips[2*n+side];
        void Rods(bool visible)
        {
            if(!view || !view.fish)return;
            foreach(var rod in view.fish.rods)if(rod!=null && rod.grip)rod.grip.gameObject.SetActive(visible);
        }
        public void Dispose()
        {
            Rods(true);
            if(root)Object.Destroy(root.gameObject);
            foreach(var m in paints)Object.Destroy(m);
        }

        // s: gear state. world: blended crew. me: this player's id. eye: their camera. ocean: the drawn sea.
        public void Show(SquidState s,in Snapshot world,ulong me,Transform eye,Ocean ocean)
        {
            Rods(false);usedNear=usedFar=0;
            lean=Mathf.MoveTowards(lean,s.Tilt,Time.deltaTime);
            for(int i=0;i<lamps.Length;i++)
            {
                lamps[i].localRotation=Quaternion.Euler(0,0,-lean*LeanDegrees); // Lamps that lean right light the left, so the shadow falls right.
                bool lit=System.Array.IndexOf(Order,i)<s.Shining;
                if(beams[i].activeSelf!=lit)beams[i].SetActive(lit);
            }
            // The school shows under the surface once it is close.
            if(s.Near && s.Shining>0 && s.Deep<=7)
                for(int i=0;i<Mathf.RoundToInt(s.Gather*9);i++)
                {
                    float t=Time.time*.35f+i*1.7f;        // Phase of its slow wander.
                    var at=hull.TransformPoint(new Vector3(s.Side*3.4f+1.1f*Mathf.Sin(t+i),0,-2.6f+2.6f*Mathf.Cos(t*.8f+i*2.1f)));
                    at.y=ocean.DisplayHeight(at.N())-.25f-.05f*s.Deep-.06f*(i%3);
                    Next(false).SetPositionAndRotation(at,Quaternion.Euler(0,40*i+30*Mathf.Sin(t*1.3f),0));
                }
            for(int n=0;n<6;n++)
            {
                var l=s.Lines[n];var socket=Deck.Socket(n).U();float side=Mathf.Sign(socket.x);
                // The line runs off the bottom of the drum, so hauling in turns it forward about its own X.
                float turn=-360*TurnsPerMetre*l.Depth; // Where the drum belongs. A line that was cut or let go puts it there at once.
                wound[n]=!started || l.Phase is JigPhase.Free or JigPhase.Rerig?turn:Mathf.MoveTowards(wound[n],turn,3240*Time.deltaTime);
                drums[n].localRotation=Quaternion.Euler(wound[n],0,0)*rest[n];
                bool wet=l.Depth>.05f || l.Phase==JigPhase.Tangle || l.Phase==JigPhase.Rail; // The line hangs over the side.
                if(lines[n].gameObject.activeSelf!=wet){lines[n].gameObject.SetActive(wet);jigs[n].gameObject.SetActive(wet);}
                held[n]=wet && l.Owner!=0;
                if(leads[n].gameObject.activeSelf!=held[n])leads[n].gameObject.SetActive(held[n]);
                if(wet)
                {
                    bool mine=l.Owner!=0 && world.At(l.Owner-1).Id==me; // This player holds the line.
                    Vector3 top=socket+new Vector3(.12f*side,.1f,0),foot=hull.TransformPoint(socket+X*(.75f*side)); // Its two ends. The lower one is in world metres.
                    if(l.Phase==JigPhase.Tangle)foot+=hull.forward*(1.2f*Mathf.Sin(Time.time*3+n)); // The shark drags it about.
                    foot.y=ocean.DisplayHeight(foot.N())-(l.Phase==JigPhase.Rail?-.1f:.5f);
                    Vector3 end=hull.InverseTransformPoint(foot),way=end-top;
                    Stretch(lines[n],top,end);
                    if(held[n])
                    {
                        float stroke=.075f+.03f*Mathf.Cos(wound[n]/(360*TurnsPerMetre*SquidRig.Pull)*Mathf.PI); // Half the space between the fists. They move apart and together once a pull, and never meet.
                        // The line runs from the guide wheel to the hands, wherever they can hold it from where they stand.
                        Vector3 from=mine?hull.InverseTransformPoint(eye.position):world.At(l.Owner-1).Pos.U(),start=socket+new Vector3(.12f*side,Hands,0);
                        var reach=Vector3.ClampMagnitude(new Vector3(start.x-from.x,0,start.z-from.z),Arm); // Level, from the holder to the hands.
                        start=new Vector3(from.x+reach.x,start.y,from.z+reach.z);
                        Stretch(leads[n],start,top);
                        for(int hand=0;hand<2;hand++)grips[2*n+hand]=hull.TransformPoint(start+(top-start).normalized*(.13f+(hand==0?stroke:-stroke)));
                        if(!mine)view.ReachRod(l.Owner-1,grips[2*n],grips[2*n+1]);
                    }
                    jigs[n].localPosition=end;jigs[n].localRotation=Quaternion.FromToRotation(Y,-way);
                    if(l.Phase==JigPhase.Rail) // Squid at the surface, one on each jig, pointing down the line.
                        for(int i=0;i<l.Squid;i++)
                            Next(mine).SetPositionAndRotation(hull.TransformPoint(end-way.normalized*(JigGap*i)),hull.rotation*Quaternion.LookRotation(way,Z)*Quaternion.Euler(0,0,60*i));
                }
                // Every squid in it, three to a layer, so the basket fills to the brim.
                for(int i=0;i<l.Basket;i++)
                {
                    var t=Next(false);
                    t.SetPositionAndRotation(baskets[n].TransformPoint(new Vector3(.025f*(i%3)-.025f,.04f+.028f*(i/3),.015f*(i%2)-.0075f)),hull.rotation*Quaternion.Euler(0,67*i,0));
                    t.localScale=Vector3.one*.6f; // Stiff 36 cm squid would stick out through the sides.
                }
            }
            started=true;
            for(int seat=0;seat<6;seat++)
            {
                var who=world.At(seat);                   // Crew member who may be carrying squid.
                if(who.Id==0)continue;
                var facing=hull.rotation*Quaternion.Euler(0,who.Yaw,0);
                for(int i=0;i<s.Held[seat]*4;i++)
                {
                    var stack=new Vector3(.07f*(i%4)-.1f,.03f*(i/2),.03f*(i%2)); // Squid piled across the arms.
                    if(who.Id==me)Next(true).SetPositionAndRotation(eye.TransformPoint(new Vector3(0,-.42f,.72f)+stack),eye.rotation*Quaternion.Euler(-18,80+9*i,0));
                    else Next(false).SetPositionAndRotation(hull.TransformPoint(who.Pos.U())+facing*(new Vector3(0,1.02f,.42f)+stack),facing*Quaternion.Euler(0,80+9*i,0));
                }
            }
            Rest(near,usedNear);Rest(far,usedFar);
            for(int i=0;i<boxes.Length;i++)boxes[i].gameObject.SetActive(i<s.Boxes);
        }
    }
}
