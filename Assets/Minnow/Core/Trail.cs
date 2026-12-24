using System;
using static System.MathF;
using V=System.Numerics.Vector3;

namespace Minnow
{
    public enum Haul : byte { Fish, Bait, Boot, Pants, Shark } // What comes in on the line.

    // Trailing a lure behind the boat. The lure swims where the player looks, a fish weaves behind it, and it closes in only
    // while the lure is in front of its nose. When it takes the lure the line dips, and a flick of the mouse yanks it aboard.
    // Step uses nothing but the player, their input and the hull, so a guest works out their own fishing at once and the host
    // agrees. That is also why it needs no messages of its own: it borrows fields of Sailor that only other modes use:
    //   Rescue       bit 0: their lane, 0 to port and 1 to starboard. bit 1: the plastic flamingo is on the line.
    //   MissingGrip  the stage: Ready, Out, Dip or Home below.
    //   SignalTicks  ticks in this stage, or since another fish took over.
    //   Recovery     number of the fish that follows now. It also decides how that one weaves and what the hook holds.
    //   Progress     metres of line out.
    //   Lift         fish caught since they sat down to it.
    //   Velocity     X: how far the lure is to starboard of the middle of its lane, metres. Y: degrees the view has just gone up.
    //                Z: metres from the lure back to the fish.
    public static class Trail
    {
        public const byte Ready=0,Out=1,Dip=2,Home=3; // Lure in hand, behind the boat, taken by a fish, and on its way in.
        public const float Far=15;          // Metres of line.
        const float Pay=14;                 // Metres of line that run out in a second.
        const float Lane=2.6f,Wide=3;       // From the middle of the boat to the middle of a lane, and the lure's reach to either side of that, metres.
        const float Follow=4;               // How fast the lure swims to where they look, 1/s.
        public const float Near=.95f;       // The fish follows a lure within this many metres to either side of it.
        public const float Start=9,Lost=11; // Metres behind the lure where a fish turns up, and where it gives up.
        const float Close=1.8f,Fall=1;      // How fast it comes nearer and drops back, m/s.
        const float Shy=4;                  // A yank frightens a fish that is nearer than this, and it drops back as far, metres.
        public const int Window=35;         // Ticks to yank once the line dips.
        const float Flick=6;                // Degrees up, nearly at once, that count as a yank.
        const int Settle=15;                // Ticks before the next flick counts, so one long one is not two.
        const int Turn=30;                  // Ticks with the lure in hand before a cast counts, because the view first swings to the stern.
        public const int Fly=45,Show=75;    // Ticks that the catch flies, and that they hold it up.
        const float Least=2;                // Boat speed below which nothing follows, m/s. About 4 knots.

        public static int LaneOf(Sailor s)=>s.Rescue&1;
        // The plastic flamingo from the sea junk is their lure. Sharks love it.
        public static bool Pink(Sailor s)=>s.Mode==Mode.Trail && (s.Rescue&2)!=0;
        public static bool Moving(Frame f)=>V.Dot(f.Velocity,f.Direction(V.UnitZ))>=Least;
        // Lure and fish, in deck metres. Y is 0: whoever draws them puts them on the water.
        public static V Lure(Sailor s)=>new V(Middle(s)+s.Velocity.X,0,Deck.Ladder.Z-s.Progress);
        public static V Fish(Sailor s)=>new V(Middle(s)+(s.MissingGrip==Dip?s.Velocity.X:Weave(s)),0,Deck.Ladder.Z-s.Progress-s.Velocity.Z);
        static float Middle(Sailor s)=>Deck.Ladder.X+(LaneOf(s)==0?-Lane:Lane);
        static uint Roll(Sailor s)
        {
            uint r=unchecked((s.Recovery+1u)*2654435761u^(uint)s.Id*1597334677u);
            return r^r>>15;
        }
        // Metres that the fish is to starboard of the middle of its lane now.
        public static float Weave(Sailor s)
        {
            uint r=Roll(s);float t=s.SignalTicks*Motor.Dt; // Seconds that this fish has followed.
            return 1.8f*Sin(.8f*t+(r&255)*.0246f)+.7f*Sin(1.5f*t+(r>>8&255)*.0246f);
        }
        public static Haul Prize(Sailor s)=>(Roll(s)>>16)%100 is var n && Pink(s)?n<75?Haul.Shark:n<88?Haul.Boot:Haul.Pants:n<45?Haul.Fish:n<62?Haul.Bait:n<88?Haul.Boot:Haul.Pants;
        public static bool Holding(Sailor s)=>s.Mode==Mode.Trail && s.MissingGrip==Home && s.SignalTicks>=Fly; // The catch is in their hand.
        public static string Name(Haul h)=>h switch{Haul.Fish=>"Supper!",Haul.Bait=>"That's bait",Haul.Boot=>"A boot",Haul.Shark=>"A SHARK!",_=>"Somebody's underpants!"};

