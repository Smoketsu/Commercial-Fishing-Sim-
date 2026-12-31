using System;
using static System.MathF;

namespace Minnow
{
    // Tuning the engine, as everybody sees it. One or two players hit the notes of EngineBeat in time. The host decides what it is worth.
    public struct Tuning
    {
        public byte Tune;           // How well she runs, 0 to Full. It is Full only while the job is done, see Hold.
        public byte First,Second;   // Crew places at the engine, 1 to 6, or 0.
        public byte Bangs;          // Backfires so far. It wraps round.

        public const byte Panel=80;         // Command.Panel while someone plays. After the last step of Weed's hook.
        public const byte Full=200;         // Tune of an engine that runs perfectly.
        public const float Good=1/32f;      // Share of a perfect tune for a note that was hit. 32 of them take a quarter of a minute.
        public const float Bad=1/50f;       // The same lost for a missed note or a wrong button.
        public const float Hold=180;        // Seconds that a perfect tune stays perfect. The game is over until then.
        public const float Rest=180;        // Seconds that a perfect tune takes to go after that, with nobody at the engine.
        public const float Gain=.12f;       // Extra push of a perfectly tuned engine, as a share of the usual.
        public const int Patience=4;        // Bad ones in a row before she backfires.
        public const float Loss=.2f;        // Share of a perfect tune that a backfire costs.
        const int GoodWrap=300,BadWrap=80;  // The two counts start over here on their way to the host.

        public float Share=>Tune/(float)Full;                       // 0 to 1.
        public float Boost=>1+Gain*Share;                           // What the engine's push is multiplied by.
        public bool Done=>Tune==Full;                               // Perfect, so there is nothing to do at the engine for now.
        public bool Has(int place)=>place>0 && (First==place || Second==place);

        // The counts travel in the two fields for a hand on the sorting table, which nobody at the engine needs. They are totals,
        // so an order that is lost loses no note.
        public static void Pack(ref Command cmd,TuneHands hands)
        {
            cmd.Panel=Panel;cmd.X=cmd.Z=0;cmd.Keys=0;
            cmd.HandYaw=hands.Good%GoodWrap;cmd.HandPitch=hands.Bad%BadWrap-cmd.Pitch; // Command.Valid keeps Pitch and HandPitch together below 90.
        }
        public static int GoodIn(Command cmd)=>(int)Round(cmd.HandYaw);
        public static int BadIn(Command cmd)=>(int)Round(cmd.Pitch+cmd.HandPitch);
        // What was added to a count since the last order. At most 9, so a strange order cannot do much.
        public static int NewGood(int now,int was)=>Math.Clamp((now-was+GoodWrap)%GoodWrap,0,9);
        public static int NewBad(int now,int was)=>Math.Clamp((now-was+BadWrap)%BadWrap,0,9);
    }

    public sealed partial class Watch
    {
        public Tuning Valves;                    // The tuning of this boat's engine.
        float tune;                              // Its Tune as a share, without the rounding.
        float holding;                           // Seconds until a perfect tune starts to wear off, or 0.
        readonly int[] goods=new int[6],bads=new int[6],rows=new int[6]; // For each crew place at the engine: the last two counts, and bad ones in a row.
        void ResetTuning(){Valves=default;tune=holding=0;}
        // Can this crew member work at the open engine now? A leak comes first, and so does the weed when the intake is fouled.
        bool AtEngine(int i,Command c)=>i>=0 && i<Crew.Length && Crew[i].Id!=0 && c.Panel==Tuning.Panel && HatchOpen && Readings.Blocked==0 && Risk.Water.Total==0 && Risk.Water.Holes==0 &&
            Danger.AtLocker(Crew[i].Pos) && EmptyHands(Crew[i]) && !Fishing.Busy(Crew[i].Id);
        void StepTuning(Command[] input)
        {
            ref var e=ref Valves;
            if(holding>0)
            {
                holding-=Motor.Dt;
                if(holding>0)return;
                tune-=Motor.Dt/Tuning.Rest;                         // Just below perfect, so that whoever starts now has to earn the next hold.
            }
            if(e.First>0 && !AtEngine(e.First-1,input[e.First-1]))e.First=0;
            if(e.Second>0 && !AtEngine(e.Second-1,input[e.Second-1]))e.Second=0;
            if(e.First==0){e.First=e.Second;e.Second=0;}
            for(int i=0;i<Crew.Length && e.Second==0;i++)
                if(!e.Has(i+1) && AtEngine(i,input[i]))
                {
                    if(e.First==0)e.First=(byte)(i+1);else e.Second=(byte)(i+1);
                    goods[i]=Tuning.GoodIn(input[i]);bads[i]=Tuning.BadIn(input[i]);rows[i]=0; // What came before is not news.
                }
            if(e.First==0)tune-=Motor.Dt/Tuning.Rest;
            for(int n=0;n<2;n++)
            {
                int i=(n==0?e.First:e.Second)-1;                    // Whose notes these are.
                if(i<0)continue;
                int good=Tuning.GoodIn(input[i]),bad=Tuning.BadIn(input[i]);
                int hit=Tuning.NewGood(good,goods[i]),miss=Tuning.NewBad(bad,bads[i]);
                goods[i]=good;bads[i]=bad;
                tune=Math.Clamp(tune+hit*Tuning.Good-miss*Tuning.Bad,0,1);
                rows[i]=(hit>0?0:rows[i])+miss;
                if(rows[i]>=Tuning.Patience){rows[i]=0;e.Bangs++;tune-=Tuning.Loss;}
            }
            tune=Math.Clamp(tune,0,1);
            e.Tune=(byte)(tune*Tuning.Full);     // Rounded down, so that only a perfect tune is Full.
            if(e.Done){holding=Tuning.Hold;e.First=e.Second=0;} // The job is done: everybody lets go.
        }
        // What the engine's push is multiplied by now: the engine the company bought, and the tuning, which a choked engine gets nothing from.
        public float Boost=>Refit.Push*(Readings.Red!=0?1:Valves.Boost);
    }
}
