using System;
using System.Collections.Generic;
using UnityEngine;
using UnityEngine.Rendering.HighDefinition;

namespace Minnow.Icing
{
    // Draws the drill from the latest picture. Nothing here changes the rules.
    // Paint numbers: 0 deck, 1 dark steel, 2-7 crew colours, 8 pale rail, 9 rubber, 10 ice, 11 loose ice,
    // 12 warning yellow, 13 safe green, 14 sea, 15 house white, 16 rust, 17 lamp.
    public sealed partial class IcingDeck
    {
        const float Eye = 1.63f;             // m, eye height above the deck
        const double RackEdge = 18.775;      // m, front edge of the tool rack. Its back is the wheelhouse wall
        Transform deck, boom, line, pot, lever, wheel; // moving boat parts
        Transform[] people, bodies, tools;   // crew, their bodies, and the six hand tools
        Transform[] crust, falling, heaps;   // ice on each patch, ice dropping from it, loose heaps
        Transform[] lamps, spray, arc;       // power lamps, spray droplets, crane arc marks on the deck
        Mesh water;                          // the drawn sea
        Vector3[] waves;                     // its points in boat space, m
        float[] gridS, gridF;                // m, flat position of each point
        readonly float[] stride = new float[IceTrial.Seats]; // rad, walking cycle
        readonly int[] struck = new int[IceTrial.Seats];     // last strike already heard, by seat
        PotState heardPot;                   // pot state already heard
        AudioSource once, winch, wind;       // one-off sounds, crane motor, storm
        AudioClip hitIce, hitMetal, latch;   // recordings already in the project
        int drawn;                           // run currently on screen

        static Vector3 P(double s, double u, double f) => new Vector3((float)s, (float)u, (float)f); // S, U, F to Unity
        Transform Group(Transform parent, string label, Vector3 at)
        {
            var t = new GameObject(label).transform;
            t.SetParent(parent, false); t.localPosition = at;
            return t;
        }
        Transform Part(Transform parent, int color, Vector3 at, Vector3 size, PrimitiveType shape = PrimitiveType.Cube)
        {
            var g = GameObject.CreatePrimitive(shape);
            Destroy(g.GetComponent<Collider>());
            g.GetComponent<Renderer>().sharedMaterial = paint[color];
            var t = g.transform;
            t.SetParent(parent, false); t.localPosition = at; t.localScale = size;
            return t;
        }
        Transform Rod(Transform parent, int color, Vector3 from, Vector3 to, float thick)
        {
            var t = Part(parent, color, Vector3.zero, Vector3.one);
            Span(t, from, to, thick);
            return t;
        }
        static void Span(Transform t, Vector3 from, Vector3 to, float thick)
        {
            t.localPosition = (from + to) * .5f;
            t.localScale = new Vector3(thick, thick, Vector3.Distance(from, to));
            if (to != from) t.localRotation = Quaternion.FromToRotation(Vector3.forward, to - from);
        }
        AudioSource Voice(string clip, bool loop, float volume)
        {
            var a = gameObject.AddComponent<AudioSource>();
            a.playOnAwake = false; a.loop = loop; a.volume = volume;
            if (clip != null) { a.clip = Resources.Load<AudioClip>(clip); if (loop && a.clip) a.Play(); }
            return a;
        }

        void BuildScene()
        {
            deck = Group(transform, "Northbound test deck", Vector3.up * 1.4f);
            BuildHull(); BuildGear(); BuildIce(); BuildSea();
            people = new Transform[IceTrial.Seats]; bodies = new Transform[IceTrial.Seats]; tools = new Transform[IceTrial.Seats];
            for (int i = 0; i < IceTrial.Seats; i++) { BuildHand(i); BuildTool(i); }
            once = Voice(null, false, .9f); winch = Voice("DeckAudio/WinchRun", true, 0); wind = Voice("FieldAudio/Gale", true, .25f);
            hitIce = Resources.Load<AudioClip>("FieldAudio/HitIce"); hitMetal = Resources.Load<AudioClip>("FieldAudio/HitMetal"); latch = Resources.Load<AudioClip>("DeckAudio/Latch");
            eyes.transform.SetPositionAndRotation(P(13, 9, -8), Quaternion.Euler(20, -35, 0));
        }

