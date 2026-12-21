using System;
using System.Collections;
using System.IO;
using UnityEngine;

namespace Minnow.Processing
{
    // Standalone development players only. The optional test cursor is appended
    // after the ordinary picture. Each participant still owns its own inputs.
    public sealed partial class ProcessingDeck
    {
        ProcessingCrew pilot;
        int requested, cue = -1, cueStart, finalTick = -1, shots, cadence;
        string takeRoot, ownDir;
        bool ready, finished, sawJam, sawShed;
        float stoppedAt = -1;
        StreamWriter frameLog;
        readonly int[] contributions = new int[6];

        void Start()
        {
            if (Application.isEditor || !Debug.isDebugBuild) return;
            var args = Environment.GetCommandLineArgs();
            string Option(string name)
            {
                int k = Array.IndexOf(args, name);
                return k < 0 || k+1 >= args.Length ? null : args[k+1];
            }
            string route = Option("-procSix");
            if (route == null) return;
            takeRoot = Option("-procRoot");
            if (!heron || !Directory.Exists(takeRoot) ||
                !int.TryParse(Option("-procSeat"), out requested) || requested < 1 || requested > 6 ||
                !int.TryParse(Option("-procFps"), out cadence) || cadence < 0 || cadence > 30 ||
                (route != "manual" && route != "powered" && route != "recovery") ||
                net.NetworkConfig.ProtocolVersion != 1212)
            {
                Debug.LogError("[ProcSix] FAIL invalid launcher options, protocol or scene");
                Application.Quit(2);
                return;
            }
            ownDir = Path.Combine(takeRoot, "P" + requested);
            if (Directory.Exists(ownDir))
            {
                Debug.LogError("[ProcSix] FAIL output already exists");
                Application.Quit(2);
                return;
            }
            Directory.CreateDirectory(ownDir);
            pilot = new ProcessingCrew(route);
            QualitySettings.vSyncCount = 0;
            Application.targetFrameRate = cadence > 0 ? 30 : 20;
            showTake = true;
            StartSession(requested == 1);
            if (cadence > 0) StartCoroutine(RecordSix());
        }

        void EndCrew(bool ok, string why)
        {
            if (finished) return;
            finished = true;
            CloseFrames();
            string result = $"{(ok ? "PASS" : "FAIL")} {pilot.Route} P{requested} tick={p.Tick} cue={cue} " +
                $"frames={shots} boxes={p.Slots} cents={p.Cents} {why}";
            Debug.Log("[ProcSix] " + result);
            File.WriteAllText(Path.Combine(ownDir, "result.txt"), result);
            if (!ok) Application.Quit(2);
        }

        void CrewUpdate()
        {
            if (finished)
            {
                // Keep the host sending the final snapshot until every process has acknowledged.
                if (File.Exists(Path.Combine(takeRoot,"release"))) Application.Quit(0);
                return;
            }
            if (!peer || !peer.IsSpawned) return;
            seat = p.Find(net.LocalClientId + 1);
            if (seat < 0) return;
            if (seat != requested - 1) { EndCrew(false, "unexpected seat"); return; }
            if (!ready)
            {
                ready = true;
                File.WriteAllText(Path.Combine(ownDir,"ready"), "P" + requested);
                Debug.Log($"[ProcSix] ready P{requested}");
            }
            if (net.IsHost && p.Epoch == 1 && File.Exists(Path.Combine(takeRoot,"go")))
            {
                if (net.ConnectedClientsIds.Count != 6 || Array.Exists(p.Crew, s => s.Id == 0)) return;
                ResetRun(true);
                host.Project();
                cue = -1;
                return;
            }
            if (p.Epoch != 2) return;
            if (Array.Exists(p.Crew, s => s.Id == 0))
            {
                EndCrew(false, "lost participant");
                return;
            }
            if (net.IsHost && cue < 0 && p.Tick >= 160) { cue = 0; cueStart = p.Tick; }
            if (cue < 0) { prompt = "Six seats • preparing lift"; return; }
            if (cue < pilot.Steps.Count)
            {
                prompt = $"SCRIPTED  /  {pilot.Route}    {cue+1}/{pilot.Steps.Count}    {pilot.Steps[cue]}";
                if (net.IsHost && p.Tick - cueStart > 1900)
                    EndCrew(false, $"stalled {pilot.Steps[cue]}  wear={p.Wear} cutter={p.State[1]}");
                return;
            }

            prompt = "SCRIPTED  /  " + pilot.Route + "    •    reconciling catch";
            if (finalTick < 0) finalTick = p.Tick;
            if (p.Tick - finalTick < 100) return;
            bool ok = p.Slots == 6 && p.Cents == pilot.Cents && p.Wet == 0 &&
                !Array.Exists(p.Action, a => a == Work.None) && (cadence == 0 || shots > 0);
            for (int k = 0; k < 20; k++) ok &= p.Count(k) == 0;
            if (net.IsHost)
            {
                ok &= host.Line.Delivered == 24 && host.Line.Lost == 0 && host.Line.Aboard == 0 &&
                    !Array.Exists(contributions, n => n == 0) && sawJam == (pilot.Route == "recovery") && sawJam == sawShed;
                Debug.Log($"[ProcSix] host actions={string.Join("/",contributions)} jam={sawJam} powerHold={sawShed}");
            }
            EndCrew(ok, ok ? "manifest agreed" : "manifest, crew, capture or fault mismatch");
        }

