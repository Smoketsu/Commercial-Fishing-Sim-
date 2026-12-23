using UnityEngine;
using static Minnow.Processing.Station;
namespace Minnow.Processing
{
    public sealed partial class ProcessingDeck
    {
        Transform deck, flag, basket, knife, scoop, blade, snag, box, hinge;
        readonly Transform[] trays = new Transform[6], covers = new Transform[6], pads = new Transform[12], cleats = new Transform[3],
            gloves = new Transform[2], sleeves = new Transform[2], frost = new Transform[2], caps = new Transform[2], gates = new Transform[2];
        readonly GloveHand[] grasp = new GloveHand[2]; // bends the left and the right glove
        readonly Transform[,] models = new Transform[48, 3];
        readonly Transform[] lamp = new Transform[3];
        readonly AudioSource[] motors = new AudioSource[3];
        readonly Fault[] previous = new Fault[3];
        readonly int[] seen = new int[6];
        int epoch;
        bool baseline;
        AudioSource effects;
        AudioClip latch, slap, shave, bump;
        Transform Model(string key, Transform parent, Vector3 position)
        {
            var t = Instantiate(templates.Find(key), parent, false);
            t.name = key;
            t.localPosition = position;
            return t;
        }
        Transform Bar(string color, Transform parent, Vector3 pos, Vector3 scale)
        {
            var go = GameObject.CreatePrimitive(PrimitiveType.Cube);
            Destroy(go.GetComponent<Collider>());
            var t = go.transform;
            t.SetParent(parent, false);
            t.localPosition = pos;
            t.localScale = scale;
            go.GetComponent<Renderer>().sharedMaterial = templates.Find(color).GetComponent<Renderer>().sharedMaterial;
            return t;
        }
        void Rig()
        {
            Vector3 At(Station s) => Line.Point(heron, s).U();
            deck = ship.hull;
            if (heron)
            {
                deck.gameObject.SetActive(false);
                deck = new GameObject("Heron • processing flat").transform;
                Bar("well/293E45", deck, new Vector3(0, -.54f, 0), new Vector3(7, 1.08f, 9.6f));
                for (int i = -5; i <= 5; i++)
                    Bar("well/779094", deck, new Vector3(.63f * i, -.016f, 0), new Vector3(.626f, .034f, 9.56f));
                foreach (int a in new[] { -1, 1 })
                {
                    for (int j = -4; j <= 4; j++)
                        Bar("well/C5D2CC", deck, new Vector3(a * 3.43f, .5f, j * 1.15f), new Vector3(.06f, 1, .06f));
                    foreach (float y in new[] { .45f, .96f })
                    {
                        Bar("well/C5D2CC", deck, new Vector3(a * 3.43f, y, 0), new Vector3(.063f, .06f, 9.5f));
                        Bar("well/C5D2CC", deck, new Vector3(0, y, a * 4.69f), new Vector3(6.9f, .06f, .063f));
                    }
                    Bar("stop/FFBB37", deck, new Vector3(.47f * a, .006f, 0), new Vector3(.042f, .01f, 9.34f));
                }
                Model("board", deck, At(Table));
                Model("bin", deck, At(Silver));
                Model("guide", deck, At(Cod));
                Model("stop", deck, At(Pump));
                Model("out", deck, At(Output));
                Model("chest", deck, At(Chest));
                hinge = new GameObject("Chest hinge").transform;
                hinge.SetParent(deck, false);
                hinge.localPosition = At(Chest) + new Vector3(.4f, .105f, 0);
                Bar("chest/E1E6D4", hinge, new Vector3(-.4f, 0, 0), new Vector3(.84f, .068f, .89f));
                for (int i = 0; i < 3; i++)
                {
                    var basePoint = At((Station)(5 + i));
                    var machine = Model(i == 0 ? "sort" : i == 1 ? "cut" : "chill", deck, basePoint);
                    cleats[i] = Model("cleats", machine, Vector3.zero);
                    lamp[i] = Bar("stop/FFBB37", machine, new Vector3(.42f, .45f, -.32f), new Vector3(.1f, .1f, .1f));
                    var audio = motors[i] = machine.gameObject.AddComponent<AudioSource>();
                    audio.clip = Resources.Load<AudioClip>("DeckAudio/WinchRun");
                    audio.loop = true;
                    audio.spatialBlend = .85f;
                    audio.volume = 0;
                    audio.Play();
                }
                blade = Model("blade", deck, At(Cutter) + Vector3.up * .23f);
                snag = Model("snag", deck, At(Cutter) + new Vector3(.12f, .15f, -.32f));
            }
            var origin = (At(A) + At(B)) * .5f;
            Model("well", deck, origin);
            Model("stop", deck, At(Brake));
            flag = Bar("stop/FFBB37", deck, origin + new Vector3(.34f, .16f, .28f), new Vector3(.035f, .29f, .15f));
            basket = Model("basket", deck, origin);
            for (int i = 0; i < 2; i++)
            {
                gates[i] = Bar("well/779094", deck, At((Station)i) + new Vector3(.342f, -.29f, 0), new Vector3(.012f, .25f, .25f)); // steel plate over the well's outlet
                gloves[i] = Model("glove", deck, Vector3.zero);
                grasp[i] = new GloveHand(gloves[i].Find("WorkGlove"), i == 1);
                sleeves[i] = Model("sleeve", deck, Vector3.zero);
                frost[i] = Model("frost", deck, Vector3.zero);
                caps[i] = Model("cap", deck, Vector3.zero);
            }
            knife = Model("knife", deck, Vector3.zero);
            scoop = Model("scoop", deck, Vector3.zero);
            box = Model("tote", deck, Vector3.zero);
            for (int i = 0; i < 6; i++)
            {
                trays[i] = Model("tote", deck, Vector3.zero);
                covers[i] = Model("cap", trays[i], Vector3.zero);
            }
            if (!heron)
                for (int i = 0; i < 6; i++)
                {
                    var locker = ship.fish.lids[i];
                    locker.SetParent(deck, false);
                    locker.localPosition = Deck.Pad(i).U();
                    locker.localRotation = Quaternion.identity;
                    locker.gameObject.SetActive(false);
                }
            for (int i = 0; i < (heron ? 12 : 6); i++)
            {
                var spot = Line.Point(heron, Pad, i).U();
                spot.y = .008f;                                   // on the deck itself; the Heron's points lie 5 cm above it
                pads[i] = Bar("stop/FFBB37", deck, spot, new Vector3(.59f, .019f, .61f)); // a thin mat, level with a parked tote's base
            }
            for (int i = 0; i < (heron ? 24 : 12); i++)
                for (int j = 0; j < (heron ? 3 : 1); j++)
                {
                    models[i, j] = Model(j == 0 ? "silver" : j == 1 ? "cod" : "loin", deck, Vector3.zero);
                    models[i, j].gameObject.SetActive(false);
                }
            effects = gameObject.AddComponent<AudioSource>();
            latch = Resources.Load<AudioClip>("DeckAudio/Latch");
            slap = Resources.Load<AudioClip>("DeckAudio/Slap0");
            shave = Resources.Load<AudioClip>("DeckAudio/Ice");
            bump = Resources.Load<AudioClip>("DeckAudio/Fender");
        }
        void Play(AudioClip clip)
        {
            if (clip)
                effects.PlayOneShot(clip, .43f);
        }
        Vector3 Carry(int i)
        {
            var s = p.Crew[i];
            var at = s.Pos.U() + Quaternion.Euler(0, i == seat ? yaw : s.Yaw, 0) * new Vector3(i == seat ? -.22f : 0,
                (s.Braced != 0 ? .89f : 1.015f) - (i == seat ? .13f : 0), i == seat ? .38f : .51f);
            if (heron)
            {
                // Lift the tray over the three sorting tables. over: 0 = clear of them, 1 = above them. Metres on deck.
                float over = Mathf.Min(Mathf.InverseLerp(.78f, .91f, at.x), Mathf.InverseLerp(-2.3f, -2.15f, at.z), Mathf.InverseLerp(1.15f, 1, at.z));
                at.y = Mathf.Lerp(at.y, Mathf.Max(at.y, 1.1f), over); // 1.1 clears the dividers and the fish
            }
            return at;
        }
        Vector3 Centre(int i)
        {
            if (i >= 10 && i < 16)
                return p.Owner[i - 10] < 0 ? Vector3.Scale(p.Parked[i - 10].U(), new Vector3(1, 0, 1)) + Vector3.up * .035f : Carry(p.Owner[i - 10]);
            if (i == 8)
                return p.Winner >= 0 ? Carry(p.Winner) : heron ? p.Point(Chest).U() : IceStation.Tray.U();
            return p.Point((Station)i).U();
        }
        void LateUpdate()
        {
            if (!peer || seat < 0 || p.Crew[seat].Id == 0)
                return;
            bool fresh = !baseline || epoch != p.Epoch;
            var pose = Picture.Pose(p.Tick);
            var c = p.Crew;
            var self = c[seat];
            if (!heron)
            {
                var snap = new Snapshot { Hull = pose, A = c[0], B = c[1], C = c[2], D = c[3], E = c[4], F = c[5], Line = p.Ring };
                ship.Show(snap, self.Id, false, self);
                if (ship.tote)
                    ship.tote.gameObject.SetActive(false);
                ship.iceLid.localRotation = Quaternion.Euler(0, 0, IceStation.OpenAngle * (open = Mathf.MoveTowards(open, p.Lid ? 1 : 0, Time.deltaTime * 2.2f)));
            }
            else
            {
                deck.SetPositionAndRotation(pose.Origin.U(), pose.Rotation.U());
                hinge.localRotation = Quaternion.Euler(0, 0, -87 * (open = Mathf.MoveTowards(open, p.Lid ? 1 : 0, Time.deltaTime * 2.2f)));
                snag.gameObject.SetActive(p.Wear >= 70);
                for (int i = 0; i < 3; i++)
                {
                    var state = p.State[i];
                    bool running = state == Fault.Running || state == Fault.Warning && p.Count(5 + i) > 0;
                    cleats[i].localPosition = Vector3.forward * ((p.Progress[i] * 14 % 1) * .1f);
                    if (i == 1)
                        blade.localRotation = Quaternion.Euler(p.Progress[i] * 360 * 14, 0, 0);
                    lamp[i].localScale = new Vector3(.08f, .07f + (float)state * .027f, .09f);
                    lamp[i].gameObject.SetActive(state != Fault.Idle && (running || Time.time % 1 < .65f));
                    if (!fresh && state != previous[i] && (state == Fault.Jam || state == Fault.Blocked || state == Fault.NoPower))
                        Play(bump);
                    motors[i].pitch = (.62f + .18f * i) * (i == 1 && p.Steady ? .72f : 1);
                    motors[i].volume = Mathf.MoveTowards(motors[i].volume, running ? .14f : 0, Time.deltaTime);
                    previous[i] = state;
                }
            }
            var basis = deck.rotation;
            var eye = self.Local ? deck.TransformPoint(self.Pos.U() + Vector3.up * 1.61f) : self.Pos.U() + Vector3.up * 1.32f;
            eyes.transform.SetPositionAndRotation(eye, (self.Local ? Quaternion.Slerp(Quaternion.identity, basis, .12f) : Quaternion.identity) * Quaternion.Euler(pitch, yaw, 0));
            flag.gameObject.SetActive(p.High);
            basket.gameObject.SetActive(p.Wet > 0);
            basket.localPosition = (p.Point(A).U() + p.Point(B).U()) * .5f + new Vector3(-1.03f * (1 - Mathf.SmoothStep(0, 1, p.Swing)), .53f + .13f * Mathf.Sin(p.Swing * 3.14f), 0);
            for (int i = 0; i < 2; i++)
                gates[i].localPosition = p.Point((Station)i).U() + new Vector3(.342f, -.29f + (p.Count(i) == 0 ? .19f : 0), 0);
            for (int i = 0; i < 6; i++)
            {
                trays[i].gameObject.SetActive(p.Count(10 + i) > 0);
                covers[i].gameObject.SetActive(p.Seal[i]);
                var goal = Centre(10 + i);
                if (!fresh && lastCount[i] == 0 && p.Owner[i] >= 0)
                {
                    var s = p.Target[p.Owner[i]];
                    trays[i].localPosition = (int)s < 10 ? p.Point(s).U() : goal;
                }
                trays[i].localPosition = fresh ? goal : Vector3.MoveTowards(trays[i].localPosition, goal, Time.deltaTime * 3.4f);
                trays[i].localRotation = Quaternion.Euler(0, p.Owner[i] < 0 ? 0 : p.Owner[i] == seat ? yaw : c[p.Owner[i]].Yaw, 0);
                lastCount[i] = p.Count(10 + i);
            }
            for (int i = 0; i < pads.Length && pads[i]; i++)
            {
                if (!heron)
                    ship.fish.lids[i].gameObject.SetActive(i < p.Slots);
                pads[i].gameObject.SetActive(i == p.Slots || heron && i < p.Slots);
                pads[i].GetComponent<Renderer>().sharedMaterial = templates.Find(i == p.Slots ? "stop/FFBB37" : "well/117A79").GetComponent<Renderer>().sharedMaterial;
            }
            box.gameObject.SetActive(p.Count(8) > 0);
            box.localPosition = Centre(8);
            box.localRotation = Quaternion.Euler(0, p.Winner < 0 ? 0 : p.Winner == seat ? yaw : c[p.Winner].Yaw, 0);
            for (int i = 0; i < 2; i++)
            {
                var state = i == 0 ? p.Stage : p.Output;
                frost[i].gameObject.SetActive(state == Pack.Iced);
                caps[i].gameObject.SetActive(state == Pack.Closed);
                frost[i].localPosition = caps[i].localPosition = Centre(8 + i);
                seated[i] = state != Pack.Closed ? 0 : fresh ? 1 : Mathf.MoveTowards(seated[i], 1, Time.deltaTime * 3.6f);
                caps[i].localPosition += Vector3.up * (.21f * (1 - seated[i]));
                caps[i].localRotation = (i == 0 ? box.localRotation : Quaternion.identity) * Quaternion.Euler(-33 * (1 - seated[i]), 0, 0);
            }
            for (int k = 0; k < 20; k++)
            {
                if (fresh) arrival[k] = -100;
                else if (p.Count(k) > counts[k])
                {
                    arrival[k] = p.Tick;
                    start[k] = Centre(k);
                    if (k < 2) start[k] += Vector3.up * .48f;
                    else if (k == 3 || k == 4) start[k] = Centre(2);
                    else if (k == 6 || k == 19) start[k] = Centre(5) + Vector3.forward * .45f;
                    else if (k == 7) start[k] = Centre(6) + Vector3.forward * .45f;
                    else if (k == 9) start[k] = Centre(7) + Vector3.forward * .45f;
                    else if (k >= 10 && k < 16 && p.Owner[k - 10] >= 0)
                    {
                        var source = p.Target[p.Owner[k - 10]];
                        if ((int)source < 10) start[k] = p.Point(source).U();
                    }
                    else for (int a = 0; a < 6; a++)
                        if ((int)p.Target[a] == k && p.Tick - p.ActionTick[a] < 8) start[k] = Carry(a);
                }
                counts[k] = p.Count(k);
            }
            int used = 0;
            for (int i = 0; i < 20; i++)
                for (int j = 0; j < p.Count(i); j++)
                {
                    int kind = p.Fish[i, j] - 1;
                    var fish = models[used, kind];
                    Enable(used++, kind);
                    Vector3 offset = new Vector3(0, .068f, (j - 1.5f) * .14f);
                    if (i <= 1)
                        offset = new Vector3(0, -.31f + .034f * (j / 2), (j % 2 - .5f) * .125f); // on the landing well's floor
                    if (i >= 5 && i <= 7)
                        offset.z += .71f * (p.Progress[i - 5] - .5f);
                    if (i == 19)
                        offset.y += .13f;
                    // A locally guided fish stays on its board until the host accepts the route.
                    if (i == 2 && drag && stroke.Job == Work.Sort && j == (stroke.Arg >> 1))
                    {
                        offset.y += .07f;
                        offset.z += Mathf.Clamp(delta.x * .003f, -.29f, .29f);
                    }
                    if (i == 4 && kind == 2)
                        offset.x += .097f;
                    if (i == 4 && kind == 1 && drag && stroke.Job == Work.Stroke && stroke.Arg == j)
                        offset.y -= .009f * Mathf.Sin(Mathf.PI * KnifeTravel);
                    if (i >= 10 && i < 16 || i == 8)
                    {
                        var parent = i == 8 ? box : trays[i - 10];
                        fish.localPosition = parent.localPosition + parent.localRotation * new Vector3(0, .066f, (j - 1.5f) * .104f);
                        fish.localRotation = parent.localRotation;
                    }
                    else
                    {
                        fish.localPosition = Centre(i) + offset;
                        fish.localRotation = i < 2 ? Quaternion.Euler(0, 0, -9.6f) : Quaternion.identity; // the well's floor slopes toward the crew
                    }
                    float travel = Mathf.Clamp01((p.Tick - arrival[i] - 1.25f * j) / 13f);
                    if (travel < 1)
                        fish.localPosition = Vector3.Lerp(start[i] + offset, fish.localPosition, travel)
                            + Vector3.up * (.087f * Mathf.Sin(travel * Mathf.PI));
                }
            while (used < lastUsed)
                Enable(--lastUsed, -1);
            lastUsed = used;
            knife.gameObject.SetActive(false);
            scoop.gameObject.SetActive(false);
            for (int i = 0; i < 6; i++)
            {
                var s = c[i];
                var model = ship.sailors[i];
                if (heron)
                {
                    model.gameObject.SetActive(s.Id != 0 && i != seat);
                    if (s.Id != 0)
                        model.SetPositionAndRotation(deck.TransformPoint(s.Pos.U()), basis * Quaternion.Euler(0, s.Yaw, 0));
                }
                if (s.Id == 0)
                    continue;
                Work job = p.Action[i];
                float f = Mathf.Clamp01((p.Tick - p.ActionTick[i]) / 28f);
                if (!fresh && p.ActionTick[i] > seen[i] && f < 1)
                    Play(job == Work.Stow || job == Work.Seal ? latch : job == Work.Ice ? shave : slap);
                seen[i] = p.ActionTick[i];
                int tray = p.Held(i);
                bool holding = tray >= 0 || p.Winner == i;
                Vector3 mid = tray >= 0 ? trays[tray].localPosition : Carry(i);
                var rot = Quaternion.Euler(0, i == seat ? yaw : s.Yaw, 0);
                Vectors(i, mid, rot, holding, f, job);
            }
            epoch = p.Epoch;
            baseline = true;
        }
        // The host owns the destination. Brief travel is presentation only.
        readonly int[] counts = new int[20], arrival = new int[20];
        readonly Vector3[] start = new Vector3[20];
        readonly float[] seated = new float[2];
        float open;
        int lastUsed;
        readonly int[] lastCount = new int[6], active = new int[48];
        void Enable(int i, int kind)
        {
            if (active[i] == kind + 1)
                return;
            if (active[i] > 0)
                models[i, active[i] - 1].gameObject.SetActive(false);
            if (kind >= 0)
                models[i, kind].gameObject.SetActive(true);
            active[i] = kind + 1;
        }
        void Vectors(int i, Vector3 mid, Quaternion rot, bool holding, float f, Work job)
        {
            float reach = Mathf.Sin(f * Mathf.PI);
            if (i == seat && drag)
            {
                reach = 1;
                job = stroke.Job;
                f = job == Work.Stroke ? KnifeTravel : Mathf.Clamp01(delta.magnitude / 100);
            }

            var offset = rot * Vector3.right * .339f;
            var aim = i == seat && drag ? stroke.At : p.Target[i];
            var point = (int)aim < 20 ? p.Point(aim).U() : mid;
            point += Vector3.up * .18f;
            if (job == Work.Stroke)
            {
                point.x += .21f - .42f * f;
                point.y -= .073f * Mathf.Sin(Mathf.PI * f);
                point.z += ((i == seat && drag ? stroke.Arg : p.CutSlot[i]) - 1.5f) * .14f;
            }
            if (job == Work.Sort && i == seat && drag)
                point.z += Mathf.Clamp(delta.x * .003f, -.29f, .29f);
            var right = holding ? mid + offset + Vector3.up * .12f : Vector3.Lerp(mid + offset - Vector3.up * .32f, point, reach);
            var left = holding ? mid - offset + Vector3.up * .12f : Vector3.Lerp(mid - offset - Vector3.up * .32f, point - offset, reach);
            if (!holding && job == Work.Stroke && reach > 0)
            {
                // Brace beside the selected guide while the knife travels toward the near stripe.
                var guide = p.Point(Cod).U();
                left = Vector3.Lerp(left, new Vector3(guide.x + .08f, guide.y + .13f, point.z + .13f), reach);
            }
            if (!holding && reach <= 0 && p.Crew[i].Braced != 0)
                for (int k = 0; k < 6; k++)
                {
                    if (p.Owner[k] >= 0 || p.Count(10 + k) == 0 || Vector3.Distance(p.Crew[i].Pos.U(), p.Parked[k].U()) >= .85f)
                        continue;
                    right = Vector3.Lerp(right, trays[k].localPosition + Vector3.up * .14f, .57f);
                    break;
                }
            if (i != seat)
            {
                if (heron || holding || reach > 0)
                    ship.ReachRod(i, deck.TransformPoint(left), deck.TransformPoint(right));
                return;
            }
            if (job == Work.Ice && reach > 0)
                right += rot * new Vector3(.18f * (1 - f), .08f, .09f);
            if (reach > 0 && (job == Work.Stroke || job == Work.Ice))
            {
                var tool = job == Work.Ice ? scoop : knife;
                tool.gameObject.SetActive(true);
                tool.localRotation = job == Work.Stroke ? Quaternion.Euler(0, 180, 12 - 22 * f) : rot * Quaternion.Euler(-12, 0, 0); // blade tipped up
                tool.localPosition = job == Work.Stroke ? right + tool.localRotation * Vector3.right * .076f : right + tool.localRotation * Vector3.forward * .075f; // held at the middle of its grip, so the blade shows past the glove
            }
            for (int k = 0; k < 2; k++)
            {
                var hand = gloves[k];
                var arm = sleeves[k];
                bool show = (holding || reach > 0 || p.Crew[i].Braced != 0) && p.Crew[i].Mode == Mode.Deck;
                hand.gameObject.SetActive(show);
                arm.gameObject.SetActive(show);
                if (!show)
                    continue;
                bool grip = k == 1 && reach > 0 && !holding && (job == Work.Stroke || job == Work.Ice); // the right hand is on a tool
                var handle = job == Work.Ice ? scoop : knife;    // the tool, if it holds one
                var held = grip ? handle.localPosition : k == 0 ? left : right; // middle of what the hand holds
                var side = Vector3.right * (k == 0 ? 1 : -1);    // from this hand toward the other
                // Which way the knuckles and the thumb point, see GloveHand.Grasp.
                Vector3 ahead, thumb;
                if (holding)
                    (ahead, thumb) = (rot * new Vector3(0, -.8f, .5f), rot * Vector3.forward);     // over the tote's end handles
                else if (grip && job == Work.Ice)
                    (ahead, thumb) = (handle.localRotation * new Vector3(-.35f, -.85f, .35f), handle.localRotation * Vector3.forward);
                else if (grip)
                    (ahead, thumb) = (rot * new Vector3(0, -.35f, 1), handle.localRotation * Vector3.right); // thumb toward the blade
                else
                    (ahead, thumb) = (rot * Quaternion.Euler(30 + reach * 22, 0, 0) * Vector3.forward, rot * side);
                var start = p.Crew[i].Pos.U() + Vector3.up * (holding ? 1.07f : 1.19f)
                    + offset * (k == 0 ? -1 : 1) - rot * Vector3.forward * .09f;
                if (holding)
                {
                    // Elbows out and back from the handles, so neither forearm cuts through the tote's wall.
                    float height = start.y;              // elbow height above the deck
                    start = held + offset * (k == 0 ? -.95f : .95f) - rot * Vector3.forward * .95f; // far enough back that looking down never shows the cut end
                    start.y = height;
                }
                var wrist = deck.InverseTransformPoint(grasp[k].Grasp(deck.TransformPoint(held), deck.TransformDirection(ahead),
                    deck.TransformDirection(thumb), .034f, holding || grip ? .85f : .35f, deck.TransformPoint(start)));
                var cuff = Vector3.MoveTowards(wrist, start, Mathf.Min(.1f, Vector3.Distance(wrist, start) * .5f)); // the sleeve begins over the glove's cuff, and keeps at least half the forearm
                arm.localPosition = (start + cuff) * .5f;
                var d = cuff - start;
                arm.localRotation = Quaternion.LookRotation(d);
                arm.localScale = new Vector3(1, 1, d.magnitude); // the model is one metre long
            }
        }
    }
}
