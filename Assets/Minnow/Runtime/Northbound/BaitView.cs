using System;
using Minnow.Pots;
using UnityEngine;

namespace Minnow
{
    // Draws the bait station of the Northbound: the bench with its fish, knives and jars, and the hook in the pot. NorthboundView makes one.
    // Only draws. BaitBench and InPot in Core own the rules. Places at the bench are in model metres, those in the pot from its middle.
    sealed class BaitView
    {
        const float large=2;                     // PackingHerring is .26 m long. Bait fish are this many times longer: .52 m.
        const float hop=.22f;                    // Seconds a fish is in the air after a blow.
        const float swing=.16f;                  // Seconds a knife takes down and up again.
        const float raised=.1f;                  // Height of a knife's point over the hand's place between two blows, metres.
        const float tall=.2f,thick=.13f;         // A jar, metres.
        const float roof=.41f;                   // Height of the bars that the hook's cord hangs from, above the middle of the pot, metres.
        readonly Transform[] fish=new Transform[BaitBench.Most];
        readonly Transform[,] marks=new Transform[BaitBench.Most,2],cuts=new Transform[BaitBench.Most,2]; // Where to cut, and what a cut looks like: toward the tail, then the head.
        readonly Vector3[] from=new Vector3[BaitBench.Most]; // Where each fish lay before the last blow.
        readonly Quaternion[] turned=new Quaternion[BaitBench.Most]; // And which way.
        readonly float[] hit=new float[BaitBench.Most]; // When that blow came, seconds.
        readonly int[] hits=new int[BaitBench.Most]; // Blows each fish had in the last frame.
        int batch=-1;                            // Set of fish in the last frame. -1 before the first.
        readonly Transform[] jars=new Transform[BaitBench.Shelf]; // On the bench.
        readonly Transform[] held=new Transform[6]; // One for each crew slot.
        readonly Transform[] knives=new Transform[6];
        readonly float[] struck=new float[6];    // When each crew slot's knife last came down, seconds.
        readonly Renderer ring;                  // Where this player's hand is.
        readonly Material free,hurt,done;        // Colours of that ring, and of the hook: waiting, hurt, and in the crosshair.
        readonly Transform line,hook,hung;       // The cord in the pot, the ring at its end, and the jar on it.
        readonly Renderer hookLook;
        float clock;                             // Trip clock that the hook is drawn at, ticks. Runs on between two packets.

