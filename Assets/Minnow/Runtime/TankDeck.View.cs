using UnityEngine;

namespace Minnow.LiveCatch
{
    // Draws the practice deck from simple shapes. Reads the state and never changes it.
    public sealed partial class TankDeck
    {
        // Positions in the paint list.
        const int Steel = 0, Dark = 1, Amber = 2, Blue = 3, Pale = 4, Rubber = 5, Water = 6, Crab = 7, Red = 8;
        Transform deck;                 // Everything aboard. Its origin is the transom centre at deck height.
        Transform motor, vane, valve;   // Pump motor fan, flow wheel above the tank, return valve wheel.
        TextMesh waterSign, pumpSign;   // Signs whose words follow the real state.
        readonly System.Collections.Generic.List<Transform> signs = new System.Collections.Generic.List<Transform>(); // Free-standing signs. They turn to the viewer.
        Font font;                      // Unity's built-in letters, used by every sign.
        Material ink;                   // Draws those letters with signShader.
        readonly Transform[] bubbles = new Transform[24]; // Rise in the tank only while water moves.
        readonly Transform[] baskets = new Transform[TankState.MaxLots];
        readonly Transform[] latches = new Transform[TankState.Slots]; // Bar across each slot. Raised = open.
        readonly Transform[] breakers = new Transform[7]; // Panel levers. Up = on, level = waiting, down = off.
        readonly Transform[] people = new Transform[TankState.Seats], bodies = new Transform[TankState.Seats];
        AudioSource hum;                // Placeholder pump note until a recording is chosen.
        float motorTurn, vaneTurn;      // Angles of the fan and the vane, degrees.

        static Vector3 P(float s, float u, float f) => new Vector3(s, u, f); // Starboard, up, forward.
        static Vector3 P(System.Numerics.Vector2 p, float u = 0) => new Vector3(p.X, u, p.Y);

        Transform Group(Transform parent, string label, Vector3 at)
        {
            Transform t = new GameObject(label).transform;
            t.SetParent(parent, false);
            t.localPosition = at;
            return t;
        }
        Transform Part(Transform parent, int color, Vector3 at, Vector3 size, PrimitiveType shape = PrimitiveType.Cube)
        {
            var g = GameObject.CreatePrimitive(shape);
            Destroy(g.GetComponent<Collider>());
            g.GetComponent<Renderer>().sharedMaterial = paint[color];
            g.transform.SetParent(parent, false);
            g.transform.localPosition = at;
            g.transform.localScale = size;
            return g.transform;
        }
        // A solid block standing on the deck, from one entry of TankTrial.Walls.
        void Block(float[] box, int color, float height) => Part(deck, color,
            P((box[0] + box[1]) / 2, height / 2, (box[2] + box[3]) / 2), P(box[1] - box[0], height, box[3] - box[2]));

