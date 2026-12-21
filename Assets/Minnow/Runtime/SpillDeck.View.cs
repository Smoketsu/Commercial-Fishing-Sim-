using UnityEngine;

namespace Minnow.Spill
{
    public sealed partial class SpillDeck
    {
        Transform deck, lid, netBag, scoop, flap;
        readonly Transform[] fish = new Transform[SpillBed.Capacity];
        readonly Transform[] people = new Transform[2], bodies = new Transform[2], tools = new Transform[2];
        readonly Transform[,] steps = new Transform[2, 2];
        readonly float[] gait = new float[2];
        int drawnEpoch, drawnCount;
        static Vector3 P(float x, float y, float z) => new Vector3(x, y, z);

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
            var t = g.transform;
            t.SetParent(parent, false); t.localPosition = at; t.localScale = size;
            return t;
        }
        void Rod(Transform parent, int color, Vector3 from, Vector3 to, float dia)
        {
            var t = Part(parent, color, (from + to) * .5f, P(dia, dia, Vector3.Distance(from, to)));
            t.localRotation = Quaternion.FromToRotation(Vector3.forward, to - from);
        }
        void BuildDeck()
        {
            deck = Group(transform, "Practice flat", Vector3.up * 1.22f);
            // Four separate plates leave a real opening into the receiving well.
            Part(deck, 0, P(0, -.15f, -1.225f), P(6.4f, .30f, 4.75f));
            Part(deck, 0, P(0, -.15f, 3.075f), P(6.4f, .30f, 1.05f));
            Part(deck, 1, P(0, -.98f, 1.85f), P(2.10f, .08f, 1.5f));
            lid = Part(deck, 10, P(0, -.031f, 1.85f), P(2, .062f, 1.4f));
            foreach (int s in new[] { -1, 1 })
            {
                Part(deck, 0, P(s * 2.1f, -.15f, 1.85f), P(2.2f, .30f, 1.40f));
                Part(deck, 1, P(s * 1.04f, -.57f, 1.85f), P(.08f, .8f, 1.4f));
                Part(deck, 1, P(0, -.57f, 1.85f + s * .74f), P(2.16f, .8f, .08f));
                Part(deck, 2, P(s * 1.06f, .004f, 1.85f), P(.12f, .008f, 1.4f));
                Part(deck, 2, P(0, .004f, 1.85f + s * .76f), P(2.24f, .008f, .12f));
                for (int i = -4; i <= 4; i++)
                    Part(deck, 1, P(i * .24f, .01f, 1.85f + s * .76f), P(.078f, .006f, .115f)).localRotation = Quaternion.Euler(0, 24, 0);
                Part(deck, 1, P(s * 3.24f, -.29f, 0), P(.08f, 1.22f, 7.36f));
                Part(deck, 1, P(0, -.29f, s * 3.64f), P(6.4f, 1.22f, .08f));
                for (int i = -3; i <= 3; i++)
                {
                    Part(deck, 4, P(s * 3.23f, .61f, i * 1.16f), P(.055f, .8f, .05f));
                    Part(deck, 4, P(i * 1.05f, .61f, s * 3.63f), P(.05f, .8f, .055f));
                }
                foreach (float height in new[] { .64f, 1.01f })
                {
                    Part(deck, 4, P(s * 3.23f, height, 0), P(.052f, .056f, 7.3f));
                    Part(deck, 4, P(0, height, s * 3.63f), P(6.45f, .056f, .052f));
                }
            }
            netBag = Group(deck, "Grounded codend", P(0, 0, -2.56f));
            Part(netBag, 6, P(0, .27f, 0), P(2.17f, .96f, 1.93f), PrimitiveType.Sphere);
            for (int j = -4; j <= 4; j++)
            {
                float u = j * .19f;
                float len = Mathf.Sqrt(1 - u * u);
                for (int i = 0; i < 8; i++)
                {
                    float a = i * Mathf.PI / 8, b = (i + 1) * Mathf.PI / 8;
                    Rod(netBag, 7, P(1.09f * len * Mathf.Cos(a), .27f + .50f * len * Mathf.Sin(a), u),
                        P(1.09f * len * Mathf.Cos(b), .27f + .50f * len * Mathf.Sin(b), u), .022f);
                }
            }
            for (int j = -4; j <= 4; j++)
            {
                float x = j * .216f, len = Mathf.Sqrt(1 - x * x / 1.17f);
                for (int i = 0; i < 8; i++)
                {
                    float a = i * Mathf.PI / 8, b = (i + 1) * Mathf.PI / 8;
                    Rod(netBag, 5, P(x, .27f + .50f * len * Mathf.Sin(a), len * Mathf.Cos(a)),
                        P(x, .27f + .50f * len * Mathf.Sin(b), len * Mathf.Cos(b)), .021f);
                }
            }
            Part(netBag, 5, P(0, .18f, .83f), P(2.06f, .36f, .32f));
            flap = Part(netBag, 7, P(0, .19f, 1), P(2.07f, .36f, .04f));
            scoop = Group(deck, "Brail spill rail", P(0, 0, -2.44f));
            Part(scoop, 1, P(0, .14f, 0), P(2.2f, .28f, 1.72f));
            Part(scoop, 2, P(0, .33f, .57f), P(1.05f, .1f, .54f));
            foreach (int s in new[] { -1, 1 }) Part(scoop, 3, P(s * .50f, .49f, .57f), P(.06f, .3f, .54f));
            for (int i = 0; i < fish.Length; i++)
            {
                var t = fish[i] = Group(deck, "Catch " + i, Vector3.zero);
                t.gameObject.AddComponent<MeshFilter>().sharedMesh = fishMesh;
                t.gameObject.AddComponent<MeshRenderer>().sharedMaterial = paint[i % 3 == 0 ? 9 : 8];
                t.gameObject.SetActive(false);
            }
            for (int i = 0; i < 2; i++) BuildHand(i);
            scoop.gameObject.SetActive(false);
            eyes.transform.SetPositionAndRotation(P(0, 6, -6), Quaternion.Euler(44, 0, 0));
        }