        // model: her model, in model metres. root: the same in deck metres. cage: the pot at the rail, which turns about its middle.
        // paint: makes a material. gear: copies the detailed models. circle: shape of a hand's ring.
        public BaitView(Transform model,Transform root,Transform cage,Func<Color,Material> paint,ShipView gear,Mesh circle)
        {
            Material steel=paint(new Color(.5f,.55f,.57f)),white=paint(new Color(.86f,.88f,.84f)),lid=paint(new Color(.84f,.12f,.04f)),
                flesh=paint(new Color(.45f,.05f,.05f)),chalk=paint(new Color(1,.95f,.6f));
            free=paint(new Color(1,.8f,.2f));hurt=paint(new Color(.9f,.1f,.05f));done=paint(new Color(.2f,.9f,.4f));
            float x=(BaitBench.Port+BaitBench.Starboard)/2,z=(BaitBench.Aft+BaitBench.Fore)/2; // Middle of the bench.
            if(!gear.AddGear("BaitTable",model,new Vector3(x,0,z))) // Its hook rail is to port, away from the crew.
            {
                NorthboundView.Part(model,new Vector3(x,BaitBench.Top-.04f,z),new Vector3(.89f,.08f,1.44f),steel);
                foreach(int a in new[]{-1,1})foreach(int b in new[]{-1,1})
                    NorthboundView.Part(model,new Vector3(x+a*.375f,.41f,z+b*.65f),new Vector3(.067f,.82f,.067f),steel);
            }
            Transform Jar(Transform parent,string name) // Its middle is at the origin.
            {
                var t=NorthboundView.Node(parent,name,Vector3.zero);
                NorthboundView.Part(t,Vector3.zero,new Vector3(thick,tall/2,thick),white,PrimitiveType.Cylinder); // A cylinder is 2 m high at scale 1.
                NorthboundView.Part(t,Vector3.up*(tall/2),new Vector3(thick+.012f,.014f,thick+.012f),lid,PrimitiveType.Cylinder);
                return t;
            }
            for(int k=0;k<fish.Length;k++)
            {
                var f=fish[k]=NorthboundView.Node(model,"Bait fish",Vector3.zero);
                var body=gear.AddGear("PackingHerring",f,Vector3.back*.03f); // So that both marks are on its thick part.
                if(body)body.localScale*=large;else NorthboundView.Part(f,Vector3.up*.022f,new Vector3(.11f,.05f,.5f),steel,PrimitiveType.Sphere);
                for(int side=0;side<2;side++)
                {
                    var at=new Vector3(0,.025f,(side*2-1)*BaitBench.Mark);float slim=side==0?.75f:1; // Across the body, like a slice. slim: it is thinner toward the tail.
                    marks[k,side]=NorthboundView.Part(f,at,new Vector3(.11f*slim,.003f,.054f*slim),chalk,PrimitiveType.Cylinder);
                    cuts[k,side]=NorthboundView.Part(f,at,new Vector3(.114f*slim,.01f,.058f*slim),flesh,PrimitiveType.Cylinder);
                    marks[k,side].localRotation=cuts[k,side].localRotation=Quaternion.Euler(90,0,0);
                }
            }
            for(int i=0;i<jars.Length;i++){jars[i]=Jar(model,"Bait jar");jars[i].localPosition=new Vector3(-4.06f,BaitBench.Top+tall/2,z+(i-1.5f)*.34f);}
            for(int i=0;i<6;i++)
            {
                held[i]=Jar(root,"Carried bait jar");struck[i]=-9;
                knives[i]=NorthboundView.Node(model,"Bait knife",Vector3.zero);
                gear.AddGear("FilletKnife",knives[i],new Vector3(0,0,-.11f)); // Its point is at the hand's place.
            }
            var hand=NorthboundView.Node(model,"Chopping hand",Vector3.zero);
            hand.gameObject.AddComponent<MeshFilter>().sharedMesh=circle;ring=hand.gameObject.AddComponent<MeshRenderer>();
            line=NorthboundView.Part(cage,Vector3.zero,new Vector3(.008f,1,.008f),steel);
            hook=NorthboundView.Node(cage,"Bait hook",Vector3.zero);hook.localRotation=Quaternion.Euler(0,0,90); // The ring faces whoever lies in the pot.
            hook.gameObject.AddComponent<MeshFilter>().sharedMesh=circle;hookLook=hook.gameObject.AddComponent<MeshRenderer>();
            hung=Jar(cage,"Hung bait jar");
            Clear();
        }
        public void Clear()
        {
            batch=-1;ring.gameObject.SetActive(false);
            foreach(var set in new[]{fish,jars,held,knives})foreach(var t in set)t.gameObject.SetActive(false);
        }
        // This player's own knife comes down.
        public void Strike(int seat)=>struck[seat]=Time.time;

