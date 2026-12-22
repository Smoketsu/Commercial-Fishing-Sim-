using System.Collections.Generic;
using Minnow.Longline;
using UnityEngine;
using UnityEngine.Rendering;
using Object=UnityEngine.Object;

namespace Minnow
{
    // Local presentation of Tin Minnow's line kit. The solid shapes are the LineRig blocks.
    // No colliders or rigid bodies on the delayed presentation hull.
    // shortcut: fish and crew grips are simple shapes, until the Needle Sound models are shared with the main scene.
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
        readonly Transform[] boxes=new Transform[DeckKit.MaxBoxes]; // Closed boxes on the deck pads.
        readonly LineRenderer[] ropes=new LineRenderer[2*Hooks+6];  // Pool of drawn rope lengths.
        readonly Vector3[] seen=new Vector3[Hooks]; // Smoothed world position of each hook in the sea.
        Vector3 a,b,sinkA,sinkB;            // Smoothed world positions of both floats and both weights.
        readonly List<Material> paints=new List<Material>(); // Destroyed with the view.
        readonly Material iron,blue,gold,orange,rubber,rope,meat,olive,white,red,green;
        readonly Renderer lamp;             // Green running, gold braked, red stopped or in trouble.
        readonly AudioSource motor,cue;     // Hauler motor loop, and single clunks and splashes.
        int used;                           // Rope lengths drawn this frame.
        int shownEpoch,shownEvent;          // Set and event number last drawn. A new set snaps into place.
        float turn;                         // Smoothed wheel travel in metres.
        static readonly Vector3 X=Vector3.right,Y=Vector3.up,Z=Vector3.forward;

