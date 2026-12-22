using System;
using System.Collections;
using System.IO;
using UnityEngine;

namespace Minnow.LiveCatch
{
    // Plays one seat from the command line. Tools/LiveCatch/pair.py starts a host and a guest.
    // It uses the same walking and action messages as a person, and stops at the first surprise.
    public sealed partial class TankDeck
    {
        string outDir;       // Folder for results and pictures. Null for a real player.
        int scriptSeat;      // 0 hosts, 1 joins.
        string fault;        // First thing that went wrong, or null.
        float goAhead;       // Scripted walking, 1 = forward and 0 = stand.
        static readonly Vector2 Mark = new Vector2(.2f, 13.6f), Outside = new Vector2(-.6f, 17.4f), Inside = new Vector2(-.6f, 19.9f),
            AtPot = new Vector2(1.9f, 11.2f), AtTank = new Vector2(.5f, 20.1f), AtPanel = new Vector2(-2.2f, 22.4f),
            Corner = new Vector2(.9f, 21.7f), AtValve = new Vector2(3f, 22.4f), AtLanding = new Vector2(-1, 11.6f);

        static string Option(string name) // Text after a command line switch, or null.
        {
            var args = Environment.GetCommandLineArgs();
            int i = Array.IndexOf(args, name);
            return i < 0 || i + 1 >= args.Length ? null : args[i + 1];
        }
        void Start()
        {
            if (Application.isEditor || Option("-tankSeat") == null) return;
            outDir = Option("-tankOut");
            if (outDir == null || !int.TryParse(Option("-tankSeat"), out scriptSeat))
            { Debug.LogError("[Tank] bad launcher options"); Application.Quit(2); return; }
            StartCoroutine(RunScript());
        }
        void Need(bool ok, string why) { if (!ok && fault == null) fault = why; }
        // Waits for something to become true. seconds = real time before it counts as a failure.
        IEnumerator Until(Func<bool> ready, float seconds, string why)
        {
            float end = Time.realtimeSinceStartup + seconds;
            while (fault == null && !ready())
            {
                if (Time.realtimeSinceStartup > end) Need(false, "timed out: " + why);
                yield return null;
            }
        }
        IEnumerator Pause(float seconds) { if (fault == null) yield return new WaitForSecondsRealtime(seconds); }
        Vector2 Feet => Seat < 0 ? Vector2.zero : new Vector2(view.Crew[Seat].Position.X, view.Crew[Seat].Position.Y);
        void Look(Vector2 at, float height) // at = deck point, height = metres above the deck.
        {
            Vector2 d = at - Feet;
            yaw = Mathf.Atan2(d.x, d.y) * Mathf.Rad2Deg;
            pitch = Mathf.Atan2(1.63f - height, d.magnitude) * Mathf.Rad2Deg;
        }
        IEnumerator Walk(params Vector2[] route)
        {
            foreach (var point in route)
            {
                yield return Until(() =>
                {
                    Look(point, 1.2f);
                    goAhead = (point - Feet).magnitude < .22f ? 0 : 1;
                    return goAhead == 0;
                }, 40, "walk to " + point);
                goAhead = 0;
            }
            yield return Pause(.4f); // Let a guest's last step arrive.
        }
        IEnumerator Do(Verb verb, int arg, Answer expect)
        {
            if (fault != null) yield break;
            if (!Online) { Need(false, "not connected for " + verb); yield break; }
            Send(verb, arg);
            int asked = sequence; // Number of this request.
            yield return Until(() => Seat >= 0 && view.Crew[Seat].LastSeq >= asked, 10, "reply to " + verb);
            if (fault == null) Need(view.Crew[Seat].Last == expect, $"{verb} {arg}: {view.Crew[Seat].Last}, expected {expect}");
        }
        IEnumerator Shot(string name)
        {
            if (fault != null) yield break;
            yield return Pause(.3f);
            ScreenCapture.CaptureScreenshot(Path.Combine(outDir, $"P{scriptSeat + 1}-{name}.png"));
            yield return Pause(.5f);
        }
        static Vector2 Spot(System.Numerics.Vector2 p) => new Vector2(p.X, p.Y);

