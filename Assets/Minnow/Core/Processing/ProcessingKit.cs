using System;
using System.Collections.Generic;
using V = System.Numerics.Vector3;

namespace Minnow.Processing
{
    // Fabrication in metres. Editor and review renderer consume the same parts.
    public static class Kit
    {
        public struct Part
        {
            public string material, shape;
            public float x, y, z, w, h, d, rx, ry, rz;
        }
        public static List<Part> Make(string model)
        {
            var parts = new List<Part>();
            const string metal = "779094", bright = "C5D2CC", dark = "172A34", rubber = "293E45", teal = "117A79",
                safety = "EC6229", stripe = "FFBB37", white = "E1E6D4", blue = "234F64", ice = "B1DFEA";
            void P(string m, float x, float y, float z, float w, float h, float d, float rx = 0, float ry = 0, float rz = 0, string shape = "box")
                => parts.Add(new Part { material = m, x = x, y = y, z = z, w = w, h = h, d = d, rx = rx, ry = ry, rz = rz, shape = shape });
            void Tube(string m, float x, float y, float z, float r, float length, float ax = 0, float az = 0)
                => P(m, x, y, z, r, length, r, ax, 0, az, "tube");
            void Oval(string m, float x, float y, float z, float a, float b, float c, float rz = 0)
                => P(m, x, y, z, a, b, c, 0, 0, rz, "oval");
            void Bench(float w, float d, float height)
            {
                foreach (int a in new[] { -1, 1 })
                    foreach (int b in new[] { -1, 1 })
                    {
                        float x = a * (w * .5f - .07f), z = b * (d * .5f - .07f);
                        Tube(metal, x, -height * .5f, z, .063f, height);
                        Tube(dark, x, -height + .06f, z, .09f, .12f);
                        Tube(bright, x, -height + .01f, z, .13f, .02f);
                    }
                P(rubber, 0, -.125f, 0, w, .17f, d);
                P(metal, 0, -.046f, 0, w + .02f, .08f, d);
                foreach (int a in new[] { -1, 1 })
                {
                    P(bright, a * w * .5f, .02f, 0, .03f, .09f, d);
                    P(teal, a * (w * .5f - .07f), -.55f, 0, .06f, .07f, d - .1f);
                }
            }
            switch (model)
            {
                case "well":
                    Bench(.69f, .76f, .85f);
                    foreach (int a in new[] { -1, 1 })
                    {
                        P(teal, 0, -.28f, .29f * a, .66f, .56f, .055f, 15 * a);
                        P(bright, 0, 0, .37f * a, .72f, .04f, .04f);
                        P(blue, .298f, -.33f, .18f * a, .035f, .27f, .30f);
                        Tube(stripe, .337f, -.32f, .19f * a, .037f, .22f, 90);
                        P(metal, .27f, -.49f, .18f * a, .17f, .038f, .31f);
                    }
                    P(teal, -.285f, -.31f, 0, .06f, .58f, .63f, 0, 0, -8);
                    P(metal, 0, -.05f, 0, .68f, .22f, .036f);
                    P(teal, .329f, -.10f, 0, .05f, .20f, .75f);
                    break;
                case "stop":
                    P(dark, 0, -.5f, 0, .088f, 1, .08f);
                    P(stripe, 0, 0, 0, .18f, .20f, .21f);
                    Tube("AF2419", .11f, 0, 0, .13f, .08f, 0, 90);
                    break;
                case "basket":
                    for (int i = 0; i < 16; i++)
                    {
                        float a = MathF.PI * i / 8;
                        Tube(dark, .22f * MathF.Cos(a), .2f, .22f * MathF.Sin(a), .014f, .42f);
                        foreach (float y in new[] { 0f, .105f, .21f, .315f, .42f })
                            P(y > .4f ? stripe : rubber, .22f * MathF.Cos(a), y, .22f * MathF.Sin(a), .02f, .022f, .09f, 0, -22.5f * i);
                    }
                    Tube(blue, 0, 0, 0, .45f, .033f);
                    Tube(metal, 0, 1.395f, 0, .027f, 1.07f); // same colour as the three legs, so all four stay when the basket is swapped
                    foreach (int turn in new[] { -60, 60, 180 }) // degrees about the pole: where the detailed basket has its lifting eyes
                        P(metal, .108f * MathF.Sin(turn * MathF.PI / 180), .627f, .108f * MathF.Cos(turn * MathF.PI / 180),
                            .015f, .52f, .015f, -24.5f, turn, 0, "tube"); // from the eye up to the pole's lower end
                    break;
                case "board":
                case "bin":
                case "guide":
                    Bench(.76f, .78f, .9f);
                    P(model == "guide" ? white : teal, 0, .002f, 0, .72f, .022f, .74f);
                    foreach (int a in new[] { -1, 1 })
                    {
                        P(bright, 0, .05f, a * .383f, .76f, .12f, .025f);
                        if (model == "guide")
                            P(stripe, .26f * a, .024f, 0, .015f, .014f, .72f);
                    }
                    for (int k = 0; k < 8; k++)
                        P(dark, -.3f, .015f, .06f * k - .2f, .035f, .003f, .011f);
                    break;
                case "sort":
                case "cut":
                case "chill":
                    Bench(.87f, 1.44f, .9f);
                    P(blue, 0, -.398f, 0, .71f, .36f, 1.23f);
                    P(metal, .37f, -.392f, 0, .04f, .32f, .97f);
                    for (int k = 0; k < 9; k++)
                        P(dark, .396f, -.40f, k * .055f - .22f, .015f, .13f, .018f);
                    for (int i = 0; i < 14; i++)
                        Tube(rubber, 0, -.015f, i * .1f - .65f, .081f, .79f, 0, 90);
                    foreach (int a in new[] { -1, 1 })
                    {
                        P(bright, a * .38f, .09f, 0, .036f, .17f, 1.43f);
                        P(teal, a * .36f, .21f, .04f, .075f, .41f, .38f);
                        for (int k = 0; k < 7; k++)
                            Tube(dark, a * .454f, -.04f, k * .20f - .6f, .039f, .018f, 0, 90);
                    }
                    P(metal, 0, .425f, .04f, .82f, .11f, .41f);
                    P(model == "cut" ? stripe : teal, 0, .37f, -.18f, .79f, .10f, .025f);
                    if (model == "cut")
                        for (int i = -3; i <= 3; i++)
                            P(dark, i * .1f, .37f, -.195f, .038f, .104f, .009f, 0, 0, -27);
                    if (model == "chill")
                    {
                        P(white, 0, .63f, 0, .59f, .34f, .55f);
                        for (int i = 0; i < 8; i++)
                            P(blue, .30f, .55f + .026f * i, 0, .02f, .012f, .43f);
                        P(ice, 0, .81f, 0, .57f, .04f, .50f);
                    }
                    Tube(blue, -.32f, .23f, -.49f, .04f, .49f);
                    Tube(stripe, -.32f, .53f, -.49f, .075f, .12f);
                    P(dark, .44f, .20f, -.32f, .14f, .27f, .35f);
                    foreach (int i in new[] { -1, 1 })
                        Tube(i < 0 ? safety : teal, .53f, .20f, i * .08f - .32f, .096f, .07f, 0, 90);
                    break;
                case "cleats":
                    for (int i = 0; i < 13; i++)
                        P(metal, 0, .039f, i * .1f - .65f, .70f, .018f, .026f);
                    break;
                case "blade":
                    Tube(bright, 0, 0, 0, .32f, .023f, 0, 90);
                    Tube(blue, 0, 0, 0, .091f, .09f, 0, 90);
                    for (int i = 0; i < 6; i++)
                        P(rubber, 0, .103f * MathF.Cos(i * 1.047f), .103f * MathF.Sin(i * 1.047f), .032f, .022f, .022f);
                    break;
                case "snag":
                    for (int i = 0; i < 6; i++)
                        Tube(safety, .02f * i, .012f * i, 0, .038f, .37f, 60 - i * 18, i * 14);
                    break;
                case "chest":
                case "out":
                    P(blue, 0, -.45f, 0, .8f, .7f, .86f);
                    foreach (int a in new[] { -1, 1 })
                    {
                        P(teal, .375f * a, -.07f, 0, .052f, .29f, .85f);
                        P(white, 0, -.07f, .416f * a, .78f, .29f, .043f);
                        P(metal, .4f * a, -.32f, 0, .024f, .07f, .75f);
                    }
                    P(ice, 0, -.1f, 0, .73f, .026f, .82f);
                    break;
                case "tote":
                    P(teal, 0, 0, 0, .64f, .034f, .50f);
                    foreach (int a in new[] { -1, 1 })
                    {
                        P(teal, .306f * a, .062f, 0, .034f, .13f, .51f);
                        P(teal, 0, .062f, .244f * a, .64f, .13f, .025f);
                        P(bright, 0, .13f, .245f * a, .65f, .023f, .036f);
                        Tube(dark, .344f * a, .113f, 0, .036f, .22f, 90);
                        foreach (int j in new[] { -1, 1 })
                            P(stripe, .327f * a, .101f, .106f * j, .058f, .065f, .028f);
                        for (int k = -3; k <= 3; k++)
                            P(blue, k * .08f, .062f, .26f * a, .045f, .027f, .009f);
                    }
                    break;
                case "cap":
                    P(white, 0, .145f, 0, .66f, .046f, .54f);
                    foreach (int a in new[] { -1, 1 })
                        P(safety, .21f * a, .13f, 0, .043f, .086f, .56f);
                    break;
                case "frost":
                    for (int i = 0; i < 32; i++)
                        P(i % 2 == 0 ? ice : white, .072f * (i % 8 - 3.5f), .116f + .013f * MathF.Sin(i), .097f * (i / 8 - 1.5f), .075f, .049f, .091f, 13 * i, 31 * i, 21 * i);
                    break;
                case "cod":
                case "silver":
                    bool cod = model == "cod";
                    string skin = cod ? "927445" : "236276";
                    Oval(cod ? "C6AB74" : "A6C6C9", .024f, 0, 0, .42f, cod ? .124f : .085f, .109f);
                    Oval(skin, .008f, .015f, 0, .39f, cod ? .112f : .073f, .092f);
                    Oval(skin, -.178f, 0, 0, .138f, .044f, .052f);
                    foreach (int a in new[] { -1, 1 })
                    {
                        P(skin, -.24f, 0, .025f * a, .078f, .012f, .056f, 0, 34 * a);
                        Oval(dark, .157f, .032f, .036f * a, .031f, .023f, .021f);
                        Oval(white, .161f, .041f, .036f * a, .009f, .006f, .011f);
                        P(skin, .048f, .012f, .059f * a, .091f, .013f, .036f, 0, 32 * a);
                    }
                    for (int k = 0; k < 8; k++)
                        Oval(cod ? "574832" : dark, k * .03f - .12f, (cod ? .067f : .048f) - MathF.Abs(k - 4) * .003f, .006f * MathF.Sin(k), .011f, .009f, cod ? .021f : .056f);
                    break;
                case "loin":
                    foreach (int a in new[] { -1, 1 })
                        Oval("E2CBA4", 0, 0, .032f * a, .385f, .044f, .061f);
                    break;
                case "glove":
                    Oval("DF7626", 0, 0, 0, .115f, .082f, .141f);
                    for (int j = 0; j < 4; j++)
                        Oval(stripe, (j - 1.5f) * .026f, -.02f, .069f, .027f, .054f, .09f, -8);
                    Oval(safety, -.057f, 0, .016f, .041f, .061f, .083f, 26);
                    break;
                case "knife":
                    P(bright, .108f, 0, 0, .25f, .048f, .009f);
                    P(dark, -.076f, 0, 0, .144f, .042f, .042f);
                    break;
                case "scoop":
                    P(bright, 0, 0, .1f, .17f, .035f, .23f);
                    Tube(blue, 0, 0, -.063f, .048f, .18f, 90);
                    for (int i = 0; i < 30; i++)
                    {
                        // Crushed ice heaped in the blade. x: across it, z: along it, both in metres from the hand.
                        float x = .022f * (i % 5 - 2), z = .058f + .023f * (i / 5);
                        P(ice, x, -.012f + .03f * MathF.Cos(x * 30) * MathF.Sin((z - .04f) * 21), z, .028f, .022f, .03f, 37 * i, 71 * i, 23 * i);
                    }
                    break;
            }
            return parts;
        }
    }
}
