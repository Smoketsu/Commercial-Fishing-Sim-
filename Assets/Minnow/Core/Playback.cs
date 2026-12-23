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

        public bool Empty=>kept.Count==0;
        public double Tick {get;private set;} // Host time on screen, in ticks.

        // cut: nothing before this update belongs with it, such as another trip. The picture then waits a moment at this update.
        public void Arrive(int tick,T value,double now,bool cut)
        {
            if(kept.Count>0 && !cut)
            {
                var last=kept[kept.Count-1];
                if(tick<=last.Tick)return;  // Late or doubled. The picture has already bridged it.
                // The update before had to last until the frame before this one. The delay settles where nearly all of them do.
                // While nothing was drawn for a while, as in a rescue scene, there is nothing to learn.
                if(now-drawn<.2)wait+=drawn-last.Tick*(double)Motor.Dt>wait?Learn*(1-Early):-Learn*Early;
            }
            if(cut || kept.Count==0)
            {
                kept.Clear();
                double first=now-tick*(double)Motor.Dt+.045;             // One update's time and a little more, until arrivals tell.
                if(Math.Abs(first-wait)>Lost)wait=first;                 // Another host. Otherwise keep what was learned.
                Tick=(now-wait)/Motor.Dt;drawn=now;
            }
            if(kept.Count==Kept)kept.RemoveAt(0);
            kept.Add((tick,value));
        }

        // Once a frame, after at least one Arrive. share: how far from From to To, a little over 1 when an update is late.
        public (T From,T To,float Share) Show(double now)
        {
            double step=now-drawn,behind=now-wait-(Tick*Motor.Dt+step);   // Seconds since the last frame, and how far the clock then lags.
            drawn=now;
            Tick=Math.Abs(behind)>Lost?(now-wait)/Motor.Dt:Tick+step/Motor.Dt*(1+Math.Clamp(2*behind,-.2,.2));
            int end=kept.Count-1;
            Tick=Math.Min(Tick,kept[end].Tick+Ahead);
            while(end>1 && kept[1].Tick<=Tick){kept.RemoveAt(0);end--;}
            var a=kept[0];
            if(end==0 || Tick<=a.Tick)return (a.Value,a.Value,1);
            var b=kept[1];
            return (a.Value,b.Value,(float)((Tick-a.Tick)/(b.Tick-a.Tick)));
        }
    }
}
