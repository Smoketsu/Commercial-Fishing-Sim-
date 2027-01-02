using UnityEngine;

namespace Minnow.Heron
{
    // Draws scalloping aboard the Blue Heron: the dredge at the stern and on deck, scallops and rubble, and the shucking table with its knives.
    // Only draws. HeronTrawl and ShuckTable own the rules. Every place is in model metres, Z from the transom.
    sealed class ScallopView
    {
        const float plate=.95f;                  // Height of the table's plate above the deck, metres. As in ShrimpView.
        const float big=1.3f;                    // Scallops are drawn this much larger than life, so that they can be told from rock at a glance.
        const float ajar=14,open=112;            // How far the upper shell stands open once it is cut, and once it is flicked, degrees.
        static readonly Vector3 hinge=new Vector3(0,.022f,-.062f); // Of the upper shell, in the model's metres. See Scallop in Tools/Quay/models.py.
        const float eye=.95f;                    // From the middle of the dredge to the ring that lifts it, metres.
        static readonly Vector3 parked=new Vector3(HeronTrawl.Knot.X,.75f,-.85f); // Where the empty dredge hangs behind the transom.
        static readonly Vector3 rest=HeronHull.CodEnd.Centre.U()+Vector3.forward*HeronHull.Mid-Vector3.up*(HeronHull.CodEnd.Size.Y/2); // Middle of the dredge on deck.

        readonly System.Func<string,Transform,Vector3,float,Transform> add; // Copies a detailed model, see ShipView.AddGear. Null without them.
        const int Corners=4;                     // Flag buoys round each bed.
        const float tall=2.5f,sight=450;         // How much larger than the real ones they are drawn, so that a skipper sees them, and how far off they are drawn, metres.
        readonly Transform[] flags=new Transform[16*Corners]; // All of them, bed after bed. Each is made when it first comes into sight. HeronTrawl.Beds has 16 bits.
        readonly Transform root;                 // The boat model.
        readonly Transform dredge,load;          // The dredge, and the rock that shows between its rings. load is null in an older scene.
        readonly Transform[] kept=new Transform[36]; // The first scallops in the dredge, on top of the rock.
        readonly Quaternion[] rolled=new Quaternion[Minnow.Spill.SpillBed.Capacity]; // How the rock in each place on deck has rolled.
        const float steady=2.5f;                 // How fast a shaking wire comes to rest, 1/s.
        int hadKeep=-1,hadRock;                  // Most scallops and most rubble in the dredge so far on this tow. -1 before the first tow is seen, because what is in it then is not news.
        float shook=-9,jolt;                     // When something last hit the dredge, seconds, and how far that throws the float on the wire, metres.
        float landed=-9,high;                    // When the winch let the dredge down on deck, seconds, and how high it hung then, metres.
        bool lay;                                // It lay on deck in the last frame.
        readonly Transform table;                // Everything on the shucking table.
        readonly Transform[] shells=new Transform[ShuckTable.Most],tops=new Transform[ShuckTable.Most],meats=new Transform[ShuckTable.Most]; // Each scallop, its upper shell and its meat.
        readonly float[] lid=new float[ShuckTable.Most]; // How far each upper shell stands open now, degrees.
        readonly Transform[] knives=new Transform[6]; // One for each crew slot, point down and forward.
        readonly Renderer[] rings=new Renderer[6];    // Where each crew slot's hand is.
        readonly Material free,hurt;             // Colours of a hand's ring.
        readonly Mesh circle;
        bool drawn;                              // The dredge was drawn in the last frame.

        // root: parent, on the boat model. paint: makes a material from a name, a colour and how metallic it is. add: ShipView.AddGear.
        public ScallopView(Transform root,System.Func<string,Color,float,Material> paint,System.Func<string,Transform,Vector3,float,Transform> add)
        {
            this.add=add;this.root=root;
            add?.Invoke("FreeingPort",root,new Vector3(3.24f,0,(HeronTrawl.PortAft+HeronTrawl.PortFore)/2),0);
            dredge=NetRigView.Group(root,"Dredge",parked);
            var steel=add?.Invoke("ScallopDredge",dredge,Vector3.zero,0);
            if(steel)load=steel.Find("Load");
            for(int i=0;i<kept.Length;i++)
            {
                kept[i]=NetRigView.Group(dredge,"Caught scallop",Vector3.zero);kept[i].localScale=Vector3.one*big;
                add?.Invoke("Scallop",kept[i],Vector3.zero,0);
            }
            for(int i=0;i<rolled.Length;i++)rolled[i]=Quaternion.Euler(i*37%30-15,i*83,0); // No two lie alike.
            free=paint("Knife hand",new Color(1,.8f,.2f),0);hurt=paint("Knife hand cut",new Color(.9f,.1f,.05f),0);
            circle=ShrimpView.Shape.Ring();
            table=NetRigView.Group(root,"Shucking table",Vector3.zero);
            for(int k=0;k<ShuckTable.Most;k++)
            {
                shells[k]=NetRigView.Group(table,"Scallop",Vector3.zero);shells[k].localScale=Vector3.one*big;
                var one=add?.Invoke("Scallop",shells[k],Vector3.zero,0);
                if(one){tops[k]=one.Find("Top");meats[k]=one.Find("Meat");}
            }
            for(int i=0;i<6;i++)
            {
                knives[i]=NetRigView.Group(table,"Knife",Vector3.zero);
                add?.Invoke("FilletKnife",knives[i],new Vector3(0,0,-.11f),0); // Its point is at the hand's place.
                var ring=NetRigView.Group(table,"Hand",Vector3.zero);
                ring.gameObject.AddComponent<MeshFilter>().sharedMesh=circle;rings[i]=ring.gameObject.AddComponent<MeshRenderer>();
            }
            table.gameObject.SetActive(false);
        }
        public void Dispose()=>Object.Destroy(circle);

