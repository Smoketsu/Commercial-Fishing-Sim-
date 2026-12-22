using System;
using System.IO;
using Unity.Netcode;
using Unity.Netcode.Transports.UTP;
using UnityEngine;
using UnityEngine.InputSystem;

namespace Minnow.Icing
{
    // The icing practice scene: menu, input, network and on-screen text. The rules live in IceTrial.
    // Drawing is in IcingDeck.View.cs and the scripted runs are in IcingDeck.Script.cs.
    public sealed partial class IcingDeck : MonoBehaviour
    {
        public static IcingDeck Active { get; private set; }
        public NetworkManager net;       // set by IcingBuilder, as are the next four
        public UnityTransport transport;
        public Camera eyes;
        public Ocean sea;                // only its sky and light are used here
        public Material[] paint;         // colours, in the order IcingBuilder lists them
        public const ushort Port = 7822; // UDP
        public const int Protocol = 2222; // refuses a connection from any other trial or version

        IcingPeer self;                  // this player's network object
        IceTrial host;                   // the real drill, only on the host
        IceFrame view = new IceFrame();  // the picture everyone draws from
        string address = "127.0.0.1", note = ""; // typed host address, last menu message
        bool menu, outside, steady, numbers;     // Esc menu, outside camera, level horizon, test numbers on screen
        float yaw, pitch = 18,           // deg, where this player looks
            lastFrame,                   // s, when the last picture arrived
            cutHeld;                     // s the cut-away key has been held
        int sequence, orders,            // counts of held-control and order messages sent
            generation,                  // last run number used
            swungAt = -999,              // tick of this player's last swing
            aim = -1;                    // patch this player is pointing at
        Start begin = Start.WhiteShelf; Sky sky = Sky.Storm; bool landed; // host's choices for the next run

        public IceFrame Latest => view;
        public IceTrial Host => host;
        bool Online => self && self.IsSpawned;
        bool Stale => !net.IsHost && Time.unscaledTime - lastFrame > .45f;
        ulong Me => net.LocalClientId + 1;
        int Seat => view.Find(Me);
        static readonly string[] Names = { "Amber", "Blue", "Green", "Red", "White", "Violet" };
        static readonly string[] Calls = { "", "Hold the crane", "Load secured", "Clear starboard", "Heat to brake", "Deck clear" };

        void Awake()
        {
            Active = this;
            Application.runInBackground = true;
            Time.fixedDeltaTime = .02f;
            net.ConnectionApprovalCallback = (req, res) =>
            {
                res.Approved = net.ConnectedClientsIds.Count < IceTrial.Seats;
                res.CreatePlayerObject = res.Approved;
                res.Pending = false;
                if (!res.Approved) res.Reason = "All six places are taken";
            };
            net.OnClientDisconnectCallback += Disconnected;
            sea.Set(1, 1, 1);
            sea.water.enabled = false; // the drill draws the exact sea its hull rides on
            eyes.fieldOfView = 76;
            eyes.farClipPlane = 600;
            BuildScene();
            ReadScript();
        }
        void OnDestroy()
        {
            SaveTrace();
            if (net) net.OnClientDisconnectCallback -= Disconnected;
            if (Active == this) { Active = null; Lock(false); }
        }
        void Disconnected(ulong id)
        {
            if (id == net.LocalClientId || (!net.IsServer && id == NetworkManager.ServerClientId))
            {
                note = string.IsNullOrEmpty(net.DisconnectReason) ? "Disconnected. Check the host and that both builds match." : net.DisconnectReason;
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
                parsed.AddressFamily != System.Net.Sockets.AddressFamily.InterNetwork)) { note = "Enter the host's IPv4 address"; return; }
            view = new IceFrame();
            sequence = orders = 0;
            menu = outside = false;
            note = "";
            lastFrame = Time.unscaledTime;
            host = server ? NewRun() : null;
            transport.SetConnectionData(server ? "127.0.0.1" : ip, Port, server ? "0.0.0.0" : null);
            if (!(server ? net.StartHost() : net.StartClient())) { note = "Could not start. Is UDP " + Port + " already in use?"; host = null; }
        }
        IceTrial NewRun() => new IceTrial(++generation, begin, sky, landed) { Log = new IceTrace("unity-" + begin + "-" + sky + "-" + generation) };
        public void Bind(IcingPeer who) { self = who; menu = false; Lock(who != null && plan == null); }
        public void Arrive(ulong id)
        {
            if (host.Join(id)) Debug.Log($"[Icing] joined id={id} seat={host.Find(id) + 1} run={host.Epoch}");
        }
        public void Leave(ulong id) => host?.Leave(id);
        public void Receive(byte[] raw) { if (IceFrame.Read(ref view, raw)) lastFrame = Time.unscaledTime; }
        public void Drive(ulong id, int epoch, int seq, float walkS, float walkF, float aimYaw, bool act) => host?.Drive(id, epoch, seq, walkS, walkF, aimYaw, act);
        public void Do(ulong id, int epoch, int number, Order what, int arg, int revision) => host?.Do(id, epoch, number, what, arg, revision);
        void Send(Order what, int arg = 0, int revision = 0)
        {
            if (net.IsHost) Do(Me, view.Epoch, ++orders, what, arg, revision);
            else self.OrderRpc(view.Epoch, ++orders, (byte)what, arg, revision);
        }

