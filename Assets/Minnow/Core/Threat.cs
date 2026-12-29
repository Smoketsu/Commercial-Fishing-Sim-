using System;
using V=System.Numerics.Vector3;

namespace Minnow
{
    // Quiet: it may still come today. Warning: announced, and going away is still free. Attack: it does harm. Over: done for the day.
    public enum ThreatStage : byte { Quiet, Warning, Attack, Over }

    // Warning and pacing shared by every threat. The gear a threat is drawn to calls Watch.StepThreat once a tick
    // and decides what a strike does. Host only. Guests get copies. Times are ticks, 50 a second.
    // Rules kept here: a warning always comes first, at most one attack a day, never together with a squall or a leak,
    // and 90 quiet seconds on both sides of one.
    public struct Threat
    {
        public const int Warning=1250;  // Shortest warning, 25 seconds. The same as a squall's.
        public const int Longest=3000;  // Longest attack, 60 seconds.
        public const int Calm=4500;     // Quiet time kept between two dangers, 90 seconds.
        public const int SharkBite=400; // Sharks take one fish this often, every 8 seconds.
        public const int SharkMeal=800; // One fish thrown to the sharks keeps them off the net this long, 16 seconds.
        public const int Pack=3;        // Sharks in a visit. Each one that the harpoon drives off makes the bites rarer.

        public ThreatKind Kind;
        public ThreatStage Stage;
        public bool Bait;               // There was something to attack at the last tick.
        public byte Losses;             // Strikes that cost the crew something.
        public int Left;                // Time left in this stage. A warning can stay at 0 while there is nothing to attack.
        public int Next;                // Time until the next strike.
        public int Interest;            // How much more lure it takes before this threat notices the boat.
        public byte Harpooner;          // Crew slot with the harpoon in hand, counted from 1. 0 while it hangs on its rack.
        public short Flight;            // Ticks until a thrown harpoon is back in hand.
        public byte Throws;             // Throws so far. Only goes up, so every screen sees each one.
        public byte Struck;             // Shark that the last throw hit, counted from 1. 0 for a miss, SharkHarpoon.OnBoat for a throw into the boat.
        public byte Gone;               // One bit for each shark that was driven off.
        int rest;                       // Quiet time still owed after another danger.
        // They are here, trailing or biting.
        public bool About=>Stage==ThreatStage.Warning || Stage==ThreatStage.Attack;
        // i: shark 0 to Pack-1. True once a harpoon has driven it off.
        public bool Driven(int i)=>(Gone>>i&1)!=0;
        // Shark that the last throw hit, from 0, or -1.
        public int Hit=>Struck<=Pack?Struck-1:-1;
        // Sharks that are still in the visit.
        public int Sharks{get{int n=0;for(int i=0;i<Pack;i++)if(!Driven(i))n++;return n;}}
        // Sharks want a fish now: they are at a net that still holds some, are not busy with the last one
        // thrown, and will bite again before they leave.
        public bool Hungry=>Stage==ThreatStage.Attack && Bait && Next<=SharkBite && Next<Left;

        // seed: the day's trip seed. The threat needs 90 to 149 seconds of plain lure first.
        public static Threat Start(ThreatKind kind,int seed)=>new Threat{Kind=kind,Interest=50*(90+(int)((uint)seed%60))};

        // One tick. Returns true when a strike lands.
        // busy: another danger is here now, so this one stays away or breaks off.
        // clear: nothing else is due soon and nobody is swimming, so a warning or an attack may begin.
        // lure: 0 when there is nothing to come for, otherwise how strongly it draws. bait: there is something to attack.
        // every: time between strikes.
        public bool Step(bool busy,bool clear,int lure,bool bait,int every)
        {
            if(Kind==ThreatKind.None || Stage==ThreatStage.Over)return false;
            Bait=bait;
            if(Stage==ThreatStage.Quiet)
            {
                rest=busy?Calm:Math.Max(0,rest-1);
                Interest=Math.Max(0,Interest-lure);
                if(lure==0 || Interest>0 || rest>0 || !clear)return false;
                Stage=ThreatStage.Warning;Left=Warning;
                return false;
            }
            if(busy || lure==0){Stage=ThreatStage.Over;Left=0;return false;}
            if(Stage==ThreatStage.Warning)
            {
                if(Left>0)Left--;
                else if(bait && clear){Stage=ThreatStage.Attack;Left=Longest;Next=every;}
                return false;
            }
            if(--Left<=0){Stage=ThreatStage.Over;return false;}
            if(--Next>0)return false;
            Next=every;return true;
        }
        // Something else keeps it busy for this long.
        public void Distract(int ticks)=>Next=Math.Max(Next,ticks);
    }

    public sealed partial class Watch
    {
        // Today's threat. The host sets it with Threat.Start after StartTrip. Reset clears it.
        public Threat Threat;
        int biteEvery;                  // Time between bites of a whole pack at the gear in use, ticks. For StretchBite.
        // Time between bites now, ticks. Fewer sharks bite less often.
        int BiteEvery=>biteEvery*Threat.Pack/Math.Max(1,Threat.Sharks);
        // A shark has just gone, so the bite already due comes later too. before: how many there were. The wait still to go grows as the time
        // between bites does, up to one whole wait of the smaller pack. A longer wait, after a thrown fish, stays as it is.
        void StretchBite(int before)=>Threat.Distract(Math.Min(Threat.Next*before/Math.Max(1,Threat.Sharks),BiteEvery));
        // Whether a squall would arrive in this many ticks. hull: the boat now.
        bool SquallDue(Frame hull,int span)
        {
            // As if the boat lay still, because its course swings right round while it sets a net.
            var still=new Frame(hull.Origin,hull.Rotation,V.Zero,V.Zero,hull.Centre);
            return Risk.Enabled!=0 && (Risk.Spatial ? !Risk.Spent && Risk.Plan(Fishing.TripSeed).Eta(still)<span*Motor.Dt :
                Risk.Until>0 && Risk.Until<span);
        }
        // hull: the boat now. The other values are explained at Threat.Step.
        public bool StepThreat(Frame hull,int lure,bool bait,int every)
        {
            biteEvery=every;
            bool swimmer=false; // Someone is in the water. That is enough trouble to start with.
            foreach(var s in Crew)swimmer|=s.Id!=0 && Danger.Wet(s.Mode);
            bool busy=Kraken.Busy || Risk.Alert || Risk.Storm || Risk.Easing || Risk.Water.Holes!=0 || Risk.Water.Alarm;
            // What is left of the visit, and the calm after it. A long wait for bait uses up the time before a squall.
            int span=(Threat.Stage==ThreatStage.Warning?Threat.Left:Threat.Warning)+Threat.Longest+Threat.Calm;
            bool strike=Threat.Step(busy,!SquallDue(hull,span) && !swimmer,lure,bait,BiteEvery);
            StepHarpoon();
            return strike;
        }
    }
}
