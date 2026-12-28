using System.Collections.Generic;
using UnityEngine;
using Object=UnityEngine.Object;

namespace Minnow
{
    // The kraken's arms on the Blue Heron and the gaffs that pry at them. Presentation only: Core/Kraken.cs counts the suckers.
    // Every arm comes out of the sea, up the side, over the rail and along the deck. Popping a sucker draws its tip back to the next one.
    // shortcut: plain grey tubes and discs, put a real model here once the fight has proved fun
    sealed class KrakenView
    {
        const int Rings=44;             // Points along a drawn arm.
        const int Fine=96;              // Points in which the whole curve is measured.
        const float Stuck=2.9f;         // Metres of arm that carry suckers, from its tip back over the rail.
        const float Tip=.22f;           // From the tip to the first sucker, metres.
        const float Thin=.06f,Thick=.3f,Taper=.075f; // Half its thickness at the tip and at most, and how much it gains per metre.
        const float Reach=1.2f;         // Seconds in which an arm comes up, or slides back.
        const float Pull=6;             // How fast a tip draws back to the next sucker, metres a second.
        const float Hook=2.15f;         // From the gaff's after grip to the bend of its hook, metres.
        // The way of an arm on the starboard side, deck metres: x out from the middle, y up, z along the boat from its place at the rail.
        // The first point hangs in the sea. The hull's side is at x 3.45, and the rail's top at y .94.
        static readonly Vector3[] Way={new Vector3(5.6f,0,0),new Vector3(4.7f,-2.6f,.1f),new Vector3(4,-1.2f,0),new Vector3(3.72f,-.3f,0),new Vector3(3.7f,.55f,0),
            new Vector3(3.4f,1.16f,0),new Vector3(2.98f,.8f,-.04f),new Vector3(2.7f,.32f,-.16f),new Vector3(2.35f,.16f,-.5f),new Vector3(2.15f,.13f,-1),new Vector3(2.2f,.2f,-1.45f)};

        readonly ShipView view;
        readonly Transform root;        // Parent of everything. Stays at the world's origin.
        readonly List<Material> paints=new List<Material>(); // Destroyed with the view.
        readonly RopeTube[] tubes=new RopeTube[Kraken.Most];
        readonly Transform[,] suckers=new Transform[Kraken.Most,12];  // Discs, counted from the tip an arm had at first. 12 is the most on one arm.
        readonly Renderer[,] discs=new Renderer[Kraken.Most,12];      // Their pale rims, which change paint.
        readonly Material pale,bright;  // A sucker, and the one to pry next.
        readonly Transform[] gaffs=new Transform[6]; // One for each crew slot, made when they first pry.
        readonly float[] grown=new float[Kraken.Most];  // How much of each arm is out, 0 to 1.
        readonly float[] drawn=new float[Kraken.Most];  // How far each tip has drawn back, metres.
        readonly Vector3[] next=new Vector3[Kraken.Most];             // The sucker to pry next on each arm, world metres.
        readonly bool[] ready=new bool[Kraken.Most];                  // Whether that place is known: the arm holds and is all the way out.
        readonly Vector3[] ways=new Vector3[Way.Length],fine=new Vector3[Fine],points=new Vector3[Rings]; // One arm: its corners, its measured curve and what is drawn, world metres.
        readonly float[] along=new float[Fine],thick=new float[Rings];                                    // Length of the curve up to each fine point, and half the thickness at each ring, metres.
        readonly Vector3[] grips=new Vector3[2]; // This player's left and right hand on the gaff, world metres.
        Vector3 place;                  // The deck's middle that the arms hold, world metres. Stays behind when she is thrown.
        Quaternion turn=Quaternion.identity; // How she lay then.

        /// <summary>This player's hands are round a gaff.</summary>
        public bool Bar {get;private set;}
        /// <summary>Way the gaff points from their hands, in the world.</summary>
        public Vector3 BarWay {get;private set;}
        /// <summary>Where a hand of this player is, world metres. side: 0 left, 1 right.</summary>
        public Vector3 Grip(int side)=>grips[side];
        /// <summary>An arm is all the way out, so Next is known.</summary>
        public bool Ready(int arm)=>ready[arm];
        /// <summary>Where the next sucker of an arm is, world metres.</summary>
        public Vector3 Next(int arm)=>next[arm];

