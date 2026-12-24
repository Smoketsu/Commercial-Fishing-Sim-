using System.Collections.Generic;
using Minnow.Longline;
using UnityEngine;
using UnityEngine.Rendering;
using Object=UnityEngine.Object;

namespace Minnow
{
    // Local presentation of Tin Minnow's line kit. The solid shapes are the LineRig blocks.
    // No colliders or rigid bodies on the delayed presentation hull.
    // shortcut: crew grips are simple shapes, until the Needle Sound models are shared with the main scene.
    sealed class LineKitView
    {
        const int Hooks=DeckKit.HookCount;  // Hooks on the line.
        const int Bends=9;                  // Points in each drawn length of rope.
        readonly ShipView view;             // Tin Minnow's model.
        readonly Transform hull,root;       // Drawn hull, and the parent of everything here.
        readonly Transform wheel,lever;     // Turning sheave and the hauler's control lever.
        readonly Transform floatA,floatB,weightA,weightB; // Marker buoys and end weights.
        readonly Transform[] hooks=new Transform[Hooks],baits=new Transform[Hooks]; // One per hook.
        readonly Transform[] cod=new Transform[Hooks],halibut=new Transform[Hooks]; // One of each per hook, shown when caught.
        readonly Renderer[][] looks=new Renderer[2*Hooks][]; // Drawn parts of each cod, then of each halibut.
        readonly Transform[] boxes=new Transform[DeckKit.MaxBoxes]; // Closed boxes on the deck pads.
        readonly LineRenderer[] ropes=new LineRenderer[2*Hooks+6];  // Pool of drawn rope lengths.
        readonly Vector3[] seen=new Vector3[Hooks]; // Smoothed world position of each hook in the sea.
        Vector3 a,b,sinkA,sinkB;            // Smoothed world positions of both floats and both weights.
        readonly List<Material> paints=new List<Material>(); // Destroyed with the view.
        readonly Material iron,gold,rope,meat,red,green;
        readonly Renderer lamp;             // Green running, gold braked, red stopped or in trouble.
        readonly AudioSource motor,cue;     // Hauler motor loop, and single clunks and splashes.
        readonly MaterialPropertyBlock skin=new MaterialPropertyBlock(); // Colour of the fish being drawn.
        static readonly int BaseColour=Shader.PropertyToID("_BaseColor");
        int used;                           // Rope lengths drawn this frame.
        int shownEpoch,shownEvent;          // Set and event number last drawn. A new set snaps into place.
        float turn;                         // Smoothed wheel travel in metres.
        static readonly Vector3 X=Vector3.right,Y=Vector3.up,Z=Vector3.forward;

