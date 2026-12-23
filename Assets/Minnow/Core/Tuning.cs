using System;
using static System.MathF;
using V=System.Numerics.Vector3;

namespace Minnow
{
    // Tuning the engine, as everybody sees it. The host decides it.
    public struct Tuning
    {
        public byte Tune;           // How well she runs, 0 to Full.
        public byte First,Second;   // Crew places at the engine, 1 to 6, or 0. Alone, the first has both valves. Two have one each.
        public sbyte Left,Right;    // How far each valve is turned, -Open to Open.
        public byte Bangs;          // Backfires so far. It wraps round.

        public const byte Panel=80;         // Command.Panel while someone turns the valves. After the last step of Weed's hook.
        public const byte Full=200;         // Tune of an engine that runs perfectly.
        public const int Open=100;          // Tune and valves are sent as whole numbers. A valve goes this far either way.
        public const float Green=.24f;      // A needle this near the middle is in the green. The dial's ends are at -1 and 1.
        public const float Red=.85f;        // From here to the end it is in the red.
        public const float Rise=18;         // Seconds in the green from nothing to a perfect tune.
        public const float Slip=40;         // Seconds that a perfect tune takes to go while someone has a needle out of the green.
        public const float Rest=180;        // The same with nobody at the engine.
        public const float Gain=.12f;       // Extra push of a perfectly tuned engine, as a share of the usual.
        public const int Patience=30;       // Ticks in the red before she backfires.
        public const int Calm=100;          // Ticks after a backfire before the next one can come.
        public const float Loss=.25f;       // Share of a perfect tune that a backfire costs.

        public float Share=>Tune/(float)Full;                       // 0 to 1.
        public float Boost=>1+Gain*Share;                           // What the engine's push is multiplied by.
        public bool Has(int place)=>place>0 && (First==place || Second==place);
        // Does this crew place turn valve n, 0 left and 1 right?
        public bool Turns(int place,int n)=>Has(place) && (Second==0 || (n==0?First:Second)==place);
        public float Valve(int n)=>(n==0?Left:Right)/(float)Open;   // -1 to 1.

        // How far the engine itself pushes needle n. Everybody works it out from the same clock, so a needle follows the mouse
        // without waiting for the host. ticks: Fishing.Hold.Clock, with a fraction between two ticks.
        // It jumps every few seconds, at a different beat for each needle, and wanders in between.
        public static float Push(int n,float ticks)
        {
            int beat=n==0?170:210;                                  // Ticks between two jumps.
            float u=ticks/beat;int k=(int)Floor(u);                 // Which jump, and how long since it as a share of the beat.
            float step=Math.Clamp((u-k)*beat/15,0,1);step=step*step*(3-2*step); // The jump itself takes 0.3 seconds.
            float from=Spot(n,k-1);
            return from+(Spot(n,k)-from)*step+.13f*Sin(ticks*(n==0?.045f:.037f)+n*2);
        }
        // Where jump k takes needle n. Always to the other side, so that nobody can leave a valve alone.
        static float Spot(int n,int k)
        {
            uint h=unchecked((uint)(k*7919+n*104729+17)*2654435761u);h^=h>>15; // A number that looks random.
            return ((k+n&1)==0?1:-1)*(.3f+.45f*((h&255)/255f));
        }
        // Where needle n stands, -1 to 1. valve: how far its valve is turned.
        public static float Needle(int n,float valve,float ticks)=>Math.Clamp(valve+Push(n,ticks),-1,1);

        // The valves travel in the two fields for a hand on the sorting table, which nobody at the engine needs.
        public static void Pack(ref Command cmd,float left,float right)
        {
            cmd.Panel=Panel;cmd.X=cmd.Z=0;cmd.Keys=0;
            cmd.HandYaw=left*100;cmd.HandPitch=right*80-cmd.Pitch;  // Command.Valid keeps Pitch and HandPitch together below 90.
        }
        public static float Unpack(Command cmd,int n)=>Math.Clamp(n==0?cmd.HandYaw/100:(cmd.Pitch+cmd.HandPitch)/80,-1,1);
    }

    public sealed partial class Watch
    {
        public Tuning Valves;                   // The tuning of this boat's engine.
        float tune;                              // Its Tune as a share, without the rounding.
        int hot,calm;                            // Ticks a needle has been in the red, and ticks until she can backfire again.
        void ResetTuning(){Valves=default;tune=0;hot=calm=0;}
        // Can this crew member work at the open engine now? A leak comes first, and so does the weed when the intake is fouled.
        bool AtEngine(int i,Command c)=>i>=0 && i<Crew.Length && Crew[i].Id!=0 && c.Panel==Tuning.Panel && HatchOpen && Readings.Blocked==0 && Risk.Water.Total==0 && Risk.Water.Holes==0 &&
            Danger.AtLocker(Crew[i].Pos) && CrewRules.Available(Crew[i],Box.Owner,Line.User) && !Fishing.Busy(Crew[i].Id);
        void StepTuning(Command[] input)
        {
            ref var e=ref Valves;
            if(e.First>0 && !AtEngine(e.First-1,input[e.First-1]))e.First=0;
            if(e.Second>0 && !AtEngine(e.Second-1,input[e.Second-1]))e.Second=0;
            if(e.First==0){e.First=e.Second;e.Second=0;}
            for(int i=0;i<Crew.Length && e.Second==0;i++)
                if(!e.Has(i+1) && AtEngine(i,input[i])){if(e.First==0)e.First=(byte)(i+1);else e.Second=(byte)(i+1);}
            if(calm>0)calm--;
            if(e.First==0){hot=0;tune-=Motor.Dt/Tuning.Rest;}
            else
            {
                float worst=0;                   // The needle farthest from the middle.
                for(int n=0;n<2;n++)
                {
                    int who=n==0 || e.Second==0?e.First:e.Second; // Crew place at this valve.
                    float valve=Tuning.Unpack(input[who-1],n);
                    if(n==0)e.Left=(sbyte)Round(valve*Tuning.Open);else e.Right=(sbyte)Round(valve*Tuning.Open);
                    worst=Max(worst,Abs(Tuning.Needle(n,valve,Fishing.Hold.Clock)));
                }
                tune+=worst<=Tuning.Green?Motor.Dt/Tuning.Rise:-Motor.Dt/Tuning.Slip;
                hot=worst>=Tuning.Red && calm==0?hot+1:0;
                if(hot>=Tuning.Patience){hot=0;calm=Tuning.Calm;e.Bangs++;tune-=Tuning.Loss;}
            }
            tune=Math.Clamp(tune,0,1);
            e.Tune=(byte)Round(tune*Tuning.Full);
        }
        // What tuning does for the engine now. A choked engine gets nothing from it.
        public float Boost=>Readings.Red!=0?1:Valves.Boost;
    }
}
