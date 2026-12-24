#if DEVELOPMENT_BUILD || CREW_TEST
using System;
using System.Collections.Generic;
using V=System.Numerics.Vector3;

namespace Minnow
{
    // Finds the scripted captain's way between the pier and a ground, round the land and the shallows, as a player would draw it on the chart.
    // SeaTrial.TestCampaign.cs sails it in the game. Tools/CampaignTrial sails it without Unity. Never used in normal play.
    internal static class CampaignCourse
    {
        const float Cell=12;      // Spacing of the search grid, metres.
        const int Most=60000;     // Grid places looked at before giving up.
        // Clear water beside a leg, metres, and how many times its own length it then counts for. The boat swings wide in a turn,
        // so she only goes close to land when there is no other way, for example after a stop just off the rocks.
        static readonly (float pad,float worth)[] room={(25,1),(14,2),(6.3f,5),(2,12)};

        // Points to sail through after from, ending at to. Empty when there is no way. from, to: world metres. deep: depth of the water at a point, metres.
        internal static List<V> Find(V from,V to,Func<V,float> deep)
        {
            from=Fishery.Flat(from);to=Fishery.Flat(to);
            if(Autopilot.Clear(from,to,deep,room[0].pad))return new List<V>{to};
            V Point((int x,int z) c)=>from+new V(c.x*Cell,0,c.z*Cell);
            var came=new Dictionary<(int x,int z),(int x,int z)>();              // The place before each place found.
            var cost=new Dictionary<(int x,int z),float>{[(0,0)]=0};              // Metres sailed to each place, more for tight water.
            var open=new SortedSet<(float guess,int x,int z)>{(V.Distance(from,to),0,0)}; // Places still to look at, by the whole way through them.
            var done=new HashSet<(int x,int z)>();
            while(open.Count>0 && done.Count<Most)
            {
                var first=open.Min;open.Remove(first);
                var c=(first.x,first.z);
                if(!done.Add(c))continue;
                if(V.Distance(Point(c),to)<2*Cell && Autopilot.Clear(Point(c),to,deep,2))
                {
                    var way=new List<V>{to};
                    for(var p=c;p!=(0,0);p=came[p])way.Add(Point(p));
                    way.Reverse();
                    return Straight(from,way,deep);
                }
                for(int dx=-1;dx<=1;dx++)for(int dz=-1;dz<=1;dz++)
                {
                    var next=(c.x+dx,c.z+dz);
                    if(done.Contains(next))continue;
                    int tight=Array.FindIndex(room,r=>Autopilot.Clear(Point(c),Point(next),deep,r.pad)); // Row of room, or -1 for land.
                    if(tight<0)continue;
                    float far=cost[c]+V.Distance(Point(c),Point(next))*room[tight].worth; // The way to there through c.
                    if(cost.TryGetValue(next,out float was) && was<=far)continue;
                    cost[next]=far;came[next]=c;open.Add((far+V.Distance(Point(next),to),next.Item1,next.Item2));
                }
            }
            return new List<V>();
        }
        // Leaves out the points that can be sailed past in a straight line, with room to spare for the boat's own way of turning.
        static List<V> Straight(V from,List<V> way,Func<V,float> deep)
        {
            var kept=new List<V>();
            for(int i=0;i<way.Count;)
            {
                int far=i;                                                        // The furthest point she can go straight to.
                for(int k=i+1;k<way.Count;k++)if(Autopilot.Clear(from,way[k],deep,room[0].pad))far=k;
                from=way[far];kept.Add(from);i=far+1;
            }
            return kept;
        }
    }

    // The scripted captain at the wheel. Sails to one place with the game's own autopilot, but hands on the lever and wheel like a person's,
    // because the game refuses to steer itself with two aboard. After a stop for land ahead she backs off and finds a new way.
    internal sealed class CampaignHelm
    {
        const int Astern=600;     // Ticks she backs off after the first stop, twelve seconds. Longer after each more.
        readonly V to;            // Where she goes, world metres.
        Autopilot pilot;          // Follows the way found last. Null when a new one is due.
        int back;                 // Ticks still to back off.
        float swing;              // Which way she was turning when she stopped, -1 port to 1 starboard.
        internal int Stops {get;private set;}      // Times land ahead stopped her.
        internal bool Lost {get;private set;}      // There is no way, or she was stopped too often.
        internal bool Arrived {get;private set;}
        internal CampaignHelm(V to){this.to=Fishery.Flat(to);}

        // One tick. f: the hull. deep: depth of the water at a point, metres. throttle, rudder: the boat's own lever and wheel.
        internal void Step(Frame f,Func<V,float> deep,ref float throttle,ref float rudder)
        {
            float speed=V.Dot(f.Velocity,f.Direction(V.UnitZ)); // Speed ahead, metres per second.
            bool pier=to==Harbor.Berth && Harbor.Inside(f);      // In the berth, wherever in it.
            if(pier || Arrived || Lost)
            {
                Arrived|=pier && Harbor.Safe(f);
                throttle=Math.Clamp(-speed,-.6f,.6f);rudder=0;return;
            }
            if(back>0)
            {
                V aft=Fishery.Flat(f.Origin);                     // She stops short of land behind her too.
                if(speed<-.1f && !Autopilot.Clear(aft,aft-V.Normalize(Fishery.Flat(f.Direction(V.UnitZ)))*(12-6*speed),deep,2))back=1;
                back--;throttle=speed>.2f?-1:speed<-1.5f || back<100?0:-.6f;
                rudder=speed<-.1f?-swing:0;                       // Astern the wheel works the other way, so the bow keeps swinging.
                return;
            }
            if(pilot==null)
            {
                var way=CampaignCourse.Find(f.Origin,to,deep);
                if(way.Count==0){Stop();return;}
                pilot=new Autopilot(f.Origin,way){Fast=true};
            }
            swing=rudder;                                         // The pilot sets it to 0 as it stops.
            var end=pilot.Step(f,null,deep,ref throttle,ref rudder);
            if(end==PathEnd.None)return;
            pilot=null;
            if(to!=Harbor.Berth && Inlet.Range(f.Origin,to)<12){Arrived=true;return;}
            Stop();
        }
        void Stop(){Lost=++Stops>8;back=Astern+Astern/2*(Stops-1);swing=Math.Sign(swing);}
    }
}
#endif