        public LineKitView(ShipView ship)
        {
            view=ship;hull=ship.hull;
            root=NetRigView.Group(hull,"Port longline kit",Vector3.zero);
            Shader lit=Shader.Find("HDRP/Lit");
            if(!lit)lit=ship.panel.sharedMaterial.shader;
            Material Paint(string name,Color tint,float metal=.1f)=>NetRigView.Paint(paints,lit,name,tint,metal);
            iron=Paint("Steel",new Color(.49f,.58f,.61f),.65f);
            gold=Paint("Warning",new Color(1,.64f,.075f));rope=Paint("Rope",new Color(.86f,.8f,.55f),0);
            meat=Paint("Bait",new Color(.82f,.42f,.36f),0);
            red=Paint("Stop",new Color(.93f,.038f,.02f));green=Paint("Running",new Color(.08f,.96f,.41f));

            // Stand, sheave and lever of the removable hauler.
            Vector3 foot=LineRig.Hauler.Centre.U();foot.y=0;
            view.AddGear("HaulerStand",root,foot,90);                 // Crew side inboard. Has the rail clamp, stop button and cleat.
            wheel=NetRigView.Group(root,"Sheave",LineRig.Guide.U()-Y*.02f); // On the stand's axle.
            view.AddGear("HaulerSheave",wheel,-Y*.137f,90);           // Its axle runs along the boat, .137 m above its base.
            Vector3 pivot=LineRig.Control.U();
            lever=NetRigView.Group(root,"Hauler lever",pivot);
            var stick=view.AddGear("NetLever",root,pivot-Y*.012f);    // Its mounting plate stays on the stand's slot.
            if(stick)stick.Find("Stick").SetParent(lever,true);       // The boot, shaft and grip, which swing.
            // Status lamp, half sunk into the stand's top 1 m above the deck.
            lamp=NetRigView.Part(root,PrimitiveType.Sphere,gold,pivot-Z*.12f-Y*.015f,Vector3.one*.05f).GetComponent<Renderer>();
            // Two open tubs with a coil of line in each.
            foreach(var tub in new[]{LineRig.TubA,LineRig.TubB})
            {
                Vector3 mid=tub.Centre.U();mid.y=0;
                view.AddGear("LineTub",root,mid,tub.Centre.Z==LineRig.TubA.Centre.Z?90:-90); // Turned apart, so the two don't look alike.
            }
            // Each model's float sits .32 m up, and its flag must point along +X.
            floatA=NetRigView.Group(root,"First marker",Vector3.zero);
            view.AddGear("FlagBuoy",floatA,-Y*.32f,180);
            floatB=NetRigView.Group(root,"Second marker",Vector3.zero);
            view.AddGear("FlagBuoyWhite",floatB,-Y*.32f,180);
            Transform Weight(string name)
            {
                var t=NetRigView.Group(root,name,Vector3.zero);
                view.AddGear("LineWeight",t,-Y*.15f);                 // The rope meets it just under the steel eye.
                return t;
            }
            weightA=Weight("First weight");weightB=Weight("Second weight");
            for(int i=0;i<Hooks;i++)
            {
                var hook=hooks[i]=NetRigView.Group(root,"Hook "+(i+1),Vector3.zero);
                NetRigView.Pipe(hook,iron,Vector3.zero,Y*.09f,.006f);
                NetRigView.Pipe(hook,iron,Vector3.zero,X*.045f-Y*.01f,.006f);
                NetRigView.Pipe(hook,iron,X*.045f-Y*.01f,X*.05f+Y*.035f,.006f);
                baits[i]=NetRigView.Part(hook,PrimitiveType.Sphere,meat,X*.03f+Y*.005f,new Vector3(.075f,.05f,.05f));
                cod[i]=Fish("LineCod",.136f);
                halibut[i]=Fish("LandedHalibut",.09f);
                looks[i]=cod[i].GetComponentsInChildren<Renderer>(true);looks[Hooks+i]=halibut[i].GetComponentsInChildren<Renderer>(true);
            }
            for(int i=0;i<boxes.Length;i++)
            {
                boxes[i]=NetRigView.Group(root,"Longline box "+(i+1),Deck.Pad(5-i).U());
                view.AddGear("FishBox",boxes[i],Vector3.zero);
            }
            for(int i=0;i<ropes.Length;i++)
            {
                var l=ropes[i]=NetRigView.Group(root,"Rope",Vector3.zero).gameObject.AddComponent<LineRenderer>();
                l.useWorldSpace=true;l.positionCount=Bends;l.sharedMaterial=rope;l.numCapVertices=2;
                l.generateLightingData=true;l.shadowCastingMode=ShadowCastingMode.Off;
            }
            motor=Sound(true);cue=Sound(false);
            motor.clip=Resources.Load<AudioClip>("DeckAudio/WinchRun");if(motor.clip)motor.Play();
            Rods(false);
        }
        // Detailed fish lying on its side, nose along +X. thick: its thickness, metres.
        Transform Fish(string model,float thick)
        {
            var t=NetRigView.Group(root,model,Vector3.zero);
            view.AddGear(model,t,-Y*(thick/2),90); // Down by half its thickness, so it sits on the middle.
            t.gameObject.SetActive(false);return t;
        }
        AudioSource Sound(bool loop)
        {
            var s=wheel.gameObject.AddComponent<AudioSource>();
            s.spatialBlend=1;s.minDistance=2;s.maxDistance=30;s.loop=loop;s.playOnAwake=false;s.volume=0;return s;
        }
        // The two rods behind the tubs cannot be used, so they are put away.
        void Rods(bool visible)
        {
            if(!view || !view.fish)return;
            for(int n=0;n<6;n++)
                if(LineRig.Masked(n) && view.fish.rods[n].grip.gameObject.activeSelf!=visible)view.fish.rods[n].grip.gameObject.SetActive(visible);
        }
        /// <summary>This player's hands are on a marker or a fish.</summary>
        public bool Held {get;private set;}
        /// <summary>They lie flat under a fish and are not closed round a pole.</summary>
        public bool Flat {get;private set;}
        // Left and right hand of this player: its middle in world metres, and the ways its fingers and its thumb point.
        public readonly Vector3[] Grips=new Vector3[2],Fingers=new Vector3[2],Thumbs=new Vector3[2];
        // Lays both hands of a crew slot on what they carry. mine: this player. flat: palms up under a fish. facing: the way they look, level with the deck.
        // left, right: middle of each hand, world metres. pole: along the marker's pole, length 1. Not used when flat.
        void Hold(int slot,bool mine,bool flat,Quaternion facing,Vector3 left,Vector3 right,Vector3 pole)
        {
            Vector3 Thumb(float side)=>flat?facing*X*side:pole; // Outward with the palms up, or up the pole. side: -1 left, 1 right.
            Vector3 Reach(float side)=>flat?facing*Z:Vector3.ProjectOnPlane(facing*new Vector3(-.35f*side,0,1),pole).normalized; // Forward, and a little inward round the pole.
            if(!mine){view.Hold(slot,left,right,Reach(-1),Reach(1),Thumb(-1),Thumb(1));return;}
            Held=true;Flat=flat;
            Grips[0]=left;Grips[1]=right;
            for(int h=0;h<2;h++){Fingers[h]=Reach(2*h-1);Thumbs[h]=Thumb(2*h-1);}
        }
        // The way a crew member looks, level with the deck. eye: this player's camera, or null for a crewmate.
        Quaternion Facing(in Sailor who,Transform eye)=>eye?Quaternion.LookRotation(Vector3.Cross(eye.right,hull.up),hull.up):hull.rotation*Quaternion.Euler(0,who.Yaw,0);
        public Vector3 LeverGrip=>lever.TransformPoint(Y*.2f);
        public Vector3 RailGrip=>hull.TransformPoint(LineRig.Cleat.U()+Z*.05f);
        public void Hide()
        {
            Held=false;
            if(!root || !root.gameObject.activeSelf)return;
            root.gameObject.SetActive(false);Rods(true);
        }
        public void Dispose()
        {
            Hide();
            if(root)Object.Destroy(root.gameObject);
            foreach(var m in paints)Object.Destroy(m);
        }

