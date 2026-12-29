using System.Collections.Generic;
using UnityEngine;
using Object=UnityEngine.Object;

namespace Minnow
{
    // The kraken's one huge arm on the Blue Heron and the gaffs that pry at it. Presentation only: Core/Kraken.cs counts the suckers.
    // It comes out of the sea to starboard, arches over the deck, goes down the port side and under the keel, and comes up to starboard
    // again further forward, where its end lies along the rail. The suckers are on the underside of the arch.
    // Where a rail's patch has none left, the arch rises off that rail.
    // shortcut: a plain grey tube with discs, put a real model here once the fight has proved fun
    sealed class KrakenView
    {
        const int Rings=120,Sides=28;   // Points along the drawn arm, and flat faces round it.
        const int Fine=260;             // Points in which the whole curve is measured.
        const float Inside=3.1f;        // The suckers lie between this far to starboard and to port, metres. A third of the way for each patch.
        const float Thin=.1f,Thick=.95f,Taper=.07f; // Half its thickness at the tip and at most, metres, and how much it gains per metre.
        const float Reach=3;            // Seconds in which it comes round the boat, or slides back. It is there when the warning ends.
        const float Give=.4f;           // How far it follows the side that it presses in, metres.
        const float Free=.8f;           // How far it rises off a rail without suckers, metres.
        const float Low=5,High=60;      // Its two rows of suckers: turned this far from straight inward toward the bow, degrees.
        const float Hook=2.15f;         // From the gaff's after grip to the bend of its hook, metres.
        const float Steep=30;          // The right hand is held out no higher or lower than this from level, degrees, however steep the pole is. Otherwise your own sleeve fills a third of the screen under a sucker overhead.
        const int Rail=3,Port=9;        // The points of Way beside the starboard and the port rail. The arch is between them.
        // Its way, deck metres: x to starboard, y up, z ahead of where it crosses the deck. The first point hangs in the sea.
        // The hull's side is at x 3.45, the rail's top at y .94 and her bottom at y -2.69.
        // Over the deck its underside is 2.2 m up, so that people can walk below.
        static readonly Vector3[] Way={
            new Vector3(8,-5,0),new Vector3(6.1f,-2.7f,.05f),new Vector3(4.85f,-1.1f,.03f),new Vector3(4.4f,.35f,0),new Vector3(3.5f,1.85f,0),new Vector3(1.75f,2.95f,0),
            new Vector3(0,3.2f,0),new Vector3(-1.75f,2.95f,0),new Vector3(-3.5f,1.85f,0),new Vector3(-4.4f,.35f,.05f),new Vector3(-4.3f,-1.3f,.25f),
            new Vector3(-3.5f,-2.85f,.6f),new Vector3(-1.6f,-3.45f,1.05f),new Vector3(.6f,-3.42f,1.55f),new Vector3(2.7f,-3.02f,2.1f),new Vector3(3.9f,-1.8f,2.45f),
            new Vector3(4.02f,-.3f,2.65f),new Vector3(3.8f,.9f,2.9f),new Vector3(3.45f,1.45f,3.55f),new Vector3(3.38f,1.3f,4.85f),new Vector3(3.32f,1.2f,6.25f),new Vector3(3.05f,1.3f,7.45f)};

        readonly ShipView view;
        readonly Transform root;        // Parent of everything. Stays at the world's origin.
        readonly List<Material> paints=new List<Material>(); // Destroyed with the view.
        readonly RopeTube tube;         // The arm.
        readonly Transform[,] suckers=new Transform[Kraken.Most,12];  // Discs, in the order in which they come off. 12 is the most on one patch.
        readonly Renderer[,] discs=new Renderer[Kraken.Most,12];      // Their pale rims, which change paint.
        readonly Material pale,bright;  // A sucker, and the one to pry next.
        readonly Transform[] gaffs=new Transform[6]; // One for each crew slot, made when they first pry.
        float grown;                    // How much of the arm is out, 0 to 1.
        readonly float[] loose=new float[2];            // How far it has risen off the starboard and the port rail, 0 to 1.
        readonly float[] ends=new float[2];             // Where on the arm the suckers begin and end, metres from its foot.
        readonly Vector3[] next=new Vector3[Kraken.Most]; // The sucker to pry next on each patch, world metres.
        readonly bool[] ready=new bool[Kraken.Most];    // Whether that place is known: the patch holds and the arm is all the way out.
        readonly Vector3[] ways=new Vector3[Way.Length],fine=new Vector3[Fine],points=new Vector3[Rings]; // Its corners, its measured curve and what is drawn, world metres.
        readonly float[] along=new float[Fine],thick=new float[Rings]; // Length of the curve up to each fine point, and half the thickness at each ring, metres.
        readonly Vector3[] grips=new Vector3[2]; // This player's left and right hand on the gaff, world metres.
        Vector3 place;                  // The deck's middle that the arm holds, world metres. Stays behind when she is thrown.
        Quaternion turn=Quaternion.identity; // How she lay then.