        public KrakenView(ShipView ship)
        {
            view=ship;
            root=NetRigView.Group(null,"Kraken",Vector3.zero);
            Shader lit=Shader.Find("HDRP/Lit");
            if(!lit)lit=ship.panel.sharedMaterial.shader;
            Material Paint(string name,Color tint)=>NetRigView.Paint(paints,lit,name,tint,0);
            Material skin=Paint("Kraken arm",new Color(.33f,.35f,.37f)),dark=Paint("Sucker middle",new Color(.5f,.4f,.4f));
            pale=Paint("Sucker",new Color(.72f,.62f,.6f));bright=Paint("Next sucker",new Color(1,.72f,.2f));
            for(int i=0;i<Kraken.Most;i++)
            {
                tubes[i]=new RopeTube(root,skin,Rings);
                for(int n=0;n<12;n++)
                {
                    var disc=suckers[i,n]=NetRigView.Group(root,"Sucker",Vector3.zero); // Its flat face points along +Y.
                    discs[i,n]=NetRigView.Part(disc,PrimitiveType.Sphere,pale,Vector3.zero,new Vector3(1,.3f,1)).GetComponent<Renderer>();
                    NetRigView.Part(disc,PrimitiveType.Sphere,dark,Vector3.up*.07f,new Vector3(.68f,.2f,.68f));
                }
            }
            Hide();
        }
        public void Hide()
        {
            root.gameObject.SetActive(false);Bar=false;
            System.Array.Clear(grown,0,grown.Length);System.Array.Clear(drawn,0,drawn.Length);System.Array.Clear(ready,0,ready.Length);
        }
        public void Dispose()
        {
            foreach(var tube in tubes)tube.Dispose();
            foreach(var paint in paints)Object.Destroy(paint);
            if(root)Object.Destroy(root.gameObject);
        }
        // k: the kraken now. left: ticks left of its stage. world: the crew and the hull as drawn. eye: this player's camera, or null when it is outside.
        public void Show(in Kraken k,float left,in Snapshot world,ulong me,Transform eye,Ocean ocean)
        {
            Bar=false;
            bool holding=k.Stage==KrakenStage.Grip || k.Stage==KrakenStage.Lift; // The arms are on her.
            if(k.Stage!=KrakenStage.Flight && k.Stage!=KrakenStage.Over){place=view.hull.position;turn=view.hull.rotation;}
            float squeeze=k.Stage==KrakenStage.Grip?1-left/Kraken.Hold:holding?1:0; // How far it has pressed the side in, 0 to 1.
            bool any=false;                                           // Something is still to be seen.
            for(int i=0;i<Kraken.Most;i++)
            {
                bool on=holding && k[i].Left>0;                       // This arm still holds.
                grown[i]=Mathf.MoveTowards(grown[i],on?1:0,Time.deltaTime/Reach);
                bool shown=grown[i]>0;
                tubes[i].Show(shown);any|=shown;
                float step=Stuck/Mathf.Max(1,(int)k.Each);            // From one sucker to the next, metres.
                int gone=on?k.Each-k[i].Left:0;                       // Suckers off this arm.
                if(on)drawn[i]=Mathf.MoveTowards(drawn[i],gone*step,Pull*Time.deltaTime);
                else if(!shown)drawn[i]=0;
                ready[i]=on && grown[i]==1;
                if(shown)Arm(i,squeeze,ocean);
                for(int n=0;n<12;n++)
                {
                    bool seen=ready[i] && n>=gone && n<k.Each;
                    if(suckers[i,n].gameObject.activeSelf!=seen)suckers[i,n].gameObject.SetActive(seen);
                    if(seen)Sucker(i,n,n==gone,k[i].Pried/(float)Kraken.Pop,Tip+n*step-drawn[i]);
                }
            }
            if(root.gameObject.activeSelf!=any)root.gameObject.SetActive(any);
            if(any)for(int slot=0;slot<6;slot++)Gaff(slot,k,world,me,eye);
        }
        // Lays one arm. Its points, thickness and the length of its curve stay in points, thick and along.
        void Arm(int i,float squeeze,Ocean ocean)
        {
            int side=Kraken.Side(i);
            for(int n=0;n<Way.Length;n++)
            {
                var p=Way[n];
                if(n==3 || n==4)p.x-=Mathf.Lerp(.02f,.2f,squeeze);    // Into the groove it presses.
                float sway=.05f*Mathf.Sin(Time.time*1.7f+n*.9f+i*2)*(n<3?3:n>8?1:0); // The loose ends move. What holds the rail doesn't.
                ways[n]=place+turn*new Vector3(side*p.x,p.y,Kraken.Along(i)+p.z+sway);
            }
            ways[0].y=ocean.DisplayHeight(ways[0].N())-3;             // It always comes out of the sea, also while it lifts her.
            for(int n=0;n<Fine;n++)
            {
                float at=n*(Way.Length-1f)/(Fine-1);int a=Mathf.Min((int)at,Way.Length-2); // Place on the curve, and the corner before it.
                fine[n]=Curve(ways[Mathf.Max(a-1,0)],ways[a],ways[a+1],ways[Mathf.Min(a+2,Way.Length-1)],at-a);
                along[n]=n==0?0:along[n-1]+Vector3.Distance(fine[n],fine[n-1]);
            }
            float end=Mathf.Max(.1f,along[Fine-1]*Mathf.SmoothStep(0,1,grown[i])-drawn[i]); // Metres of it that are drawn.
            for(int n=0;n<Rings;n++)
            {
                float at=end*n/(Rings-1);
                points[n]=On(at);thick[n]=n==Rings-1?0:Half(end-at);  // Closed at the tip.
            }
            tubes[i].Draw(points,0,null,thick);
        }
        // Half the thickness this far from the tip, metres.
        static float Half(float back)=>Mathf.Min(Thick,Thin+Taper*back);
        // Smooth curve from b to c, at t from 0 to 1. a and d: the corners before and after.
        static Vector3 Curve(Vector3 a,Vector3 b,Vector3 c,Vector3 d,float t)=>
            .5f*(2*b+(c-a)*t+(2*a-5*b+4*c-d)*(t*t)+(3*b-a-3*c+d)*(t*t*t));
        // Point of the arm laid last, this many metres from its foot.
        Vector3 On(float metres)
        {
            int n=1;
            while(n<Fine-1 && along[n]<metres)n++;
            return Vector3.LerpUnclamped(fine[n-1],fine[n],Mathf.Clamp01(Mathf.InverseLerp(along[n-1],along[n],metres)));
        }
        // Places sucker n of arm i. ready: it is the one to pry. work: how far that is, 0 to 1. back: metres from the tip.
        void Sucker(int i,int n,bool ready,float work,float back)
        {
            float at=along[Fine-1]-drawn[i]-back,half=Half(back);     // Its place along the arm, and half the thickness there.
            Vector3 p=On(at),way=(On(at+.05f)-On(at-.05f)).normalized;
            Vector3 open=Vector3.Cross(way,turn*Vector3.forward)*Kraken.Side(i)+turn*Vector3.up*.6f; // Away from the hull and the deck.
            open=Vector3.ProjectOnPlane(open,way).normalized;
            var face=Quaternion.AngleAxis(n%2==0?42:-42,way)*open;    // In two rows, turned up so that they can be seen.
            var disc=suckers[i,n];
            float size=Mathf.Clamp(half*1.3f,.13f,.25f)*(ready?1.35f+.08f*Mathf.Sin(Time.time*7):1);
            p+=face*(half+(ready?.1f*work:0));                        // The one that is pried stretches off the arm.
            disc.SetPositionAndRotation(p,Quaternion.FromToRotation(Vector3.up,face));
            disc.localScale=new Vector3(size,size*(ready?1+2*work:1),size);
            discs[i,n].sharedMaterial=ready?bright:pale;
            if(ready)next[i]=p;
        }
        // The gaff in the hands of whoever pries, with its hook at the sucker.
        void Gaff(int slot,in Kraken k,in Snapshot world,ulong me,Transform eye)
        {
            var who=world.At(slot);
            int arm=(k.Prying&1<<slot)!=0 && who.Id!=0?k.At(who.Pos):-1;
            bool mine=who.Id==me;
            bool seen=arm>=0 && ready[arm] && !(mine && !eye);        // From outside, your own hands are not drawn.
            if(!seen){if(gaffs[slot])gaffs[slot].gameObject.SetActive(false);return;}
            if(!gaffs[slot])
            {
                gaffs[slot]=NetRigView.Group(root,"Gaff",Vector3.zero);
                view.AddGear("Gaff",gaffs[slot],Vector3.zero);
            }
            gaffs[slot].gameObject.SetActive(true);
            var from=mine?eye.position:view.hull.TransformPoint(who.Pos.U()+Vector3.up*1.3f); // Their eyes, or a crewmate's chest.
            var facing=Quaternion.LookRotation(next[arm]-from,view.hull.up);
            var hand=from+facing*(mine?new Vector3(.27f,-.2f,.3f):new Vector3(.3f,0,.3f)); // The right hand, on the after grip.
            hand+=facing*Vector3.forward*(.05f*Mathf.Sin(Time.time*9)); // They work it back and forth.
            Vector3 look=(next[arm]-hand).normalized,front=hand+look*.32f; // The way it points, and the left hand.
            // shortcut: the whole pole is stretched or squeezed to reach, draw one that slides through the hands if it looks wrong
            float reach=Mathf.Clamp(Vector3.Distance(hand,next[arm])/Hook,.45f,1.3f);
            gaffs[slot].SetPositionAndRotation(hand,Quaternion.LookRotation(look,view.hull.up));
            gaffs[slot].localScale=new Vector3(1,1,reach);
            if(mine){Bar=true;BarWay=look;grips[0]=front;grips[1]=hand;}
            else view.HoldRope(slot,front,hand,look);
        }
    }
}
