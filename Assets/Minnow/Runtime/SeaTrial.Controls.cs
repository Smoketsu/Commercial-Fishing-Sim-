using UnityEngine;
using UnityEngine.InputSystem;
namespace Minnow
{
    public sealed partial class SeaTrial
    {
        string address="127.0.0.1",port="7777";
        bool menu,stats=true,jump,exterior,wasLocal=true,atHelm;
        float pitch,yaw,fov,sensitivity,roll,fps;
        static void Lock() {Cursor.lockState=CursorLockMode.Locked;Cursor.visible=false;}
        static void Unlock() {Cursor.lockState=CursorLockMode.None;Cursor.visible=true;}
        void LoadComfort()
        {
            sensitivity=PlayerPrefs.GetFloat("minnow.look",.12f);
            fov=PlayerPrefs.GetFloat("minnow.fov",78);
            roll=PlayerPrefs.GetFloat("minnow.roll",.12f);
        }
        void Update()
        {
            fps=Mathf.Lerp(fps,1/Mathf.Max(.001f,Time.unscaledDeltaTime),.075f);
            var k=Keyboard.current;var mouse=Mouse.current;
            if (k==null || local==null || !local.IsSpawned) return;
            if (k.escapeKey.wasPressedThisFrame || k.f1Key.wasPressedThisFrame)
            {
                menu=!menu;
                if (menu) Unlock();
                else
                {
                    PlayerPrefs.SetFloat("minnow.look",sensitivity);
                    PlayerPrefs.SetFloat("minnow.fov",fov);
                    PlayerPrefs.SetFloat("minnow.roll",roll);
                    PlayerPrefs.Save();Lock();
                }
                return;
            }
            if (k.f3Key.wasPressedThisFrame) stats=!stats;
            if (menu) return;
            bool carrying=latest.Box.Owner==Me;
            var self=latest.Get(Me);
            bool canTake=latest.Box.CanTake(self,latest.Cargo,latest.Line);
            if (mouse!=null)
            {
                Vector2 delta=mouse.delta.ReadValue()*sensitivity;
                yaw=Mathf.Repeat(yaw+delta.x,360);
                pitch=Mathf.Clamp(pitch-delta.y,-83,83);
                if (mouse.leftButton.wasPressedThisFrame)
                {
                    if (carrying) local.ToteRpc(ToteAction.Throw,latest.Box.Revision);
                    else if (latest.Line.State==RingMode.Held && latest.Line.User==Me) local.UseRpc(ActionKey.Throw);
                }
            }
            if (canTake && k.fKey.wasPressedThisFrame) local.ToteRpc(ToteAction.Take,latest.Box.Revision);
            else if (k.eKey.wasPressedThisFrame)
            {
                if (canTake && Deck.Nearby(self.Pos,self.Mode,latest.Cargo)==Fixture.None)
                    local.ToteRpc(ToteAction.Take,latest.Box.Revision);
                else if (!carrying) local.UseRpc(ActionKey.Use);
            }
            if (k.gKey.wasPressedThisFrame)
            {
                if (carrying) local.ToteRpc(ToteAction.Drop,latest.Box.Revision);
                else local.UseRpc(ActionKey.Drop);
            }
            if (k.f6Key.wasPressedThisFrame) local.UseRpc(ActionKey.Overboard);
            if (k.f7Key.wasPressedThisFrame) local.UseRpc(ActionKey.Respawn);
            if (k.cKey.wasPressedThisFrame && latest.Pilot==Me) exterior=!exterior;
            if (k.spaceKey.wasPressedThisFrame) jump=true;
            if (!net.IsHost) return;
            if (k.digit1Key.wasPressedThisFrame) Preset(0);
            if (k.digit2Key.wasPressedThisFrame) Preset(1);
            if (k.digit3Key.wasPressedThisFrame) Preset(2);
            if (k.f8Key.wasPressedThisFrame) ResetTrial();
            if (k.f9Key.wasPressedThisFrame) sim.Box.Restore();
        }
        Command ReadCommand(int seq)
        {
            var cmd=new Command{Seq=seq,Yaw=yaw,Pitch=pitch};
            var k=Keyboard.current;
            if (k!=null && !menu)
            {
                cmd.X=(k.dKey.isPressed ? 1:0)-(k.aKey.isPressed ? 1:0);
                cmd.Z=(k.wKey.isPressed ? 1:0)-(k.sKey.isPressed ? 1:0);
                if (k.leftShiftKey.isPressed) cmd.Keys|=Buttons.Sprint;
                if (k.leftCtrlKey.isPressed) cmd.Keys|=Buttons.Duck;
                if (k.qKey.isPressed) cmd.Keys|=Buttons.Brace;
                if (jump) cmd.Keys|=Buttons.Jump;
                if (latest.Box.Owner!=Me && Mouse.current!=null && Mouse.current.leftButton.isPressed) cmd.Keys|=Buttons.Reel;
            }
            jump=false;
            return cmd;
        }
        void CameraPose(Sailor s,Frame f)
        {
            if (s.Local!=wasLocal)
            {
                yaw=Mathf.Repeat(yaw+(s.Local ? -f.Heading : f.Heading),360);
                wasLocal=s.Local;
            }
            if (s.Mode==Mode.Helm && !atHelm) yaw=pitch=0;
            atHelm=s.Mode==Mode.Helm;
            if (!atHelm) exterior=false;
            eyes.fieldOfView=fov;
            var horizon=Quaternion.Euler(0,f.Heading,0);
            if (exterior)
            {
                eyes.transform.position=f.Origin.U()+Quaternion.Euler(0,f.Heading+yaw,0)*new Vector3(0,6,-12);
                eyes.transform.LookAt(f.Origin.U()+Vector3.up);
                return;
            }
            var tilt=s.Local ? Quaternion.Slerp(horizon,f.Rotation.U(),roll) : Quaternion.identity;
            Vector3 up=s.Local ? f.Rotation.U()*Vector3.up : Vector3.up;
            eyes.transform.SetPositionAndRotation(s.World(f).U()+up*(s.Height-.15f),tilt*Quaternion.Euler(pitch,yaw,0));
        }
        void Preset(int index)=>ocean.Set(index,1,index);
        static float Slider(string label,float n,float min,float max)
        {
            GUILayout.Label(label+"   "+n.ToString("0.00"));
            return GUILayout.HorizontalSlider(n,min,max);
        }
        void OnGUI()
        {
            GUI.matrix=Matrix4x4.Scale(Vector3.one*Mathf.Clamp(Screen.height/850f,.65f,1.7f));
            float width=Screen.width/GUI.matrix.m00, height=Screen.height/GUI.matrix.m11;
            if (local==null)
            {
                GUILayout.BeginArea(new Rect(34,40,340,300),GUI.skin.box);
                GUILayout.Label("<b> TIN MINNOW    /    CARGO TRIAL    0.4 </b>");
                GUILayout.Space(10);GUILayout.Label("Host IPv4 address");
                address=GUILayout.TextField(address,48);
                GUILayout.Label("UDP port");port=GUILayout.TextField(port,5);
                GUI.enabled=!running && !net.ShutdownInProgress;
                if (GUILayout.Button("Host on LAN",GUILayout.Height(34))) Connect(true);
                if (GUILayout.Button("Join crew",GUILayout.Height(34))) Connect(false);
                GUI.enabled=true;
                if (running && GUILayout.Button("Cancel")) net.Shutdown();
                GUILayout.Label(status);
                GUILayout.EndArea();return;
            }
            Sailor self=latest.Get(Me);
            if (self.Id==0) return;
            var h=latest.Hull;
            var angles=h.Rotation.U().eulerAngles;
            float list=Mathf.DeltaAngle(0,angles.z);
            float knots=Vector3.Dot(h.Velocity.U(),h.Rotation.U()*Vector3.forward)*1.94384f;
            string job=latest.Pilot==0 ? "Free" : "#"+latest.Pilot;
            GUI.Box(new Rect(16,14,525,53),$"<b>MINNOW    /    #{Me}   {self.Mode}      HELM   {job}      {knots:F1} kn      {Mathf.Repeat(h.Heading,360):000}°</b>\nThrottle {latest.Throttle:P0}     Rudder {latest.Rudder:P0}     List {list:F1}°     Load {latest.Cargo}");
            string prompt=Watch.Prompt(self,h,latest.Line,latest.Cargo,latest.Pilot);
            if (latest.Box.Owner==Me) prompt="Tote in hand     G  Drop     LMB  Throw";
            else if (latest.Box.CanTake(self,latest.Cargo,latest.Line))
                prompt=Deck.Nearby(self.Pos,self.Mode,latest.Cargo)==Fixture.None
                    ? "E  Take cargo tote" : prompt+"     F  Take tote";
            GUI.Box(new Rect(width/2-255,height-71,510,48),prompt+"\nF1  Trial controls     F3  Diagnostics     Q  Brace");
            GUI.Label(new Rect(width/2-4,height/2-10,18,22),"+");
            if (stats)
            {
                ulong rtt=net.IsServer ? 0 : transport.GetCurrentRtt(NetworkManager.ServerClientId);
                GUI.Box(new Rect(16,73,395,134),
                    $"{(net.IsHost ? "HOST" : "GUEST")}    {fps:F0} fps    RTT {rtt} ms    Tick {latest.Tick}\n"+
                    $"Ack {self.Ack} / {sequence}     Correction {correction:F3} m    Max {peak:F2}\n"+
                    $"Pitch {Mathf.DeltaAngle(0,angles.x):F1}°    Lift {latest.Support/1000:F1} kN    Sea {latest.Sea+1}\n"+
                    $"Local {h.Local(self.World(h)).U():F2}    Ring {latest.Line.State}\n"+
                    $"Water queries {ocean.Samples}    Fallbacks {ocean.Misses}\n"+
                    $"Tote {latest.Box.Mode}    Owner {latest.Box.Owner}    Revision {latest.Box.Revision}");
            }
            for (int i=0;i<6;i++)
            {
                var s=display.At(i);
                if (s.Id==0 || s.Id==Me) continue;
                Vector3 p=eyes.WorldToScreenPoint(s.World(display.Hull).U()+Vector3.up*(s.Height+.22f));
                if (p.z>0 && p.z<80) GUI.Box(new Rect(p.x/GUI.matrix.m00-48,height-p.y/GUI.matrix.m11,96,24),"#"+s.Id+"  "+s.Mode);
            }
            if (!menu) return;
            GUILayout.BeginArea(new Rect(width-365,20,345,Mathf.Min(740,height-28)),GUI.skin.box);
            GUILayout.Label("<b>SEA TRIALS     /     F1 to resume</b>");
            fov=Slider("Field of view",fov,55,105);
            sensitivity=Slider("Mouse sensitivity",sensitivity,.025f,.45f);
            roll=Slider("Hull tilt influence",roll,0,1);
            if (GUILayout.Button("Go overboard    F6")) local.UseRpc(ActionKey.Overboard);
            if (GUILayout.Button("Respawn aboard    F7")) local.UseRpc(ActionKey.Respawn);
            if (net.IsHost)
            {
                GUILayout.Space(8);GUILayout.Label("HOST     /     Ocean and vessel");
                GUILayout.BeginHorizontal();
                if (GUILayout.Button("1   Calm")) Preset(0);
                if (GUILayout.Button("2   Swell")) Preset(1);
                if (GUILayout.Button("3   Storm")) Preset(2);
                GUILayout.EndHorizontal();
                float gain=Slider("Wave multiplier",ocean.Gain,.1f,1.35f);
                int weather=GUILayout.Toolbar(ocean.Weather,new[]{"Clear","Overcast","Fog"});
                ocean.Set(ocean.SeaState,gain,weather);
                sim.Throttle=Slider("Throttle",sim.Throttle,-.55f,1);
                GUILayout.BeginHorizontal();
                if (GUILayout.Button("Neutral")) sim.Throttle=0;
                if (GUILayout.Button("Stop motion")) {vessel.body.linearVelocity=Vector3.zero;sim.Throttle=0;}
                GUILayout.EndHorizontal();
                GUILayout.Label("Test weight   /   occupied slots block moves");
                GUILayout.BeginHorizontal();
                if (GUILayout.Button("Port")) sim.Shift(-1,vessel.Pose);
                if (GUILayout.Button("Unload")) sim.Shift(0,vessel.Pose);
                if (GUILayout.Button("Starboard")) sim.Shift(1,vessel.Pose);
                GUILayout.EndHorizontal();
                if (GUILayout.Button("Return tote to starboard    F9")) sim.Box.Restore();
                if (GUILayout.Button("Reset hull and crew    F8")) ResetTrial();
            }
            GUILayout.Space(8);
            if (GUILayout.Button("Disconnect")) net.Shutdown();
            GUILayout.EndArea();
        }
    }
}