        void BuildHull()
        {
            for (float f = 0; f < 31.9f; f += 1)
            {
                float half = (float)IceDeck.Half(f + .5f); // m, half width of this slice
                Part(deck, 0, P(0, -.06, f + .5), P(half * 2, .12, 1));
                foreach (int s in new[] { -1, 1 })
                {
                    Part(deck, 1, P(s * (half - .04), -1.5, f + .5), P(.1, 2.9, 1.02));
                    // The gap under the rail is the open edge loose ice is pushed through. The low sill stops it sliding.
                    Part(deck, 12, P(s * (half - .12), .05, f + .5), P(.08, .1, 1));
                    Part(deck, 8, P(s * half, 1.1, f + .5), P(.07, .07, 1.05));
                    Part(deck, 8, P(s * half, .65, f + .5), P(.05, .05, 1.05));
                    if ((int)f % 2 == 0) Part(deck, 8, P(s * half, .55, f + .1), P(.06, 1.1, .06));
                }
            }
            Part(deck, 1, P(0, -1.5, 0), P(9.6, 2.9, .1));
            Part(deck, 8, P(0, 1.1, .05), P(9.6, .07, .07)); Part(deck, 8, P(0, .65, .05), P(9.6, .05, .05));
            // Port walk: the marked way past the work.
            for (int i = 0; i < 24; i++) Part(deck, 13, P(-3.15, .006, 1.2 + i), P(.07, .008, .55));
            // Wheelhouse
            double hs = (IceDeck.HousePort + IceDeck.HouseStbd) / 2, hf = (IceDeck.HouseAft + IceDeck.HouseFore) / 2, // m, house centre
                hw = IceDeck.HouseStbd - IceDeck.HousePort, hl = IceDeck.HouseFore - IceDeck.HouseAft;               // m, house width and length
            Part(deck, 15, P(hs, 1.25, hf), P(hw, 2.5, hl));
            Part(deck, 1, P(hs, 3.1, hf + .5), P(hw - .5, 1.2, hl - 1.4));
            Part(deck, 15, P(hs, 3.78, hf + .5), P(hw, .16, hl - .8));
            Part(deck, 8, P(hs, 2.6, IceDeck.HouseAft), P(hw, .08, .08));
            Rod(deck, 8, P(hs, 3.8, hf), P(hs, 7.5, hf), .14f);
            foreach (double s in new[] { -2.0, 2.6 })
            {
                Part(deck, 17, P(s, 2.95, IceDeck.HouseAft - .06), P(.35, .18, .1));
                Part(deck, 8, P(s, 2.68, IceDeck.HouseAft - .03), P(.06, .4, .06)); // bracket holding the lamp above the roof edge
            }
            for (int i = 0; i < 2; i++)
            {
                var lamp = Group(deck, "Work lamp", P(i == 0 ? -2 : 2.6, 2.9, IceDeck.HouseAft - .2)).gameObject.AddComponent<Light>();
                lamp.type = LightType.Spot; lamp.spotAngle = 110; lamp.range = 22; lamp.intensity = 9000;
                lamp.transform.localRotation = Quaternion.Euler(35, 180, 0);
                if (!lamp.GetComponent<HDAdditionalLightData>()) lamp.gameObject.AddComponent<HDAdditionalLightData>();
            }
            // Pot stack: two by two footprint, three high
            for (int level = 0; level < 3; level++)
                foreach (double s in new[] { -1.1, 1.1 })
                    foreach (double f in new[] { 4.7, 6.9 }) Pot(deck, P(s, .47 + level * .93, f));
        }
        // One 2.1 m square, .9 m tall crab pot as bars.
        void Pot(Transform parent, Vector3 at)
        {
            var t = Group(parent, "Pot", at);
            foreach (int a in new[] { -1, 1 })
                foreach (int b in new[] { -1, 1 })
                {
                    Rod(t, 16, P(-1.05, a * .45, b * 1.05), P(1.05, a * .45, b * 1.05), .06f);
                    Rod(t, 16, P(b * 1.05, a * .45, -1.05), P(b * 1.05, a * .45, 1.05), .06f);
                    Rod(t, 16, P(a * 1.05, -.45, b * 1.05), P(a * 1.05, .45, b * 1.05), .06f);
                }
            for (int i = -2; i <= 2; i++)
                foreach (int a in new[] { -1, 1 })
                {
                    Rod(t, 9, P(a * 1.05, -.45, i * .35 - .17), P(a * 1.05, .45, i * .35 + .17), .02f);
                    Rod(t, 9, P(i * .35 - .17, -.45, a * 1.05), P(i * .35 + .17, .45, a * 1.05), .02f);
                }
        }
        void BuildGear()
        {
            double ts = (IceDeck.TableIn + 4.45) / 2, tf = (IceDeck.TableAft + IceDeck.TableFore) / 2; // m, table centre
            Part(deck, 1, P(ts, .8, tf), P(2.1, .08, 2.1));
            foreach (int a in new[] { -1, 1 }) foreach (int b in new[] { -1, 1 }) Part(deck, 1, P(ts + a * .95, .4, tf + b * .95), P(.1, .8, .1));
            Part(deck, 12, P(IceDeck.PostS, 2.9, IceDeck.PostF), P(.7, 2.9, .7), PrimitiveType.Cylinder);
            boom = Rod(deck, 12, P(IceDeck.PostS, 5.6, IceDeck.PostF), P(6.6, 5.6, 11), .3f);
            line = Rod(deck, 9, P(6.6, 5.6, 11), P(6.6, 2.6, 11), .05f);
            pot = Group(deck, "Working pot", P(3.4, 1.3, 11)); Pot(pot, Vector3.zero);
            // Hauler brake drum above the rail, where the ice slows it
            Part(deck, 16, P(3.6, 1.5, 11), P(.5, .16, .5), PrimitiveType.Cylinder).localRotation = Quaternion.Euler(0, 0, 90);
            Part(deck, 1, P(3.6, 1.05, 11), P(.12, .45, .3)); // stand between the table and the drum
            arc = new Transform[14];
            for (int i = 0; i < arc.Length; i++)
            {
                arc[i] = i < 4 ? Part(deck, 12, P(1.7 + i * .8, .008, 9.2), P(.5, .01, .1)) : i < 10 ? Part(deck, 12, P(1.45, .008, 9.4 + (i - 4) * .65), P(.1, .01, .4)) :
                    Part(deck, 12, P(1.7 + (i - 10) * .8, .008, 12.8), P(.5, .01, .1));
            }
            // Stations: helm wheel, brake lever and power panel
            Vector3 At(Post p, double ahead) => P(IceTrial.PostS[(int)p], 0, IceTrial.PostF[(int)p] + ahead);
            Part(deck, 1, At(Post.Helm, .4) + P(0, .55, 0), P(.5, 1.1, .3));
            wheel = Group(deck, "Wheel", At(Post.Helm, .2) + P(0, 1.1, 0));
            for (int i = 0; i < 3; i++) Rod(wheel, 8, Quaternion.Euler(0, 0, i * 60) * P(-.28, 0, 0), Quaternion.Euler(0, 0, i * 60) * P(.28, 0, 0), .04f);
            Part(deck, 1, P(2.1, .5, 12.2), P(.25, 1, .25));
            lever = Group(deck, "Brake lever", P(2.1, 1, 12.2)); Rod(lever, 12, Vector3.zero, P(0, .5, 0), .06f);
            Part(deck, 1, At(Post.Panel, .5) + P(0, 1.2, 0), P(1.3, .7, .12));
            lamps = new Transform[7];
            for (int i = 0; i < 7; i++) lamps[i] = Part(deck, 13, At(Post.Panel, .42) + P((i - 3) * .17, 1.25, 0), P(.1, .1, .04));
            Part(deck, 1, P(0, .9, (RackEdge + IceDeck.HouseAft) / 2), P(3.2, .1, IceDeck.HouseAft - RackEdge)); // tool rack, fixed to the wall
        }
        void BuildIce()
        {
            crust = new Transform[IceField.Count]; falling = new Transform[IceField.Count];
            for (int i = 0; i < IceField.Count; i++)
            {
                var p = IceField.Patches[i];
                crust[i] = Group(i == IceField.Pot ? pot : deck, "Ice " + p.Id, i == IceField.Pot ? P(0, .1, 0) : P(p.S, p.U, p.F));
                var rng = new System.Random(100 + i); // same shapes on every screen
                bool across = Math.Abs(p.NF) > .9 || p.Zone == "HT"; // the surface runs across the boat instead of along it
                float longWay = p.Zone == "BR" ? .3f : 1.05f, tall = p.Zone == "RK" ? 1.1f : p.Zone == "BR" ? .25f : .4f; // m, half spread
                for (int n = 0; n < 14; n++)
                {
                    float a = (float)(rng.NextDouble() * 2 - 1) * longWay, b = (float)(rng.NextDouble() * 2 - 1) * tall, c = (float)(rng.NextDouble() - .5) * .15f; // m, offsets
                    if (p.Zone == "RK") b -= tall * .6f;
                    if (p.Zone == "SR" || p.Zone == "PR" || p.Zone == "BW")
                    {
                        // Wrap it around the two rail bars, which follow the narrowing bow. The rules' point is a little inboard.
                        c += (float)(Math.Sign(p.S) * IceDeck.Half(p.F + a) - p.S);
                        b = (b > 0 ? 1.1f : .65f) - (float)p.U;
                    }
                    float top = (p.Zone == "RK" ? 2.78f : p.Zone == "HT" ? 2.5f : 99) - (float)p.U; // m, upper edge of the stack or wall, from the patch point
                    if (b > top)
                    {
                        // Nothing to hold on to above the edge, so that ice lies on top instead, as far in as it would have stood up.
                        c += (b - top) * (across ? (p.NF > 0 ? -1 : 1) : -Math.Sign(p.NS));
                        b = top;
                    }
                    var lump = Part(crust[i], 10, across ? P(a, b, c) : P(c, b, a), Vector3.one, PrimitiveType.Sphere);
                    lump.localRotation = Quaternion.Euler(rng.Next(360), rng.Next(360), rng.Next(360));
                }
                falling[i] = Part(deck, 11, Vector3.zero, Vector3.one * .3f);
            }
            heaps = new Transform[IceField.Slots];
            for (int k = 0; k < heaps.Length; k++)
            {
                heaps[k] = Group(deck, "Loose ice", Vector3.zero);
                var rng = new System.Random(500 + k);
                for (int n = 0; n < 5; n++)
                {
                    var bit = Part(heaps[k], 11, P(rng.NextDouble() - .5, .12 + rng.NextDouble() * .15, rng.NextDouble() - .5), P(.3 + rng.NextDouble() * .3, .22, .3 + rng.NextDouble() * .25));
                    bit.localRotation = Quaternion.Euler(rng.Next(-25, 25), rng.Next(360), rng.Next(-25, 25));
                }
            }
            spray = new Transform[60];
            for (int i = 0; i < spray.Length; i++) spray[i] = Part(deck, 10, Vector3.zero, Vector3.one * .05f, PrimitiveType.Sphere);
        }
        void BuildSea()
        {
            const int n = 81; // points on each side, packed close to the hull and spread out to 260 m
            waves = new Vector3[n * n]; gridS = new float[n * n]; gridF = new float[n * n];
            var tris = new List<int>();
            for (int y = 0; y < n; y++)
                for (int x = 0; x < n; x++)
                {
                    float a = x * 2f / (n - 1) - 1, b = y * 2f / (n - 1) - 1; // -1..1
                    int i = y * n + x;
                    gridS[i] = 30 * a + 230 * a * a * a * a * a; gridF[i] = 15 + 40 * b + 220 * b * b * b * b * b;
                    if (x > 0 && y > 0) tris.AddRange(new[] { i - n - 1, i - 1, i, i - n - 1, i, i - n });
                }
            water = new Mesh { name = "Drill sea" };
            water.vertices = waves; water.SetTriangles(tris, 0); water.MarkDynamic();
            var g = new GameObject("Drill sea"); g.transform.SetParent(transform, false);
            g.AddComponent<MeshFilter>().sharedMesh = water;
            g.AddComponent<MeshRenderer>().sharedMaterial = paint[14];
            water.bounds = new Bounds(P(0, 0, 15), P(600, 40, 600));
        }
        void BuildHand(int i)
        {
            var root = people[i] = Group(deck, Names[i], Vector3.zero);
            var body = bodies[i] = Group(root, "Work gear", Vector3.zero);
            Part(body, 1, P(0, .98, 0), P(.46, .64, .32)); Part(body, 2 + i, P(0, 1.29, 0), P(.51, .5, .36)); Part(body, 8, P(0, 1.24, 0), P(.52, .054, .37));
            Part(body, 9, P(0, 1.61, .025), P(.31, .32, .31), PrimitiveType.Sphere); Part(body, 2 + i, P(0, 1.74, .03), P(.36, .21, .36), PrimitiveType.Sphere);
            for (int j = -1; j <= 1; j += 2)
            {
                var leg = Group(body, "Leg", P(j * .136, 0, 0));
                Part(leg, 1, P(0, .49, 0), P(.19, .77, .23)); Part(leg, 9, P(0, .095, .055), P(.2, .19, .32));
                Rod(body, 2 + i, P(j * .27, 1.42, 0), P(j * .16, 1.12, .34), .12f);
            }
            root.gameObject.SetActive(false);
        }
        void BuildTool(int i)
        {
            var t = tools[i] = Group(deck, "Tool", Vector3.zero);
            if (i % 2 == 0)
            {
                Rod(t, 16, P(0, 0, 0), P(0, .85, 0), .045f); Part(t, 9, P(0, .85, 0), P(.13, .13, .3));
            }
            else
            {
                Rod(t, 8, P(0, 1.1, .3), P(0, .14, .95), .045f); Part(t, 12, P(0, .11, .95), P(1.1, .22, .06));
            }
        }

