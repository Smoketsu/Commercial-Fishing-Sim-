using System;
using System.Collections;
using System.IO;
using UnityEngine;

namespace Minnow.Icing
{
    // Runs a seat from the command line for recorded trials. Tools/Icing/crew.py starts the windows.
    public sealed partial class IcingDeck
    {
        string plan, outDir;       // scripted plan name (null for a real player) and where its files go
        IceBot bot;                // the scripted crew member in this window
        int seat, expected, seconds, // seat number from 0, windows expected, run length in s
            fps, shots;            // pictures saved per second, pictures saved so far
        bool begun, done;          // the shared run has started, the result is written

        static string Option(string name)
        {
            var args = Environment.GetCommandLineArgs();
            int i = Array.IndexOf(args, name);
            return i < 0 || i + 1 >= args.Length ? null : args[i + 1];
        }
        void ReadScript()
        {
            if (Application.isEditor) return;
            string wanted = Option("-icePlan");
            if (wanted == null) return;
            plan = wanted; outDir = Option("-iceOut");
            if (outDir == null || !int.TryParse(Option("-iceSeat"), out seat) || !int.TryParse(Option("-icePeople"), out expected) ||
                !int.TryParse(Option("-iceSeconds"), out seconds) || !int.TryParse(Option("-iceFps"), out fps))
            {
                Debug.LogError("[Icing] bad launcher options"); Application.Quit(2); return;
            }
            landed = plan != "drill";
            QualitySettings.vSyncCount = 0;
            Application.targetFrameRate = 30;
            StartCoroutine(RunScript());
        }
        IEnumerator RunScript()
        {
            yield return null;
            StartDrill(seat == 0, "127.0.0.1");
            // The host waits for every window, then restarts so all of them share tick 0.
            float until = Time.realtimeSinceStartup + 180; // s, give up time
            while (seat == 0 && net.ConnectedClientsIds.Count < expected && Time.realtimeSinceStartup < until) yield return null;
            if (seat == 0)
            {
                if (net.ConnectedClientsIds.Count < expected) { Finish("FAIL not everyone joined"); yield break; }
                yield return new WaitForSecondsRealtime(3);
                Restart(begin, sky, landed);
            }
            while (view.Epoch < 2 && Time.realtimeSinceStartup < until + 30) yield return null;
            if (view.Epoch < 2) { Finish("FAIL run never started"); yield break; }
            begun = true;
            var end = new WaitForEndOfFrame();
            float next = 0; // s, time of the next picture
            while (view.Tick < seconds * 50 && !view.Lost)
            {
                yield return end;
                if (!Online) { Finish("FAIL link lost"); yield break; }
                if (Stale && Time.unscaledTime - lastFrame > 10) { Finish("FAIL no picture for ten seconds"); yield break; }
                if (fps <= 0 || Time.realtimeSinceStartup < next) continue;
                next = Time.realtimeSinceStartup + 1f / fps;
                var shot = ScreenCapture.CaptureScreenshotAsTexture();
                File.WriteAllBytes(Path.Combine(outDir, $"P{seat + 1}-{shots++:D5}.jpg"), shot.EncodeToJPG(85));
                Destroy(shot);
            }
            Finish(view.Lost ? "FAIL boat lost" : "PASS");
            // The host stays up so slower windows still receive the end of the run.
            yield return new WaitForSecondsRealtime(seat == 0 ? 10 : 1);
            Application.Quit(0);
        }
        void Finish(string result)
        {
            if (done) return;
            done = true;
            if (net.IsHost) SaveTrace();
            File.WriteAllText(Path.Combine(outDir, $"P{seat + 1}.txt"),
                $"{result} plan={plan} tick={view.Tick} fixedG={view.FixedGrams} looseG={view.LooseGrams} removedG={view.Removed} needleDeg={view.Needle:0.00} pot={view.Pot} pictures={shots}");
            if (result.StartsWith("FAIL")) Application.Quit(2);
        }
        void Script(ref float walkS, ref float walkF, ref bool act)
        {
            if (!begun || done) return;
            if (bot == null) bot = IceBot.For(plan, seat, Me);
            bot.Think(view);
            walkS = (float)bot.WalkS; walkF = (float)bot.WalkF; act = bot.Act;
            yaw = (float)bot.Yaw * Mathf.Rad2Deg;
            if (bot.Ask is Order what) Send(what, bot.Arg, bot.Rev);
        }
    }
}