        void BuildDeck()
        {
            deck = Group(transform, "Live crab deck", Vector3.up * 1.22f);
            font = Resources.GetBuiltinResource<Font>("LegacyRuntime.ttf");
            ink = new Material(signShader) { mainTexture = font.material.mainTexture };
            Part(deck, Steel, P(0, -.15f, 18), P(9.6f, .3f, 18.6f));
            foreach (int side in new[] { -1, 1 })
                foreach (float height in new[] { .55f, 1.05f }) Part(deck, Pale, P(side * 4.75f, height, 18), P(.06f, .06f, 18.4f));
            var walls = TankTrial.Walls;
            Block(walls[0], Dark, .85f); Block(walls[1], Pale, .85f);
            // The aft wall is low so the crew can see the pot from the tank. The other walls are full height.
            Block(walls[3], Pale, 1.1f); Block(walls[4], Pale, 1.1f);
            for (int i = 5; i < 8; i++) Block(walls[i], Pale, 2.2f);

            // Tank: a low steel box, water surface, and four numbered seats.
            Vector3 mid = P(TankState.Hatch);
            Part(deck, Dark, mid + P(0, .2f, 0), P(1.6f, .4f, 1.6f));
            Part(deck, Water, mid + P(0, .41f, 0), P(1.5f, .02f, 1.5f));
            for (int i = 0; i < TankState.Slots; i++)
            {
                Vector3 at = P(TankState.Slot(i));
                Label((i + 1).ToString(), at + P(0, .88f, 0), .02f); // Just above the closed bar, so it reads with its own basket.
                for (int n = 0; n <= i; n++) // One to four pale marks, so the number shows without text.
                    Part(deck, Pale, at + P(i % 2 == 0 ? -.41f : .41f, .3f, (n - i * .5f) * .12f), P(.03f, .12f, .06f));
                latches[i] = Part(deck, Amber, at + P(0, .75f, 0), P(.7f, .05f, .08f));
            }
            for (int i = 0; i < bubbles.Length; i++) bubbles[i] = Part(deck, Pale, mid, Vector3.one * .05f, PrimitiveType.Sphere);

            // Flow wheel on a post in the middle of the tank, seen from every side. Only moving water turns it.
            Part(deck, Dark, mid + P(0, .7f, 0), P(.05f, .6f, .05f));
            vane = Group(deck, "Flow wheel", mid + P(0, 1.08f, 0));
            Part(vane, Red, P(.13f, 0, 0), P(.24f, .16f, .03f)); Part(vane, Red, P(-.13f, 0, 0), P(.24f, .16f, .03f));
            Part(vane, Amber, P(0, 0, .13f), P(.03f, .16f, .24f)); Part(vane, Amber, P(0, 0, -.13f), P(.03f, .16f, .24f));
            waterSign = Label("", mid + P(0, 1.26f, 0), .016f);

            // Pump: the motor fan shows power, which is not the same as flow.
            Part(deck, Blue, P(3.3f, .3f, 20.9f), P(.5f, .6f, .7f));
            motor = Group(deck, "Pump fan", P(3.03f, .4f, 20.9f));
            Part(motor, Amber, Vector3.zero, P(.03f, .4f, .08f));
            pumpSign = Label("", P(3, 1.25f, 20.9f), .02f); // High and clear of the wall, away from slot 4's number.
            // Pipes: tank to pump, pump to valve, valve back to tank.
            Part(deck, Blue, P(2.8f, .1f, 20.4f), P(.7f, .12f, .12f));
            Part(deck, Blue, P(3.5f, .1f, 21.7f), P(.12f, .12f, 1.6f));
            Part(deck, Blue, P(2.6f, .04f, 22.5f), P(1.8f, .06f, .12f));
            Part(deck, Blue, P(1.7f, .04f, 21.65f), P(.12f, .06f, 1.7f));
            valve = Group(deck, "Return valve", P(TankState.Valve, .95f));
            Part(valve, Red, Vector3.zero, P(.05f, .44f, .07f)); Part(valve, Red, Vector3.zero, P(.05f, .07f, .44f));
            Label("RETURN", P(3.45f, 1.4f, 22.5f), .016f);

            Part(deck, Dark, P(TankState.Panel, 1.2f), P(.1f, .8f, 1.7f));
            for (int i = 0; i < 7; i++)
            {
                float f = 21.84f + i * .22f; // Place of this breaker along the panel.
                breakers[i] = Part(deck, i == 5 ? Blue : Amber, P(-2.6f, 1.15f, f), P(.12f, .05f, .09f));
                Label((i + 1) + " " + Circuits[i], P(-2.62f, 1.32f, f), .005f, true);
            }
            Label("POWER", P(-2.62f, 1.5f, 22.5f), .012f, true);
            Label("POT", P(3.4f, 1.5f, 11), .025f); Label("LANDING", P(-1, 1.2f, 10.5f), .02f);

            for (int i = 0; i < baskets.Length; i++) baskets[i] = BuildBasket(i);
            for (int i = 0; i < people.Length; i++) BuildHand(i);
            hum = deck.gameObject.AddComponent<AudioSource>();
            hum.clip = Hum(); hum.loop = true; hum.volume = 0; hum.Play();
            eyes.transform.SetPositionAndRotation(P(0, 7, 6), Quaternion.Euler(38, 0, 0));
        }
        TextMesh Label(string text, Vector3 at, float size, bool onPanel = false) // size = letter scale. .01 is about 6 cm tall. onPanel = lies flat on the power panel.
        {
            var t = Group(deck, "Label " + text, at);
            if (onPanel) t.localRotation = Quaternion.LookRotation(Vector3.left); else signs.Add(t);
            var m = t.gameObject.AddComponent<TextMesh>();
            m.text = text; m.characterSize = size; m.fontSize = 60; m.anchor = TextAnchor.MiddleCenter; m.color = Color.white;
            m.font = font; m.GetComponent<MeshRenderer>().sharedMaterial = ink;
            return m;
        }
        Transform BuildBasket(int i)
        {
            var root = Group(deck, "Basket " + (i + 1), Vector3.zero);
            Part(root, Rubber, P(0, .04f, 0), P(.62f, .06f, .62f));
            foreach (int side in new[] { -1, 1 })
                foreach (float height in new[] { .16f, .3f })
                {
                    Part(root, Pale, P(side * .3f, height, 0), P(.03f, .04f, .62f));
                    Part(root, Pale, P(0, height, side * .3f), P(.62f, .04f, .03f));
                }
            for (int n = 0; n < 9; n++) // Nine crab shells stand for the whole lot.
                Part(root, Crab, P((n % 3 - 1) * .18f, .14f + n % 2 * .06f, (n / 3 - 1) * .18f), P(.19f, .09f, .15f), PrimitiveType.Sphere);
            root.gameObject.SetActive(false);
            return root;
        }
        void BuildHand(int i)
        {
            var root = people[i] = Group(deck, "Crew " + (i + 1), Vector3.zero);
            var body = bodies[i] = Group(root, "Work gear", Vector3.zero);
            int dye = i % 2 == 0 ? Amber : Blue;
            Part(body, Dark, P(-.13f, .45f, 0), P(.19f, .9f, .23f)); Part(body, Dark, P(.13f, .45f, 0), P(.19f, .9f, .23f));
            Part(body, dye, P(0, 1.18f, 0), P(.5f, .62f, .34f));
            Part(body, Rubber, P(0, 1.63f, .02f), P(.3f, .32f, .3f), PrimitiveType.Sphere);
            Part(body, dye, P(0, 1.75f, .02f), P(.36f, .2f, .36f), PrimitiveType.Sphere);
            root.gameObject.SetActive(false);
        }
        static AudioClip Hum()
        {
            const int rate = 22050; // Samples in one second of sound.
            var wave = new float[rate];
            for (int i = 0; i < rate; i++)
            {
                float t = i / (float)rate * 2 * Mathf.PI; // Phase of a 1 Hz tone, radians.
                wave[i] = .5f * Mathf.Sin(50 * t) + .25f * Mathf.Sin(100 * t) + .1f * Mathf.Sin(300 * t);
            }
            var clip = AudioClip.Create("Practice pump hum", rate, 1, rate, false);
            clip.SetData(wave, 0);
            return clip;
        }

