using System;
using V=System.Numerics.Vector3;

namespace Minnow
{
    // One flock that a lookout put on the chart.
    public struct FlockMark
    {
        public short East,North; // Where the birds were diving, whole metres of the chart.
        public int Tick;         // Host tick when it was seen, 0 for an empty place.
        public byte Crew;        // Crew place of who found it, 1 to 6.
        public byte Found;       // How many flocks they have found this trip, with this one.
        public V Point=>new V(East,0,North);
        public bool Fresh(int now)=>Tick>0 && now-Tick<Lookout.Life; // now: host tick.
    }
    public struct FlockMarks
    {
        public FlockMark A,B,C; // The last three. A new one takes the oldest place.
        public FlockMark At(int i)=>i==0?A:i==1?B:C;
        public void Put(int i,FlockMark s){if(i==0)A=s;else if(i==1)B=s;else C=s;}
    }

    // The bird lookout: one or two of the crew sit on the wheelhouse roof with binoculars. Diving birds mean feeding fish, and
    // a flock they click shows on the captain's chart. While Mode is Lookout, Sailor.Progress is how far up they are, from 0 to 1,
    // and Sailor.Rescue is their seat, 0 to port and 1 to starboard. Sailor.Board clears both.
    public static class Lookout
    {
        public const int Life=4500;         // Ticks that a flock stays on the chart, 90 s. The fish have moved on by then.
        public static float Climb=>Deck.Pick(1.1f,1.1f,1.6f); // Seconds to get up. The Northbound's roof is higher and wider.
        public const float Ladder=.7f;      // Share of Climb spent on the ladder. The rest is the walk to the seat.
        public const float Upright=.85f;    // Share of the Northbound's ladder that goes straight up. The rest is the step onto her roof.
        public const int Rest=25;           // Ticks after climbing down before they can climb again, so a second press of E does nothing. Also from a trailed lure to skiing.
        public const float Aim=1.8f;        // Degrees from the middle of the binoculars that count as looking at a flock.
        public const float Slack=6;          // What the host allows on top, because their view leans and the click arrives late.
        public const string Prompt="E  Climb on the roof";

        public static float Top=>Deck.Pick(2.61f,3.63f,5.93f); // Height of the roof, metres above the deck.
        // Where the ladder stands on deck, and where whoever climbs it steps onto the roof.
        public static V Foot=>Array.Find(Deck.Stations,x=>x.Kind==Fixture.Roof).Point;
        public static V Edge=>Deck.Pick(new V(1.45f,Top,2),new V(-1.4f,Top,3.4f),new V(2.4f,Top,-15.7f)); // Tin Minnow is climbed at her starboard side.
        // n: 0 to port, 1 to starboard. The Northbound's are at the sides, because her mast and its boards stand across the middle.
        public static V Seat(int n)=>Deck.Pick(new V(n==0?-.8f:.8f,Top,1.8f),new V(n==0?-.8f:.8f,Top,4.35f),n==0?new V(-2.2f,Top,-12.8f):new V(2.6f,Top,-14.75f));
        static readonly V bend=new V(-.4f,5.93f,-14.75f); // On the way to the Northbound's port seat: between her searchlight and her funnel.