        Transform Box(Material m,Vector3 p,float x,float y,float z)=>
            NetRigView.Part(root,PrimitiveType.Cube,m,p,new Vector3(x,y,z));
        public LineKitView(ShipView ship)
        {
            view=ship;hull=ship.hull;
            root=NetRigView.Group(hull,"Port longline kit",Vector3.zero);
            Shader lit=Shader.Find("HDRP/Lit");
            if(!lit)lit=ship.panel.sharedMaterial.shader;
            Material Paint(string name,Color tint,float metal=.1f)=>NetRigView.Paint(paints,lit,name,tint,metal);
            iron=Paint("Steel",new Color(.49f,.58f,.61f),.65f);blue=Paint("Enamel",new Color(.045f,.26f,.33f));
            gold=Paint("Warning",new Color(1,.64f,.075f));orange=Paint("Buoy",new Color(1,.25f,.035f),0);
            rubber=Paint("Rubber",new Color(.044f,.058f,.066f),0);rope=Paint("Rope",new Color(.86f,.8f,.55f),0);
            meat=Paint("Bait",new Color(.82f,.42f,.36f),0);
            olive=Paint("Halibut",new Color(.2f,.21f,.14f),0);white=Paint("Belly",new Color(.9f,.89f,.82f),0);
            red=Paint("Stop",new Color(.93f,.038f,.02f));green=Paint("Running",new Color(.08f,.96f,.41f));

            // Pedestal, clamp, sheave and lever of the removable hauler.
            var block=LineRig.Hauler;Vector3 foot=block.Centre.U();foot.y=0;
            Box(iron,foot+Y*.03f,block.Size.X,.06f,block.Size.Z);
            NetRigView.Pipe(root,blue,foot+Y*.06f,foot+Y*.86f,.075f);
            Box(blue,foot+Y*.9f,.34f,.2f,.36f);
            Box(gold,new Vector3(-2.25f,1.01f,foot.z),.16f,.05f,.3f); // Clamp over the side rail.
            Vector3 roller=LineRig.Guide.U();
            NetRigView.Pipe(root,blue,foot+Y*.98f,roller-Y*.1f,.035f);
            wheel=NetRigView.Group(root,"Sheave",roller-Y*.02f);
            NetRigView.Pipe(wheel,iron,-Z*.05f,Z*.05f,.13f);
            NetRigView.Pipe(wheel,rubber,-Z*.018f,Z*.018f,.137f);
            for(int i=0;i<5;i++)
            {
                Vector3 n=Quaternion.AngleAxis(i*72,Z)*X; // Direction of this spoke.
                NetRigView.Pipe(wheel,gold,n*.03f+Z*.053f,n*.11f+Z*.053f,.012f);
            }
            Vector3 pivot=LineRig.Control.U();
            lever=NetRigView.Group(root,"Hauler lever",pivot);
            NetRigView.Pipe(lever,iron,Vector3.zero,Y*.2f,.014f);
            NetRigView.Pipe(lever,orange,Y*.16f,Y*.24f,.03f);
            NetRigView.Pipe(root,red,pivot+Z*.13f,pivot+Z*.13f+Y*.05f,.045f); // Emergency stop.
            lamp=Box(gold,pivot-Z*.12f+Y*.02f,.08f,.04f,.06f).GetComponent<Renderer>();
            Vector3 horn=LineRig.Cleat.U();
            NetRigView.Pipe(root,iron,horn-Y*.12f,horn,.022f);
            NetRigView.Pipe(root,iron,horn-Z*.11f,horn+Z*.11f,.018f);
            // Two open tubs with a coil of line in each.
            foreach(var tub in new[]{LineRig.TubA,LineRig.TubB})
            {
                Vector3 mid=tub.Centre.U();mid.y=0;float size=tub.Size.X,high=tub.Size.Y;
                Box(rubber,mid+Y*.02f,size,.04f,size);
                for(int s=-1;s<=1;s+=2)
                {
                    Box(blue,mid+Y*(high/2)+X*(s*(size/2-.02f)),.04f,high,size);
                    Box(blue,mid+Y*(high/2)+Z*(s*(size/2-.02f)),size-.08f,high,.04f);
                }
                for(int i=0;i<3;i++)NetRigView.Pipe(root,rope,mid+Y*(.06f+i*.09f),mid+Y*(.13f+i*.09f),.2f-.015f*i);
            }
            // The model's float sits .32 m up, and its flag must point along +X.
            floatA=NetRigView.Group(root,"First marker",Vector3.zero);
            view.AddGear("FlagBuoy",floatA,-Y*.32f,180);
            // The white-flagged marker keeps its simple shapes until its model is approved.
            floatB=NetRigView.Group(root,"Second marker",Vector3.zero);
            NetRigView.Part(floatB,PrimitiveType.Sphere,orange,Y*.05f,new Vector3(.4f,.5f,.4f));
            NetRigView.Pipe(floatB,iron,Y*.25f,Y*1.3f,.014f);
            NetRigView.Part(floatB,PrimitiveType.Cube,white,Y*1.15f+X*.14f,new Vector3(.28f,.2f,.02f));
            Transform Weight(string name)
            {
                var t=NetRigView.Group(root,name,Vector3.zero);
                NetRigView.Pipe(t,iron,-Y*.15f,Y*.15f,.06f);NetRigView.Pipe(t,gold,Y*.15f,Y*.19f,.02f);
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
                cod[i]=Cod();
                halibut[i]=Fish("Halibut",olive,1.1f,.48f,.09f);
            }
            for(int i=0;i<boxes.Length;i++)
            {
                boxes[i]=NetRigView.Group(root,"Longline box "+(i+1),Deck.Pad(5-i).U());
                NetRigView.Part(boxes[i],PrimitiveType.Cube,blue,Y*.15f,new Vector3(.62f,.3f,.4f));
                NetRigView.Part(boxes[i],PrimitiveType.Cube,white,Y*.315f,new Vector3(.64f,.03f,.42f));
            }
            for(int i=0;i<ropes.Length;i++)
            {
                var l=ropes[i]=NetRigView.Group(root,"Rope",Vector3.zero).gameObject.AddComponent<LineRenderer>();
                l.useWorldSpace=true;l.positionCount=Bends;l.sharedMaterial=rope;l.numCapVertices=2;
                l.generateLightingData=true;l.shadowCastingMode=ShadowCastingMode.Off;
            }
            motor=Sound(true);cue=Sound(false);
            motor.clip=Resources.Load<AudioClip>("DeckAudio/Winch");if(motor.clip)motor.Play();
            Rods(false);
        }
        // Detailed cod lying on its side, nose along +X.
        Transform Cod()
        {
            const float size=1.5f;            // The model is .48 m long. A line-caught cod is .72 m.
            var t=NetRigView.Group(root,"Cod",Vector3.zero);
            var body=view.AddGear("PackingCod",t,-Y*(.0375f*size),90); // Down by half its thickness, so it sits on the middle.
            if(body)body.localScale=Vector3.one*size;
            t.gameObject.SetActive(false);return t;
        }
        // Nose points along +X. length, wide, thick: metres.
        Transform Fish(string name,Material skin,float length,float wide,float thick)
        {
            var t=NetRigView.Group(root,name,Vector3.zero);
            NetRigView.Part(t,PrimitiveType.Sphere,skin,Vector3.zero,new Vector3(length*.86f,thick,wide));
            NetRigView.Part(t,PrimitiveType.Sphere,white,-Y*(thick*.12f),new Vector3(length*.8f,thick*.9f,wide*.92f));
            var tail=NetRigView.Part(t,PrimitiveType.Cube,skin,-X*(length*.46f),new Vector3(.13f,.014f,.13f));
            tail.localRotation=Quaternion.Euler(0,45,0);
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
        public Vector3 LeverGrip=>lever.TransformPoint(Y*.2f);
        public Vector3 RailGrip=>hull.TransformPoint(LineRig.Cleat.U()+Z*.05f);
        public void Hide()
        {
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
            var clip=Resources.Load<AudioClip>("DeckAudio/"+(call switch{Call.Snag=>"Block",Call.Stop=>"Block",Call.Cross=>"Rigging",
                Call.Fish=>"Fish0",Call.Splash=>"Spray",Call.Secure=>"Slap1",Call.Power=>"Shift",_=>"Latch"}));
            if(clip)cue.PlayOneShot(clip,volume);
        }
        static void Lay(Transform t,Vector3 at,Quaternion facing){t.gameObject.SetActive(true);t.SetPositionAndRotation(at,facing);}

        // seen kit state, blended world, this player's id, their camera, and the gear volume from 0 to 1.
        public void Show(KitPacket kit,in Snapshot world,ulong me,Transform eye,float volume)
        {
            var s=kit.Line;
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
            if(s.Handler!=0)
            {
                var grip=D(s.GripPoint(s.Handler)); // Marker in a deckhand's hands.
                if(s.Phase==EndPhase.HeldA)buoyA=grip;else buoyB=grip;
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
            Lay(floatA,buoyA,outA?upright:hull.rotation);Lay(floatB,buoyB,outB?upright:hull.rotation);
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
            float half=h.Kind==Species.Cod?.36f:.55f;        // Half the fish's length in metres.
            switch(h.Cargo)
            {
                case Cargo.None:
                    // The host knows every bite, but a fish shows only once it nears the surface.
                    if(h.Reserved && line.y>-1f)Lay(body,line-Y*(.45f+half),hang);
                    break;
                // Lifted fish lies on the side rail just aft of the hauler, where the deckhand can see it.
                case Cargo.Cradle when s.Stage==Stage.Supported:Lay(body,hull.TransformPoint(new Vector3(-2.25f,h.Kind==Species.Cod?1.065f:1.045f,-2.75f-half)),hull.rotation*Quaternion.Euler(0,90,0));break;
                case Cargo.Cradle:Lay(body,line-hull.up*(.2f+half),hang);break;
                case Cargo.Tray:Lay(body,hull.TransformPoint(LineRig.Control.U()+Y*.1f),hull.rotation*Quaternion.Euler(0,90,0));break;
                case Cargo.Table:Lay(body,hull.TransformPoint(IceStation.Opening.U()+Y*.1f),hull.rotation*Quaternion.Euler(0,90,0));break;
                case Cargo.Dropped:Lay(body,hull.TransformPoint(h.Drop.U()+Y*.07f),hull.rotation*Quaternion.Euler(0,37*i,0));break;
                case Cargo.Hands:
                    if(h.HeldBy<1 || h.HeldBy>6)break;
                    var who=world.At(h.HeldBy-1); // Crew member carrying it.
                    if(who.Id==me)Lay(body,eye.TransformPoint(new Vector3(0,-.42f,.72f)),eye.rotation*Quaternion.Euler(-18,0,0));
                    else
                    {
                        var facing=hull.rotation*Quaternion.Euler(0,who.Yaw,0);
                        Lay(body,hull.TransformPoint(who.Pos.U())+facing*new Vector3(0,1.05f,.46f),facing);
                    }
                    break;
            }
        }
    }
}