        // One loose scallop or piece of rubble on deck, resting on the origin of one.
        public void Piece(Transform one,StockKind kind,FishMark mark)
        {
            Transform Add(string name,Vector3 at,Quaternion way) // at, way: how that model has to lie to rest on the deck.
            {
                var made=add?.Invoke(name,one,at,0);
                if(made)made.localRotation=way;
                return made;
            }
            if(kind==ScallopGround.Kind){var whole=Add("Scallop",Vector3.zero,Quaternion.identity);if(whole)whole.localScale=Vector3.one*big;return;}
            switch(Rubble.Look(mark))
            {
                case RubbleLook.Rock:Add("DeckRock",Vector3.zero,Quaternion.identity);break;
                case RubbleLook.Shell:
                    var half=Add("Scallop",Vector3.zero,Quaternion.identity); // The lower half of one that died long ago.
                    if(half)foreach(string gone in new[]{"Top","Meat"}){var part=half.Find(gone);if(part)part.gameObject.SetActive(false);}
                    break;
                case RubbleLook.Crab:Add("TableCrab",Vector3.zero,Quaternion.identity);break;
                case RubbleLook.Boot:Add("SeaBoot",new Vector3(-.22f,.08f,-.07f),Quaternion.Euler(0,0,90));break;
                case RubbleLook.Pants:Add("Underpants",new Vector3(0,.045f,.16f),Quaternion.Euler(90,0,0));break;
                default:Add("BeerCan",new Vector3(0,.033f,0),Quaternion.Euler(90,0,0));break;
            }
        }
        // The meat of one scallop on a bench, resting on the origin of one.
        public void Meat(Transform one)
        {
            var whole=add?.Invoke("Scallop",one,Vector3.zero,0);
            var meat=whole?whole.Find("Meat"):null;
            if(!meat)return;
            meat.SetParent(one,false);meat.localPosition=Vector3.down*.014f;meat.localScale=Vector3.one*big;
            Object.Destroy(whole.gameObject);
        }
        // Where a piece of rubble is that somebody threw or pushed over the side. from: where it lay. fall: seconds since then.
        public static Vector3 Over(Vector3 from,float fall)
        {
            float u=fall/(Minnow.Spill.SpillBed.DropTicks*HeronWatch.Dt); // 0 to 1.
            bool port=from.x>3;                  // It went out of the freeing port, not over the rail.
            float side=from.x<0?-4.4f:4.4f;      // Outside the bulwark, metres.
            return new Vector3(Mathf.Lerp(from.x,side,u),port?from.y-1.4f*u*u:from.y+6*u*(1-u)-.8f*u*u,from.z);
        }

