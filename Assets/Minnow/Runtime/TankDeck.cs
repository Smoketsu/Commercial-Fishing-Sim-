using System.IO;
using Unity.Netcode;
using Unity.Netcode.Transports.UTP;
using UnityEngine;
using UnityEngine.InputSystem;
using V = System.Numerics.Vector2;

namespace Minnow.LiveCatch
{
    // The live crab practice scene: connection, controls and on-screen text. Rules live in TankTrial.
    public sealed partial class TankDeck : MonoBehaviour
    {
        public static TankDeck Active { get; private set; } // The one practice deck in the scene.
        public NetworkManager net;      // Set by TankBuilder.
        public UnityTransport transport; // Set by TankBuilder.
        public Camera eyes;             // The player's view.
        public Ocean sea;               // Water around the deck, scenery only.
        public Material[] paint;        // Colours in the order of TankBuilder.Colors.
        public Shader signShader;       // Set by TankBuilder. Letters that solid objects hide.
        public const ushort Port = 7823;
        TankPeer self;                  // This player's own network link.
        TankTrial host;                 // The rules. Only the host has one.
        TankState view = new TankState(); // What is drawn. The host draws its own state.
        TankTrace trace = new TankTrace(); // Shared White Shelf event log for this machine.
        string address = "127.0.0.1", note = ""; // Address typed in the menu, and its message line.
        bool menu, overhead;            // Pause menu open, and view from above.
        float yaw, pitch = 30;          // Where the player looks, degrees.
        // Metres to the point looked at, found from eye height above a basket and the look angle.
        float Ahead => pitch < 5 ? 1.9f : Mathf.Clamp(1.03f / Mathf.Tan(pitch * Mathf.Deg2Rad), .5f, 1.9f);
        float lastFrame;                // Real time of the last picture from the host, seconds.
        int sequence;                   // Number of the last message sent. Shared by walking and actions.
        int generation;                 // Run counter on the host.
        int rank;                       // Reserve Air rank used by the next reset.
        FlowSource heard = FlowSource.Main; // Last flow state announced in a caption.
        bool turned = true;             // Whether the pump was turning at that caption.
        int answered;                   // Last request whose reply was shown.
        int lost;                       // Number of half-value baskets already announced.
        string caption = "";            // Large message line.
        float captionUntil;             // Real time when the caption disappears, seconds.
        bool Online => self && self.IsSpawned;
        bool Stale => !net.IsHost && Time.unscaledTime - lastFrame > .45f; // No recent picture from the host.
        int Seat => view.Find(net.LocalClientId + 1); // This player's crew seat, or -1.
        public TankState Latest => view;
        public TankTrial Host => host;