        public static string Prompt(Sailor s,Frame f)=>s.MissingGrip switch
        {
            Ready=>Moving(f)?"Flick the mouse up to cast     E  Leave":"The boat is too slow     E  Leave",
            Out=>Moving(f)?(Pink(s)?"Lead the shark with the flamingo     E  Leave":"Lead the fish with the lure     E  Leave"):"The boat is too slow     E  Leave",
            Dip=>Pink(s)?"YANK! Flick the mouse up":"Yank! Flick the mouse up",
            _=>""
        };

        public static void Begin(ref Sailor s,int lane,Frame f)
        {
            V feet=s.Pos;s.Board(feet);
            s.Mode=Mode.Trail;s.Rescue=(byte)lane;s.MissingGrip=Ready;s.Lift=0;s.SignalTicks=0;
            s.Recovery=(ushort)((int)Abs(f.Origin.X*97+f.Origin.Z*31)&0x3fff); // Another spot, another run of luck.
        }
        // Gives the borrowed fields back.
        public static void Off(ref Sailor s)
        {
            s.Progress=0;s.Velocity=V.Zero;s.Recovery=s.SignalTicks=0;s.Rescue=s.Lift=s.MissingGrip=0;
        }
        static void Stage(ref Sailor s,byte stage){s.MissingGrip=stage;s.SignalTicks=0;s.Velocity.Y=0;}

        // One tick. up: degrees the view went up in it. Their Yaw is already this tick's.
        public static void Step(ref Sailor s,float up,Frame f)
        {
            if(s.SignalTicks<ushort.MaxValue)s.SignalTicks++;
            s.Velocity.Y=s.Velocity.Y*.8f+up;
            if(s.MissingGrip==Ready && s.SignalTicks<Turn)s.Velocity.Y=0;
            bool flick=s.Velocity.Y>Flick && (s.MissingGrip==Dip || s.SignalTicks>=Settle); // The dip asks for a yank at once.
            if(flick)s.Velocity.Y=0;
            if(s.MissingGrip!=Home)                          // The lure goes to the point astern that they look at.
            {
                float a=s.Yaw*PI/180,aft=Max(.3f,-Cos(a));
                float want=Math.Clamp(s.Pos.X+(s.Pos.Z-Deck.Ladder.Z+Far)*Sin(a)/aft-Middle(s),-Wide,Wide);
                s.Velocity.X+=(want-s.Velocity.X)*(1-Exp(-Follow*Motor.Dt));
            }
            switch(s.MissingGrip)
            {
                case Ready:
                    if(flick && Moving(f)){Stage(ref s,Out);s.Velocity.Z=Start;}
                    break;
                case Out:
                    if(s.Progress<Far){s.Progress=Min(Far,s.Progress+Pay*Motor.Dt);break;}
                    if(flick && s.Velocity.Z<Shy)s.Velocity.Z+=Shy;
                    s.Velocity.Z+=(Moving(f) && Abs(Weave(s)-s.Velocity.X)<Near?-Close:Fall)*Motor.Dt;
                    if(s.Velocity.Z>Lost)Next(ref s);
                    else if(s.Velocity.Z<=.3f){s.Velocity.Z=.3f;Stage(ref s,Dip);}
                    break;
                case Dip:
                    if(flick){if(Prize(s) is Haul.Fish or Haul.Shark && s.Lift<byte.MaxValue)s.Lift++;Stage(ref s,Home);}
                    else if(s.SignalTicks>=Window && Prize(s)==Haul.Shark)PullIn(ref s,f);
                    else if(s.SignalTicks>=Window){Stage(ref s,Out);Next(ref s);} // It spat the lure out.
                    break;
                default:
                    s.Progress=Max(0,Far*(1-s.SignalTicks/(float)Fly));
                    if(s.SignalTicks>=Fly+Show){Stage(ref s,Ready);Next(ref s);}
                    break;
            }
        }
        // The shark wins. They fly over the stern after it, and swim.
        static void PullIn(ref Sailor s,Frame f)
        {
            V from=f.World(new V(Middle(s)*.5f,s.Pos.Y+1,Deck.Ladder.Z-1.5f)); // Just clear of the stern.
            Off(ref s);
            s.Revision++;s.Mode=Mode.Air;s.Thrown=1;s.Pos=from;s.Velocity=f.At(from)+f.Direction(new V(0,3.5f,-6));
        }
        static void Next(ref Sailor s){s.Recovery++;s.SignalTicks=0;s.Velocity.Z=Start;}
    }

    public sealed partial class Watch
    {
        // A lane that nobody has, or -1.
        int FreeLane()
        {
            for(int lane=0;lane<2;lane++)
                if(!Array.Exists(Crew,c=>c.Id!=0 && c.Mode==Mode.Trail && Trail.LaneOf(c)==lane))return lane;
            return -1;
        }
        bool FlamingoFree=>Pranks && (Junk.Kept>>(int)JunkPrize.Flamingo&1)!=0 && !Array.Exists(Crew,Trail.Pink); // It stands on the roof. It can pull somebody in, so it stays there while pranks are off.
    }
}