        // Starts over with the same people. Host only.
        public void Restart(Start load, Sky weather, bool potLanded)
        {
            if (!net.IsHost || host == null) return;
            SaveTrace();
            begin = load; sky = weather; landed = potLanded;
            var next = NewRun();
            foreach (var c in host.Crew) if (c.Id != 0) next.Join(c.Id);
            host = next;
            view = new IceFrame();
            view.Capture(host);
        }
        // Writes the shared WS-01 columns next to the game's other data.
        string SaveTrace()
        {
            if (host?.Log == null || host.Tick == 0) return null;
            try
            {
                string dir = outDir ?? Path.Combine(Application.persistentDataPath, "Icing");
                Directory.CreateDirectory(dir);
                string path = Path.Combine(dir, $"{host.Log.RunId}-{DateTime.Now:yyyyMMdd-HHmmss}.csv");
                File.WriteAllText(path, host.Log.ToString());
                Debug.Log("[Icing] trace " + path);
                host.Log = null; // written once
                return path;
            }
            catch (IOException e) { Debug.LogWarning("[Icing] trace not saved: " + e.Message); return null; }
        }

        void Update()
        {
            var k = Keyboard.current;
            if (!Online || k == null || plan != null) return;
            if (k.escapeKey.wasPressedThisFrame) { menu = !menu; Lock(!menu); }
            if (!Application.isFocused || menu || Seat < 0) return;
            if (k.f3Key.wasPressedThisFrame) outside = !outside;
            if (k.f4Key.wasPressedThisFrame) steady = !steady;
            if (k.f9Key.wasPressedThisFrame) numbers = !numbers;
            if (net.IsHost)
            {
                if (k.f8Key.wasPressedThisFrame) Restart(begin, sky, landed);
                else if (k.f5Key.wasPressedThisFrame) Restart((Start)(((int)begin + 1) % 4), sky, landed);
                else if (k.f6Key.wasPressedThisFrame) Restart(begin, (Sky)(((int)sky + 1) % 4), landed);
                else if (k.f7Key.wasPressedThisFrame) Restart(begin, sky, !landed);
            }
            if (Mouse.current != null)
            {
                Vector2 d = Mouse.current.delta.ReadValue(); // pixels moved
                yaw = Mathf.DeltaAngle(0, yaw + d.x * .13f);
                pitch = Mathf.Clamp(pitch - d.y * .13f, -70, 80);
            }
            Hand c = view.Crew[Seat];
            if (k.eKey.wasPressedThisFrame) Send(Order.Use);
            if (k.gKey.wasPressedThisFrame) Send(Order.Drop);
            int digit = Digit(k); // 1..7, or 0
            if (c.At == Post.Panel && !k.leftShiftKey.isPressed)
            {
                if (digit > 0) Send(Order.Circuit, 1 << (digit - 1));
                if (k.hKey.wasPressedThisFrame) Send(Order.Route, view.Route == Heat.Brake ? 0 : 1);
            }
            else if (digit > 0 && digit <= 5) Send(Order.Call, digit);
            if (c.At != Post.Brake) { cutHeld = 0; return; }
            if (k.xKey.wasPressedThisFrame) Send(Order.Stop);
            if (k.rKey.wasPressedThisFrame) Send(Order.Reset);
            if (k.fKey.wasPressedThisFrame) Send(Order.Secure);
            float was = cutHeld; // s held before this frame
            cutHeld = k.kKey.isPressed ? cutHeld + Time.unscaledDeltaTime : 0;
            if (was < 1.5f && cutHeld >= 1.5f) Send(Order.Cut);
        }
        static int Digit(Keyboard k)
        {
            for (int i = 0; i < 7; i++) if (k[Key.Digit1 + i].wasPressedThisFrame) return i + 1;
            return 0;
        }