        /// <summary>This player's hands are round a gaff.</summary>
        public bool Bar {get;private set;}
        /// <summary>Way the gaff points from their hands, in the world.</summary>
        public Vector3 BarWay {get;private set;}
        /// <summary>Where a hand of this player is, world metres. side: 0 left, 1 right.</summary>
        public Vector3 Grip(int side)=>grips[side];
        /// <summary>The arm is all the way out and this patch holds, so Next is known.</summary>
        public bool Ready(int patch)=>ready[patch];
        /// <summary>Where the next sucker of a patch is, world metres.</summary>
        public Vector3 Next(int patch)=>next[patch];

        /// <summary>there: it already holds her, as for somebody who joins late, so the arm is there at once.</summary>
        public KrakenView(ShipView ship,bool there)
        {
            view=ship;
            root=NetRigView.Group(null,"Kraken",Vector3.zero);
            Shader lit=Shader.Find("HDRP/Lit");
            if(!lit)lit=ship.panel.sharedMaterial.shader;
            Material Paint(string name,Color tint)=>NetRigView.Paint(paints,lit,name,tint,0);
            Material skin=Paint("Kraken arm",new Color(.33f,.35f,.37f)),dark=Paint("Sucker middle",new Color(.5f,.4f,.4f));
            pale=Paint("Sucker",new Color(.72f,.62f,.6f));bright=Paint("Next sucker",new Color(1,.72f,.2f));
            tube=new RopeTube(root,skin,Rings,sides:Sides);
            for(int i=0;i<Kraken.Most;i++)
                for(int n=0;n<12;n++)
                {
                    var disc=suckers[i,n]=NetRigView.Group(root,"Sucker",Vector3.zero); // Its flat face points along +Y.
                    discs[i,n]=NetRigView.Part(disc,PrimitiveType.Sphere,pale,Vector3.zero,new Vector3(1,.3f,1)).GetComponent<Renderer>();
                    NetRigView.Part(disc,PrimitiveType.Sphere,dark,Vector3.up*.07f,new Vector3(.68f,.2f,.68f));
                }
            Hide();
            if(there)grown=1;
        }
        public void Hide()
        {
            root.gameObject.SetActive(false);Bar=false;
            grown=0;System.Array.Clear(loose,0,loose.Length);System.Array.Clear(ready,0,ready.Length);
        }
        public void Dispose()
        {
            tube.Dispose();
            foreach(var paint in paints)Object.Destroy(paint);
            if(root)Object.Destroy(root.gameObject);
        }
        // k: the kraken now. left: ticks left of its stage. world: the crew and the hull as drawn. eye: this player's camera, or null when it is outside.
        public void Show(in Kraken k,float left,in Snapshot world,ulong me,Transform eye,Ocean ocean)
        {
            Bar=false;
            bool holding=k.Stage==KrakenStage.Grip || k.Stage==KrakenStage.Lift; // The arm is on her.
            if(k.Stage!=KrakenStage.Flight && k.Stage!=KrakenStage.Over){place=view.hull.position;turn=view.hull.rotation;}
            float squeeze=k.Stage==KrakenStage.Grip?1-left/Kraken.Hold:holding?1:0; // How far it has pressed the sides in, 0 to 1.
            bool on=holding || k.Stage==KrakenStage.Warning && left*Motor.Dt<Reach; // It is over her or coming.
            grown=Mathf.MoveTowards(grown,on?1:0,Time.deltaTime/Reach);
            bool any=grown>0;                                         // Something is to be seen.
            if(root.gameObject.activeSelf!=any)root.gameObject.SetActive(any);
            for(int i=0;i<2;i++) // A freed rail stays free while the arm leaves.
                if(!any)loose[i]=0;
                else if(k.Stage!=KrakenStage.Warning && k[i].Left==0)loose[i]=Mathf.MoveTowards(loose[i],1,Time.deltaTime);
            if(any)Arm(squeeze,ocean);
            for(int i=0;i<Kraken.Most;i++)
            {
                ready[i]=holding && grown==1 && k[i].Left>0;
                for(int n=0;n<12;n++)
                {
                    int gone=k.Each-k[i].Left;                        // Suckers off this patch.
                    bool seen=ready[i] && n>=gone && n<k.Each;
                    if(suckers[i,n].gameObject.activeSelf!=seen)suckers[i,n].gameObject.SetActive(seen);
                    if(seen)Sucker(i,n,k.Each,n==gone,k[i].Pried/(float)Kraken.Pop);
                }
            }
            if(any)for(int slot=0;slot<6;slot++)Gaff(slot,k,world,me,eye);
        }
        // Lays the arm. Its points, thickness, the length of its curve and where its suckers lie stay in points, thick, along and ends.
        void Arm(float squeeze,Ocean ocean)
        {
            for(int n=0;n<Way.Length;n++)
            {
                var p=Way[n];
                float side=n<=6?1:-1;                                 // The half of the arch it belongs to: 1 starboard, -1 port.
                float off=Mathf.SmoothStep(0,1,loose[n<=6?0:1]);      // How far that half is off its rail.
                float press=n==Rail || n==Port?1:n==Rail-1 || n==Port+1?.6f:0; // How much it follows the side there.
                p.x-=side*press*Give*squeeze*(1-off);                 // Into the groove it presses.
                if(n>=Rail && n<=Port && n!=6)p+=new Vector3(side*.5f,1)*(Free*off);
                float sway=(n<Rail-1?.15f:n>19?.12f:0)*Mathf.Sin(Time.time*1.3f+n*.9f); // The foot and the tip move. What holds the boat doesn't.
                ways[n]=place+turn*new Vector3(p.x,p.y,Kraken.Along+p.z+sway);
            }
            ways[0].y=ocean.DisplayHeight(ways[0].N())-3;             // It always comes out of the sea, also while it lifts her.
            ends[0]=ends[1]=0;
            for(int n=0;n<Fine;n++)
            {
                float at=n*(Way.Length-1f)/(Fine-1);int a=Mathf.Min((int)at,Way.Length-2); // Place on the curve, and the corner before it.
                fine[n]=Curve(ways[Mathf.Max(a-1,0)],ways[a],ways[a+1],ways[Mathf.Min(a+2,Way.Length-1)],at-a);
                along[n]=n==0?0:along[n-1]+Vector3.Distance(fine[n],fine[n-1]);
                float x=Vector3.Dot(fine[n]-place,turn*Vector3.right); // To starboard of the middle, metres.
                if(at<Rail || at<6 && x>Inside)ends[0]=along[n];
                if(at<Port && x>-Inside)ends[1]=along[n];
            }
            float end=Mathf.Max(.1f,along[Fine-1]*Mathf.SmoothStep(0,1,grown)); // Metres of it that are drawn.
            for(int n=0;n<Rings;n++)
            {
                float at=end*n/(Rings-1);
                points[n]=On(at);thick[n]=n==Rings-1?0:Half(end-at);  // Closed at the tip.
            }
            tube.Draw(points,0,null,thick);
        }
        // Half the thickness this far from the tip, metres.
        static float Half(float back)=>Mathf.Min(Thick,Thin+Taper*back);
        // Smooth curve from b to c, at t from 0 to 1. a and d: the corners before and after.
        static Vector3 Curve(Vector3 a,Vector3 b,Vector3 c,Vector3 d,float t)=>
            .5f*(2*b+(c-a)*t+(2*a-5*b+4*c-d)*(t*t)+(3*b-a-3*c+d)*(t*t*t));
        // Point of the arm, this many metres from its foot.
        Vector3 On(float metres)
        {
            int n=1;
            while(n<Fine-1 && along[n]<metres)n++;
            return Vector3.LerpUnclamped(fine[n-1],fine[n],Mathf.Clamp01(Mathf.InverseLerp(along[n-1],along[n],metres)));
        }
        // Places sucker n of patch i, which began with each of them. ready: it is the one to pry. work: how far that is, 0 to 1.
        void Sucker(int i,int n,int each,bool ready,float work)
        {
            int third=i==0?0:i==1?2:1;                                // Its patch, counted from starboard to port.
            float step=(ends[1]-ends[0])/Kraken.Most/each;            // From one sucker to the next, metres.
            float at=ends[0]+step*(third*each+(i==1?each-1-n:n)+.5f); // Its place along the arm. Those at the rails come off first.
            float half=Half(along[Fine-1]-at);                        // Half the thickness there.
            Vector3 p=On(at),way=(On(at+.05f)-On(at-.05f)).normalized,ahead=turn*Vector3.forward;
            float row=(n%2==0?High:Low)*Mathf.Deg2Rad;
            Vector3 inward=Vector3.Cross(ahead,way).normalized,fore=Vector3.Cross(way,inward); // Both straight out of the arm: toward the boat's middle, and toward the bow.
            var face=inward*Mathf.Cos(row)+fore*Mathf.Sin(row);        // In two rows, both to be seen from the working deck.
            var disc=suckers[i,n];
            float size=Mathf.Min(.52f,step*1.75f)*(ready?1.15f+.08f*Mathf.Sin(Time.time*7):1);
            p+=face*(half-.02f+(ready?.15f*work:0));                  // The one that is pried stretches off the arm.
            disc.SetPositionAndRotation(p,Quaternion.FromToRotation(Vector3.up,face));
            disc.localScale=new Vector3(size,size*(ready?1+1.5f*work:1),size);
            discs[i,n].sharedMaterial=ready?bright:pale;
            if(ready)next[i]=p;
        }
        // The gaff in the hands of whoever pries, with its hook at the sucker.
        void Gaff(int slot,in Kraken k,in Snapshot world,ulong me,Transform eye)
        {
            var who=world.At(slot);
            int patch=(k.Prying&1<<slot)!=0 && who.Id!=0?k.At(who.Pos):-1;
            bool mine=who.Id==me;
            bool seen=patch>=0 && ready[patch] && !(mine && !eye);        // From outside, your own hands are not drawn.
            if(!seen){if(gaffs[slot])gaffs[slot].gameObject.SetActive(false);return;}
            if(!gaffs[slot])
            {
                gaffs[slot]=NetRigView.Group(root,"Gaff",Vector3.zero);
                view.AddGear("Gaff",gaffs[slot],Vector3.zero);
            }
            gaffs[slot].gameObject.SetActive(true);
            var from=mine?eye.position:view.hull.TransformPoint(who.Pos.U()+Vector3.up*1.3f); // Their eyes, or a crewmate's chest.
            Vector3 up=view.hull.up,toward=(next[patch]-from).normalized; // Up from the deck, and the way to the sucker.
            var level=(Vector3.ProjectOnPlane(toward,up)+view.hull.forward*.001f).normalized; // The same without its height. The last bit counts only for a sucker straight above.
            var facing=Quaternion.LookRotation(Vector3.RotateTowards(level,toward,Steep*Mathf.Deg2Rad,0),up); // The way the hands are held out.
            var hand=from+facing*(mine?new Vector3(.27f,-.2f,.3f):new Vector3(.36f,.05f,.3f)); // The right hand. A crewmate's is out past the shoulder, so that their body doesn't hide the pole.
            hand+=facing*Vector3.forward*(.05f*Mathf.Sin(Time.time*9)); // They work it back and forth.
            Vector3 look=(next[patch]-hand).normalized,front=hand+look*.25f; // The way it points, and the left hand. Further up a steep pole its sleeve would come across your eyes.
            float far=Vector3.Distance(hand,next[patch]);                 // From the right hand to the sucker, metres.
            // A crewmate's pole keeps its length and sticks out behind their hand, where people behind them see it.
            // shortcut: your own is squeezed to reach, because its end would go through your face. Draw one that slides if it looks wrong
            float reach=Mathf.Clamp(far/Hook,mine?.45f:1,1.5f);           // Its length, as a share of the model's.
            float behind=mine?0:Mathf.Max(0,Hook*reach-far);              // How far its after grip is behind the right hand, metres.
            gaffs[slot].SetPositionAndRotation(hand-look*behind,Quaternion.LookRotation(look,up));
            gaffs[slot].localScale=new Vector3(1,1,reach);
            if(mine){Bar=true;BarWay=look;grips[0]=front;grips[1]=hand;}
            else view.HoldRope(slot,front,hand,look);
        }
    }
}