        // One length of rope between two world points. sag: drop at its middle in metres.
        void Span(Vector3 from,Vector3 to,float sag,float width=.016f)
        {
            if(used==ropes.Length)return;
            var l=ropes[used++];l.enabled=true;l.widthMultiplier=width;
            for(int i=0;i<Bends;i++)
            {
                float u=i/(Bends-1f); // Share of the way along this length.
                l.SetPosition(i,Vector3.Lerp(from,to,u)-Y*(4*u*(1-u)*sag));
            }
        }
        void Cue(Call call,float volume)
        {
            var clip=Resources.Load<AudioClip>("DeckAudio/"+(call switch{Call.Snag=>"Groan",Call.Stop=>"Clunk",Call.Cross=>"Groan",
                Call.Fish=>"Fish0",Call.Splash=>"Splash",Call.Secure=>"Slap1",Call.Power=>"Shift",_=>"Latch"}));
            if(clip)cue.PlayOneShot(clip,volume);
        }
        static void Lay(Transform t,Vector3 at,Quaternion facing){t.gameObject.SetActive(true);t.SetPositionAndRotation(at,facing);}

        // seen kit state, blended world, this player's id, their camera, and the gear volume from 0 to 1.
        public void Show(KitPacket kit,in Snapshot world,ulong me,Transform eye,float volume)
        {
            var s=kit.Line;Held=false;
            if(!root.gameObject.activeSelf){root.gameObject.SetActive(true);if(motor.clip)motor.Play();}
            Rods(false);
            Vector3 D(System.Numerics.Vector3 p)=>hull.TransformPoint(p.U()); // Deck metres to world.
            bool fresh=shownEpoch!=s.Epoch; // First frame of this set, so nothing glides in from elsewhere.
            float ease=fresh?1:1-Mathf.Exp(-12*Time.deltaTime); // Share of the gap closed this frame.
            if(fresh)shownEvent=s.Event;
            shownEpoch=s.Epoch;
            Vector3 Near(Vector3 old,System.Numerics.Vector3 now)
            {
                Vector3 p=now.U();return (p-old).sqrMagnitude>9?p:Vector3.Lerp(old,p,ease);
            }
            a=Near(a,s.A);b=Near(b,s.B);sinkA=Near(sinkA,s.AnchorA);sinkB=Near(sinkB,s.AnchorB);
            used=0;

            bool moving=s.Drive>=Drive.Slow;
            turn=fresh?s.WheelTravel:Mathf.Lerp(turn,s.WheelTravel,ease);
            wheel.localRotation=Quaternion.AngleAxis(turn/.137f*Mathf.Rad2Deg,Z);
            lever.localRotation=Quaternion.AngleAxis(s.Drive==Drive.Run?-28:s.Drive==Drive.Slow?-15:s.Drive==Drive.Ease?20:0,Z);
            lamp.sharedMaterial=s.Estop || !kit.Powered || kit.Overboard || s.Snagged || s.Crossed!=0?red:moving?green:gold;
            motor.volume=Mathf.MoveTowards(motor.volume,moving?volume*.7f:0,Time.deltaTime*4);
            motor.pitch=.75f+.25f*Mathf.Abs(s.Feed)-s.Load*.00004f;
            if(s.Event!=shownEvent){Cue(s.Call,volume);shownEvent=s.Event;}

            Vector3 guide=D(LineRig.Guide),cleat=D(LineRig.Cleat);
            bool setting=s.Stage==Stage.Setting;                          // The line is going out.
            bool joined=s.Stage>=Stage.Picked && s.Stage<Stage.Done;      // One end is aboard.
            bool working=s.Recovering;                                    // An end weight is being raised.
            // Which markers and weights are in the water. The rest hang outside the port rail.
            bool outA=s.Stage>=Stage.Setting && s.Stage<Stage.Done && (joined?s.FromB && !s.Cut:s.FromB || !s.Cut);
            bool outB=(setting?s.Phase>=EndPhase.CastB:s.Stage>=Stage.Soak && s.Stage<Stage.Done) &&
                (joined?!s.FromB && !s.Cut:!s.FromB || !s.Cut);
            bool downA=outA && s.Phase>=EndPhase.LeadDown,downB=(outB || setting) && s.TailOut;
            Vector3 stowA=D(new System.Numerics.Vector3(-2.52f,.72f,-3.45f)),stowB=D(new System.Numerics.Vector3(-2.52f,.72f,-4.15f));
            Vector3 buoyA=outA?a:stowA,buoyB=outB?b:stowB;
            var carried=hull.rotation;          // How the marker in someone's hands is turned.
            if(s.Handler!=0 && world.At(s.Handler-1).Id!=0)
            {
                // It is carried like a staff: the float low in front, and the pole back past the right shoulder, so that the flag stays out of view.
                var who=world.At(s.Handler-1);bool mine=who.Id==me;
                var facing=Facing(who,mine?eye:null);
                var lean=new Vector3(.42f,.8f,-.43f).normalized; // Along the pole, seen by whoever carries it.
                var at=mine?eye.position+facing*new Vector3(-.05f,-.72f,.65f):
                    hull.TransformPoint(who.Pos.U())+facing*new Vector3(-.05f,Mathf.Max(.25f,who.Height-1.15f),.55f); // Middle of the float.
                carried=facing*Quaternion.FromToRotation(Y,lean);
                if(s.Phase==EndPhase.HeldA)buoyA=at;else buoyB=at;
                var pole=facing*lean;
                Hold(s.Handler-1,mine,false,facing,at+pole*.38f,at+pole*.64f,pole); // The foam ends .3 m up the pole.
            }
            Vector3 deepA=downA?sinkA:stowA-hull.up*.45f,deepB=downB?sinkB:stowB-hull.up*.45f;
            if(working)
            {
                Vector3 marker=s.Recovery>=RecoveryPhase.Belayed?cleat:s.FromB?b:a; // Tied off once at the cleat.
                Vector3 weight=s.Recovery==RecoveryPhase.AtRoller?guide:s.FromB?sinkB:sinkA;
                if(s.Recovery>=RecoveryPhase.Belayed)
                {
                    marker=s.FromB?stowB:stowA;Span(marker,cleat,.15f); // The float hangs outside the rail, clear of the hauler.
                }
                if(s.FromB){buoyB=marker;deepB=weight;downB=true;}else{buoyA=marker;deepA=weight;downA=true;}
                if(s.Recovery>=RecoveryPhase.Belayed){Span(cleat,guide,.08f);Span(guide,weight,.05f+Mathf.Min(.4f,s.Slack*.25f));}
                else Span(marker,weight,.1f);
            }
            var upright=Quaternion.Euler(0,hull.eulerAngles.y,0); // Markers float level, facing with the boat.
            Lay(floatA,buoyA,outA?upright:s.Phase==EndPhase.HeldA?carried:hull.rotation);Lay(floatB,buoyB,outB?upright:s.Phase==EndPhase.HeldB?carried:hull.rotation);
            Lay(weightA,deepA,hull.rotation);Lay(weightB,deepB,hull.rotation);
            if(outA && downA && !(working && !s.FromB))Span(buoyA,deepA,.2f);
            if(outB && downB && !(working && s.FromB))Span(buoyB,deepB,.2f);

            // Main line from the first weight through every hook still in the sea.
            Vector3 last=deepA;bool linked=downA; // End of the rope drawn so far, and whether it leads on.
            if(joined && !working && !s.FromB)linked=false;
            for(int i=0;i<Hooks;i++)
            {
                var h=s.Hooks[i];
                bool sea=h.Place==Place.Sea,held=s.Current==h && (s.Stage==Stage.Rail || s.Stage==Stage.Supported); // At the roller.
                Vector3 now=h.P.U();
                seen[i]=fresh || (now-seen[i]).sqrMagnitude>9?now:Vector3.Lerp(seen[i],now,ease);
                Vector3 p=held?guide:seen[i];
                hooks[i].gameObject.SetActive(h.Place!=Place.Lost && (!sea || p.y>-4));
                baits[i].gameObject.SetActive(h.Bait);
                if(sea)
                {
                    if(linked)Span(last,p,.12f);
                    last=p;linked=true;
                    hooks[i].SetPositionAndRotation(p-Y*.45f,upright);
                    if(p.y>-4)Span(p,p-Y*.36f,.02f,.007f); // Short line down to the hook.
                }
                else
                {
                    if(joined)linked=false;
                    Vector3 rim=s.Slot(i).U()+(h.Claim!=0?new Vector3(.1f,.12f,0):Vector3.zero); // Lifted while being baited.
                    if(s.Crossed!=0 && i==s.Crossed-1)rim+=Y*(s.Lifted?.24f:.07f);
                    hooks[i].SetPositionAndRotation(hull.TransformPoint(rim),hull.rotation);
                }
                ShowFish(s,h,i,p,world,me,eye);
            }
            if(setting && s.Phase>=EndPhase.LeadDown && !s.TailOut)Span(last,guide,.1f+s.Slack*.3f);
            else if(downB && linked)Span(last,deepB,.12f);
            if(s.Stage==Stage.Haul && s.Current!=null)Span(guide,seen[s.Next],Mathf.Min(2,s.Slack*.6f));
            for(int i=used;i<ropes.Length;i++)ropes[i].enabled=false;
            for(int i=0;i<boxes.Length;i++)boxes[i].gameObject.SetActive(i<kit.Boxes);
        }
        void ShowFish(Set s,Hook h,int i,Vector3 line,in Snapshot world,ulong me,Transform eye)
        {
            cod[i].gameObject.SetActive(false);halibut[i].gameObject.SetActive(false);
            if(h.Kind!=Species.Cod && h.Kind!=Species.Halibut)return;
            var body=h.Kind==Species.Cod?cod[i]:halibut[i];
            var hang=hull.rotation*Quaternion.Euler(0,0,90); // Nose up, hanging from the hook.
            var mark=h.Mark(s.Tick);                         // Its size and freshness.
            float size=mark.Scale;
            float half=(h.Kind==Species.Cod?.36f:.55f)*size; // Half the fish's length in metres.
            float under=(h.Kind==Species.Cod?.068f:.045f)*size; // From its middle down to its lower side, metres.
            body.localScale=Vector3.one*size;
            skin.SetVector(BaseColour,mark.Tint(h.Kind==Species.Cod?MarketFish.Cod:MarketFish.Halibut,Region.Now.Id).U()); // Red, olive or grey, see FishMark.
            foreach(var part in looks[h.Kind==Species.Cod?i:Hooks+i])part.SetPropertyBlock(skin);
            bool own=false;                                  // It is in this player's hands.
            switch(h.Cargo)
            {
                case Cargo.None:
                    // The host knows every bite, but a fish shows only once it nears the surface.
                    if(h.Reserved && line.y>-1f)Lay(body,line-Y*.45f-hull.up*half,hang); // The nose stays at the hook when the boat tilts.
                    break;
                // A lifted fish lies along the side rail just aft of the hauler, on top of the rod holder there (1.044 m up),
                // and stays there until someone picks it up. Over the controls, the hauler's lever stuck up through it.
                case Cargo.Tray:
                case Cargo.Cradle when s.Stage==Stage.Supported:Lay(body,hull.TransformPoint(new Vector3(-2.25f,1.05f+under,-2.82f-half)),hull.rotation*Quaternion.Euler(0,90,0));break;
                case Cargo.Cradle:Lay(body,line-hull.up*(.2f+half),hang);break;
                case Cargo.Table:Lay(body,hull.TransformPoint(IceStation.Opening.U()+Y*(.035f+under)),hull.rotation*Quaternion.Euler(0,90,0));break;
                case Cargo.Dropped:Lay(body,hull.TransformPoint(h.Drop.U()+Y*(.004f+under)),hull.rotation*Quaternion.Euler(0,37*i,0));break;
                case Cargo.Hands:
                    if(h.HeldBy<1 || h.HeldBy>6)break;
                    var who=world.At(h.HeldBy-1); // Crew member carrying it.
                    if(who.Id==0)break;
                    bool mine=own=who.Id==me;
                    var facing=Facing(who,mine?eye:null);
                    if(mine)Lay(body,eye.position+facing*new Vector3(0,-.42f-.08f*(size-1),.65f+.2f*Mathf.Max(0,size-1)),facing*Quaternion.Euler(-18,0,0));
                    else Lay(body,hull.TransformPoint(who.Pos.U())+facing*new Vector3(0,1.05f,.46f),facing);
                    // Hands under it, half way between its middle and each end. Its nose points to the right.
                    float reach=Mathf.Min(half*.5f,.3f); // No wider than the arms go.
                    Hold(h.HeldBy-1,mine,true,facing,body.position-body.right*reach-body.up*(under+.03f),body.position+body.right*reach-body.up*(under+.03f),Y);
                    break;
            }
            if(body.gameObject.activeSelf && h.Cargo!=Cargo.None)
                view.Sights.Add(body.position+body.right*half,body.position-body.right*half,h.Kind==Species.Cod?MarketFish.Cod:MarketFish.Halibut,mark,own);
        }
    }
}