        void FixedUpdate()
        {
            if (!Online) return;
            if (net.IsHost && view.Epoch != host.Epoch) view.Capture(host);
            if (view.Epoch == 0 || Seat < 0) return;
            float walkS = 0, walkF = 0; bool act = false; // this tick's held controls
            if (plan != null) Script(ref walkS, ref walkF, ref act);
            else
            {
                var k = Keyboard.current;
                if (!menu && Application.isFocused && !Stale && k != null)
                {
                    walkS = (k.dKey.isPressed ? 1 : 0) - (k.aKey.isPressed ? 1 : 0);
                    walkF = (k.wKey.isPressed ? 1 : 0) - (k.sKey.isPressed ? 1 : 0);
                    act = Mouse.current != null && Mouse.current.leftButton.isPressed;
                }
                Hand c = view.Crew[Seat];
                aim = Aim(c);
                // Holding the button keeps swinging, so nobody has to click hundreds of times.
                // Abs, because a new run counts from 0 again and an old swing must not lock the mallet.
                if (act && aim >= 0 && c.At == Post.None && Has(c, Tool.Mallet) && Mathf.Abs(view.Tick - swungAt) >= 32)
                {
                    swungAt = view.Tick;
                    Send(Order.Strike, aim, view.Revision[aim]);
                }
            }
            if (net.IsHost)
            {
                Drive(Me, view.Epoch, ++sequence, walkS, walkF, yaw * Mathf.Deg2Rad, act);
                host.Step();
                view.Capture(host);
                if (host.Tick % 3 == 0 && net.ConnectedClientsIds.Count > 1) self.FrameRpc(view.Encode());
            }
            else self.DriveRpc(view.Epoch, ++sequence, walkS, walkF, yaw * Mathf.Deg2Rad, act);
        }
        bool Has(Hand c, Tool kind) => c.Tool >= 0 && view.Tools[c.Tool].Kind == kind;
        // The reachable patch nearest the middle of the player's view. The host checks reach again.
        int Aim(Hand c)
        {
            int best = -1; float close = 40; // deg away from the middle of the screen
            for (int i = 0; i < IceField.Count; i++)
            {
                var p = IceField.Patches[i];
                if (i == IceField.Pot && view.Pot != PotState.Secured) continue;
                Vector3 to = new Vector3((float)(p.S - c.S), (float)p.U - Eye, (float)(p.F - c.F));
                if (new Vector2(to.x, to.z).magnitude > IceTrial.Reach) continue;
                float off = Vector3.Angle(to, Quaternion.Euler(pitch, yaw, 0) * Vector3.forward);
                if (off < close) { close = off; best = i; }
            }
            return best;
        }

