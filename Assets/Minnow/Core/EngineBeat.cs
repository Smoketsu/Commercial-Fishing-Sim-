using System;
using static System.MathF;

namespace Minnow
{
    // The notes that a player hits to tune the engine. They keep a steady beat, and counts are in steps, eight to a bar, from the
    // start of the host's clock.
    public static class EngineBeat
    {
        public const int Step=7;            // Ticks of 1/50 second for one step.
        public const int Beat=4;            // Steps from one beat to the next.
        public const int Lanes=4;           // Buttons, from left to right.
        // One character for each step: the lane of the note there, or a dot for none. The first half is easier than the second.
        const string Notes=
            "2...2...2...1...2...2...2...1...2...2...2...3...3...2...0...0..."+
            "2...2...2.0.1.2.2...2...2.0.1.2.2...2...2.3.3.3.3.2.2.1.0...0...";
        public static int Length=>Notes.Length; // Steps until it starts over.
        // step: any step since the start. The lane of the note there, or -1.
        public static int Lane(int step){char c=Notes[(step%Length+Length)%Length];return c=='.'?-1:c-'0';}
        public static bool Hit(int step)=>Lane(step)>=0; // There is a note.
    }

    // One player's turn at the engine, judged on their own screen so that a slow connection never spoils it.
    public struct TuneHands
    {
        public const float Slack=6.5f;      // Ticks too early or too late that still count. Less than a step, so two notes never overlap.
        public int Good,Bad;                // Notes hit, and notes missed or wrong buttons, ever. The host counts what is new.
        public int Row;                     // Bad ones since the last good one.
        public int Next;                    // First step that has not been judged.
        // Starts at the clock, in ticks, with a second to look at it first.
        public void Begin(float clock){Next=(int)Floor(clock/EngineBeat.Step)+8;Row=0;}
        // To be called every frame before Press. Returns how many notes went by.
        public int Pass(float clock)
        {
            int late=0;
            while(Next*EngineBeat.Step<clock-Slack){if(EngineBeat.Hit(Next))late++;Next++;}
            Bad+=late;Row+=late;return late;
        }
        // A button. The step that it hit, or -1. A wrong one uses up the note, so that one slip counts once.
        public int Press(int lane,float clock)
        {
            for(int s=Next;s*EngineBeat.Step<=clock+Slack;s++)
                if(EngineBeat.Hit(s))
                {
                    Next=s+1;
                    if(EngineBeat.Lane(s)!=lane)break;
                    Good++;Row=0;return s;
                }
            Bad++;Row++;return -1;
        }
    }
}