        void LateUpdate()
        {
            int seat = Online ? Seat : -1;
            if (seat < 0)
            {
                hum.volume = 0;
                foreach (var t in people) t.gameObject.SetActive(false);
                foreach (var t in baskets) t.gameObject.SetActive(false);
                return;
            }
            float blend = net.IsHost ? 1 : 1 - Mathf.Exp(-30 * Time.deltaTime); // Smooths a guest's 17 pictures a second.
            var flow = view.Flow;
            // The motor turns on power. The vane and bubbles move only when water does.
            motorTurn += view.Turning ? (view.Powered ? 900 : 450) * Time.deltaTime : 0;
            vaneTurn += flow == FlowSource.None ? 0 : (flow == FlowSource.Main ? 260 : 130) * Time.deltaTime;
            motor.localRotation = Quaternion.Euler(motorTurn, 0, 0);
            vane.localRotation = Quaternion.Euler(0, vaneTurn, 0);
            waterSign.text = flow == FlowSource.None ? "WATER STOPPED" : "WATER MOVING";
            pumpSign.text = !view.Turning ? "PUMP OFF" : view.Powered ? "PUMP ON" : "PUMP ON BACKUP";
            valve.localRotation = Quaternion.Euler(view.Blocked ? 45 : 0, 0, 0);
            for (int i = 0; i < bubbles.Length; i++)
            {
                bubbles[i].gameObject.SetActive(flow != FlowSource.None);
                float t = Mathf.Repeat(Time.time * .9f + i * .37f, 1); // Life of one bubble, 0 to 1.
                bubbles[i].localPosition = P(TankState.Hatch, .42f + t * .05f) + P(Mathf.Sin(i * 2.4f) * .7f, 0, Mathf.Cos(i * 1.7f) * .7f);
                bubbles[i].localScale = Vector3.one * (.02f + .07f * t);
            }
            // Backup is a lower note. A blocked pump whines higher.
            hum.volume = Mathf.MoveTowards(hum.volume, view.Turning ? .16f : 0, Time.deltaTime);
            hum.pitch = !view.Powered ? .7f : view.Blocked ? 1.5f : 1;

            for (int i = 0; i < TankState.Slots; i++)
            {
                int lot = view.InSlot(i);
                bool shut = lot >= 0 && view.Lots[lot].Latched;
                latches[i].localPosition = P(TankState.Slot(i), .75f) + (shut ? Vector3.zero : P(0, .3f, 0));
                latches[i].localRotation = Quaternion.Euler(0, 0, shut ? 0 : 35);
            }
            for (int i = 0; i < 7; i++)
            {
                var c = (Load)(1 << i); // One circuit.
                breakers[i].localRotation = Quaternion.Euler(0, 0, (view.On & c) != 0 ? 35 : (view.Want & c) != 0 ? 0 : -35);
            }
            for (int i = 0; i < people.Length; i++)
            {
                var c = view.Crew[i];
                bool fresh = !people[i].gameObject.activeSelf; // Just joined, so place without smoothing.
                people[i].gameObject.SetActive(c.Id != 0);
                if (c.Id == 0) continue;
                people[i].localPosition = Vector3.Lerp(people[i].localPosition, P(c.Position), fresh ? 1 : blend);
                people[i].localRotation = Quaternion.Slerp(people[i].localRotation, Quaternion.Euler(0, c.Yaw * Mathf.Rad2Deg, 0), fresh ? 1 : blend);
                bodies[i].gameObject.SetActive(i != seat || overhead);
            }
            int stacked = 0; // Baskets drawn so far on the pot table.
            for (int i = 0; i < baskets.Length; i++)
            {
                var t = baskets[i];
                bool show = i < view.Lots.Length && view.Lots[i].Place != Place.Landed;
                t.gameObject.SetActive(show);
                if (!show) continue;
                var l = view.Lots[i];
                Vector3 at = l.Place switch
                {
                    Place.Pot => P(2.8f + stacked % 2 * .7f, .85f, 10.6f + stacked / 2 * .7f),
                    Place.Carried => people[l.Where].localPosition + people[l.Where].localRotation * P(0, .55f, .62f),
                    Place.Deck => P(l.Position),
                    _ => P(TankState.Slot(l.Where), .4f)
                };
                if (l.Place == Place.Pot) stacked++;
                t.localPosition = at;
                t.localRotation = l.Place == Place.Carried ? people[l.Where].localRotation : Quaternion.identity;
            }
            Vector3 eye = overhead ? P(0, 13, 17) : people[seat].localPosition + Vector3.up * 1.63f;
            eyes.transform.SetPositionAndRotation(deck.TransformPoint(eye),
                deck.rotation * (overhead ? Quaternion.Euler(88, 0, 0) : Quaternion.Euler(pitch, yaw, 0)));
            foreach (var t in signs) t.rotation = eyes.transform.rotation; // Never backwards, from any side.
        }
    }
}