        // The top of the full bag in the dredge's metres, as in ScallopDredge in Tools/Quay/models.py. u: -1 to 1 across. v: 0 at the mouth to 1 at the tail.
        static Vector3 Skin(float u,float v)
        {
            float full=Mathf.Sin(Mathf.Min(1,.25f+1.05f*v)*Mathf.PI/2)*(1-2.2f*Mathf.Max(0,v-.75f)); // How far it bulges, 0 to 1.
            return new Vector3(u*(.78f-.08f*v),.1f+(.3f+.34f*full)*(1-Mathf.Abs(u*u*u)),.14f-.98f*v);
        }
        // Turns the rock in place slot on deck as it rolls. one: its place, already moved. moved: how far that was in this frame, metres.
        public void Roll(int slot,Transform one,Vector3 moved)
        {
            if(one.childCount==0)return;
            const float round=.07f,low=.058f;    // Its radius, and the height of its middle in the model, metres.
            moved.y=0;
            rolled[slot]=Quaternion.AngleAxis(moved.magnitude/round*Mathf.Rad2Deg,Vector3.Cross(Vector3.up,moved))*rolled[slot];
            var turn=Quaternion.Inverse(one.localRotation)*rolled[slot];
            var rock=one.GetChild(0);
            rock.localRotation=turn;rock.localPosition=Vector3.up*low-turn*Vector3.up*low; // About its middle.
        }
        // How far the float on the wire is thrown now, metres. Rock only twitches it. Scallops make it jump for over a second, so a skipper who looks astern can tell them apart.
        public Vector3 Shake(HeronTrawl t)
        {
            int rock=t.Bag-t.Keep;
            if(hadKeep>=0 && (t.Keep>hadKeep || rock>hadRock)){shook=Time.time;jolt=t.Keep>hadKeep?.4f:.1f;}
            bool empty=t.Bag==0;                 // A new tow.
            hadKeep=empty?0:Mathf.Max(hadKeep,t.Keep);hadRock=empty?0:Mathf.Max(hadRock,rock); // Never down: a guest's count runs ahead and is then put back.
            float age=Time.time-shook,far=t.Fast?.06f:jolt*Mathf.Exp(-steady*(t.Fast?0:age)); // A boulder makes the tight wire hum.
            return new Vector3(Mathf.Sin(Time.time*31),.7f*Mathf.Sin(Time.time*43),0)*far; // Across and up and down, as seen from the wheel.
        }
        // Where the dredge hangs on its way aboard, model metres: up behind the transom, then forward over it. left: seconds to the end of the haul, at most HeronTrawl.Hang.
        public static Vector3 Aloft(float left,float sway)
        {
            float u=1-left/HeronTrawl.Hang;      // Share of the path.
            var over=HeronTrawl.Hung(left,sway);
            return new Vector3(over.X,u<.5f?Mathf.Lerp(-2,2.4f,u*2):Mathf.Lerp(2.4f,1,u*2-1),over.Y);
        }

        // Draws the dredge and returns the place of its lifting ring in the parent's metres, or null while it is under water and nobody sees it.
        public Vector3? Dredge(HeronWatch w,HeronTrawl t)
        {
            bool coming=w.NetPhase==3 && w.NetTime<=HeronTrawl.Hang,lies=t.Landed,hangs=w.NetPhase==0 && !lies; // On its way aboard, on deck, or ready behind the transom.
            bool sinks=w.NetPhase==1 && w.NetTime>HeronTrawl.ShootSeconds-1.5f;                                 // The winch has just let it go.
            bool show=t.Dredging && (coming || lies || hangs || sinks);
            dredge.gameObject.SetActive(show);
            if(!show){drawn=false;return null;}
            var at=parked;var way=Quaternion.Euler(-90,0,0); // It hangs with its mouth up.
            if(lies){at=rest;way=Quaternion.identity;}
            else if(sinks)at.y-=3*(HeronTrawl.ShootSeconds-w.NetTime);
            else if(coming)
            {
                at=Aloft(w.NetTime,t.Sway);
                way=Quaternion.Euler(0,0,t.Sway*18)*way; // It leans out as it swings on its wire.
            }
            float near=drawn?1-Mathf.Exp((coming || sinks?-20:-6)*Time.deltaTime):1; // Share of the way in this frame.
            if(lies && !lay){landed=drawn?Time.time:-9;high=Mathf.Max(.01f,dredge.localPosition.y-rest.y);} // The winch lets go, and it falls.
            lay=lies;
            dredge.localPosition=Vector3.Lerp(dredge.localPosition,at,near);
            if(lies)
            {
                const float drop=.6f;            // The fall that NetBall.Drop describes, metres. Any other one is that one, larger and slower.
                var down=dredge.localPosition;down.y=rest.y+NetBall.Drop((Time.time-landed)*Mathf.Sqrt(drop/high)).Up*high/drop;dredge.localPosition=down;
            }
            dredge.localRotation=Quaternion.Slerp(dredge.localRotation,way,near);
            drawn=true;
            float full=Mathf.Lerp(.35f,1,t.Bag/30f); // Height of the catch, which sinks as it runs out.
            if(load){load.gameObject.SetActive(t.Bag>t.Keep);load.localScale=new Vector3(1,full,1);}
            for(int i=0;i<kept.Length;i++)
            {
                kept[i].gameObject.SetActive(i<t.Keep);
                if(i>=t.Keep)continue;
                float u=-.75f+1.5f*Mathf.Repeat(.3f+i*.7549f,1),v=.1f+.75f*Mathf.Repeat(.5f+i*.5698f,1); // Its place on the bag. These steps spread them out, however few there are.
                Vector3 p=Skin(u,v),up=Vector3.Cross(Skin(u,v+.05f)-p,Skin(u+.05f,v)-p).normalized; // up: away from the bag.
                p-=up*.035f;p.y*=full;
                kept[i].localPosition=p;kept[i].localRotation=Quaternion.FromToRotation(Vector3.up,up.y<0?-up:up)*Quaternion.Euler(0,i*77,0);
            }
            return dredge.localPosition+dredge.localRotation*new Vector3(0,.34f,eye);
        }