        IEnumerator RunScript()
        {
            yield return null;
            StartDrill(scriptSeat == 0, "127.0.0.1");
            if (scriptSeat == 0)
            {
                yield return Until(() => Seat >= 0 && net.ConnectedClientsIds.Count == 2, 180, "guest joins");
                yield return Pause(2);
                ResetDeck(false);
            }
            else yield return Until(() => Seat >= 0 && view.Epoch >= 2, 200, "shared run starts");
            float began = Time.realtimeSinceStartup; int frames = Time.frameCount; // For the average frame rate.
            yield return scriptSeat == 0 ? HostScript() : GuestScript();
            float fps = (Time.frameCount - frames) / Mathf.Max(1, Time.realtimeSinceStartup - began);
            string lots = ""; // Where every basket ended. Both windows must agree.
            foreach (var l in view.Lots) lots += $" {l.Operation & 255}:{l.Place}{l.Where}:{(l.Latched ? "latched" : "open")}:{l.Grade}";
            File.WriteAllText(Path.Combine(outDir, $"P{scriptSeat + 1}.txt"),
                $"{(fault == null ? "PASS" : "FAIL " + fault)}\nfps {fps:0}\nlots{lots}\n");
            SaveTrace();
            yield return new WaitForSecondsRealtime(scriptSeat == 0 ? 8 : 1); // The guest still needs the host's last picture.
            Application.Quit(fault == null ? 0 : 2);
        }
        IEnumerator HostScript()
        {
            const int hz = TankState.Hz;
            yield return Walk(Mark, Outside, Inside, AtPanel);
            Look(Spot(TankState.Panel), 1.2f); yield return Shot("panel");
            yield return Until(() => view.Lots[3].Latched, 90, "guest latches slot 4");
            yield return Pause(3);
            host.TripTank();
            yield return Pause(6); yield return Shot("panel-tripped");
            yield return Do(Verb.SwitchOn, 5, Answer.Done);
            Need(view.Flow == FlowSource.Main, "water did not return with power");
            yield return Until(() => view.Lots[0].NoFlow == 0, 30, "recovery after the power cut");
            host.BlockReturn();
            Need(view.Powered && view.Flow == FlowSource.None, "blocked pipe");
            yield return Until(() => !view.Blocked, 60, "guest clears the valve");
            yield return Until(() => view.Lots[0].NoFlow == 0, 60, "recovery after the block");
            host.TripTank(60 * hz);
            yield return Until(() => view.Powered, 120, "power returns after 60 s");
            for (int i = 0; i < 4; i++) Need(view.Lots[i].Halved, $"basket {i + 1} kept full value after 60 s");
            yield return Walk(AtTank);
            Look(Spot(TankState.Hatch), .5f); yield return Shot("half-value");
            yield return Until(() =>
            {
                int guest = net.ConnectedClientsIds.Count == 2 ? view.Find(net.ConnectedClientsIds[1] + 1) : -1; // Guest's crew seat, or -1 if they left.
                return guest >= 0 && view.Crew[guest].Last == Answer.TankFull;
            }, 60, "guest is refused");
            yield return Do(Verb.Unlatch, 0, Answer.Done); yield return Do(Verb.Lift, 0, Answer.Done);
            yield return Walk(Inside, Outside, AtLanding);
            yield return Do(Verb.Land, 0, Answer.Done); yield return Shot("receipt");
            yield return Until(() => net.ConnectedClientsIds.Count == 1, 60, "guest drops out");
            yield return Pause(.2f);
            Need(view.Lots[4].Place == Place.Deck, "dropped basket is " + view.Lots[4].Place);
            yield return Until(() => view.Lots[4].Latched, 90, "guest rejoins and finishes");
            yield return Pause(3);
        }
        IEnumerator GuestScript()
        {
            yield return Pause(3); // Let the host leave the starting marks first.
            yield return Walk(AtPot);
            yield return Do(Verb.Take, 3, Answer.Done);
            yield return Walk(Mark, Outside, Inside, AtTank);
            yield return Do(Verb.Seat, 3, Answer.Done); yield return Do(Verb.Latch, 3, Answer.Done);
            Look(Spot(TankState.Hatch), .5f); yield return Shot("tank");
            yield return Until(() => view.Tripped, 60, "power cut");
            yield return Pause(2); yield return Shot("tank-no-power");
            yield return Until(() => view.Blocked, 60, "blocked pipe");
            yield return Walk(Corner);
            Look(new Vector2(3.05f, 20.9f), .4f); yield return Shot("pump-runs-blocked");
            Look(Spot(TankState.Hatch), 1.3f); yield return Shot("wheel-still");
            yield return Walk(AtValve);
            yield return Do(Verb.ClearReturn, 0, Answer.Done);
            Need(view.Flow == FlowSource.Main, "water did not return with the valve");
            yield return Walk(Corner, Inside, Outside, Mark, AtPot);
            yield return Until(() => view.Lots[0].Halved && view.Powered, 180, "long power cut ends");
            yield return Do(Verb.Take, 4, Answer.TankFull);
            yield return Until(() => view.Lots[0].Place == Place.Landed, 90, "host lands a basket");
            yield return Do(Verb.Take, 4, Answer.Done);
            yield return Walk(Mark);
            if (fault != null) yield break;
            net.Shutdown(); // Drop out while carrying the basket.
            yield return Until(() => !net.IsListening && !net.ShutdownInProgress && !Online, 20, "disconnect");
            yield return Pause(3);
            StartDrill(false, "127.0.0.1");
            yield return Until(() => Online && Seat >= 0, 60, "rejoin");
            yield return Do(Verb.PickUp, 4, Answer.Done);
            yield return Walk(Outside, Inside, AtTank);
            yield return Do(Verb.Seat, 0, Answer.Done); yield return Do(Verb.Latch, 0, Answer.Done);
            Look(Spot(TankState.Hatch), .5f); yield return Shot("finished");
        }
    }
}