        void LateUpdate()
        {
            bool live = Online && view.Epoch > 0 && Seat >= 0;
            if (live) Draw();
            else { DrawSea(Time.time, 0, 3 * Time.time, 0); winch.volume = 0; foreach (var p in people) p.gameObject.SetActive(false); drawn = 0; }
        }
        void Draw()
        {
            bool cut = drawn != view.Epoch; // new run: jump instead of easing
            drawn = view.Epoch;
            float ease = cut || net.IsHost ? 1 : 1 - Mathf.Exp(-25 * Time.deltaTime); // share of the way to the newest picture
            const float deg = Mathf.Rad2Deg;
            deck.localPosition = Vector3.Lerp(deck.localPosition, Vector3.up * (float)view.DeckHeight, ease);
            deck.localRotation = Quaternion.Slerp(deck.localRotation, Quaternion.Euler(-(float)view.Pitch * deg, 0, -(float)view.Roll * deg), ease);
            DrawSea(view.Time, view.East, view.North, view.Heading);

            var hook = P(view.Pot == PotState.Hanging ? view.PotS - IceHauler.Sling * Math.Sin(view.Swing) : 3.4, IceHauler.HeadU, IceHauler.SeatF); // crane head
            Span(boom, P(IceDeck.PostS, 5.4, IceDeck.PostF), hook, .3f);
            pot.gameObject.SetActive(view.Pot != PotState.Gone);
            line.gameObject.SetActive(view.Pot == PotState.Hanging);
            pot.localPosition = Vector3.Lerp(pot.localPosition, P(view.PotS, view.PotU, IceHauler.SeatF), ease);
            pot.localRotation = Quaternion.Euler(0, 0, (float)view.Swing * deg);
            Span(line, hook, pot.localPosition + Vector3.up * .45f, .05f);
            lever.localRotation = Quaternion.Euler(view.Turning ? 35 : view.Held ? -35 : 0, 0, 0);
            wheel.localRotation = Quaternion.Euler(0, 0, -(float)Math.IEEERemainder(view.Helm - view.Heading, 360) * 4);
            foreach (var a in arc) a.gameObject.SetActive(view.Safe || Time.time % .8f < .5f); // flashes while the pot can move
            for (int i = 0; i < 7; i++)
            {
                var c = (Load)(1 << i);
                // Tall when powered, a short yellow bar while waiting, gone when switched off. Shape as well as colour.
                bool on = (view.Granted & c) != 0, wait = (view.Wanted & c) != 0 && !on;
                lamps[i].localScale = on ? P(.1, .16, .04) : wait ? P(.12, .04, .04) : P(.02, .02, .04);
                lamps[i].GetComponent<Renderer>().sharedMaterial = paint[on ? 13 : 12];
            }

            for (int i = 0; i < IceField.Count; i++)
            {
                float kg = view.Attached[i] * .001f;
                crust[i].gameObject.SetActive(kg > .3f);
                float size = .07f + .36f * Mathf.Pow(kg / 150, 1 / 3f); // m, lump width. Volume follows weight
                for (int n = 0; n < crust[i].childCount; n++)
                {
                    float own = size * (.7f + .6f * ((n * 37) % 10) / 10f); // m, each lump a little different
                    crust[i].GetChild(n).localScale = P(own, own * .7f, own * 1.2f);
                }
                falling[i].gameObject.SetActive(view.Cracked[i] > 0);
                if (view.Cracked[i] > 0)
                {
                    var from = i == IceField.Pot ? pot.localPosition : P(IceField.Patches[i].S, IceField.Patches[i].U, IceField.Patches[i].F);
                    var t = falling[i];
                    if (cut || t.localPosition.y > from.y || t.localPosition.x != from.x) t.localPosition = from;
                    t.localPosition = new Vector3(from.x, Mathf.Max(.1f, t.localPosition.y - 5 * Time.deltaTime), from.z);
                    t.localScale = Vector3.one * (.13f * Mathf.Pow(view.Cracked[i] * .001f, 1 / 3f));
                }
                else falling[i].localPosition = P(0, 99, 0);
            }
            for (int k = 0; k < heaps.Length; k++)
            {
                var h = view.Loose[k];
                bool fresh = !heaps[k].gameObject.activeSelf; // just landed, so do not slide in from the old spot
                heaps[k].gameObject.SetActive(h.Grams > 0);
                if (h.Grams == 0) continue;
                heaps[k].localPosition = Vector3.Lerp(heaps[k].localPosition, P(h.S, 0, h.F), fresh ? 1 : ease);
                heaps[k].localScale = Vector3.one * (.28f * Mathf.Pow(h.Grams * .001f, 1 / 3f));
            }
            DrawCrew(ease, cut);
            DrawSpray();

            winch.volume = view.Turning ? .5f : 0;
            wind.volume = view.Sky == Sky.Mild ? .08f : .25f;
            if (view.Pot != heardPot) { if (view.Pot == PotState.Secured && !cut && latch) once.PlayOneShot(latch); heardPot = view.Pot; }

            Quaternion level = Quaternion.Slerp(Quaternion.identity, deck.localRotation, steady ? .15f : 1); // how much roll the camera takes
            if (outside) eyes.transform.SetPositionAndRotation(P(17, 8, -9), Quaternion.LookRotation(P(-15, -7, 20)));
            else eyes.transform.SetPositionAndRotation(deck.TransformPoint(people[Seat].localPosition + Vector3.up * Eye), level * Quaternion.Euler(pitch, yaw, 0));
        }
        void DrawCrew(float ease, bool cut)
        {
            for (int i = 0; i < IceTrial.Seats; i++)
            {
                Hand c = view.Crew[i];
                bool joined = cut || !people[i].gameObject.activeSelf; // first sight of this player
                people[i].gameObject.SetActive(c.Id != 0);
                if (c.Id == 0) continue;
                Vector3 to = Vector3.Lerp(people[i].localPosition, P(c.S, 0, c.F), joined ? 1 : ease);
                stride[i] += Vector3.Distance(to, people[i].localPosition) * 7;
                people[i].localPosition = to;
                people[i].localRotation = Quaternion.Slerp(people[i].localRotation, Quaternion.Euler(0, (float)c.Yaw * Mathf.Rad2Deg, 0), joined ? 1 : ease);
                bodies[i].gameObject.SetActive(i != Seat || outside);
                int side = -1; // which leg
                foreach (Transform part in bodies[i])
                    if (part.name == "Leg")
                    {
                        part.localPosition = P(side * .136, .05 * Mathf.Max(0, side * Mathf.Cos(stride[i])), side * .13 * Mathf.Sin(stride[i]));
                        side = 1;
                    }
                if (joined) struck[i] = c.StruckAt;
                if (c.StruckAt == struck[i]) continue;
                struck[i] = c.StruckAt;
                var clip = c.Said == Reply.Broke ? hitIce : c.Said == Reply.Bare ? hitMetal : null; // ice and bare metal sound different
                if (clip) once.PlayOneShot(clip, i == Seat ? 1 : .6f);
            }
            for (int i = 0; i < tools.Length; i++)
            {
                var t = tools[i]; var item = view.Tools[i];
                bool held = item.Owner >= 0;
                var parent = held ? people[item.Owner] : deck;
                if (t.parent != parent) t.SetParent(parent, false);
                if (!held)
                {
                    t.gameObject.SetActive(true);
                    bool racked = Math.Abs(item.S - IceTrial.RackS(i)) < .01 && Math.Abs(item.F - IceTrial.RackF) < .01, // never moved from its place
                        push = item.Kind == Tool.Pusher;
                    // Racked: a mallet hangs by its head, a pusher stands on its blade and leans on the rack. The 10 degree turn keeps
                    // neighbouring blades apart. Otherwise it lies on the deck, a pusher on its blade edge and handle end. Each height puts the lowest part on its support.
                    t.localRotation = racked ? (push ? Quaternion.Euler(46, 10, 0) : Quaternion.identity) : push ? Quaternion.Euler(-59.6f, 0, 0) : Quaternion.Euler(0, 0, 90);
                    t.localPosition = racked ? (push ? P(item.S, .705, RackEdge - .03) - Quaternion.Euler(0, 10, 0) * P(0, 0, .936) : P(item.S, .165, RackEdge - .025))
                        : P(item.S, push ? -.793 : .066, item.F);
                    continue;
                }
                Hand c = view.Crew[item.Owner];
                t.gameObject.SetActive(c.At == Post.None);
                if (item.Kind == Tool.Pusher) { t.localPosition = P(0, c.Act ? 0 : .22, 0); t.localRotation = Quaternion.identity; continue; }
                float since = (view.Tick - c.StruckAt) / 14f; // 0 at the blow, 1 once recovered
                t.localPosition = P(.24, 1.05, .32);
                t.localRotation = Quaternion.Euler(Mathf.Lerp(80, 15, Mathf.Clamp01(since)), 0, 0);
            }
        }
        void DrawSpray()
        {
            float from = (float)(IceHull.SwellFrom - view.Heading) * Mathf.Deg2Rad; // rad, wind direction seen from the boat
            Vector3 blow = P(-Mathf.Sin(from), 0, -Mathf.Cos(from));                // unit, the way spray travels
            int side = Mathf.Sin(from) >= 0 ? 1 : -1;                               // rail it comes over
            for (int i = 0; i < spray.Length; i++)
            {
                bool on = i < spray.Length * view.Spray && view.Sky != Sky.DryCold;
                spray[i].gameObject.SetActive(on);
                if (!on) continue;
                float t = Mathf.Repeat(Time.time * .9f + i * .37f, 1), f = 4 + (i * 7.3f) % 24; // 0..1 of its flight, m along the rail
                spray[i].localPosition = P(side * 5, .8 + (3 + i % 3) * t - 5 * t * t, f) + blow * (8 * t);
            }
        }
        void DrawSea(double time, double east, double north, double heading)
        {
            double h = heading * Math.PI / 180, sin = Math.Sin(h), cos = Math.Cos(h);
            Vector3 up = deck.localRotation * Vector3.up; // deck normal
            for (int i = 0; i < waves.Length; i++)
            {
                float s = gridS[i], f = gridF[i], y = (float)IceHull.Sea(east + f * sin + s * cos, north + f * cos - s * sin, time); // m
                if (f > -.6f && f < 32.4f && Mathf.Abs(s) < IceDeck.Half(f) + .3)
                    y = Mathf.Min(y, deck.localPosition.y - (up.x * s + up.z * f) / up.y - .6f); // keeps the sea out of the hull
                waves[i] = new Vector3(s, y, f);
            }
            water.vertices = waves;
            water.RecalculateNormals();
        }
    }
}