        public static void Start(ref Sailor s,int seat)
        {
            s.Board(Foot);
            s.Mode=Mode.Lookout;s.Rescue=(byte)seat;
        }
        // The host and the guest's own prediction both run this.
        public static void Step(ref Sailor s)
        {
            s.Progress=MathF.Min(1,s.Progress+Motor.Dt/Climb);
            if(s.Progress<Ladder)
            {
                float up=s.Progress/Ladder;                 // Share of the ladder, 0 to 1.
                if(Deck.Boat!=Boat.Northbound){s.Pos=V.Lerp(Foot,Edge,up);return;}
                V over=new V(Foot.X,Top,Foot.Z);            // The Northbound's roof hangs out over her deck: straight up in front of its edge, then a step forward.
                s.Pos=up<Upright?V.Lerp(Foot,over,up/Upright):V.Lerp(over,Edge,(up-Upright)/(1-Upright));
                return;
            }
            float w=(s.Progress-Ladder)/(1-Ladder);         // Share of the walk, 0 to 1.
            V from=Edge,to=Seat(s.Rescue);
            if(s.Rescue==0 && Deck.Boat==Boat.Northbound) // Two halves: to the bend, then straight to the seat.
            {
                if(w>=.5f){s.Pos=V.Lerp(bend,to,w*2-1);return;}
                to=bend;w*=2;
            }
            s.Pos=new V(from.X+(to.X-from.X)*w*w,Top,from.Z+(to.Z-from.Z)*w*(2-w)); // Forward first, then across: past the finds from the sea.
        }
        public static bool Up(Sailor s)=>s.Mode==Mode.Lookout && s.Progress>=1; // In the seat.
        // Degrees from the middle of the view that still count, at a flock some metres away. Gulls circle up to 4 m out.
        public static float Width(float metres)=>MathF.Max(Aim,MathF.Atan2(4,metres)*180/MathF.PI);
        // Degrees between where they look and point p, seen from above.
        public static float Off(Sailor s,Frame hull,V p)=>
            MathF.Abs(Danger.Delta(Soundings.Bearing(Fishery.Flat(p-hull.World(s.Pos))),hull.Heading+s.Yaw));
    }

    public sealed partial class Watch
    {
        public FlockMarks Birds;                  // What the lookouts have put on the chart.
        public int BirdChange{get;private set;}  // Goes up when Birds changes, so the host knows when to send it.
        readonly int[] flocks=new int[3];        // School under each place of Birds, so one flock never counts twice.
        readonly byte[] flocksFound=new byte[6]; // Flocks each crew place has found this trip.
        readonly int[] cameDown={-99,-99,-99,-99,-99,-99}; // Fishing.Hold.Clock when each crew place last climbed down, or left a trailed lure.

        public void ResetLookout()
        {
            Birds=default;BirdChange++;
            Array.Clear(flocks,0,3);Array.Clear(flocksFound,0,6);Array.Fill(cameDown,-99);
        }
        // A seat that nobody has, or -1.
        int FreeSeat()
        {
            for(int seat=0;seat<2;seat++)
                if(!Array.Exists(Crew,c=>c.Id!=0 && c.Mode==Mode.Lookout && c.Rescue==seat))return seat;
            return -1;
        }
        // The lookout clicked. id: who. best: the flock on their screen, a place in Fishing. now: host tick. True when they do look that way.
        public bool SpotBirds(ulong id,int best,Frame hull,int now)
        {
            int i=Find(id);
            if(id==0 || i<0 || !Lookout.Up(Crew[i]) || Fitted==RailKit.Squid || best<0 || best>=Fishing.SchoolCount || // No gulls feed by night.
                Lookout.Off(Crew[i],hull,Fishing.Centre(best))>Lookout.Width(Inlet.Range(hull.World(Crew[i].Pos),Fishing.Centre(best)))+Lookout.Slack)return false;
            int school=Grounds!=null?Grounds.Visible[best]:best+1; // Its lasting number.
            var at=Fishing.Centre(best);
            int place=0;       // Of Birds: the same flock's, or else the oldest.
            bool known=false;  // It is on the chart already.
            for(int k=0;k<3 && !known;k++)
                if(flocks[k]==school && Birds.At(k).Fresh(now)){place=k;known=true;}
                else if(Birds.At(k).Tick<Birds.At(place).Tick)place=k;
            var s=known?Birds.At(place):new FlockMark{Crew=(byte)(i+1),Found=flocksFound[i]=(byte)Math.Min(255,flocksFound[i]+1)};
            s.East=(short)MathF.Round(at.X);s.North=(short)MathF.Round(at.Z);s.Tick=now; // Seen again: only the place and time are new.
            Birds.Put(place,s);flocks[place]=school;BirdChange++;
            return true;
        }
    }
}
