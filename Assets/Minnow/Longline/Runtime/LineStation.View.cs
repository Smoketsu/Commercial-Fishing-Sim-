using UnityEngine;
using UnityEngine.InputSystem;
using V=System.Numerics.Vector3;
using U=UnityEngine.Vector3;
using Q=UnityEngine.Quaternion;
namespace Minnow.Longline
{
    public sealed partial class LineStation
    {
        Transform wheel,lever,sling,flagA,flagB,weightA,weightB,tool,needle,indicator,ring;
        Transform speedNeedle,loadNeedle,leadPointer;
        bool displayed;
        U foot;
        float travel;
        Transform Instrument(float x)
        {
            var face=Group(DeckRoot,"Helm repeater");
            face.localPosition=new U(x,1.81f,14.97f);face.localRotation=Q.Euler(28,0,0);
            Ball(face,U.zero,new U(.202f,.202f,.038f),Ink);
            for(int i=-4;i<=4;i++)
            {
                var r=Q.Euler(0,0,28*i);
                Shape(face,r*new U(0,.079f,-.016f),new U(.008f,.023f,.007f),i< -2?Orange:Light).localRotation=r;
            }
            var pivot=Group(face,"Needle");
            Shape(pivot,new U(0,.035f,-.025f),new U(.009f,.076f,.009f),Yellow);
            return pivot;
        }
        readonly Transform[] hooks=new Transform[16],pieces=new Transform[16],fish=new Transform[16],
            trayBait=new Transform[16],bodies=new Transform[7],hands=new Transform[2],wrists=new Transform[2];
        readonly Transform[][] spines=new Transform[16][];
        readonly Species[] skins=new Species[16];
        UnityEngine.Light fill;
        readonly Transform[,] fingers=new Transform[2,5];
        readonly LineRenderer[] cables=new LineRenderer[48];
        int lines;
        AudioSource motor,water,engine,click;
        bool under,watchingGear;
        static U U3(V v)=>new U(v.X,v.Y,v.Z);
        Transform Spawn(string name,Transform parent=null)
        {
            foreach(var part in Parts)if(part.name==name)return Instantiate(part,parent,false).transform;
            throw new System.InvalidOperationException(name);
        }
        Transform Shape(Transform root,U p,U size,Material mat,PrimitiveType type=PrimitiveType.Cube)
        {
            var go=GameObject.CreatePrimitive(type);Destroy(go.GetComponent<Collider>());
            go.transform.SetParent(root,false);go.transform.localPosition=p;go.transform.localScale=size;
            go.GetComponent<Renderer>().sharedMaterial=mat;return go.transform;
        }
        Transform Ball(Transform root,U p,U size,Material mat)=>Shape(root,p,size,mat,PrimitiveType.Sphere);
        Transform Group(Transform parent,string label)
        {var tr=new GameObject(label).transform;tr.SetParent(parent,false);return tr;}
        AudioSource Audio(string clip,bool loop,float volume,Transform point)
        {
            var a=point.gameObject.AddComponent<AudioSource>();
            a.spatialBlend=1;a.minDistance=2;a.maxDistance=30;a.volume=volume;a.loop=loop;
            a.clip=Resources.Load<AudioClip>("DeckAudio/"+clip);if(loop&&a.clip)a.Play();return a;
        }
        void Cue(Call call)
        {
            string name=call switch{Call.Snag=>"Groan",Call.Cross=>"Groan",Call.Fish=>"Fish0",Call.Seat=>"Latch",
                Call.Secure=>"Slap1",Call.Power=>"Shift",Call.Rescue=>"Splash",Call.Splash=>"Splash",Call.Stop=>"Clunk",_=>"Latch"};
            var clip=Resources.Load<AudioClip>("DeckAudio/"+name);if(clip)click.PlayOneShot(clip);
        }
        void Assemble()
        {
            MakeSea();
            if(WetVolume)fill=WetVolume.GetComponent<UnityEngine.Light>();
            speedNeedle=Instrument(-1.12f);loadNeedle=Instrument(-.85f);leadPointer=Instrument(-.58f);
            wheel=Spawn("Wheel",DeckRoot);wheel.localPosition=new U(-2.69f,1.22f,5.22f);
            // All of these stand on the control box, whose roof is 1.105 m above the deck.
            lever=Spawn("Lever",DeckRoot);lever.localPosition=new U(-1.58f,1.22f,4.69f);
            Shape(DeckRoot,new U(-1.56f,1.112f,4.82f),new U(.052f,.007f,.052f),Metal,PrimitiveType.Cylinder);
            indicator=Ball(DeckRoot,new U(-1.56f,1.122f,4.82f),U.one*.042f,Yellow);
            // Line load dial facing the crew: metal case, pale face, orange pointer.
            var face=Q.Euler(0,0,90);                            // turns a flat disc upright
            Shape(DeckRoot,new U(-1.55f,1.154f,4.58f),new U(.1f,.012f,.1f),Metal,PrimitiveType.Cylinder).localRotation=face;
            Shape(DeckRoot,new U(-1.544f,1.154f,4.58f),new U(.086f,.01f,.086f),Light,PrimitiveType.Cylinder).localRotation=face;
            needle=Shape(DeckRoot,new U(-1.532f,1.154f,4.58f),new U(.005f,.072f,.008f),Orange);
            ring=Ball(DeckRoot,new U(1.7f,1,.2f),new U(.52f,.07f,.52f),Orange);
            sling=Spawn("Sling",DeckRoot);
            flagA=Spawn("A");flagB=Spawn("B");weightA=Spawn("Weight");weightB=Spawn("Weight");
            Shape(DeckRoot,U3(Set.Cleat)-U.up*.08f,new U(.09f,.17f,.09f),Metal);
            Shape(DeckRoot,U3(Set.Cleat),new U(.075f,.045f,.32f),Metal);
            tool=Shape(DeckRoot,U.zero,new U(.033f,.033f,1),Metal);
            for(int i=0;i<16;i++)
            {
                hooks[i]=Spawn("Hook");pieces[i]=Ball(null,U.zero,new U(.049f,.05f,.061f),Bait);
                trayBait[i]=Shape(DeckRoot,new U(-2.15f+.078f*(i%4),.945f+.027f*(i/8),5.145f+.062f*(i/4)),new U(.067f,.04f,.05f),Bait);
            }
            for(int j=0;j<2;j++)
            {
                var g=hands[j]=Group(DeckRoot,"Glove");Ball(g,U.zero,new U(.116f,.072f,.148f),Yellow);
                for(int k=0;k<5;k++)fingers[j,k]=Ball(g,new U((k-1.7f)*.024f,0,k==4?.021f:.076f),new U(.026f,.033f,.092f),Ink);
                wrists[j]=Ball(DeckRoot,U.zero,U.one,Orange);
            }
            for(int i=1;i<=6;i++)
            {
                var b=bodies[i]=Group(DeckRoot,"Crew "+i);
                restingArms[i]=Group(b,"Resting arms");
                Ball(b,U.up*1.07f,new U(.51f,.84f,.38f),Orange);
                Ball(b,U.up*1.56f,new U(.32f,.38f,.32f),Yellow);
                Ball(b,U.up*1.69f,new U(.35f,.24f,.35f),Ink);
                for(int j=-1;j<=1;j+=2)
                {
                    Ball(b,new U(.11f*j,.45f,0),new U(.19f,.99f,.24f),Ink);
                    Ball(restingArms[i],new U(.25f*j,1.14f,.16f),new U(.15f,.52f,.18f),Orange).localRotation=Q.Euler(-46,0,0);
                    Ball(restingArms[i],new U(.24f*j,1,.36f),U.one*.14f,Yellow);
                }
            }
            for(int i=0;i<cables.Length;i++)
            {
                var l=cables[i]=Group(null,"Working span").gameObject.AddComponent<LineRenderer>();
                l.generateLightingData=true;l.useWorldSpace=true;l.positionCount=9;l.sharedMaterial=Yellow;l.numCapVertices=2;
            }
            motor=Audio("WinchRun",true,0,wheel);water=Audio("Water",true,.21f,DeckRoot);
            engine=Audio("Exhaust",true,.18f,DeckRoot);click=Audio("Latch",false,.9f,wheel);
            MountHauler();
            BuildRackHands();
        }
        void Span(U a,U b,float sag,float width=.018f)
        {
            if(lines==cables.Length)return;
            var l=cables[lines++];l.enabled=true;l.widthMultiplier=width;
            for(int j=0;j<=8;j++)
            {
                float u=j/8f;
                l.SetPosition(j,U.Lerp(a,b,u)-U.up*(4*u*(1-u)*sag));
            }
        }
        static void Bar(Transform t,U a,U b,float w)
        {
            t.position=(a+b)*.5f;if((b-a).sqrMagnitude>1e-9f)t.rotation=Q.LookRotation((b-a).normalized);
            t.localScale=new U(w,w,(b-a).magnitude);
        }
        U D(U p)=>DeckRoot.TransformPoint(p);
        void Hands(float time)
        {
            var c=Self;float elapsed=c.Gesture==Act.None?1:(S.Tick-c.GestureTick)*.02f;
            bool bait=c.Gesture>=Act.Take&&c.Gesture<=Act.Park;
            U goal=U3(S.Slot(Mathf.Clamp(c.GestureSlot,0,S.Hooks.Length-1)))+new U(.07f,.17f,0);
            if(c.Gesture==Act.Take)goal=new U(-1.98f,1.02f,5.24f);
            else if(c.Gesture==Act.Lay||c.Gesture==Act.Ice)goal=U3(Set.Table)+U.up*.18f;
            else if(!bait)goal=U3(Set.Control)+U.up*.21f;
            for(int j=0;j<2;j++)
            {
                var h=hands[j];bool show=!watchingGear&&!under&&!tracking&&!(exterior&&S.Pilot==Me)&&!c.Swim;
                h.gameObject.SetActive(show);wrists[j].gameObject.SetActive(show);if(!show)continue;
                int dir=j==0?-1:1;
                var idle=Eyes.transform.TransformPoint(new U(dir*.193f,-.205f,.417f));
                float reach=elapsed<.48f?Mathf.Sin(Mathf.PI*elapsed/.48f):0;
                if(c.Target!=0)reach=Mathf.Max(.8f,reach);
                if(j==1&&S.Driver==Me&&(S.Stage==Stage.Haul||S.Recovering)&&nearRail&&!exterior)
                {
                    goal=lever.localPosition+lever.localRotation*U.up*.131f+
                        new U(.031f,-.012f+.013f*blow,.014f*cross);
                    reach=1;
                }
                if(S.Recovering&&nearRail&&S.Recovery==RecoveryPhase.Hooked)
                {
                    float pull=Mathf.SmoothStep(0,1,Mathf.Clamp01((S.Tick-S.StrokeTick)/21f));
                    goal=U3(Set.Control)+new U(-.44f+.39f*pull-.2f*j,.4f+.07f*pull,.13f*j);
                    reach=1;
                }
                else if(S.Recovering&&c.Gesture==Act.Belay)goal=U3(Set.Cleat);
                else if(S.Handler==Me)
                {
                    goal=U3(S.GripPoint(Me))+new U(.018f,.06f,dir*.074f);
                    reach=Mathf.Clamp01((S.Tick-S.PhaseTick)/8f);
                }
                else if((c.Gesture==Act.ReleaseA||c.Gesture==Act.ReleaseB)&&elapsed<.42f)
                {
                    float u=elapsed/.42f;
                    goal=U3(c.Pos)+new U(-.47f-.37f*Mathf.Sin(u*Mathf.PI),1.24f+.23f*Mathf.Sin(u*Mathf.PI),-.05f);
                    reach=1-u*u;
                }
                else if(S.Crossed>0&&S.Lifted&&nearRail&&c.Gesture==Act.LiftLead)
                {
                    goal=U3(S.Slot(S.Crossed-1))+new U(.085f,.26f,0);reach=1;
                }
                if(V.Distance(c.Pos,Set.Control)>2.5f&&c.Gesture!=Act.Lay)reach=0;
                bool grip=j==1&&S.Driver==Me&&(S.Stage==Stage.Haul||S.Recovering)&&nearRail&&!exterior;
                h.position=U.Lerp(idle,D(goal)+Eyes.transform.right*(grip?0:dir*.079f),reach);
                h.rotation=Eyes.transform.rotation*Q.Euler(7,-dir*(15+reach*39),dir*19);
                for(int k=0;k<5;k++)fingers[j,k].localRotation=Q.Euler(16+reach*53,k==4?-33:0,0);
                Bar(wrists[j],Eyes.transform.TransformPoint(new U(dir*.275f,-.37f,.045f)),h.position,.118f);
            }
        }
        void ShowFish(Hook h,int i,float time)
        {
            bool visible=h.Kind!=0&&(h.Reserved||h.Cargo>=Cargo.Cradle&&h.Cargo<=Cargo.Table||h.Cargo==Cargo.Dropped);
            if(!visible||!FollowRig){HideFish(i);return;}
            bool flat=h.Kind==Species.Halibut;
            if(!fish[i]||skins[i]!=h.Kind)
            {
                if(fish[i])Destroy(fish[i].gameObject);
                // Clone the 1.8 skinned renderer and its bone hierarchy only on reveal.
                var skin=Instantiate(FollowRig.Fish[flat?2:1],transform);
                skin.enabled=true;
                fish[i]=skin.transform;
                spines[i]=skin.bones;
                skins[i]=h.Kind;
            }
            var root=fish[i];
            root.gameObject.SetActive(true);
            float length=flat?1.23f:.76f;
            var rotation=DeckRoot.rotation*Q.Euler(0,90,0);
            var center=sling.position+U.up*.17f;
            if(h.Cargo==Cargo.Table)center=D(U3(Set.Table)+new U(.38f,.15f,0));
            if(h.Cargo==Cargo.Dropped)center=D(U3(h.Drop)+U.up*.13f);
            if(h.Cargo==Cargo.Hands)
            {
                var c=S.Crew[h.HeldBy];
                var turn=Q.Euler(0,c.Yaw,0);
                rotation=DeckRoot.rotation*turn;
                center=D(U3(c.Pos)+turn*new U(0,1.22f,.56f));
            }
            var mouth=center-rotation*U.right*(length*.46f);
            if(h.Reserved&&S.Stage==Stage.Haul)mouth=U3(h.P)+U.down*.26f;
            root.SetPositionAndRotation(mouth,rotation);
            root.localScale=U.one*length;
            var pose=new BottomWatch.Pose{Flat=flat,Phase=time*(flat?7:12),Beat=h.Reserved?.94f:.36f,Jaw=.12f};
            BottomCamera.Animate(spines[i],pose);
        }
        void HideFish(int i){if(fish[i])fish[i].gameObject.SetActive(false);}
        bool tracking;
        int lastShot=-1;
        U followPosition,followTarget;
        static int Focus(Set gear)
        {
            // Stay with the landing until the fish leaves the tray.
            var tray=gear.At(Cargo.Tray)??gear.At(Cargo.Hands)??gear.At(Cargo.Table);
            if(tray!=null)return tray.Id-1;
            if(gear.Stage==Stage.Soak)return gear.Tick<403?0:gear.Tick<695?1:5;
            return Mathf.Clamp(gear.Next,0,5);
        }
        void FollowCatch(Set gear)
        {
            var h=gear.Hooks[Focus(gear)];
            var pose=BottomWatch.See(h);
            float alongside=HaulView.Alongside(gear,h);
            var target=U3(HaulView.Jaw(gear,h))+U.Lerp(U.right,-DeckRoot.forward,alongside)*(.43f*pose.Length);
            if(pose.Visible&&!h.Reserved)target+=(U3(pose.Mouth)-U3(h.Branch.Eye))*.38f;
            target.y-=h.Branch.Lift*pose.Length*.26f;
            bool deck=HaulView.OnDeck(gear,h);
            // Frame empty returns at the working roller, not a submerged bare hook.
            if(deck)
            {
                target=sling.position+U.up*.16f;
                if(h.Cargo==Cargo.Hands)target=D(U3(gear.Crew[h.HeldBy].Pos)+U.up*1.15f);
                if(h.Cargo==Cargo.Table)target=D(U3(Set.Table)+U.up*.15f);
            }
            var offset=h.Id==6?new U(-.55f,1.36f,2.12f):new U(-.32f,.66f,1.93f);
            // Rise outboard of the port roller before looking down into the cradle.
            float lift=Mathf.SmoothStep(0,1,Mathf.InverseLerp(-4,1,target.y));
            offset=U.Lerp(offset,DeckRoot.TransformDirection(new U(-2.35f,1.64f,-1.28f)),lift);
            // Keep the lens close to jaw height at the waterline so the opaque
            // practice surface cannot hide the ascent for the last two metres.
            float crossing=Mathf.Clamp01(1.45f-Mathf.Abs(target.y));
            offset.y=Mathf.Lerp(offset.y,.08f,crossing);
            if(deck)offset=DeckRoot.TransformDirection(new U(-1.4f,2.15f,-2.3f));
            // Reframe a new hook immediately. Interpolating between widely separated
            // hooks would drive the camera straight through the ship.
            int shot=Focus(gear);
            float blend=ready&&followPosition!=U.zero&&shot==lastShot?1-Mathf.Exp(-Time.deltaTime*10):1;
            lastShot=shot;
            followPosition=U.Lerp(followPosition,target+offset,blend);
            followTarget=U.Lerp(followTarget,target,blend);
            var local=DeckRoot.InverseTransformPoint(followPosition);
            followPosition=D(U3(HaulView.Lens(new V(local.x,local.y,local.z))));
            Eyes.transform.position=followPosition;
            Eyes.transform.LookAt(followTarget);
            Eyes.fieldOfView=Mathf.Lerp(43,53,lift);
            sampler.Time=gear.Tick*Set.Dt;
            under=followPosition.y<sampler.Height(new V(followPosition.x,0,followPosition.z));
        }

