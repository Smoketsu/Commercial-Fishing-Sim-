using System;
using Unity.Netcode;
using Unity.Netcode.Transports.UTP;
using UnityEngine;
using UnityEngine.InputSystem;
using V = System.Numerics.Vector2;

namespace Minnow.Spill
{
    public sealed partial class SpillDeck : MonoBehaviour
    {
        public static SpillDeck Active { get; private set; }
        public NetworkManager net;
        public UnityTransport transport;
        public Camera eyes;
        public Ocean sea;
        public Material[] paint;
        public Mesh fishMesh;
        public const ushort Port = 7816;
        SpillPeer self;
        SpillTrial host;
        SpillFrame view = new SpillFrame();
        string address = "127.0.0.1", note = "";
        bool menu, overhead, trace;
        float yaw, pitch = 44, lastFrame;
        int sequence, boundEpoch, seat, generation;
        bool Online => self && self.IsSpawned;
        bool Stale => !net.IsHost && Time.unscaledTime - lastFrame > .45f;
        public SpillFrame Latest => view;

        void Awake()
        {
            Active = this;
            Application.runInBackground = true;
            Time.fixedDeltaTime = .02f;
            net.ConnectionApprovalCallback = (req, res) =>
            {
                res.Approved = net.ConnectedClientsIds.Count < 2;
                res.CreatePlayerObject = res.Approved;
                res.Pending = false;
                if (!res.Approved) res.Reason = "Both pushers in use";
            };
            net.OnClientDisconnectCallback += Disconnected;
            sea.Set(0, 1, 0);
            eyes.fieldOfView = 78;
            BuildDeck();
        }
        void OnDestroy()
        {
            if (net) net.OnClientDisconnectCallback -= Disconnected;
            if (Active == this) { Active = null; Lock(false); }
        }
        void Disconnected(ulong id)
        {
            if (net.IsServer) Leave(id + 1);
            if (id == net.LocalClientId || (!net.IsServer && id == NetworkManager.ServerClientId))
            {
                note = "Disconnected. Check the host and both builds.";
                Bind(null);
            }
        }
        static void Lock(bool captured)
        {
            Cursor.lockState = captured ? CursorLockMode.Locked : CursorLockMode.None;
            Cursor.visible = !captured;
        }
        public void StartDrill(bool server, string ip)
        {
            if (net.IsListening || net.ShutdownInProgress) return;
            if (!server && (!System.Net.IPAddress.TryParse(ip, out var parsed) ||
                parsed.AddressFamily != System.Net.Sockets.AddressFamily.InterNetwork))
            { note = "Enter the host IPv4 address"; return; }
            view = new SpillFrame();
            boundEpoch = sequence = 0;
            menu = overhead = false;
            lastFrame = Time.unscaledTime;
            host = server ? new SpillTrial(++generation, Origin.Trawl) : null;
            transport.SetConnectionData(server ? "127.0.0.1" : ip, Port, server ? "0.0.0.0" : null);
            if (!(server ? net.StartHost() : net.StartClient())) note = "Unable to start deck";
        }
        public void Bind(SpillPeer who)
        {
            self = who;
            menu = false;
            Lock(who != null);
        }
        public void Arrive(ulong id, int side)
        {
            if (!host.Join(id, side))
            {
                if (id > 1) net.DisconnectClient(id - 1);
                return;
            }
            Debug.Log($"[Spill] joined P{side + 1} id={id} run={host.Epoch}");
        }
        public void Leave(ulong id) => host?.Leave(id);
        public void Receive(byte[] packet)
        {
            if (view.Read(packet)) lastFrame = Time.unscaledTime;
        }
        public void Drive(ulong id, int epoch, int seq, float x, float z, float angle, bool press)
            => host?.Drive(id, epoch, seq, new V(x, z), angle, press);

