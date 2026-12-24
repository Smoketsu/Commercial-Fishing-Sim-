using System;
using System.Collections.Generic;

namespace Minnow
{
    // Plays the host's updates on a guest's screen at an even pace. Updates leave every 40 ms and are only picked up on a frame,
    // so timing the picture by their arrival made the boat stop and catch up. Here the picture has a clock of its own.
    // T: what an update holds. Ticks are the host's, 50 a second. Times are this PC's, in seconds.
    public sealed class Playback<T>
    {
        const int Kept=16;                  // Most updates to hold. Only a screen that stopped drawing fills it.
        const double Learn=.002;            // Seconds the delay moves for one late update.
        const double Early=.1;              // Share of the updates that may come later than the delay allows for. Ahead covers those.
        const double Ahead=3;               // Ticks the picture may run past the newest update before it stands still.
        const double Lost=.25;              // Seconds the clock may be wrong and still drift back. Beyond it, it jumps.
        readonly List<(int Tick,T Value)> kept=new List<(int Tick,T Value)>(); // Oldest first.
        double wait;                        // This PC's time minus the host time to show. Holds the delay and the two clocks' difference.
        double drawn;                       // Time of the last frame.
        int seen;                           // Newest update at the last frame, its tick.
        double late;                        // How late the last update was, as in Hear.

        public bool Empty=>kept.Count==0;
        public double Tick {get;private set;} // Host time on screen, in ticks.

        // cut: nothing before this update belongs with it, such as another trip. The picture then waits a moment at this update.
        public void Arrive(int tick,T value,double now,bool cut)
        {
            if(cut || Empty)
            {
                double first=now-tick*(double)Motor.Dt+.045;             // One update's time and a little more, until arrivals tell.
                if(Empty || Math.Abs(first-wait)>Lost)wait=first;        // Otherwise keep what was learned.
                kept.Clear();
                Tick=(now-wait)/Motor.Dt;drawn=now;seen=tick;late=0;
            }
            else if(tick<=kept[kept.Count-1].Tick)return;                // Late or doubled. The picture has already bridged it.
            if(kept.Count==Kept)kept.RemoveAt(0);
            kept.Add((tick,value));
        }

        // Once a frame, after at least one Arrive.
        // share: how far from From to To. Above 1 while an update is late, up to 2.5 after a normal one, or 4 after one a tick apart.
        public (T From,T To,float Share) Show(double now)
        {
            double step=now-drawn;                                       // Seconds since the last frame.
            int end=kept.Count-1;
            if(kept[end].Tick!=seen)
            {
                // While nothing was drawn for a while, as in a rescue scene, there is nothing to learn.
                if(step<.2)Hear(drawn-seen*(double)Motor.Dt-wait);
                seen=kept[end].Tick;
            }
            drawn=now;
            double behind=now-wait-(Tick*Motor.Dt+step);                 // How far the clock would lag after this frame, seconds.
            double next=Math.Abs(behind)>Lost?(now-wait)/Motor.Dt:Tick+(step+Math.Min(step,.5)*Math.Clamp(2*behind,-.2,.2))/Motor.Dt;
            Tick=Math.Min(Math.Max(Tick,next),kept[end].Tick+Ahead);     // Never back.
            while(end>1 && kept[1].Tick<=Tick){kept.RemoveAt(0);end--;}
            var a=kept[0];
            if(end==0 || Tick<=a.Tick)return (a.Value,a.Value,1);
            var b=kept[1];
            return (a.Value,b.Value,(float)((Tick-a.Tick)/(b.Tick-a.Tick)));
        }

        // now: seconds by which an update came later than the delay allows for. The delay settles where nearly all come in time.
        void Hear(double now)
        {
            // One update far off is a hiccup on the way. Two in a row mean that the host stood still and its clock lost that time,
            // or that the way got shorter. Then take over at once what Ahead can't cover.
            wait+=(now>0?Learn*(1-Early):-Learn*Early)+Math.Max(0,Math.Min(now,late)-Ahead*Motor.Dt)+Math.Min(0,Math.Max(now,late)+.1);
            late=now;
        }
    }
}