        // ---- on-screen text ---------------------------------------------------------------------------
        void OnGUI()
        {
            float scale = Mathf.Max(1, Screen.height / 720f); // keeps text the same size on larger screens
            GUI.matrix = Matrix4x4.Scale(new Vector3(scale, scale, 1));
            float w = Screen.width / scale, h = Screen.height / scale;
            if (!Online || menu) { Menu(w, h); return; }
            if (view.Epoch == 0 || Seat < 0) { GUI.Box(new Rect(w / 2 - 110, h / 2 - 14, 220, 28), "Waiting for the host"); return; }
            Hand c = view.Crew[Seat];
            Needle(w / 2, 14);
            string crane = view.Pot == PotState.Secured ? "CRANE   Pot secured" : view.Pot == PotState.Gone ? "CRANE   Pot cut away" :
                view.Turning ? "! CRANE MOVING   Keep out of the marked arc" : !view.Calm ? "! POT SWINGING   Keep out of the marked arc" : "CRANE   Pot hanging, brake holding";
            GUI.Box(new Rect(12, 12, 330, 26), crane);
            if (Stale) GUI.Box(new Rect(12, 42, 330, 26), "LINK LOST");
            float y = 72; // px, next call line
            for (int i = 0; i < view.Crew.Length; i++)
            {
                var o = view.Crew[i];
                if (o.Id == 0 || o.Call == Call.None || view.Tick - o.CalledAt > IceTrial.CallTicks) continue;
                GUI.Box(new Rect(12, y, 330, 26), $"{Names[i]}: \"{Calls[(int)o.Call]}\""); y += 28;
            }
            if (view.Lost) GUI.Box(new Rect(w / 2 - 210, h / 2 - 30, 420, 54), "She has gone too far over to recover. The drill ends here.\n" + (net.IsHost ? "F8 starts again" : "Waiting for the host to start again"));
            if (numbers) Numbers(w);
            GUI.Box(new Rect(12, h - 62, w - 24, 50), Prompt(c) + "\n" + (plan != null ? "SCRIPTED PLAYER, " + plan :
                "WASD walk   Mouse look   E use   G drop   1-5 calls   F3 outside view   F4 level horizon   F9 numbers   Esc menu" + (net.IsHost ? "   F8 restart" : "")));
        }
        string Prompt(Hand c)
        {
            if (c.At == Post.Helm) return $"HELM   A/D course {view.Helm:0}, heading {view.Heading:0}   W/S throttle {view.Throttle * 100:0}%   Wind and sea from {IceHull.SwellFrom:0}   E leave";
            if (c.At == Post.Brake) return view.Pot != PotState.Hanging ? "BRAKE   Nothing on the crane   E leave" :
                (view.Tripped ? "STOPPED   R reset" : view.Across < 1 ? "Hold left mouse to swing the pot in, let go to brake" : view.Held && view.Calm ? "F secure the pot" : "Wait for the swing to settle") + "   X emergency stop   Hold K to cut it away   E leave";
            if (c.At == Post.Panel) return $"POWER {IceBoard.Units(view.Granted)}/{IceBoard.Limit}   {Switches()}   H heat goes to {(view.Route == Heat.Brake ? "BRAKE" : "CABIN")}   E leave";
            string near = "";
            for (int p = 1; p < IceTrial.PostS.Length; p++)
                if (IceTrial.Far(c.S, c.F, IceTrial.PostS[p], IceTrial.PostF[p]) < IceTrial.Grab) near = "E use " + ((Post)p == Post.Helm ? "helm" : (Post)p == Post.Brake ? "crane brake" : "power panel") + "   ";
            for (int i = 0; near == "" && i < view.Tools.Length; i++)
                if (view.Tools[i].Owner < 0 && IceTrial.Far(c.S, c.F, view.Tools[i].S, view.Tools[i].F) < IceTrial.Grab) near = "E take " + (view.Tools[i].Kind == Tool.Mallet ? "mallet" : "pusher") + "   ";
            string said = c.Said == Reply.Choked ? "Too much loose ice below. Clear the deck first." : c.Said == Reply.Bare ? "Bare metal." : "";
            if (Has(c, Tool.Mallet)) return near + (aim >= 0 ? "Hold left mouse to break the ice   " : "Face a crusted surface and get close   ") + said;
            if (Has(c, Tool.Pusher)) return near + "Hold left mouse and walk to push loose ice over the side. It still weighs her down until it goes.";
            return near + "Take a mallet or a pusher from the rack by the wheelhouse";
        }
        string Switches()
        {
            string s = "";
            for (int i = 0; i < 7; i++)
            {
                var c = (Load)(1 << i);
                s += $"{i + 1} {c} {((view.Granted & c) != 0 ? "on" : (view.Wanted & c) != 0 ? "WAITING" : "off")}   ";
            }
            return s;
        }
        // The damped tilt needle, with words and an arrow so the side never depends on colour.
        void Needle(float x, float y)
        {
            GUI.Box(new Rect(x - 130, y, 260, 58), "");
            GUI.Label(new Rect(x - 124, y + 4, 60, 20), "PORT"); GUI.Label(new Rect(x + 52, y + 4, 80, 20), "STARBOARD");
            float lean = Mathf.Clamp((float)view.Needle, -12, 12); // deg of standing list
            GUI.Box(new Rect(x - 1, y + 24, 2, 14), "");
            GUI.Box(new Rect(x - 5 + lean * 9, y + 22, 10, 18), "");
            GUI.Label(new Rect(x - 90, y + 38, 200, 20), lean > 1.5f ? "Leaning to starboard  >>" : lean < -1.5f ? "<<  Leaning to port" : "Standing upright");
        }
        void Numbers(float w)
        {
            const double deg = 57.2958; // degrees per radian
            string s = $"Run {view.Epoch}  tick {view.Tick}  {view.Begin} / {view.Sky}\nIce fixed {view.FixedGrams / 1000} kg  loose {view.LooseGrams / 1000}  gone {view.Removed / 1000}\n" +
                $"Roll {view.Roll * deg:0.0}  needle {view.Needle:0.0}  trim {view.Pitch * deg:0.0} deg\nBrake would take {view.Need:0.00} s, last {view.Lag:0.00} s, slack {view.Slack:0.0} m\n" +
                $"Power {IceBoard.Units(view.Granted)}/{IceBoard.Limit}";
            if (net.IsHost) s += "\nF5 load, F6 weather, F7 pot start: " + (landed ? "secured" : "hanging");
            GUI.Box(new Rect(w - 322, 12, 310, 118), s);
        }
        void Menu(float w, float h)
        {
            GUILayout.BeginArea(new Rect(w * .5f - 190, h * .5f - 150, 380, 300), GUI.skin.box);
            GUILayout.Label("WHITE SHELF ICING PRACTICE");
            GUILayout.Label("Ice is building up on the starboard side. Find where the weight is, break it off and push it over. Practice only: no sale, no company save.");
            if (menu && Online)
            {
                if (GUILayout.Button("Resume")) { menu = false; Lock(true); }
                if (net.IsHost && GUILayout.Button("Restart this run")) { Restart(begin, sky, landed); menu = false; Lock(true); }
                if (GUILayout.Button("Leave drill")) { menu = false; SaveTrace(); Lock(false); net.Shutdown(); }
            }
            else if (!net.IsListening && !net.ShutdownInProgress)
            {
                if (GUILayout.Button("Host drill")) StartDrill(true, address);
                address = GUILayout.TextField(address, 32);
                if (GUILayout.Button("Join by IPv4")) StartDrill(false, address);
                GUILayout.Label(note);
            }
            else if (GUILayout.Button("Cancel connection")) net.Shutdown();
            GUILayout.Label("One to six players   UDP " + Port);
            GUILayout.EndArea();
        }
    }
}