        void BuildHand(int i)
        {
            var root = people[i] = Group(deck, i == 0 ? "Amber" : "Blue", Vector3.zero);
            int dye = 2 + i;
            var body = bodies[i] = Group(root, "Work gear", Vector3.zero);
            Part(body, 1, P(0, .98f, 0), P(.46f, .64f, .32f));
            Part(body, dye, P(0, 1.29f, 0), P(.51f, .5f, .36f));
            Part(body, 4, P(0, 1.24f, 0), P(.52f, .054f, .37f));
            Part(body, 5, P(0, 1.61f, .025f), P(.31f, .32f, .31f), PrimitiveType.Sphere);
            Part(body, dye, P(0, 1.74f, .03f), P(.36f, .21f, .36f), PrimitiveType.Sphere);
            Part(body, dye, P(0, 1.7f, .07f), P(.36f, .04f, .40f));
            var tool = tools[i] = Group(root, "Pusher", Vector3.zero);
            Part(tool, dye, P(0, .112f, .83f), P(2 * Blade.Half, .224f, .062f));
            Part(tool, 1, P(0, .018f, .83f), P(2 * Blade.Half, .036f, .066f));
            Rod(tool, 4, P(0, .14f, .83f), P(0, 1.19f, .28f), .047f);
            Rod(tool, 5, P(-.27f, 1.15f, .30f), P(.27f, 1.15f, .30f), .06f);
            for (int j = 0; j < 2; j++)
            {
                float s = j * 2 - 1;
                var leg = steps[i, j] = Group(body, "Leg", P(s * .136f, 0, 0));
                Part(leg, 1, P(0, .49f, 0), P(.19f, .77f, .23f));
                Part(leg, 5, P(0, .095f, .055f), P(.20f, .19f, .32f));
                Rod(tool, dye, P(s * .255f, 1.36f, 0), P(s * .20f, 1.16f, .30f), .126f);
                Part(tool, 5, P(s * .20f, 1.155f, .30f), P(.115f, .108f, .13f));
            }
            root.gameObject.SetActive(false);
        }