        void LateUpdate()
        {
            bool rig=Local&&S!=null&&LiveRig;
            if(FollowRig&&FollowRig.gameObject.activeSelf!=rig)FollowRig.gameObject.SetActive(rig);
            if(!Local||S==null)
            {
                if(WetVolume)WetVolume.weight=0;
                if(fill)fill.enabled=false;
                return;
            }
            tracking=rig&&follow&&!Self.Swim&&S.Pilot!=Me;
            var s=S;float time=s.Tick*.02f;var q=s.Hull.Rotation;
            var targetPose=new Q(q.X,q.Y,q.Z,q.W);
            float blend=displayed?1-Mathf.Exp(-21*Time.deltaTime):1;
            DeckRoot.SetPositionAndRotation(U.Lerp(DeckRoot.position,U3(s.Hull.Origin),blend),Q.Slerp(DeckRoot.rotation,targetPose,blend));
            foot=U.Lerp(foot,U3(Self.Pos),blend);
            if(!displayed)travel=s.WheelTravel;
            displayed=true;
            speedNeedle.localRotation=Q.Euler(0,0,111-Mathf.Abs(view.Speed)*53);
            DriveInstruments(s,blend);
            leadPointer.localRotation=Q.Euler(0,0,95*s.Side);
            var c=Self;var eyes=Eyes.transform;
            bool watch=setTest!=null?setTest.Follow:Keyboard.current!=null&&Keyboard.current.uKey.isPressed;
            watchingGear=under=watch&&s.Released>0;
            if(s.Pilot!=Me)exterior=false;
            eyes.position=D(foot+U.up*(c.Duck?1.09f:1.62f));
            eyes.rotation=Q.Euler(pitch,view.Course+yaw,0);
            if(exterior){eyes.position=D(new U(-10,7,-5));eyes.LookAt(D(new U(-1,0,8)));}
            if(under)
            {
                var subject=s.PhysicalDeployment&&s.Stage<=Stage.Soak?
                    s.Hooks[setTest!=null&&s.Stage==Stage.Setting?1:s.Released-1]:s.Current??s.Hooks[0];
                var point=U3(s.Recovering?s.WorkingAnchor:subject.P);
                eyes.position=point+new U(-1.6f,.72f,1.34f);eyes.LookAt(point);
                if(s.PhysicalDeployment)under=eyes.position.y<sampler.Height(subject.P);
            }
            if(c.Swim){eyes.position=D(new U(2.62f,-.91f,-1.2f));eyes.LookAt(D(U3(Set.Ring)));}
            Eyes.fieldOfView=73;
            if(tracking)FollowCatch(Host.Gear);else lastShot=-1;
            if(WetVolume)WetVolume.weight=Mathf.MoveTowards(WetVolume.weight,under?1:0,Time.deltaTime*6);
            if(fill)fill.enabled=under;
            Surface(time,D(U3(Set.Guide)));
            for(int j=1;j<=6;j++)
            {
                var person=s.Crew[j];var b=bodies[j];
                b.gameObject.SetActive(person.Online&&(j!=Me||exterior||tracking));
                b.localPosition=person.Swim?new U(2.6f,-2.61f,-1.35f):U.Lerp(b.localPosition,U3(person.Pos),blend);
                b.localRotation=Q.Euler(0,person.Yaw,0);b.localScale=new U(1,person.Duck?.74f:1,1);
            }
            Hands(time);
            travel+=(s.WheelTravel-travel)*blend;
            wheel.localRotation=Q.Euler(0,0,travel*298);
            indicator.GetComponent<Renderer>().sharedMaterial=s.Estop||s.Snagged||s.Crossed!=0?Orange:s.Drive==Drive.Brake?Yellow:Green;
            needle.localRotation=Q.Euler(s.Load*.016f-59,0,0);
            engine.pitch=.76f+Mathf.Abs(view.Speed)*.09f;
            var guide=D(U3(Set.Guide));lines=0;
            var home=new U(-2.04f,1.1f,5.23f);
            sling.localPosition=U.MoveTowards(sling.localPosition==U.zero?home:sling.localPosition,
                (s.Stage==Stage.Rail||rig&&s.Stage==Stage.Haul&&s.Left<1.8f)?new U(-3.56f,1.23f,5.22f):home,Time.deltaTime*2.7f);
            if(rig)FollowRig.RenderGear(Host.Gear,Focus(Host.Gear),sling);
            bool afloat=s.Stage>=Stage.Setting&&s.Stage<Stage.Done;
            bool attached=s.Stage>=Stage.Picked&&s.Stage<Stage.Done;
            flagA.gameObject.SetActive(afloat&&(!attached?s.FromB||!s.Cut:s.FromB&&!s.Cut));
            flagB.gameObject.SetActive(afloat&&s.Stage!=Stage.Setting&&(!attached?!s.FromB||!s.Cut:!s.FromB&&!s.Cut));
            flagA.position=U3(s.A);flagB.position=U3(s.B);
            weightA.gameObject.SetActive(flagA.gameObject.activeSelf);weightB.gameObject.SetActive(flagB.gameObject.activeSelf);
            weightA.position=U3(s.A)-U.up*(view.Mode==Drill.Seabed?BottomWatch.Depth:Mathf.Min(time*1.8f,Set.Depth(s.A)));
            weightB.position=U3(s.B)-U.up*(view.Mode==Drill.Seabed?BottomWatch.Depth:Set.Depth(s.B));
            if(s.PhysicalDeployment)
            {
                if(s.Stage<=Stage.Setting)
                {
                    bool second=s.Phase>=EndPhase.Paying;
                    flagA.gameObject.SetActive(true);weightA.gameObject.SetActive(true);
                    flagB.gameObject.SetActive(second);weightB.gameObject.SetActive(second);
                    U grip=s.Handler>0?D(U3(s.GripPoint(s.Handler))):D(new U(-2.05f,.83f,5.99f));
                    if(s.Phase<EndPhase.CastA)flagA.position=grip;
                    if(s.Phase<EndPhase.CastB)flagB.position=grip;
                }
                weightA.position=s.Phase>=EndPhase.LeadDown?U3(s.AnchorA):D(new U(-3.42f,1.25f,5.22f));
                weightB.position=s.TailOut?U3(s.AnchorB):D(new U(-3.36f,1.25f,5.46f));
            }
            else if(s.Stage==Stage.Rack||s.Stage==Stage.Setting)
            {
                var buoy=s.Stage==Stage.Rack?flagA:flagB;var sinker=s.Stage==Stage.Rack?weightA:weightB;
                buoy.gameObject.SetActive(true);sinker.gameObject.SetActive(true);
                bool launch=s.Stage==Stage.Rack?s.Armed:s.Released>0&&s.Drive==Drive.Brake;
                buoy.position=D(launch?new U(-3.44f,1.66f,5.22f):new U(-2.63f,.45f,5.82f));
                sinker.position=buoy.position-DeckRoot.forward*.21f-U.up*.22f;
            }
            if(s.Recovering)
            {
                var buoy=s.FromB?flagB:flagA;
                var weight=s.FromB?weightB:weightA;
                buoy.gameObject.SetActive(true);weight.gameObject.SetActive(true);
                if(s.Recovery>=RecoveryPhase.Belayed)
                {
                    Span(buoy.position,guide,.095f);
                    Span(guide,weight.position,.05f+Mathf.Min(.33f,s.Slack*.24f));
                }
                else Span(buoy.position,weight.position,.05f);
            }
            if(weightA.gameObject.activeSelf&&(!s.Recovering||s.FromB))Span(flagA.position,weightA.position,.03f);
            if(weightB.gameObject.activeSelf&&(!s.Recovering||!s.FromB))Span(flagB.position,weightB.position,.03f);
            var aim=(s.Recovering?s.FromB:aimedB)?flagB:flagA;
            tool.gameObject.SetActive(nearRail&&(s.Stage==Stage.Soak&&U.Distance(aim.position,guide)<4.8f||
                s.Recovering&&s.Recovery<=RecoveryPhase.AtRail));
            if(tool.gameObject.activeSelf)Bar(tool,D(U3(Set.Control)+U.up*.46f),aim.position+U.up*.28f,.04f);
            U prev=weightA.position;bool linked=weightA.gameObject.activeSelf;
            RunningLine(s.Recovering&&s.Recovery>=RecoveryPhase.Threaded||s.Stage==Stage.Setting&&!s.TailOut||s.Stage>=Stage.Haul&&s.Stage<=Stage.Supported);
            if(s.Stage==Stage.Haul)guide=D(Roller+U.forward*(.117f*cross));
            if(s.Stage==Stage.Setting&&s.Released==0)Span(weightA.position,guide,.16f);
            for(int i=0;i<16;i++)
            {
                bool exists=i<s.Hooks.Length&&s.Hooks[i].Place!=Place.Lost;
                hooks[i].gameObject.SetActive(exists);trayBait[i].gameObject.SetActive(i<s.Loose);
                if(!exists){HideFish(i);pieces[i].gameObject.SetActive(false);linked=false;continue;}
                var h=s.Hooks[i];if(h.Place!=Place.Sea)linked=false;var p=D(U3(s.Slot(i)));
                if(h.Place==Place.Sea)
                {
                    var point=U3(rig?Host.Gear.Hooks[i].P:h.P);
                    if(linked)Span(prev,point,view.Mode==Drill.Seabed?.008f:.075f);
                    linked=true;prev=point;
                    p=point+new U(.22f+.04f*Mathf.Sin(time*2+i),-.08f,.07f);
                    if(s.PhysicalDeployment&&s.Stage<=Stage.Soak)
                    {
                        float swing=Mathf.Clamp01((-point.y+2.6f)*.35f);
                        p=point+new U(-.22f-.25f*swing,-.14f-.42f*swing,.14f*Mathf.Sin(time*2+i));
                        p.y=Mathf.Max(p.y,-Set.Depth(new V(p.x,0,p.z))+.06f);
                    }
                    if(h==s.Current&&s.Stage>=Stage.Rail)p=sling.position+DeckRoot.forward*.35f+U.up*.15f;
                    if(!rig)Span(point,p+U.up*.11f,.045f,.007f);
                    else hooks[i].gameObject.SetActive(false);
                }
                else
                {
                    if(i==slot&&nearRail&&h.Claim==0)p+=U.up*.024f;
                    if(h.Claim>0)p+=DeckRoot.TransformVector(new U(.12f,.14f,0));
                    if(h.Place==Place.Returned)p+=DeckRoot.TransformVector(new U(-.15f,.06f,0));
                    if(i==s.Released&&s.Stage==Stage.Setting&&!s.TailOut)
                    {
                        float v=Mathf.Clamp01((s.Material/Set.Spacing-i-.68f)/.32f);var drum=D(Drum+U.up*.18f);
                        p=(v<.5f?U.Lerp(p,drum,2*v):U.Lerp(drum,guide,2*v-1))+U.up*.12f*Mathf.Sin(v*Mathf.PI);
                    }
                    if(s.Crossed>0&&(i==s.Crossed||i==s.Crossed-1))p+=DeckRoot.forward*(i==s.Crossed?-.085f:.085f)+U.up*(s.Lifted?.26f:.09f);
                }
                hooks[i].position=p;hooks[i].rotation=DeckRoot.rotation;
                pieces[i].gameObject.SetActive(h.Bait||Self.Portion&&i==slot);
                pieces[i].rotation=DeckRoot.rotation;
                pieces[i].position=h.Bait?p+DeckRoot.TransformVector(h.Step==Set.Shallow?new U(0,.052f,.044f):new U(0,.023f,.031f)):hands[0].position+hands[0].forward*.08f;
                if(rig&&h.Place==Place.Sea)pieces[i].gameObject.SetActive(false);
                if(rig&&(i==1||i==2||i==5)&&(h.Place==Place.Sea||h.Cargo==Cargo.Tray))
                    HideFish(i);
                else ShowFish(h,i,time);
            }
            if(s.Released>0&&s.Stage==Stage.Setting&&!s.TailOut)Span(U3(s.Hooks[s.Released-1].P),guide,.08f+s.Slack*.3f);
            if((s.Stage!=Stage.Setting||s.TailOut)&&s.Released>0&&weightB.gameObject.activeSelf&&s.Hooks[s.Released-1].Place==Place.Sea)Span(U3(s.Hooks[s.Released-1].P),weightB.position,view.Mode==Drill.Seabed?.008f:.1f);
            if(attached&&!s.Recovering&&s.Current!=null)Span(guide,U3(rig&&Host.Gear.Current!=null?Host.Gear.Current.P:s.Current.P),Mathf.Min(2,s.Slack*.58f));
            if(s.Overboard>0&&s.Crew[s.Overboard].Ring){ring.localPosition=new U(2.6f,-1,-1.35f);Span(D(U3(Set.Ring)),ring.position,.15f);}
            else ring.localPosition=U3(Set.Ring);
            RackView();
            for(int i=lines;i<cables.Length;i++)cables[i].enabled=false;
        }
    }
}