        void Awake()
        {
            if (!signShader) // A deck generated before the signs had their own shader.
            { Debug.LogError("[Tank] Run Minnow > Live crab tank > Generate practice deck again"); enabled = false; return; }
            Active = this;
            Application.runInBackground = true;
            Time.fixedDeltaTime = 1f / TankState.Hz;
            net.ConnectionApprovalCallback = (req, res) =>
            {
                res.Approved = net.ConnectedClientsIds.Count < TankState.Seats;
                res.CreatePlayerObject = res.Approved;
                res.Pending = false;
                if (!res.Approved) res.Reason = "All six places are in use";
            };
            net.OnClientDisconnectCallback += Disconnected;
            sea.Set(0, 1, 0);
            eyes.fieldOfView = 74;
            BuildDeck();
        }
        void OnDestroy()
        {
            SaveTrace();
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
        // server = host the run, otherwise join the computer at ip.
        public void StartDrill(bool server, string ip)
        {
            if (net.IsListening || net.ShutdownInProgress) return;
            if (!server && (!System.Net.IPAddress.TryParse(ip, out var parsed) ||
                parsed.AddressFamily != System.Net.Sockets.AddressFamily.InterNetwork))
            { note = "Enter the host IPv4 address"; return; }
            view = new TankState();
            menu = overhead = false;
            lastFrame = Time.unscaledTime;
            host = null;
            if (server) { host = new TankTrial(++generation, 6, 3, rank); view = host.State; }
            transport.SetConnectionData(server ? "127.0.0.1" : ip, Port, server ? (outDir == null ? "0.0.0.0" : "127.0.0.1") : null); // A scripted host takes no other PC.
            if (!(server ? net.StartHost() : net.StartClient())) note = "Unable to start the practice";
        }
        public void Bind(TankPeer who)
        {
            self = who;
            menu = false;
            Lock(who != null && outDir == null); // A scripted window leaves the mouse free.
            if (who == null) SaveTrace();
        }
        public void Arrive(ulong id)
        {
            if (host.Join(id) < 0 && id > 1) net.DisconnectClient(id - 1);
        }
        public void Leave(ulong id) => host?.Leave(id);
        public void Receive(byte[] packet)
        {
            var next = view.Read(packet);
            if (next == null) return;
            view = next;
            lastFrame = Time.unscaledTime;
            trace.Note(view);
        }
        public void Drive(ulong id, int epoch, int seq, float x, float z, float angle) => host?.Drive(id, epoch, seq, new V(x, z), angle);
        public void Act(ulong id, int epoch, int seq, Verb verb, int arg) => host?.Act(id, epoch, seq, verb, arg);

        // full = start with four baskets in the tank and none waiting. Otherwise three seated, three in the pot.
        public void ResetDeck(bool full)
        {
            if (!net.IsHost || host == null) return;
            var next = new TankTrial(++generation, full ? 4 : 6, full ? 4 : 3, rank);
            foreach (var c in host.State.Crew) next.Join(c.Id);
            host = next;
            view = host.State;
        }
        void SaveTrace()
        {
            if (trace.Rows.Count < 2) return;
            string path = Path.Combine(outDir ?? Application.persistentDataPath,
                $"LiveCatch-{(host != null ? "host" : "guest")}-{System.DateTime.UtcNow:yyyyMMdd-HHmmss}.csv");
            File.WriteAllLines(path, trace.Rows);
            Debug.Log("[Tank] trace saved to " + path);
            trace = new TankTrace();
        }
        void Send(Verb verb, int arg)
        {
            if (verb == Verb.None) return;
            if (net.IsHost) Act(net.LocalClientId + 1, view.Epoch, ++sequence, verb, arg);
            else self.ActRpc(view.Epoch, ++sequence, (byte)verb, arg);
        }
        void Update()
        {
            var k = Keyboard.current;
            if (!Online || k == null || outDir != null) return;
            if (k.escapeKey.wasPressedThisFrame) { menu = !menu; Lock(!menu); }
            if (!Application.isFocused || menu) return;
            if (k.f3Key.wasPressedThisFrame) overhead = !overhead;
            if (net.IsHost)
            {
                if (k.f5Key.wasPressedThisFrame) host.TripTank(59 * TankState.Hz);
                if (k.f6Key.wasPressedThisFrame) host.TripTank(60 * TankState.Hz);
                if (k.f7Key.wasPressedThisFrame) host.BlockReturn();
                if (k.f8Key.wasPressedThisFrame) ResetDeck(k.leftShiftKey.isPressed);
                if (k.f9Key.wasPressedThisFrame) { rank = (rank + 1) % 5; Say($"Next reset uses Reserve Air rank {rank}"); }
            }
            int seat = Seat;
            if (seat < 0 || Stale) return;
            if (k.eKey.wasPressedThisFrame) { var s = view.Suggest(seat, false, Ahead); Send(s.Verb, s.Arg); }
            if (k.fKey.wasPressedThisFrame) { var s = view.Suggest(seat, true, Ahead); Send(s.Verb, s.Arg); }
            if (k.qKey.wasPressedThisFrame) Send(Verb.CallHold, 0);
            if (k.rKey.wasPressedThisFrame) Send(Verb.CallOpen, 0);
            if (TankState.Near(view.Crew[seat].Position, TankState.Panel))
            {
                for (int i = 0; i < 7; i++) // Number keys 1 to 7 throw the seven breakers.
                    if (k[(Key)((int)Key.Digit1 + i)].wasPressedThisFrame)
                        Send((view.Want & (Load)(1 << i)) != 0 ? Verb.SwitchOff : Verb.SwitchOn, i);
                if (k.digit8Key.wasPressedThisFrame) Send(view.HeatToBrake ? Verb.HeatCabin : Verb.HeatBrake, 0);
            }
            if (Mouse.current == null) return;
            Vector2 d = Mouse.current.delta.ReadValue(); // Mouse travel since the last frame, pixels.
            yaw = Mathf.DeltaAngle(0, yaw + d.x * .13f);
            pitch = Mathf.Clamp(pitch - d.y * .13f, -60, 84);
        }
        void FixedUpdate()
        {
            if (!Online) return;
            float x = 0, z = 0; // Wanted direction: right and ahead.
            var k = Keyboard.current;
            if (outDir != null) z = Stale ? 0 : goAhead;
            else if (!menu && Application.isFocused && !Stale && k != null)
            {
                x = (k.dKey.isPressed ? 1 : 0) - (k.aKey.isPressed ? 1 : 0);
                z = (k.wKey.isPressed ? 1 : 0) - (k.sKey.isPressed ? 1 : 0);
            }
            if (!net.IsHost)
            {
                if (view.Epoch > 0) self.DriveRpc(view.Epoch, ++sequence, x, z, yaw * Mathf.Deg2Rad);
                Announce();
                return;
            }
            Drive(net.LocalClientId + 1, view.Epoch, ++sequence, x, z, yaw * Mathf.Deg2Rad);
            host.Step();
            trace.Note(view);
            Announce();
            if (view.Tick % 3 == 0 && net.ConnectedClientsIds.Count > 1) self.FrameRpc(view.Encode());
        }
        void Say(string text) { caption = text; captionUntil = Time.unscaledTime + 4; }
        // Captions for the changes a player would otherwise only hear.
        void Announce()
        {
            int seat = Seat;
            if (seat < 0) return;
            var flow = view.Flow;
            if (flow != heard || view.Turning != turned) // A blocked pump can stop without the flow changing.
                Say(flow == FlowSource.Main ? "Water is moving again" : flow == FlowSource.Reserve ? "Main power lost. Backup is moving the water" :
                    view.Turning ? "Pump is running but no water is moving. Clear the return valve" : "Pump stopped. No water is moving");
            heard = flow; turned = view.Turning;
            int half = 0; // Baskets at half value now.
            foreach (var l in view.Lots) if (l.Halved) half++;
            if (half > lost) Say("Crab went too long without water and dropped to half value");
            lost = half;
            var me = view.Crew[seat]; // This player.
            if (me.LastSeq != answered && Reason(me.Last) != "") Say(Reason(me.Last));
            answered = me.LastSeq;
        }

        static readonly string[] Circuits = { "Sorter", "Icer", "Cutter", "Winch", "Heat", "Tank", "Bilge" };
        static string Prompt(TankState s, (Verb Verb, int Arg) p) => p.Verb switch
        {
            Verb.Take => s.Aboard >= TankState.Slots ? "Tank is full. Land a basket first" : "Take the next basket",
            Verb.Seat => $"Put the basket in slot {p.Arg + 1}",
            Verb.Latch => $"Latch slot {p.Arg + 1}",
            Verb.Unlatch => $"Unlatch slot {p.Arg + 1}",
            Verb.Lift => s.Lots[s.InSlot(p.Arg)].Latched ? "" : $"Lift out basket {p.Arg + 1}",
            Verb.SetDown => "Set the basket down",
            Verb.PickUp => "Pick up the basket",
            Verb.Land => "Land the basket",
            Verb.ClearReturn => "Clear the return valve",
            _ => ""
        };
        static string Reason(Answer a) => a switch
        {
            Answer.TankFull => "Tank is full. The basket stays in the pot",
            Answer.SlotTaken => "That slot is taken. You still have the basket",
            Answer.LatchShut => "Unlatch it first",
            Answer.HandsFull => "Your hands are full",
            Answer.HandsEmpty => "You have no basket",
            Answer.TooFar => "Move closer",
            Answer.NothingThere => "Nothing there",
            Answer.Waiting => "Waiting for free power. Switch something else off",
            _ => ""
        };
        static string Seconds(int ticks) => Mathf.CeilToInt(ticks / (float)TankState.Hz) + " s";

        GUIStyle dark; // White text on a nearly solid dark box, readable over any background.
        void Panel(Rect at, string text)
        {
            if (dark == null)
            {
                var back = new Texture2D(1, 1); // One pixel stretched over the box.
                back.SetPixel(0, 0, new Color(.03f, .07f, .09f, .9f)); back.Apply();
                dark = new GUIStyle(GUI.skin.box);
                dark.normal.background = back; dark.normal.textColor = Color.white;
            }
            GUI.Box(at, text, dark);
        }
        void OnGUI()
        {
            float w = Screen.width, h = Screen.height;
            int seat = Online ? Seat : -1;
            if (!Online || menu)
            {
                GUILayout.BeginArea(new Rect(w * .5f - 190, h * .5f - 150, 380, 300), GUI.skin.box);
                GUILayout.Label("LIVE CRAB TANK    /    UP TO SIX CREW");
                GUILayout.Label("Practice only. Nothing is sold or saved to a company.");
                if (menu && Online)
                {
                    if (GUILayout.Button("Resume")) { menu = false; Lock(true); }
                    if (GUILayout.Button("Leave practice")) { menu = false; Lock(false); net.Shutdown(); }
                }
                else if (!net.IsListening && !net.ShutdownInProgress)
                {
                    if (GUILayout.Button("Host practice")) StartDrill(true, address);
                    address = GUILayout.TextField(address, 32);
                    if (GUILayout.Button("Join by IPv4")) StartDrill(false, address);
                    GUILayout.Label(note);
                }
                else if (GUILayout.Button("Cancel connection")) net.Shutdown();
                GUILayout.Label("WASD walk    Mouse look    E use    F lift or set down\nQ call hold    R call open slot    F3 overhead    Esc menu");
                GUILayout.EndArea();
                return;
            }
            if (seat < 0) { Panel(new Rect(12, 12, 260, 28), Stale ? "LINK LOST" : "Waiting for the host"); return; }

            // Top left: the tank at a glance. Words carry the meaning, so no colour is needed.
            string water = view.Flow == FlowSource.Main ? "WATER MOVING" :
                view.Flow == FlowSource.Reserve ? $"ON BACKUP, {Seconds(view.Reserve)} left" :
                view.Turning ? "NO FLOW: return blocked, pump still running" : view.Tripped ? "NO FLOW: tank breaker tripped" : "NO FLOW: tank has no power";
            int left = view.Remaining; // Ticks until a basket drops to half value, or -1.
            string text = (Stale ? "LINK LOST    " : "") + water + (left >= 0 ? $"\nHalf value in {Seconds(left)}" : "");
            for (int i = 0; i < TankState.Slots; i++)
            {
                int lot = view.InSlot(i);
                text += $"\nSlot {i + 1}: " + (lot < 0 ? "empty" : view.Lots[lot].Grade + "% value" + (view.Lots[lot].Latched ? "" : ", LATCH OPEN") +
                    (!view.Lots[lot].Halved && view.Lots[lot].NoFlow > 0 && view.Wet(view.Lots[lot]) ? $", recovering {Seconds(view.Lots[lot].NoFlow)}" : ""));
            }
            Panel(new Rect(12, 12, 330, 118), text);

            int waiting = 0; // Baskets still in the pot.
            string receipt = "Landed baskets (test value, not a sale)";
            foreach (var l in view.Lots)
            {
                if (l.Place == Place.Pot) waiting++;
                if (l.Place != Place.Landed) continue;
                receipt += $"\nLot {l.Operation & 255}: ${l.BaseCents / 100f:0.00}" +
                    (l.Halved ? $" less tank loss ${(l.BaseCents - l.Cents) / 100f:0.00}" : "") + $" = ${l.Cents / 100f:0.00}";
            }
            Panel(new Rect(w - 412, 12, 400, 118), $"Baskets waiting in the pot: {waiting}\n" + receipt);

            if (TankState.Near(view.Crew[seat].Position, TankState.Panel))
            {
                string board = $"POWER PANEL   {view.Used} of {TankState.Capacity} units";
                for (int i = 0; i < 7; i++)
                {
                    var c = (Load)(1 << i); // One circuit.
                    board += $"\n{i + 1}  {Circuits[i]} ({TankState.Units(c)}): " +
                        ((view.On & c) != 0 ? "on" : (view.Want & c) != 0 ? "WAITING" : "off");
                }
                Panel(new Rect(12, 140, 240, 170), board + $"\n8  Heat goes to the {(view.HeatToBrake ? "brake" : "cabin")}");
            }
            var use = view.Suggest(seat, false, Ahead); // What E would do here.
            var lift = view.Suggest(seat, true, Ahead); // What F would do here.
            string keys = Prompt(view, use), other = Prompt(view, lift);
            string line = (keys == "" ? "" : "E  " + keys) + (other == "" || lift.Verb == use.Verb ? "" : "      F  " + other);
            Panel(new Rect(w * .5f - 260, h - 96, 520, 28), line);
            if (Time.unscaledTime < captionUntil) Panel(new Rect(w * .5f - 260, h * .22f, 520, 28), caption);
            if (view.CallAt > 0 && view.Tick - view.CallAt < 4 * TankState.Hz)
                Panel(new Rect(w * .5f - 260, h * .22f + 34, 520, 28),
                    $"Crew {view.CallBy + 1}: " + (view.Call == Verb.CallHold ? "HOLD the next basket" : "A slot is open, send one"));
            Panel(new Rect(12, h - 60, w - 24, 48), "WASD walk    E use    F lift or set down    Q call hold    R call open slot    F3 view    Esc menu\n" +
                (net.IsHost ? $"Host: F5 power off 59 s    F6 power off 60 s    F7 block return    F8 reset    Shift+F8 reset with a full tank    F9 backup rank {rank}" : ""));
        }
    }
}