        void LateUpdate()
        {
            if (!Online || view.Epoch == 0)
            {
                if (drawnEpoch != 0)
                {
                    foreach (var t in fish) t.gameObject.SetActive(false);
                    foreach (var person in people) person.gameObject.SetActive(false);
                    drawnEpoch = drawnCount = 0;
                    eyes.transform.SetPositionAndRotation(P(0, 6, -6), Quaternion.Euler(44, 0, 0));
                }
                return;
            }
            bool reset = drawnEpoch != view.Epoch;
            float blend = reset || net.IsHost ? 1 : 1 - Mathf.Exp(-30 * Time.deltaTime);
            deck.localRotation = Quaternion.Euler(SpillTrial.Pitch(view.Tick) * Mathf.Rad2Deg, 0,
                SpillTrial.Roll(view.Tick) * Mathf.Rad2Deg);
            lid.gameObject.SetActive(!view.Open);
            netBag.gameObject.SetActive(view.Source == Origin.Trawl);
            scoop.gameObject.SetActive(view.Source == Origin.Brail);
            netBag.localScale = P(1, 1 - .64f * view.Count / SpillBed.Capacity, 1);
            flap.gameObject.SetActive(!view.Released);
            for (int i = 0; i < Mathf.Max(view.Count, drawnCount); i++)
            {
                var f = view.Fish[i];
                var t = fish[i];
                bool visible = i < view.Count && f.State != Phase.Received;
                bool newFish = reset || !t.gameObject.activeSelf;
                if (visible != t.gameObject.activeSelf) t.gameObject.SetActive(visible);
                if (!visible) continue;
                float a = newFish ? 1 : blend;
                float fall = f.Fall * .02f;
                t.localPosition = Vector3.Lerp(t.localPosition, P(f.Position.X, .045f - 4.905f * fall * fall, f.Position.Y), a);
                t.localRotation = Quaternion.Slerp(t.localRotation, Quaternion.Euler(130 * fall, f.Yaw * Mathf.Rad2Deg, 0), a);
            }
            drawnEpoch = view.Epoch; drawnCount = view.Count;
            for (int i = 0; i < 2; i++)
            {
                Hand c = view.Crew[i];
                var root = people[i];
                bool joined = !root.gameObject.activeSelf;
                root.gameObject.SetActive(c.Id != 0);
                if (c.Id == 0) continue;
                Vector3 dest = P(c.Position.X, 0, c.Position.Y);
                float a = joined ? 1 : blend;
                Vector3 next = Vector3.Lerp(root.localPosition, dest, a);
                gait[i] += Vector3.Distance(root.localPosition, next) * 7;
                root.localPosition = next;
                root.localRotation = Quaternion.Slerp(root.localRotation, Quaternion.Euler(0, c.Yaw * Mathf.Rad2Deg, 0), a);
                bodies[i].gameObject.SetActive(i != seat || overhead);
                tools[i].localPosition = Vector3.Lerp(tools[i].localPosition, Vector3.up * (c.Down ? 0 : .24f), Mathf.Min(1, Time.deltaTime * 24));
                for (int j = 0; j < 2; j++)
                {
                    float sign = j * 2 - 1;
                    steps[i, j].localPosition = P(sign * .136f, .034f * Mathf.Max(0, sign * Mathf.Cos(gait[i])), sign * .13f * Mathf.Sin(gait[i]));
                }
            }
            Vector3 eye = overhead ? P(0, 8, -.52f) : people[seat].localPosition + Vector3.up * 1.60f;
            eyes.transform.SetPositionAndRotation(deck.TransformPoint(eye), deck.rotation *
                (overhead ? Quaternion.Euler(86, 0, 0) : Quaternion.Euler(pitch, yaw, 0)));
        }
    }
}