        // s: the working deck now. world, self, me: the crew on this screen. hand: where this player's hand is over the bench, or null away from it.
        // pose: the pot as drawn. aim: this player lies in it with the hook in their crosshair. palms, elbows: where this player's gloves and elbows go, left then right.
        // True when this player has a jar in their hands.
        public bool Show(NorthboundShip s,Snapshot world,Sailor self,ulong me,System.Numerics.Vector2? hand,in CrabHaulHost.Pose pose,bool aim,Transform[] palms,Transform[] elbows)
        {
            var bench=s.Bench;
            bool fresh=batch!=bench.Batch;       // Another set of fish, so nothing is still moving.
            batch=bench.Batch;
            for(int k=0;k<fish.Length;k++)
            {
                var f=bench.Fish[k];var t=fish[k];
                t.gameObject.SetActive(bench.Busy);
                if(!bench.Busy)continue;
                bench.Place(k,out var at,out float yaw);
                var place=new Vector3(at.X,BaitBench.Top,at.Y);var way=Quaternion.Euler(0,yaw*Mathf.Rad2Deg,0);
                if(fresh){hits[k]=f.Hits;hit[k]=-9;}
                else if(hits[k]!=f.Hits)
                {
                    hits[k]=f.Hits;hit[k]=Time.time;from[k]=t.localPosition;turned[k]=t.localRotation;
                    int who=-1;float near=.4f;   // The crewmate whose hand is closest brings the knife down.
                    for(int i=0;i<6;i++)
                        if(world.At(i).Id!=me && knives[i].gameObject.activeSelf && Vector3.Distance(knives[i].localPosition,from[k]) is var d && d<near){who=i;near=d;}
                    if(who>=0)struck[who]=Time.time;
                }
                float u=Mathf.Clamp01((Time.time-hit[k])/hop); // Share of the hop.
                t.localPosition=(u<1?Vector3.Lerp(from[k],place,u):place)+Vector3.up*(.36f*u*(1-u));
                t.localRotation=(u<1?Quaternion.Slerp(turned[k],way,u):way)*Quaternion.Euler(0,0,40*Mathf.Sin(u*2*Mathf.PI)*(1-u));
                for(int side=0;side<2;side++)
                {
                    bool cut=(f.Cuts>>side&1)!=0;
                    marks[k,side].gameObject.SetActive(!cut);cuts[k,side].gameObject.SetActive(cut);
                }
            }
            for(int i=0;i<jars.Length;i++)jars[i].gameObject.SetActive(i<s.Jars);

            ring.gameObject.SetActive(hand!=null);
            bool full=false;                     // This player has a jar.
            for(int i=0;i<6;i++)
            {
                var who=world.At(i);bool own=who.Id==me && me!=0;
                if(own)who=self;
                // A knife at the bench, where that person looks.
                var at=own?hand:bench.Busy && who.Id!=0 && who.Mode==Mode.Deck && who.Partner==0 && who.Patch==0 && who.Hands<HandPose.Crate && BaitBench.At(who.Pos)?BaitBench.Aim(who.Pos,who.Yaw,who.Pitch):null;
                bool chops=at is System.Numerics.Vector2 p && p.X>BaitBench.Port-.1f && p.X<BaitBench.Starboard+.15f && p.Y>BaitBench.Aft-.15f && p.Y<BaitBench.Fore+.15f;
                knives[i].gameObject.SetActive(chops);
                if(own)ring.gameObject.SetActive(chops);
                if(chops)
                {
                    float u=Mathf.Clamp01((Time.time-struck[i])/swing); // 0 when it comes down, 1 when it is up again.
                    var spot=new Vector3(at.Value.X,BaitBench.Top+SortTable.Over,at.Value.Y);
                    knives[i].localPosition=spot+Vector3.up*(raised*u-SortTable.Over*(1-u));
                    knives[i].localRotation=Quaternion.Euler(Mathf.Lerp(8,38,u),who.Yaw,0); // Away from the body.
                    if(own){ring.transform.localPosition=spot;ring.sharedMaterial=bench.Hurt(i)?hurt:free;}
                }
                // A jar in both hands, on deck or in the pot.
                bool jar=s.Jar(i);
                held[i].gameObject.SetActive(jar);
                if(!jar)continue;
                Vector3 place;Quaternion way;
                if(s.Inside==i)
                {
                    var local=System.Numerics.Vector3.Lerp(new System.Numerics.Vector3(.08f,-.26f,0),InPot.Hook(clock)-System.Numerics.Vector3.UnitY*(.07f+tall/2),s.Hang); // Up to the hook as the work goes on.
                    place=InPot.Place(pose,local).U();way=Quaternion.Euler(0,0,(float)pose.Angle*Mathf.Rad2Deg)*Quaternion.Euler(0,90,0);
                }
                else {way=Quaternion.Euler(0,who.Yaw,0);place=who.Pos.U()+way*new Vector3(0,1.12f,.46f);}
                held[i].localPosition=place;held[i].localRotation=way;
                if(!own)continue;
                full=true;
                for(int side=0;side<2;side++)
                {
                    int sign=2*side-1;
                    palms[side].SetLocalPositionAndRotation(place+way*new Vector3(sign*thick/2,0,0),way);
                    elbows[side].SetLocalPositionAndRotation(place+way*new Vector3(sign*.3f,-.06f,-.5f),way);
                }
            }

            // The hook in the pot, and the jar on it. It is stowed when the pot comes up.
            bool hangs=s.Rail>=0 && pose.Phase>=SetPhase.Ready && pose.Phase<SetPhase.Casting;
            bool baited=hangs && s.Pots[s.Rail].Bait;
            line.gameObject.SetActive(hangs);hook.gameObject.SetActive(hangs);hung.gameObject.SetActive(baited);
            clock+=Time.deltaTime*50;
            float now=world.Fishing.Hold.Clock;
            clock=Mathf.Abs(now-clock)>15?now:Mathf.Lerp(clock,now,1-Mathf.Exp(-3*Time.deltaTime));
            if(!hangs)return full;
            var end=InPot.Hook(clock).U();var top=new Vector3(end.x,roof,0); // The ring, and where its cord is tied.
            hook.localPosition=end;
            line.localPosition=(end+top)/2;line.localRotation=Quaternion.FromToRotation(Vector3.up,top-end);line.localScale=new Vector3(.008f,(top-end).magnitude,.008f);
            hung.localPosition=end+Vector3.down*(.07f+tall/2);
            hookLook.sharedMaterial=baited || aim?done:free;
            return full;
        }
        // Where the hook is drawn, for the check of this player's own aim. In ticks.
        public float Clock=>clock;
    }
}