        // The flag buoys round every bed that is worth a tow. sea: height of the drawn sea at a world point, null in the practice scene.
        public void Flags(HeronTrawl t,System.Func<Vector3,float> sea)
        {
            var beds=ScallopGround.All;
            for(int n=0;n<flags.Length;n++)
            {
                int k=n/Corners;                 // The bed it belongs to.
                var at=Vector3.zero;             // Where it floats, world metres.
                bool show=sea!=null && k<beds.Length && (t.Beds>>k&1)!=0;
                if(show)
                {
                    at=beds[k].Point.U()+new Vector3(n%2*2-1,0,n/2%2*2-1)*ScallopGround.Flag;
                    var aboard=root.InverseTransformPoint(at); // The same on the boat model. She pushes under what she sails over.
                    show=aboard.sqrMagnitude<sight*sight && !(Mathf.Abs(aboard.x)<4 && aboard.z>-1 && aboard.z<HeronHull.Length+3);
                }
                if(show && !flags[n])
                {
                    flags[n]=NetRigView.Group(root,"Scallop flag",Vector3.zero);flags[n].localScale=Vector3.one*tall;
                    add?.Invoke("FlagBuoy",flags[n],Vector3.down*.32f,0); // Its float sits this far up in the model.
                }
                if(flags[n])flags[n].gameObject.SetActive(show);
                if(!show)continue;
                at.y=sea(at);
                flags[n].SetPositionAndRotation(at,Quaternion.Euler(6*Mathf.Sin(Time.time*1.1f+n),n*77,5*Mathf.Sin(Time.time*.9f+n*2))); // It nods in the swell.
            }
        }

        // w: machines and crew, with this player looking the way their camera does. me: this player's crew slot. near: share of the way to a new place in this frame.
        public void Show(HeronWatch w,int me,float near)
        {
            var t=w.Trawl.Shuck;
            if(!t.Busy){table.gameObject.SetActive(false);return;}
            bool fresh=!table.gameObject.activeSelf;     // Another box, so nothing is still moving.
            table.gameObject.SetActive(true);
            for(int i=0;i<6;i++)
            {
                var h=w.Crew[i];
                var hand=ShrimpTable.At(h) && !w.Trawl.Holds(i)?ShrimpTable.Hand(h):null;
                bool show=hand!=null && hand.Value.X>ShrimpTable.Left-.8f && hand.Value.X<ShrimpTable.Right+.1f && hand.Value.Y>ShrimpTable.Aft-.1f && hand.Value.Y<ShrimpTable.Fore+.1f;
                knives[i].gameObject.SetActive(show);rings[i].gameObject.SetActive(show);
                if(!show)continue;
                var at=new Vector3(hand.Value.X,ShrimpTable.Top+ShrimpTable.Over,hand.Value.Y);
                rings[i].transform.localPosition=at;rings[i].sharedMaterial=t.Hurt(i)?hurt:free;
                bool cuts=t.Held(i)>=0;                  // The knife is in a shell.
                knives[i].localPosition=at+Vector3.down*(cuts?.055f:0);
                knives[i].localRotation=Quaternion.Euler(cuts?12:35,h.Yaw,0); // Away from the body, flatter while it cuts.
            }
            for(int k=0;k<ShuckTable.Most;k++)
            {
                var s=t.Shells[k];
                shells[k].gameObject.SetActive(s.On);
                if(!s.On){lid[k]=0;continue;}
                shells[k].localPosition=new Vector3(s.At.X,plate,s.At.Y);shells[k].localRotation=Quaternion.Euler(0,90+(k%2==0?-14:11),0); // Hinge to port, away from the hands.
                float want=s.Stage==Shell.Open?open:s.Stage==Shell.Slit?ajar:0;
                lid[k]=fresh?want:Mathf.Lerp(lid[k],want,near);
                if(tops[k])
                {
                    var turn=Quaternion.Euler(-lid[k],0,0);
                    tops[k].localRotation=turn;tops[k].localPosition=hinge-turn*hinge;
                }
                if(meats[k])meats[k].localScale=new Vector3(s.Torn?.7f:1,s.Torn?.8f:1,1);
            }
        }
    }
}