        public void ResetDeck(bool scoop)
        {
            if (!net.IsHost || host == null) return;
            var next = new SpillTrial(++generation, scoop ? Origin.Brail : Origin.Trawl);
            for (int i = 0; i < 2; i++)
                if (host.Crew[i].Id != 0) next.Join(host.Crew[i].Id, i);
            host = next;
            view.Capture(host);
        }
        public void OpenNet()
        {
            if (net.IsHost && host != null) host.Release();
        }
        void Update()
        {
            var k = Keyboard.current;
            if (!Online || k == null) return;
            if (k.escapeKey.wasPressedThisFrame) { menu = !menu; Lock(!menu); }
            if (!Application.isFocused || menu) return;
            if (k.f3Key.wasPressedThisFrame) overhead = !overhead;
            if (k.f9Key.wasPressedThisFrame) trace = !trace;
            if (net.IsHost)
            {
                if (k.f8Key.wasPressedThisFrame) ResetDeck(k.leftShiftKey.isPressed);
                if (k.hKey.wasPressedThisFrame && host.Bed.Falling == 0) host.Bed.Open = !host.Bed.Open;
                if (k.spaceKey.wasPressedThisFrame) OpenNet();
            }
            if (Mouse.current == null) return;
            Vector2 d = Mouse.current.delta.ReadValue();
            yaw = Mathf.DeltaAngle(0, yaw + d.x * .13f);
            pitch = Mathf.Clamp(pitch - d.y * .13f, -40, 84);
        }
        void FixedUpdate()
        {
            if (!Online) return;
            seat = net.IsHost ? 0 : 1;
            if (net.IsHost && view.Epoch == 0) view.Capture(host);
            if (boundEpoch != view.Epoch)
            {
                boundEpoch = view.Epoch;
                yaw = view.Crew[seat].Yaw * Mathf.Rad2Deg;
                pitch = 44;
            }
            int x = 0, z = 0;
            bool press = false;
            var k = Keyboard.current;
            if (!menu && Application.isFocused && !Stale && k != null)
            {
                x = (k.dKey.isPressed ? 1 : 0) - (k.aKey.isPressed ? 1 : 0);
                z = (k.wKey.isPressed ? 1 : 0) - (k.sKey.isPressed ? 1 : 0);
                press = Mouse.current != null && Mouse.current.leftButton.isPressed;
            }
            if (!net.IsHost)
            {
                if (boundEpoch > 0) self.DriveRpc(boundEpoch, ++sequence, x, z, yaw * Mathf.Deg2Rad, press);
                return;
            }
            Drive(net.LocalClientId + 1, boundEpoch, ++sequence, x, z, yaw * Mathf.Deg2Rad, press);
            host.Step();
            view.Capture(host);
            if (host.Tick % 3 == 0 && host.Crew[1].Id != 0) self.FrameRpc(view.Encode());
            if (trace && host.Tick % 25 == 0)
                Debug.Log($"[Spill] run={view.Epoch} t={view.Tick} p1={view.Crew[0].Id} p2={view.Crew[1].Id} " +
                    $"down={view.Crew[0].Down}/{view.Crew[1].Down} contacts={view.Touches[0]}/{view.Touches[1]} " +
                    $"released={view.Count} loose={view.Count - view.Received - view.Falling} falling={view.Falling} received={view.Received}");
        }
        void OnGUI()
        {
            float w = Screen.width, h = Screen.height;
            if (!Online || menu)
            {
                GUILayout.BeginArea(new Rect(w * .5f - 175, h * .5f - 132, 350, 264), GUI.skin.box);
                GUILayout.Label("DECK PRACTICE    /    TWO PUSHERS");
                GUILayout.Label("Isolated drill   •   No sale or company save");
                if (menu && Online)
                {
                    if (GUILayout.Button("Resume")) { menu = false; Lock(true); }
                    if (GUILayout.Button("Leave drill")) { menu = false; Lock(false); net.Shutdown(); }
                }
                else if (!net.IsListening && !net.ShutdownInProgress)
                {
                    if (GUILayout.Button("Host deck")) StartDrill(true, address);
                    address = GUILayout.TextField(address, 32);
                    if (GUILayout.Button("Join by IPv4")) StartDrill(false, address);
                    GUILayout.Label(note);
                }
                else if (GUILayout.Button("Cancel connection")) net.Shutdown();
                GUILayout.Label("WASD walk    Mouse aim    Hold LMB to lower\nF3 overhead    Esc menu    UDP 7816");
                GUILayout.EndArea();
                return;
            }
            string state = Stale ? "LINK LOST" : view.Open ? "HATCH OPEN" : "HATCH CLOSED";
            int total = view.Source == Origin.Trawl ? SpillBed.Capacity : 4;
            GUI.Box(new Rect(12, 12, Mathf.Min(580, w - 24), 64),
                $"{view.Source.ToString().ToUpperInvariant()}    /    P{seat + 1}    •    {state}    •    Run {view.Epoch}    Tick {view.Tick}\n" +
                $"Waiting {total - view.Count}     On deck {view.Count - view.Received - view.Falling}     Falling {view.Falling}     Received {view.Received}/{total}\n" +
                Status(0) + "        " + Status(1));
            GUI.Box(new Rect(12, h - 64, w - 24, 52),
                "WASD walk    Aim with mouse    Hold LMB + walk to push    Release to lift    F3 view    Esc menu\n" +
                (net.IsHost ? "Space spill    H gate (when clear)    F8 trawl    Shift+F8 scoop    F9 trace " + (trace ? "ON" : "OFF") :
                    view.Released ? "Work toward the striped rim" : "Waiting for host to release the catch"));
        }
        string Status(int i) => (i == 0 ? "Amber  " : "Blue  ") + (view.Crew[i].Id == 0 ? "vacant" :
            (view.Crew[i].Down ? "down" : "lifted") + "   contacts " + view.Touches[i]);
    }
}
