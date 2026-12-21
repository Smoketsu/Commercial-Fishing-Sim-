using UnityEngine;
using Unity.Netcode;
using Unity.Netcode.Transports.UTP;
using UnityEngine.InputSystem;
using V=System.Numerics.Vector3;
using U=UnityEngine.Vector3;
namespace Minnow.Longline
{
    public sealed partial class LineStation:MonoBehaviour
    {
        public static LineStation Active;
        public NetworkManager Net;
        public UnityTransport Transport;
        public Camera Eyes;
        public BottomCamera FollowRig;
        public UnityEngine.Rendering.Volume WetVolume;
        bool ready,follow;
        bool LiveRig=>Net.IsHost&&Host!=null&&Host.Mode==Drill.Seabed&&FollowRig;
        public Transform DeckRoot;
        public Transform SeaTile;
        public GameObject[] Parts;
        public Material Metal,Orange,Yellow,Ink,Bait,Light,Green;
        public LinePeer Local;
        public Trial Host {get;private set;}
        readonly LinePeer[] peers=new LinePeer[7];
        Packet.View view=new Packet.View();
        string address="127.0.0.1",notice="",trouble="";
        bool connecting;
        int epoch,serial,walk,slot,count=12,extra,observed,delay;
        float yaw=-90,pitch=32,hold,noticeEnd;
        bool exterior,chart,hud=true,nearRail,nearTable,nearWheel,aimedB,glide;
        Act next;
        Set S=>view.State;
        int Me=>view.Me;
        Hand Self=>S.Crew[Me];
        void Awake()
        {
            Active=this;Net.ConnectionApprovalCallback=Approve;
            Assemble();
        }
        void Approve(NetworkManager.ConnectionApprovalRequest req,NetworkManager.ConnectionApprovalResponse res)
        {
            res.Approved=Net.ConnectedClientsIds.Count<6;res.CreatePlayerObject=res.Approved;
            res.Pending=false;if(!res.Approved)res.Reason="All six longline seats are taken";
        }
        void Connect(int index,int draw=-1)
        {
            if(Net.IsListening||Net.ShutdownInProgress)return;
            if(index<0&&(!System.Net.IPAddress.TryParse(address,out var ip)||
                ip.AddressFamily!=System.Net.Sockets.AddressFamily.InterNetwork))
            {trouble="Enter the host IPv4 address.";return;}
            trouble="";connecting=true;
            previousStep=-1;releaseHook=false;awaiting=0;hold=0;
            ready=index!=(int)Drill.Seabed&&!(rackTest!=null&&serverRun);
            follow=index==(int)Drill.Seabed;Host=null;
            view=new Packet.View();Local=null;serial=walk=0;displayed=false;observed=0;
            Transport.SetConnectionData(index<0?address:"127.0.0.1",7786,script!=null?"127.0.0.1":"0.0.0.0");
            if(index>=0){Host=new Trial(++epoch,(Drill)index,index==(int)Drill.Read?(draw<0?Random.Range(0,3):draw):1607,count,extra);Host.Gear.PhysicalRack=true;
                Host.Gear.PhysicalDeployment=Host.Gear.Stage==Stage.Rack&&Host.Mode!=Drill.Harbor;
                if(!Net.StartHost())Fail("Could not host. Another program may be using port 7786.");}
            else if(!Net.StartClient())Fail("Could not start networking.");
        }
        void Fail(string message)
        {
            Exit();Host=null;trouble=message;
        }
#if UNITY_EDITOR
        void RecordPull(int draw)
        {
            if(Net.IsListening||Eyes.GetComponent<GameViewEvidence>())return;
            Connect((int)Drill.Read,draw);
            StartCoroutine(WaitForSeat(draw));
        }
        System.Collections.IEnumerator WaitForSeat(int draw)
        {
            var session=Host;
            double end=Time.realtimeSinceStartupAsDouble+12;
            while(Host==session&&Time.realtimeSinceStartupAsDouble<end)
            {
                if(Net.IsHost&&Local&&Local.IsSpawned&&S!=null&&S.Epoch==session.Gear.Epoch)
                {
                    GameViewEvidence.Begin(Eyes,"pull-"+draw,()=>Local&&Host==session?S:null,()=>
                    {
                        if(Local&&Local.IsSpawned&&S.Stage==Stage.Haul&&S.Drive==Drive.Brake&&!S.Snagged)
                            Send(Act.Slow);
                    });
                    yield break;
                }
                yield return null;
            }
            Debug.LogWarning("Capture skipped. No local seat in the requested session.");
        }
#endif
        public void Register(LinePeer peer)
        {
            for(int i=1;i<=6;i++)if(!peers[i])
            {
                peer.Seat=i;peers[i]=peer;Host.JoinDeck(i);return;
            }
        }
        public void Remove(LinePeer peer)
        {
            if(peer==Local){Local=null;Silence();}
            int id=peer.Seat;if(id<=0||peers[id]!=peer)return;
            Host?.Gear.Leave(id);peers[id]=null;
        }
        void Exit()
        {
            connecting=false;Silence();Host?.Gear.Finish();if(Net.IsListening)Net.Shutdown();
            Local=null;Unlock();
        }
        void OnDestroy(){if(Active==this){Host?.Gear.Finish();if(waves)Destroy(waves);if(bottom)Destroy(bottom);Active=null;Unlock();}}
        static void Unlock(){Cursor.visible=true;Cursor.lockState=CursorLockMode.None;}
        public void Receive(byte[] data)
        {
            bool first=S==null;
            bool wasPinned=!first&&S.Snagged;
            bool driving=!first&&S.Driver==Me;
            if(!view.Read(data))return;
            snapshotAt=Time.unscaledTime;
            if(!first&&!wasPinned&&S.Snagged&&rumble&&Application.isFocused&&
                (driving||((Self.Gesture==Act.Run||Self.Gesture==Act.Slow)&&S.Tick-Self.GestureTick<12)))
                stopUntil=snapshotAt+.12f;
            if(first)
            {
                yaw=Self.Yaw;pitch=Self.Pitch;slot=view.Mode==Drill.Baiting&&Me==2?6:0;exterior=false;
                Cursor.lockState=CursorLockMode.Locked;Cursor.visible=false;
            }
            serial=Mathf.Max(serial,Self.Seq);
            if(S.Event!=observed){observed=S.Event;if(!first)Cue(S.Call);notice=S.Call.ToString();noticeEnd=Time.time+2;}
        }
        void FixedUpdate()
        {
            if(!Net.IsServer||Host==null)return;
            if(ready)Host.Step();
            if(++delay%4!=0)return;
            for(int i=1;i<=6;i++)if(peers[i]&&peers[i].IsSpawned)
                peers[i].StateRpc(Packet.Write(Host,i));
        }
        internal void Work(int seat,int session,int revision,int lease,int seq,Act action,int index)
        {
            if(ready)Host.Command(seat,session,revision,lease,seq,action,index);
        }
        void Send(Act action,int index=-1)
        {
            if(action==Act.None)return;
            Local.WorkRpc(S.Epoch,S.Revision,Self.Lease,++serial,action,index<0?slot:index);
        }
        int Closest()
        {
            int who=0;float best=1.44f;
            for(int i=1;i<=6;i++)if(i!=Me&&S.Crew[i].Online)
            {float d=V.Distance(Self.Pos,S.Crew[i].Pos);if(d<best){best=d;who=i;}}
            return who;
        }
        bool HasDrop()
        {
            foreach(var h in S.Hooks)if(h.Cargo==Cargo.Dropped&&Set.InReach(Self.Pos,h.Drop))return true;
            return false;
        }
        Act Context()
        {
            var s=S;var c=Self;
            if(c.Swim||s.Stage==Stage.Closed)return Act.None;
            if(s.Overboard>0)return Set.InReach(c.Pos,Set.Ring)?s.Crew[s.Overboard].Ring?Act.Pull:Act.ThrowRing:Act.None;
            if(s.Pilot==Me||nearWheel)return Act.Helm;
            if(s.Carry(Me)!=null)return nearTable?Act.Lay:Act.None;
            if(nearTable&&s.At(Cargo.Table)!=null)return Act.Ice;
            if(HasDrop())return Act.LiftTray;
            if(!nearRail)return Act.None;
            if(s.Estop)return Act.Reset;
            if(c.Target!=0||c.Portion)return Prepare();
            if(s.PhysicalDeployment&&s.Stage<=Stage.Setting)
            {
                if(s.Handler!=0)return s.Handler!=Me?Act.None:s.Armed?Act.ReleaseA:Act.ReleaseB;
                if(s.Crossed>0)return s.Lifted?Act.Clear:Act.LiftLead;
                if(s.Stage==Stage.Setting)return s.Phase switch
                {
                    EndPhase.FloatA=>Act.Weight,
                    EndPhase.Paying=>s.Driver!=0?Act.Brake:s.Released==s.Hooks.Length?Act.Weight:Act.Run,
                    EndPhase.TailDown=>Act.ArmB,
                    _=>Act.None
                };
            }
            if(s.Crossed>0)return Act.Clear;
            if(s.Snagged)return s.Drive==Drive.Brake?Act.Test:Act.Brake;
            if(s.At(Cargo.Tray)!=null)return Act.LiftTray;
            switch(s.Stage)
            {
                case Stage.Rack:return s.Armed?Act.ReleaseA:s.Bare>0||s.Repairs>0?Prepare():Act.ArmA;
                case Stage.Setting:return s.Released==s.Hooks.Length?Act.ReleaseB:s.Driver==0?Act.Run:Act.Brake;
                case Stage.Soak:return aimedB?Act.PickB:Act.PickA;
                case Stage.Picked:return s.Recovering?s.RecoveryAction():Act.Thread;
                case Stage.Haul:return s.Driver==0?Act.Run:Act.Brake;
                case Stage.Rail:return s.Current.Reserved?Act.Support:Act.Unhook;
                case Stage.Supported:return Act.Unhook;
                case Stage.Tail:return Act.Stow;
                default:return Prepare();
            }
        }
        void Update()
        {
            if(script!=null){ScriptFrame();return;}
            var k=Keyboard.current;var m=Mouse.current;
            if(!Net.IsListening&&connecting)Fail("The host left or did not answer. "+Net.DisconnectReason);
            if(!Net.IsListening){Silence();if(Cursor.lockState==CursorLockMode.Locked)Unlock();return;}
            if(k==null||m==null)return;
            if(k.escapeKey.wasPressedThisFrame){Exit();return;}
            if(!Local||S==null||!Local.IsSpawned)return;
            if(Net.IsServer)
            {
                if(k.f6Key.wasPressedThisFrame)Host.Gear.Fall(Host.Gear.Crew[2].Online?2:1);
                if(k.f5Key.wasPressedThisFrame)Host.Gear.SwitchedOff=!Host.Gear.SwitchedOff;
                if(k.endKey.wasPressedThisFrame)Host.Gear.Finish();
            }
            var d=m.delta.ReadValue();
            if(!Application.isFocused)return;
            if(m.leftButton.wasPressedThisFrame){Cursor.lockState=CursorLockMode.Locked;Cursor.visible=false;}
            if(Working&&!glide&&(m.leftButton.isPressed||m.leftButton.wasReleasedThisFrame))
            {
                Stroke(m,d);d=Vector2.zero;
            }
            yaw=Mathf.DeltaAngle(0,yaw+d.x*.12f);pitch=Mathf.Clamp(pitch-d.y*.12f,-80,85);
            if(LiveRig)
            {
                if(k.vKey.wasPressedThisFrame)follow=!follow;
                if(!ready&&k.enterKey.wasPressedThisFrame)
                {
                    ready=true;
#if UNITY_EDITOR
                    GameViewEvidence.Begin(Eyes,"seabed-to-deck",()=>Local&&LiveRig?Host.Gear:null);
#endif
                }
            }
            if(k.f1Key.wasPressedThisFrame)hud=!hud;
            if(k.f8Key.wasPressedThisFrame)rumble=!rumble;
            if(k.f7Key.wasPressedThisFrame&&ready)
                GameViewEvidence.Toggle(Eyes,view.Mode==Drill.Baiting?"manual-rack-"+Me:"deck",()=>Local?S:null);
            if(k.cKey.wasPressedThisFrame)exterior=!exterior;
            if(k.tabKey.wasPressedThisFrame){glide=!glide;releaseHook=false;across=down=drift=0;}
            chart=k.nKey.isPressed;
            float x=(k.dKey.isPressed?1:0)-(k.aKey.isPressed?1:0),z=(k.wKey.isPressed?1:0)-(k.sKey.isPressed?1:0);
            if(Time.unscaledTime>=moveAt)
            {
                Local.WalkRpc(S.Epoch,Self.Lease,++walk,x,z,yaw,pitch,k.leftCtrlKey.isPressed);
                moveAt=Time.unscaledTime+.025f;
            }
            nearRail=Set.InReach(Self.Pos,Set.Control);
            nearTable=Set.InReach(Self.Pos,Set.Table);
            nearWheel=Set.InReach(Self.Pos,Set.Wheel);
            if(m.scroll.ReadValue().y!=0&&Self.Target==0)
                slot=(slot+(m.scroll.ReadValue().y>0?1:-1)+S.Hooks.Length)%S.Hooks.Length;
            if(Self.Target!=0)slot=Self.Target-1;
            else if(nearRail&&m.leftButton.wasPressedThisFrame&&pitch>14)
            {
                // Project the eye ray onto the top of the hook rail. Scroll selection remains a fallback.
                float h=(Self.Duck?1.09f:1.62f)-.96f;
                float distance=h/Mathf.Tan(pitch*Trial.Deg);
                var hit=Self.Pos+new V(Mathf.Sin(yaw*Trial.Deg),0,Mathf.Cos(yaw*Trial.Deg))*distance;
                if(Mathf.Abs(hit.X+1.69f)<.21f&&hit.Z>4.49f&&hit.Z<5.85f)
                    slot=Mathf.Clamp(Mathf.RoundToInt((hit.Z-4.57f)*(S.Hooks.Length-1)/1.2f),0,S.Hooks.Length-1);
            }
            aimedB=V.Distance(S.Hull.World(Set.Guide),S.B)<=V.Distance(S.Hull.World(Set.Guide),S.A);
            next=Context();
            if(k.qKey.isPressed&&nearRail&&k.tKey.wasPressedThisFrame)Send(Act.Steady);
            else if(k.kKey.wasPressedThisFrame)Send(Act.Emergency);
            else if(m.middleButton.wasPressedThisFrame)Send(Act.Ping);
            else if(k.hKey.wasPressedThisFrame&&Set.InReach(Self.Pos,Set.Selector))Send(Act.SelectPump,S.Priority?0:1);
            else if(k.gKey.wasPressedThisFrame)Send(Act.Drop);
            else if(k.pKey.wasPressedThisFrame)Send(Act.Pass,Closest());
            else if(k.lKey.wasPressedThisFrame)Send(Act.Gloves);
            else if(k.eKey.wasPressedThisFrame)Send(next);
            else if(S.Handler==Me&&m.leftButton.wasReleasedThisFrame)Send(next);
            else if(nearRail&&m.leftButton.wasPressedThisFrame&&(next==Act.PickA||next==Act.PickB||
                next==Act.Draw||next==Act.Belay||next==Act.Thread||next==Act.StowWeight))Send(next);
            else if(nearRail&&m.leftButton.wasPressedThisFrame&&(next==Act.ArmA||next==Act.ArmB||
                next==Act.Weight||next==Act.LiftLead||next==Act.Clear))Send(next);
            else if(k.mKey.wasPressedThisFrame)Send(Act.Mark);
            else if(k.rKey.wasPressedThisFrame&&nearTable)Send(Act.Portion);
            else if(nearRail)
            {
                if(m.rightButton.wasPressedThisFrame)Send(Act.Brake);
                else if(k.digit1Key.wasPressedThisFrame)Send(Act.Slow);
                else if(k.digit2Key.wasPressedThisFrame)Send(Act.Run);
                else if(k.digit3Key.wasPressedThisFrame)Send(Act.Neutral);
                else if(k.digit4Key.wasPressedThisFrame)Send(Act.Ease);
                else if(k.rKey.wasPressedThisFrame&&S.Stage<=Stage.Setting)
                    Send(S.Handler==Me?Act.Cancel:S.Stage==Stage.Rack?Act.ArmA:Act.Weight);
                else if(k.bKey.wasPressedThisFrame)Send(Act.PickB);
                else if(k.jKey.wasPressedThisFrame)Send(Act.PickA);
                else if(k.xKey.wasPressedThisFrame)Send(Act.Inspect);
                else if(k.f9Key.wasPressedThisFrame)Send(Act.CutLeader);
                else if(k.f10Key.wasPressedThisFrame)Send(Act.CutMain);
                else if(k.f11Key.wasPressedThisFrame)Send(Act.Abandon);
                else WorkRack(m);
            }
        }
        string SettingHint(Set s)
        {
            if(s.Crossed!=0)return s.Load>Set.LiftLimit?"Loaded leader   /   Back toward the line":
                Mathf.Abs(view.Speed)>.5f?"Crossed leader   /   Stop the boat":
                s.Pilot==Me?"Hold position while crew clears the leader":
                s.Lifted?"E   Lay the leader fair":"E   Lift crossed leader "+s.Crossed;
            if(s.Pilot==Me)return s.Drive==Drive.Brake?"Brake set   /   Hold position":
                s.Slack>1?"Take up slack   /   Increase speed":Mathf.Abs(view.Speed)>s.Feed+.4f?
                "Tension rising   /   Slow down":"Match payout   /   "+(s.Drive==Drive.Run?"1.8":"0.9")+" m/s";
            if(s.Handler!=0)return s.Handler!=Me?$"Seat {s.Handler} holding marker":
                $"Release LMB or E   Throw {(s.Armed?"A":"B")}   {Mathf.Clamp01((s.Tick-s.PhaseTick-12)/33f):P0}   G cancel";
            if(s.Stage==Stage.Rack)return next==Act.ArmA?"Hold LMB or E   Lift marker A":"Prepare hooks   /   R lift A with bare hooks";
            if(s.Phase==EndPhase.Paying&&s.Released>0&&s.Drive==Drive.Brake&&Mathf.Abs(view.Speed)>1.6f)
                return "Slow below 1.6 m/s to drop tail weight";
            return next switch
            {
                Act.Weight=>s.Phase==EndPhase.FloatA?"E   Drop lead weight":"E   Drop tail weight",
                Act.ArmB=>"Hold LMB or E   Lift marker B",
                Act.Brake=>"E   Brake   /   Match boat speed to payout",
                Act.Run=>s.Released==0?"E   Start payout":"E   Resume payout   /   R finish short",
                _=>s.Phase==EndPhase.LeadDown?"Waiting for lead weight to clear":"Marker in flight"
            };
        }
        float moveAt;
        void OnGUI()
        {
            if(!Net.IsListening)
            {
                if(script!=null){GUI.Box(new Rect(20,20,340,42),"Crew drill   /   Connecting to host");return;}
                GUI.Box(new Rect(20,20,360,432),"NEEDLE SOUND    /    LONG LINE    1.6");
                string[] modes={"Empty rack   /   scripted return","Soaked set   /   buoy B","Hook 07   /   broadside","Free set   /   moving stock","Harbor   /   empty fitting"};
                for(int n=0;n<5;n++)if(GUI.Button(new Rect(38,59+39*n,324,33),modes[n]))Connect(n);
                if(GUI.Button(new Rect(38,261,324,32),"Read the line   /   blind pull at 07"))Connect((int)Drill.Read);
                if(GUI.Button(new Rect(38,300,155,32),"Free set    "+count+" hooks"))count=count==16?8:count+4;
                if(GUI.Button(new Rect(202,300,160,32),"Extra bait    "+extra))extra=9-extra;
                address=GUI.TextField(new Rect(38,349,190,30),address);
                if(GUI.Button(new Rect(233,349,130,30),"Join   /   7786"))Connect(-1);
                GUI.Label(new Rect(38,391,310,43),trouble!=""?trouble:"Practice only. No company inventory or pay.\nEsc leaves the session.");
#if UNITY_EDITOR
                GUI.Box(new Rect(20,458,360,77),"Game view + audio   /   F7 stops   /   auto slow");
                if(GUI.Button(new Rect(30,489,106,32),"Record cod"))RecordPull(0);
                if(GUI.Button(new Rect(143,489,110,32),"Record flatfish"))RecordPull(1);
                if(GUI.Button(new Rect(260,489,110,32),"Record snag"))RecordPull(2);
#endif
                if(GUI.Button(new Rect(20,583,360,36),"Baiting rack    /    two deckhands"))
                    Connect((int)Drill.Baiting);
                if(GUI.Button(new Rect(20,625,360,36),"Set the line    /    rack to seabed"))
                    Connect((int)Drill.Deployment);
                if(FollowRig&&GUI.Button(new Rect(20,541,360,36),"Seabed to deck    /    crew haul"))
                    Connect((int)Drill.Seabed);
                return;
            }
            if(S==null||!Local){GUI.Box(new Rect(20,20,260,42),"Joining crew    /    Esc to leave");return;}
            if(LiveRig&&!ready)
                GUI.Box(new Rect(Screen.width/2-205,Screen.height-63,410,48),
                    "Waiting for crew    /    Host press Enter to start\nV    Follow hook or return to first person");
            if(!hud)return;
            if(LiveRig&&follow&&ready)
            {
                var gear=Host.Gear;
                string prompt=next==Act.None?"":"E "+next+"     ";
                string status=gear.Requesting?"HOLD REQUEST":gear.Estop?"EMERGENCY STOP":gear.Stage.ToString();
                GUI.Box(new Rect(18,18,386,64),
                    $"NEEDLE SOUND    /    LIVE PRACTICE    {gear.Tick*Set.Dt:F1} s\n"+
                    $"Hook {Focus(gear)+1:00}     {status}     {gear.Drive}     {gear.Load/1000:F1} kN\n"+
                    $"V deck view     {prompt}1 slow     2 run     RMB brake");
                return;
            }
            var s=S;string hint=next.ToString();
            if(s.Overboard!=0)hint=Self.Swim?"Wait for the ring":next==Act.None?"Go to the orange ring at the stern":hint;
            else if(s.Estop)hint="E   Reset at the stopped drive";
            else if(s.Snagged)hint=s.ReadLine();
            else if(s.Recovering&&(nearRail||s.Pilot==Me))
                hint=s.Pilot==Me?"Hold position for the deck crew":s.Recovery switch
                {
                    RecoveryPhase.Hooked=>Mathf.Abs(view.Speed)>1.1f?"Slow down to draw the marker":"LMB or E   Pull the pole toward you",
                    RecoveryPhase.AtRail=>"LMB or E   Secure marker on cleat",
                    RecoveryPhase.Belayed=>"LMB or E   Thread the hauler",
                    RecoveryPhase.Threaded=>s.Driver==0?"1 or 2   Raise weight":"RMB   Brake and hold",
                    _=>"LMB or E   Stow weight and free the guide"
                };
            else if(s.PhysicalDeployment&&s.Stage<=Stage.Setting&&(nearRail||s.Pilot==Me)&&!Working)
                hint=SettingHint(s);
            else if(s.Armed&&s.Stage==Stage.Rack&&s.Bare>0)hint=$"E   Release A with {s.Bare} bare     /     R wave off";
            else if(s.Carry(Me)!=null&&!nearTable)hint="Carry to the starboard hand table";
            else if(s.Stage==Stage.Done||s.Stage==Stage.Closed)hint=$"{s.Returned} returned   {s.Lost} lost   {s.Count(Cargo.Iced)} iced";
            else if(nearRail&&s.Stage==Stage.Rack&&s.Repairs>0)hint="Check the orange rack markers";
            else if(next==Act.None)hint="Move to station or scroll to a bare slot";
            else hint="E   "+hint;
            GUI.Box(new Rect(18,18,390,83),$"NEEDLE SOUND    /    {view.Mode}     {s.Tick/3000:00}:{s.Tick/50%60:00}\n{hint}\n{(Time.time<noticeEnd?notice:s.Stage.ToString())}    •    {s.Drive}    {s.Load/1000:F1} kN    {s.Eased:F1} m eased");
            if(nearRail&&(Working||s.Stage==Stage.Rack&&!s.Armed||s.Stage==Stage.Done))
            {
                string action=glide?"Hold LMB for assisted steps":RackPrompt();
                GUI.Box(new Rect(18,106,390,66),$"Hook {slot+1:00}     {s.Baited}/{s.Hooks.Length} baited     {s.Loose} loose     {s.Repairs} to fix\n"+
                    $"{action}\nE step    G cancel    Tab {(glide?"manual":"assist")}    R arm");
            }
            else if(s.Recovering&&(nearRail||s.Pilot==Me))
                GUI.Box(new Rect(18,106,390,66),$"Marker {(s.FromB?"B":"A")}    {s.Recovery}    {s.Left:F1} m remaining\n"+
                    $"Speed {view.Speed:F1} m/s    Slack {s.Slack:F1} m    Load {s.Load*.001f:F1} kN\n"+
                    $"Feed {s.Feed:F1} m/s    {s.Drive}    {(s.SwitchedOff?"POWER OFF":"")}");
            else if(s.PhysicalDeployment&&s.Stage<=Stage.Setting&&(nearRail||s.Pilot==Me))
                GUI.Box(new Rect(18,106,390,66),$"{s.Released}/{s.Hooks.Length} out    {s.Material:F1} m    {s.Slack:F1} m slack    {s.Bare} bare\n"+
                    $"Boat {view.Speed:F1} m/s    Feed {s.Feed:F1} m/s    {s.Phase}\n"+
                    (s.Pilot==Me?"W / S throttle     A / D steer     E leave helm":"1 slow    2 run    RMB brake    K stop    U underwater"));
            else if(nearRail)GUI.Box(new Rect(18,106,390,66),$"Slot {slot+1:00}    loose {s.Loose}    bare {s.Bare}    LMB {(glide?"hold":"step")}\n1 slow    2 run    3 neutral    4 ease    RMB brake    K stop\n{s.Released} out    {s.Material:F1} m    side {s.Side:P0}    {(s.SwitchedOff?"POWER OFF":"")}");
            if(view.Guarded)GUI.Box(new Rect(18,178,420,67),$"F9 sacrifice {s.Next+1:00}   /   F10 cut behind {s.Next+1:00}\nOther end {(s.FromB?"A":"B")} keeps {s.Reachable} branches. Wet claims release on loss.\nF11 abandon all wet gear. Landed trays stay aboard.");
            if(exterior)GUI.Box(new Rect(Screen.width-260,20,240,49),$"Heading {Mathf.Repeat(view.Course,360):000}°    {view.Speed*1.944f:F1} kn\nGuide offset {s.Hull.World(Set.Guide).X-s.Track:F1} m");
            HaulerPanel();
            if(chart)Chart();
            GUI.Label(new Rect(Screen.width/2-4,Screen.height/2-10,20,24),"+");
        }
        void Chart()
        {
            var s=S;float x=Screen.width-367,y=85;
            GUI.Box(new Rect(x,y,350,470),$"SET {s.Epoch}   /   Crew {s.Owner}    •    {s.Material:F0} m    •    {s.SoakTime:F0} s soak");
            void Dot(V p,string label,Color col)
            {
                GUI.color=col;GUI.Label(new Rect(x+158+Mathf.Clamp(p.X*3,-141,141),y+370-Mathf.Clamp(p.Z*3,-15,323),48,25),label);
            }
            for(int j=0;j<=100;j+=5)Dot(new V(s.Track,0,j),"|",Color.gray);
            foreach(var h in s.Hooks)if(h.Place==Place.Sea)Dot(h.P,"•",Color.white);
            if(s.Stage>=Stage.Setting)Dot(s.A,"A",Color.yellow);
            if(s.Stage>=Stage.Soak)Dot(s.B,"B",new Color(1,.55f,.21f));
            Dot(s.Hull.World(Set.Guide),"▲",Color.cyan);GUI.color=Color.white;
            float t=s.Latest(aimedB,360,1,false);
            GUI.Label(new Rect(x+18,y+410,326,56),$"Latest pickup ~{(int)t/60:00}:{(int)t%60:00} elapsed    /    nearest flag\nAssumes 360 m home, moderate sea and 24% margin");
        }
    }
}
