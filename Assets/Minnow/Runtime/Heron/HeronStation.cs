using Unity.Netcode;
using Unity.Netcode.Transports.UTP;
using UnityEngine;
using UnityEngine.InputSystem;

namespace Minnow.Heron
{
    public sealed class HeronStation : MonoBehaviour
    {
        public static HeronStation Active;
        public NetworkManager Net;
        public UnityTransport Transport;
        public Camera Eyes;
        public Ocean Sea;
        public TextAsset Hull;
        public Material Paint,Glazing,Instruments;
        public const string Revision="B3.3";
        public HeronPeer Local {get;set;}
        public HeronWatch Host {get;private set;}
        readonly HeronPeer[] seats=new HeronPeer[6];
        readonly HeronWatch preview=new HeronWatch();
        readonly string[] modes={"Fishing trip","Balanced","Port heavy","Missed latch","Chute jam"};
        HeronWatch remote;
        HeronWatch State=>Host??remote;
        HeronView view;
        int me=-1,move,click,lastLost,lastChange;
        string address="127.0.0.1",notice="";
        float yaw,pitch,priorStep;
        bool outside,connecting,help=true;
        AudioSource engine,wind,winch,effect;
        AudioClip latch,impact;
        AudioSource Sound(string name,float level)
        {
            var source=gameObject.AddComponent<AudioSource>();
            source.clip=Resources.Load<AudioClip>("DeckAudio/"+name);
            source.loop=true;source.volume=level;
            if(source.clip)source.Play();
            return source;
        }
        VesselEvidence evidence;
        HeronDrill driver;
        readonly int[] lastInput=new int[6],actions=new int[6];
        bool automated,reported,priorBackground;
        void Start()
        {
            if(Application.isEditor)return;
            var args=System.Environment.GetCommandLineArgs();
            evidence=VesselEvidence.Open(this,true);
            evidence?.Strip(Sea,GameObject.Find("Heron motion"));
            if(evidence!=null)StartTrip(evidence.Seat==0?0:-1);
            else if(System.Array.IndexOf(args,"-b31Host")>=0)StartTrip(0);
            else if(System.Array.IndexOf(args,"-b31Join")>=0)StartTrip(-1);
        }
        public void InputReceived(int seat,Command cmd)
        {
            if(Host!=null&&Host.Move(seat,cmd))lastInput[seat]=Host.Tick;
        }
        public void Interact(int seat,int sequence,Job job,bool alternate)
        {
            if(Host==null||!Host.Use(seat,sequence,job,alternate))return;
            actions[seat]++;
            if(Host.DrillStart>0)Debug.Log($"B31 tick {Host.Tick} {HeronDrill.Roles[seat]} {job}");
        }
        void Awake()
        {
            priorBackground=Application.runInBackground;Application.runInBackground=true;
            Active=this;priorStep=Time.fixedDeltaTime;Time.fixedDeltaTime=HeronWatch.Dt;
            Net.ConnectionApprovalCallback=Approve;
            preview.Join(0);preview.Step();
            view=new HeronView(this);
            engine=Sound("Block",.12f);wind=Sound("Water",.12f);winch=Sound("Winch",0);
            effect=gameObject.AddComponent<AudioSource>();
            latch=Resources.Load<AudioClip>("DeckAudio/Latch");
            impact=Resources.Load<AudioClip>("DeckAudio/Ice");
            Capture(false);
        }
        static void Capture(bool playing)
        {
            Cursor.lockState=playing?CursorLockMode.Locked:CursorLockMode.None;
            Cursor.visible=!playing;
        }
        void Approve(NetworkManager.ConnectionApprovalRequest req,NetworkManager.ConnectionApprovalResponse res)
        {
            res.Approved=Net.ConnectedClientsIds.Count<6;
            res.CreatePlayerObject=res.Approved;res.Pending=false;
            if(!res.Approved)res.Reason="All six stations are occupied.";
        }
        void StartTrip(int mode)
        {
            if(Net.IsListening||Net.ShutdownInProgress)return;
            if(mode<0&&(!System.Net.IPAddress.TryParse(address,out var ip)||
                ip.AddressFamily!=System.Net.Sockets.AddressFamily.InterNetwork)){
                notice="Enter the host IPv4 address.";return;
            }
            Transport.SetConnectionData(mode<0?address:"127.0.0.1",7784,"0.0.0.0");
            var args=System.Environment.GetCommandLineArgs();
            automated=evidence!=null||!Application.isEditor&&(System.Array.IndexOf(args,"-b31Host")>=0||System.Array.IndexOf(args,"-b31Join")>=0);
            driver=new HeronDrill();reported=false;
            System.Array.Clear(actions,0,6);
            connecting=true;notice="";move=click=lastChange=lastLost=0;
            if(mode>=0)Host=new HeronWatch((Run)mode);
            if(!(mode<0?Net.StartClient():Net.StartHost()))StopTrip("Could not start networking.");
        }
        public void Register(HeronPeer peer)
        {
            for(int i=0;i<6;i++)if(!seats[i]){
                seats[i]=peer;peer.Seat=i;Host.Join(i);lastInput[i]=Host.Tick+500;
                if(peer.IsOwner)Enter(Host,i);
                return;
            }
            Net.DisconnectClient(peer.OwnerClientId);
        }
        public void Remove(HeronPeer peer)
        {
            int i=peer.Seat;
            if(i>=0&&seats[i]==peer){Host?.Leave(i);seats[i]=null;}
            if(peer==Local)Local=null;
            peer.Seat=-1;
        }
        void Enter(HeronWatch w,int seat)
        {
            me=seat;yaw=w.Crew[seat].Yaw;pitch=w.Crew[seat].Pitch;
            outside=false;Capture(!automated);
            if(automated)help=false;
            if(automated)Debug.Log("B31 ready "+HeronDrill.Roles[seat]);
        }
        public void Receive(byte[] packet)
        {
            if(!connecting||Host!=null||packet==null||packet.Length>1200)return;
            try{
                var next=HeronWire.Read(packet,out int seat);
                if(remote!=null&&(next.Tick<=remote.Tick||seat!=me))return;
                remote=next;
                if(me<0)Enter(next,seat);
            }catch(System.IO.IOException){ }
        }
        void StopTrip(string message)
        {
            connecting=false;me=-1;notice=message;Capture(false);
            if(Net.IsListening)Net.Shutdown();
            System.Array.Clear(seats,0,6);
            Host=remote=null;Local=null;
        }
        void OnDestroy()
        {
            if(Active==this){Active=null;Application.runInBackground=priorBackground;Capture(false);Time.fixedDeltaTime=priorStep;}
            evidence?.Dispose();
            view?.Dispose();
        }
        void FixedUpdate()
        {
            var k=Keyboard.current;
            if(Local&&Local.IsSpawned&&me>=0&&(automated||k==null)){
                var cmd=automated?driver.Sample(State,me,++move):new Command{Seq=++move,Yaw=yaw,Pitch=pitch};
                yaw=cmd.Yaw;pitch=cmd.Pitch;
                // Angle only the local review camera. Leave steering and network inputs unchanged.
                if(automated&&me==0&&State.Pilot==0)pitch=23;
                Local.MoveRpc(move,cmd.X,cmd.Z,yaw,pitch,(byte)cmd.Keys);
                if(automated&&driver.Action!=Job.None)Local.UseRpc(++click,(byte)driver.Action,driver.Alternate);
            }else if(Local&&Local.IsSpawned&&me>=0&&k!=null){
                float Axis(bool plus,bool minus)=>(plus?1:0)-(minus?1:0);
                Buttons buttons=0;
                if(k.leftShiftKey.isPressed)buttons|=Buttons.Sprint;
                if(k.leftCtrlKey.isPressed)buttons|=Buttons.Duck;
                if(k.qKey.isPressed)buttons|=Buttons.Brace;
                if(k.eKey.isPressed)buttons|=Buttons.Work;
                Local.MoveRpc(++move,Axis(k.dKey.isPressed,k.aKey.isPressed),Axis(k.wKey.isPressed,k.sKey.isPressed),yaw,pitch,(byte)buttons);
            }
            if(!Net.IsServer||Host==null)return;
            // Input packets double as heartbeats even for a stationary player. Leave
            // immediately on expiry, so a stale peer cannot move a reused seat.
            int live=0;
            for(int i=0;i<6;i++){
                var peer=seats[i];
                if(!peer||!peer.IsSpawned)continue;
                if(!peer.IsOwner&&Host.Tick-lastInput[i]>=HeronWatch.TimeoutTicks){
                    ulong owner=peer.OwnerClientId;
                    Remove(peer);Net.DisconnectClient(owner);
                }else live++;
            }
            if(automated&&Host.DrillStart==0&&live==6){
                Host.DrillStart=Host.Tick+(evidence!=null&&!evidence.Film?1500:150);Host.Storm=1;
                Debug.Log("B31 all six seats connected, drill starts at "+Host.DrillStart);
            }
            Host.Step();
            if(automated&&!reported&&Host.DrillStart>0){
                bool success=Host.Mark==192&&Host.CatchKg==100&&Host.Count[2]==2&&Host.Count[8]==2
                    &&Host.Shut[2]&&Host.Shut[8]&&Host.Gate[2]==0&&Host.Gate[8]==0&&Host.Waiting==0
                    &&System.Array.TrueForAll(actions,n=>n>0);
                if(success||live<6||Host.Tick-Host.DrillStart>4000){
                    reported=true;
                    Debug.Log("B31 "+(success&&live==6?"PASS":"INCOMPLETE")+" tick "+Host.Tick+" actions "+string.Join("/",actions));
                }
            }
            if(Host.Tick%2!=0)return;
            for(int i=0;i<6;i++)if(seats[i]&&seats[i].IsSpawned&&!seats[i].IsOwner)
                seats[i].StateRpc(HeronWire.Write(Host,i));
        }
        void Update()
        {
            var k=Keyboard.current;
            if(!connecting)return;
            if(!Net.IsListening||(me>=0&&!Local)){
                StopTrip("Connection ended. "+Net.DisconnectReason);return;
            }
            if(k==null || evidence!=null)return;
            if(k.escapeKey.wasPressedThisFrame){StopTrip("");return;}
            if(me<0||!Local||!Local.IsSpawned)return;
            if(automated){
                if(k.vKey.wasPressedThisFrame)outside=!outside;
                if(k.hKey.wasPressedThisFrame)help=!help;
                return;
            }
            if(Mouse.current!=null){
                var delta=Mouse.current.delta.ReadValue();
                yaw=(yaw+delta.x*.12f)%360;
                pitch=Mathf.Clamp(pitch-delta.y*.12f,-79,79);
                if(Mouse.current.leftButton.wasPressedThisFrame)Capture(true);
            }
            bool alt=k.rKey.wasPressedThisFrame;
            if(alt||k.eKey.wasPressedThisFrame)
                Local.UseRpc(++click,(byte)State.Context(me,alt),alt);
            if(k.vKey.wasPressedThisFrame)outside=!outside;
            if(k.hKey.wasPressedThisFrame)help=!help;
            if(Host!=null&&k.tKey.wasPressedThisFrame)Host.Storm=(Host.Storm+1)%3;
        }
        void LateUpdate()
        {
            var w=me<0?preview:State;
            bool lower=me>=0&&!outside&&w.Crew[me].Lower;
            Sea.Set(w.Storm,1,w.Storm);
            if(Sea.water.gameObject.activeSelf==lower)Sea.water.gameObject.SetActive(!lower);
            view.Draw(w,me<0?0:me,me<0?32:yaw,pitch,me<0||outside);
            engine.volume=w.Power?(lower?.24f:.1f):0;
            engine.pitch=.89f+Mathf.Abs(w.Throttle)*.52f;
            wind.volume=lower?.04f:.14f+.095f*w.Storm;
            winch.volume=w.NetTime>0&&w.Power&&Mathf.Abs(w.Knots)<3.5f?.28f:0;
            if(me<0)return;
            if(evidence!=null){
                int live=0;
                foreach(var crew in w.Crew)if(crew.Active)live++;
                evidence.Step(live,w.Tick-w.DrillStart,w.Boxes,w.DrillStart>0 || live==1);
            }
            if(w.LostToDeck!=lastLost&&impact)effect.PlayOneShot(impact,.69f);
            else if(w.Revision!=lastChange&&latch)effect.PlayOneShot(latch,.24f);
            lastLost=w.LostToDeck;lastChange=w.Revision;
        }
        void OnGUI()
        {
            if(evidence!=null&&evidence.Without("hud"))return;
            float scale=Mathf.Min(Screen.width/990f,Screen.height/550f);
            GUI.matrix=Matrix4x4.Scale(new Vector3(scale,scale,1));
            float width=Screen.width/scale,height=Screen.height/scale;
            if(me<0){
                GUILayout.BeginArea(new Rect((width-580)/2,(height-348)/2,580,348),GUI.skin.box);
                GUILayout.Space(18);
                GUILayout.Label("BLUE HERON    /    "+Revision+"    •    1.4    CREW PRACTICE",new GUIStyle(GUI.skin.label){fontSize=20,alignment=TextAnchor.MiddleCenter});
                if(connecting)GUILayout.Label("Joining crew...     Esc to leave");
                else{
                    GUILayout.Space(14);
                    GUILayout.Label("   Host a trip for 1 to 6 players");
                    GUILayout.BeginHorizontal();
                    for(int i=0;i<modes.Length;i++)if(GUILayout.Button(modes[i],GUILayout.Height(44)))StartTrip(i);
                    GUILayout.EndHorizontal();
                    GUILayout.Space(16);GUILayout.Label("   Join by host IPv4 address on UDP 7784");
                    GUILayout.BeginHorizontal();
                    address=GUILayout.TextField(address,32,GUILayout.Height(28));
                    if(GUILayout.Button("Join crew",GUILayout.Width(125),GUILayout.Height(28)))StartTrip(-1);
                    GUILayout.EndHorizontal();
                    GUILayout.Space(16);
                    GUILayout.Label("   WASD   Move or steer       E   Use       R   Rack gate       Q + move   Push\n   V   Camera       H   Help       T   Host weather       Esc   Leave");
                    GUILayout.Label("   "+notice);
                }
                GUILayout.EndArea();return;
            }
            var w=State;var h=w.Crew[me];
            int count=0,loose=0;
            foreach(var member in w.Crew)if(member.Active)count++;
            foreach(var box in w.Loose)if(box.On)loose++;
            GUI.Box(new Rect(18,15,660,54),$"BLUE HERON {Revision}   /   {modes[(int)w.Scenario]}     {count}/6 crew     {w.Knots:0.0} kn     {(w.Heading+360)%360:000}°     Throttle {w.Throttle:P0}     Heel {w.Roll:0.0}°     {loose} loose\n"+HeronUI.Status(w));
            if(automated)GUI.Box(new Rect(width-304,15,288,45),Revision+"   /   "+HeronDrill.Roles[me]+(w.DrillStart==0?"   Waiting for crew":"   Auto"));
            if(help)GUI.Box(new Rect(18,74,360,63),h.Lower?
                "R   Rack gate     E   Stack or recover     Q + move   Push\nAft ladder by diesel   /   Forward escape\nV   Camera     H   Help     Esc   Leave":
                "E   Stern winch → port benches → starboard chute\nShift   Sprint     Ctrl   Duck     Q + move   Push\nV   Camera     T   Host weather     H   Help     Esc   Leave");
            GUI.Box(new Rect((width-580)/2,height-68,580,44),HeronUI.Prompt(w,me));
            if(h.Climb>0)GUI.DrawTexture(new Rect(0,0,width,height),Texture2D.blackTexture);
        }
    }
}