        Command CrewCommand(int serial)
        {
            seat = p.Find(net.LocalClientId + 1);
            var cmd = pilot.Drive(p,seat,cue);
            cmd.Seq = serial;
            yaw = cmd.Yaw;
            pitch = cmd.Pitch;
            drag = false;
            if (finished || seat < 0 || cue < 0 || cue >= pilot.Steps.Count) return cmd;
            var job = pilot.Steps[cue];
            if (job.Seat == seat && pilot.Pull > 0)
            {
                drag = true;
                stroke = new Intent { Job = Work.Stroke, At = job.At, Arg = job.Arg };
                delta = new Vector2(0, -76 * pilot.Pull);
            }
            if (pilot.Fire)
            {
                target = job.At;
                var c = Make(job.Job,job.Arg);
                c.Sequence = pilot.Sequence;
                if (net.IsHost) Feedback(Execute(1,c));
                else peer.WorkRpc(c);
            }
            return cmd;
        }

        void ObserveCrew()
        {
            if (finished || p.Epoch != 2) return;
            if (host.Line.Total != host.Line.Aboard + host.Line.Wet + host.Line.Delivered + host.Line.Lost || host.Line.Lost != 0)
            {
                EndCrew(false,"cargo reconciliation");
                return;
            }
            if (!sawJam && p.State[1] == Fault.Jam)
            {
                sawJam = true;
                Debug.Log($"[ProcSix] Jam tick={p.Tick} wear={p.Wear}");
            }
            if (p.State[1] == Fault.NoPower)
            {
                if (!sawShed)
                {
                    stoppedAt = p.Progress[1];
                    sawShed = true;
                    Debug.Log($"[ProcSix] NoPower tick={p.Tick} progress={stoppedAt}");
                }
                if (stoppedAt <= 0 || stoppedAt != p.Progress[1] || p.Count(Station.Cutter) != 4)
                    EndCrew(false, "interrupted batch changed");
            }
        }

        void CloseFrames()
        {
            frameLog?.Dispose();
            frameLog = null;
        }

        IEnumerator RecordSix()
        {
            var rendered = new WaitForEndOfFrame();
            float next = 0;
            frameLog = new StreamWriter(Path.Combine(ownDir,"frames.csv"));
            frameLog.WriteLine("frame,tick,realtime_ms,cue,wear,cutter,slots,cents");
            while (!finished)
            {
                yield return rendered;
                float now = Time.realtimeSinceStartup;
                if (finished || p.Epoch != 2 || now < next || seat < 0) continue;
                next = now + 1f / cadence;
                Texture2D frame = null;
                try
                {
                    frame = ScreenCapture.CaptureScreenshotAsTexture();
                    File.WriteAllBytes(Path.Combine(ownDir,shots.ToString("D6") + ".jpg"),frame.EncodeToJPG(85));
                    frameLog.WriteLine($"{shots},{p.Tick},{(long)(now*1000)},{cue},{p.Wear},{p.State[1]},{p.Slots},{p.Cents}");
                    if (++shots % 25 == 0) frameLog.Flush();
                }
                catch (Exception ex) { EndCrew(false, "capture " + ex.Message); }
                finally { if (frame) Destroy(frame); }
            }
        }
    }
}
