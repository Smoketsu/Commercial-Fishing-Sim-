using System;
using System.IO;
using Unity.Netcode;
using Unity.Netcode.Transports.UTP;
using UnityEngine;
using UnityEngine.InputSystem;
using static Minnow.Processing.Station;

namespace Minnow.Processing
{
    public sealed partial class ProcessingDeck : MonoBehaviour
    {
        public static ProcessingDeck Active
        {
            get; private set;
        }
        public bool heron;
        public Picture Latest => p;
        public void Practice() => StartSession(true);
        public NetworkManager net;
        public UnityTransport transport;
        public ShipView ship;
        public Camera eyes;
        public Ocean sea;
        public Transform templates;
        Drill host;
        Picture p = new Picture();
        ProcessingPeer peer;
        string address = "127.0.0.1", message = "", prompt = "";
        float yaw = 270, pitch = 35, until;
        int seq, motion, seat = -1;
        readonly int[] arrived = new int[6];
        readonly MemoryStream wire = new MemoryStream(1024);
        BinaryWriter writer;
        bool paused, drag;
        Intent stroke;
        Vector2 delta;
        int slot;
        Station target;
        int other;
        void Awake()
        {
            Active = this;
            Application.runInBackground = true;
            Time.fixedDeltaTime = .02f;
            net.ConnectionApprovalCallback = (req, res) =>
            {
                res.Approved = net.ConnectedClientsIds.Count < 6;
                res.CreatePlayerObject = res.Approved;
                res.Pending = false;
            };
            writer = new BinaryWriter(wire);
            sea.Set(0, 1, 0);
            eyes.fieldOfView = 78;
            Rig();
        }
        void OnDestroy()
        {
            if (Active == this)
                Active = null;
            writer?.Dispose();
            Lock(false);
        }
        void Lock(bool on)
        {
            Cursor.lockState = on ? CursorLockMode.Locked : CursorLockMode.None;
            Cursor.visible = !on;
        }
        void StartSession(bool server)
        {
            p = new Picture();
            seat = -1;
            seq = motion = 0;
            paused = false;
            if (server)
            {
                host = new Drill(heron, 1);
                p = host.View;
            }
            transport.SetConnectionData(server ? "127.0.0.1" : address, (ushort)(heron ? 7792 : 7791), server ? "0.0.0.0" : null);
            if (!(server ? net.StartHost() : net.StartClient()))
                message = "Could not start practice";
        }
        public void Bind(ProcessingPeer who)
        {
            peer = who;
            Lock(who != null);
            baseline = false;
            drag = false;
        }
        public void Join(ulong who) => host.Join(who);
        public void Leave(ulong who) => host.Leave(who);
        public void Walk(ulong who, Command c, int epoch)
        {
            int i = host.Watch.Find(who);
            if (i < 0 || epoch != host.Line.Epoch || !c.Valid || c.Seq <= host.Input[i].Seq)
                return;
            arrived[i] = host.Tick;
            host.Input[i] = c;
        }
        public Cause Execute(ulong who, Intent c) => host.Apply(who, c.Epoch, c.Sequence, c.Revision, c.Hold, c.Job, c.At, c.Arg, c.Yaw, c.Pitch);
        public void Feedback(Cause c)
        {
            message = c switch
            {
                Cause.OK => "",
                Cause.Stale => "Load changed • check the station",
                Cause.Reach => "Step closer and face the work",
                Cause.Full => "No room • free a slot",
                Cause.Busy => "Hands occupied",
                _ => "Check lid, route and free space"
            };
            until = Time.time + 1.75f;
        }
        public void Receive(byte[] data)
        {
            using var r = new BinaryReader(new MemoryStream(data));
            p.Read(r);
        }
        void ResetRun(bool cod)
        {
            var next = new Drill(heron, host.Line.Epoch + 1, cod);
            foreach (var s in host.Watch.Crew)
                if (s.Id != 0)
                    next.Join(s.Id);
            host.Line.Finish();
            host = next;
            p = next.View;
            baseline = false;
            drag = false;
        }
        void FixedUpdate()
        {
            if (!peer || !peer.IsSpawned)
                return;
            var k = Keyboard.current;
            var cmd = new Command { Seq = ++motion, Yaw = yaw, Pitch = pitch };
            if (k != null && !paused && Application.isFocused)
            {
                cmd.X = (k.dKey.isPressed ? 1 : 0) - (k.aKey.isPressed ? 1 : 0);
                cmd.Z = (k.wKey.isPressed ? 1 : 0) - (k.sKey.isPressed ? 1 : 0);
                if (k.qKey.isPressed)
                    cmd.Keys |= Buttons.Brace;
                if (Mouse.current != null && Mouse.current.leftButton.isPressed && !drag)
                    cmd.Keys |= Buttons.Reel;
            }
            if (!net.IsHost)
            {
                peer.WalkRpc(new InputPacket { C = cmd }, p.Epoch);
                return;
            }
            Walk(1, cmd, p.Epoch);
            for (int i = 0; i < 6; i++)
                if (host.Tick - arrived[i] > 12)
                {
                    host.Input[i].X = host.Input[i].Z = 0;
                    host.Input[i].Keys = 0;
                }
            host.Step();
            if (host.Tick % 3 == 0 && net.ConnectedClientsIds.Count > 1)
            {
                wire.SetLength(0);
                wire.Position = 0;
                p.Write(writer);
                peer.PictureRpc(wire.ToArray());
            }
        }
        Intent Make(Work job, int arg = 0) => new Intent { Epoch = p.Epoch, Revision = p.Rev, Hold = p.HoldRev, Job = job, At = target, Arg = arg, Yaw = yaw, Pitch = pitch };
        void Send(Intent c)
        {
            drag = false;
            if (c.Job == Work.None)
                return;
            c.Sequence = ++seq;
            if (net.IsHost)
                Feedback(Execute(1, c));
            else
                peer.WorkRpc(c);
        }
        void Update()
        {
            if (!peer || !peer.IsSpawned)
                return;
            var k = Keyboard.current;
            var m = Mouse.current;
            if (k == null || m == null)
                return;
            if (k.escapeKey.wasPressedThisFrame)
            {
                paused = !paused;
                Lock(!paused);
            }
            if (!Application.isFocused || paused)
            {
                drag = false;
                return;
            }
            if (net.IsHost && k.f8Key.wasPressedThisFrame)
            {
                ResetRun(k.leftShiftKey.isPressed);
                return;
            }
            seat = p.Find(net.LocalClientId + 1);
            if (seat < 0)
                return;
            var s = p.Crew[seat];
            var mouse = m.delta.ReadValue();
            if (!drag)
            {
                yaw = Mathf.Repeat(yaw + mouse.x * .115f, 360);
                pitch = Mathf.Clamp(pitch - mouse.y * .115f, -80, 86);
            }
            target = p.Aim(seat, yaw, pitch, out slot, out other);
            bool e = k.eKey.wasPressedThisFrame, r = k.rKey.wasPressedThisFrame, g = k.gKey.wasPressedThisFrame;
            bool click = m.leftButton.wasPressedThisFrame;
            if (!heron && k.f6Key.wasPressedThisFrame)
            {
                Send(Make(Work.Swim));
                return;
            }
            if (!heron && (s.Mode != Mode.Deck || p.Ring.User == s.Id || Deck.Nearby(s.Pos, s.Mode, 0) == Fixture.Ring && target != (Station)16))
            {
                prompt = Watch.Prompt(s, Picture.Pose(p.Tick), p.Ring, 0, 0);
                if (g)
                    Send(Make(Work.Release));
                else if (e)
                    Send(Make(Work.Ring));
                else if (click && p.Ring.User == s.Id)
                    Send(Make(Work.Throw));
                if (e || g || click || s.Mode != Mode.Deck || p.Ring.User == s.Id)
                    return;
                if ((int)target == 255)
                    return;
            }
            int t = p.Held(seat);
            if (g)
            {
                Send(Make(Work.Park));
                return;
            }
            if (m.rightButton.wasPressedThisFrame)
            {
                drag = false;
                return;
            }
            if (drag)
            {
                delta += mouse;
                prompt = "Release to place   /   RMB cancel";
                if (m.leftButton.wasReleasedThisFrame)
                {
                    if (stroke.Job == Work.Sort && Mathf.Abs(delta.x) > 24)
                        stroke.Arg = (stroke.Arg & ~1) | (delta.x > 0 ? 1 : 0);
                    if (stroke.Job == Work.Stroke && delta.magnitude > 12 && delta.magnitude < 52)
                    {
                        drag = false;
                        message = "Follow through or tap to assist";
                        until = Time.time + 1.4f;
                    }
                    else
                        Send(stroke);
                }
                return;
            }
            prompt = "Face a station   /   Q brace   /   G park";
            if (other >= 0)
            {
                prompt = "R   Pass to crew " + (other + 1);
                if (r)
                    Send(Make(Work.Pass, other));
                return;
            }
            if ((int)target >= 20)
                return;
            int n = p.Count(target);
            Work use = Work.None, alt = Work.None, hand = Work.None;
            int arg = 0;
            if (target == A || target == B)
                use = Work.Draw;
            if (target == Brake)
                alt = Work.Brake;
            if (target == Pump)
                alt = Work.Pump;
            if (target >= Tray0 && target <= Tray5)
                use = Work.Recover;
            if (target == Pad)
                use = Work.Stow;
            if (target == Chest)
            {
                alt = Work.Lid;
                if (p.Lid)
                    use = t >= 0 ? Work.Deposit : p.Stage == Pack.Filling ? Work.Ice : p.Stage == Pack.Iced ? Work.Seal : Work.Lift;
                if (use == Work.Ice || use == Work.Seal)
                    hand = use;
            }
            if (target == Table)
            {
                if (t >= 0)
                    use = Work.Lay;
                else if (n > 0)
                {
                    hand = Work.Sort;
                    use = Work.Sweep;
                    arg = (slot << 1) | (p.Fish[2, slot] == 1 ? 0 : 1);
                }
            }
            if (target == Silver || target == Cod)
            {
                use = Work.Collect;
                alt = Work.Undo;
                if (target == Cod && n > 0)
                {
                    hand = Work.Stroke;
                    arg = slot;
                }
            }
            if (target == Output && n > 0)
                use = p.Output == Pack.Iced ? Work.Seal : Work.Lift;
            if (target >= Sorter && target <= Icer)
            {
                int i = (int)target - 5;
                alt = p.State[i] == Fault.Stopped || p.State[i] == Fault.Reset ? Work.Run : Work.Stop;
                if (target == Sorter)
                {
                    use = t >= 0 ? Work.Feed : Work.Route;
                    if (t < 0 && n > 0)
                        hand = Work.Divert;
                }
                if (target == Cutter && p.Wear > 0)
                    use = Work.Clear;
                if (target == Icer)
                    use = Work.Refill;
            }
            string label = target == Table && n > 0 && t < 0 ? (p.Fish[2, slot] == 1 ? "Mackerel ←" : "Cod →") + " #" + (slot + 1) :
                target == Pad ? "Pad " + (p.Slots + 1) : target == Chest && !p.Lid ? "Chest closed" : target.ToString();
            if (target == Cod && n > 0)
                label = (p.Fish[4, slot] == 3 ? "Prepared" : "Whole cod") + " #" + (slot + 1);
            if (target == Cutter && p.Wear >= 2)
                label = p.State[1] == Fault.Stopped ? "Stopped • R clear" : p.Pump ? "Pump priority" : "Debris • E stop first";
            if (target == Sorter && p.State[0] == Fault.Blocked)
                label = "Output full • divert";
            if (target == Icer && p.State[2] == Fault.Blocked)
                label = "Remove output";
            prompt = label + (n > 0 ? "  " + n + "/4  " + p.Grade[(int)target] + "%" : "") +
                (use == Work.None ? "" : "    R  " + use) + (alt == Work.None ? "" : "    E  " + alt) + (hand == Work.None ? "" : "    LMB  " + hand);
            if (e)
                Send(Make(alt));
            else if (r)
                Send(Make(use, arg));
            else if (click && hand != Work.None)
            {
                drag = true;
                stroke = Make(hand, arg);
                delta = Vector2.zero;
            }
        }
        void OnGUI()
        {
            float w = Screen.width, h = Screen.height;
            if (!peer || !peer.IsSpawned || paused)
            {
                GUILayout.BeginArea(new Rect(w / 2 - 175, h / 2 - 145, 350, 300), GUI.skin.box);
                GUILayout.Label(heron ? "BLUE HERON   /   Processing lab" : "TIN MINNOW   /   Hopper trial");
                GUILayout.Label("Practice only   •   No company saves");
                if (paused)
                {
                    if (GUILayout.Button("Resume"))
                    {
                        paused = false;
                        Lock(true);
                    }
                    if (GUILayout.Button("Leave deck"))
                    {
                        paused = false;
                        net.Shutdown();
                        Lock(false);
                    }
                }
                else if (!net.IsListening && !net.ShutdownInProgress)
                {
                    if (GUILayout.Button("Host practice"))
                        StartSession(true);
                    address = GUILayout.TextField(address, 32);
                    if (GUILayout.Button("Join host by IPv4"))
                        StartSession(false);
                    GUILayout.Label(message);
                }
                else if (GUILayout.Button("Connecting • cancel"))
                    net.Shutdown();
                GUILayout.Label("WASD walk     Q steady     E operate     G park\nR transfer     LMB guide     RMB cancel\nHost F8 reset     " + (heron ? "Shift + F8 cod" : "F6 overboard"));
                GUILayout.EndArea();
                return;
            }
            if (seat < 0 || seat >= 6)
                return;
            GUI.Box(new Rect(10, 10, Math.Min(620, w - 20), 50),
                $"A  {p.Space[0]} free · {p.Age[0]}s    B  {p.Space[1]} free · {p.Age[1]}s    {(p.Brake ? "BRAKE" : p.High ? "HIGH • HOLD" : "RECEIVING")}    {p.Wet} incoming\n{p.Slots} latched    ${p.Cents / 100.0:F2} secured    $0 banked    •    {p.Count(8)}/4 in chest");
            if (heron)
            {
                string panel = $"Ice {p.Ice}/3   •   {(p.Pump ? "PUMP ON" : "Pump off")}   •   Cod → {(p.Whole ? "ice" : "blade")}";
                for (int i = 0; i < 3; i++)
                    panel += $"\n{(Station)(5 + i)}   {p.Count(5 + i)}/4   {p.Progress[i]:P0}   {p.State[i]}";
                GUI.Box(new Rect(10, 65, 285, 91), panel);
            }
            GUI.Box(new Rect(w * .5f - 4, h * .5f - 4, 8, 8), "");
            GUI.Box(new Rect(12, h - 77, w - 24, 60), (Time.time < until && message != "" ? message : prompt) + "\n" +
                (p.Held(seat) >= 0 ? "Tray   /   aim at a friend to pass • G park" : heron ? "Port machinery   •   Starboard hand table" : "Port hopper → open chest → lit pad"));
        }
    }
}
