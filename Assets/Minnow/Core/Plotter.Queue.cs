using System.Collections.Generic;
using V=System.Numerics.Vector3;

namespace Minnow
{
    // One change to the chart that a player asked for.
    public struct ChartOrder
    {
        public Plot Action; // What to change.
        public int Index;   // Marker or sonar slot it is about.
        public int Number;  // Fish it is about, so it can't hit another one that took the slot.
        public V Point;     // Place for a marker, world metres.
        // It is about a marker by its place in the list, so it is wrong once the list moves up. Undo means the last one.
        public bool Placed=>Action==Plot.Insert || Action==Plot.Revise || Action==Plot.Drop || Action==Plot.Remove;
    }

    // A player's changes on their way to the host. One is sent at a time, and the next waits until the host's chart has moved on.
    public sealed class PlotQueue
    {
        // Seconds to wait for an answer. Well over a slow round trip, so a late answer isn't taken for the next change's.
        public const float Patience=2;
        readonly List<ChartOrder> list=new List<ChartOrder>(); // The first may be under way. The rest wait.
        bool sent;                                             // The first is under way.
        int revision,arrived,lease,epoch;                      // The host's chart as last seen here.
        float until;                                           // Time to give up on the answer.
        public bool Waiting=>list.Count>0;                     // Some changes have no answer yet.
        public bool GaveUp {get;private set;}                  // The last call to Next dropped changes that got no answer.
        public void Clear(){list.Clear();sent=false;}
        // host: the host's latest chart, as for the calls below.
        public void Add(ChartOrder order,PlotState host)
        {
            if(host.Lease!=lease || host.Epoch!=epoch)Clear(); // Left from an earlier turn at the chart.
            if(list.Count==0){lease=host.Lease;epoch=host.Epoch;arrived=host.Route.Arrived;}
            list.Add(order);
        }
        // Looks at the host's answer. True when order should be sent now, with the host's revision. now: seconds.
        public bool Next(PlotState host,float now,out ChartOrder order)
        {
            order=default;GaveUp=false;
            if(list.Count==0)return false;
            if(host.Lease!=lease || host.Epoch!=epoch){Clear();GaveUp=true;return false;}
            // A new route also sets Arrived back to 0. That is not a marker being reached.
            bool reached=host.Route.Arrived!=arrived && host.Route.Arrived!=0;
            arrived=host.Route.Arrived;
            if(sent && host.Revision!=revision)
            {
                sent=false;
                // One step that was a marker being reached means the host turned the change down. Send it again if it still fits.
                if(!reached || host.Revision!=revision+1)list.RemoveAt(0);
            }
            else if(sent)
            {
                if(now>=until){Clear();GaveUp=true;}
                return false;
            }
            if(reached)list.RemoveAll(o=>o.Placed);
            if(list.Count==0)return false;
            order=list[0];sent=true;revision=host.Revision;until=now+Patience;
            return true;
        }
        // The chart with the player's changes already on it.
        public PlotState Show(PlotState host)
        {
            if(host.Lease!=lease || host.Epoch!=epoch)return host;
            foreach(var o in list)
                if(o.Action==Plot.Select)host.Selected=o.Index;
                else if(o.Action==Plot.Clear){host.Route=default;host.MarkNumber=0;}
                // The host works out where to meet them. Until then the one new marker shows on the fish, so that a
                // change made to it, or a clear, is about the new route and not the old one.
                else if(o.Action==Plot.Lead)host.Route=new Course{A=host.Focus.Fix,Count=1};
                else if(o.Action==Plot.Mark){host.Mark=host.Focus.Fix;host.MarkTick=host.Focus.Seen;host.MarkNumber=o.Number;}
                else host.Route.Change(o.Action,o.Index,o.Point);
            return host;
        }
    }
}
