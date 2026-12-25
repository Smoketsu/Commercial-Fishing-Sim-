using System;

namespace Minnow
{
    // Weed on the cooling intake. Three strands wrap the strainer. A hook turned to the angle where a strand gives pulls it
    // free. Turned elsewhere it only comes part way, and how far it comes tells the player how close they are.
    // One byte in the snapshot (Instruments.Clear) holds all progress: strand*Full+pull.
    public static class Weed
    {
        public const int Strands=3;  // Strands to pull before the water flows.
        public const int Full=80;    // Pull that brings one strand out.
        public const int Steps=60;   // The hook turns through a half circle in this many steps of 3 degrees.
        public const int Near=4;     // Steps either side of the right angle that still bring a strand out.
        public const int Patience=50;// Ticks the hook holds a strand that is stuck before it slips off.
        public const int Hook=16;    // Command.Panel value for the hook at step 0. Hook+Steps is the last one.
        public const int Rise=4;     // Pull gained a tick while a strand is coming.
        public const int Sag=6;      // Pull lost a tick when nobody pulls, or the hook turns away.

        // foul: which clog of the trip this is (Instruments.Blocked). strand: 0 to 2.
        // The step where that strand gives. Host and guests work out the same one, so it never has to be sent.
        public static int Give(int foul,int strand)
        {
            uint mix=(uint)foul*2654435761u^(uint)(strand+1)*2246822519u; // Scrambled, so one strand says nothing about the next.
            mix^=mix>>15;mix*=3266489917u;mix^=mix>>16;
            return 6+(int)(mix%(Steps-11));
        }
        // seed: the trip's seed, 0 in practice. foul: clogs before this one on the trip. The clog's number, 1 to 255.
        // The seed gives every trip other angles. 4 more keeps the first ones in practice away from where the hook starts.
        public static byte Number(int seed,int foul)=>(byte)(1+((seed&0x7fffffff)%255+4+foul)%255);
        public static int Strand(int clear)=>clear/Full; // Strands already out.
        public static int Pull(int clear)=>clear%Full;   // How far the current one has come.

        // off: steps between the hook and the right angle. near: steps that count as right. The furthest the strand comes.
        public static int Limit(int off,int near)=>off<=near?Full:Math.Max(8,64-2*(off-near));
    }

    // A plate over a sprung seam, held by four bolts: 0 top left, 1 top right, 2 bottom left, 3 bottom right.
    // One byte a side holds it: 0 is no plate, otherwise 1 plus each bolt's tightness (0 to 2) as a base 3 digit.
    public static class Plate
    {
        public const int Bolts=4;
        public const int Tight=2;    // A bolt is loose at 0, snug at 1 and tight at 2.
        public const int Sealed=81;  // Every bolt tight.
        public const int First=3;    // Command.Panel value for bolt 0. The other bolts follow it.
        public const int Turn=100;   // Sailor.Repair that finishes one step of a bolt.
        public const int Rate=3;     // Turn gained a tick.
        public const int Across=5;   // Turn gained a tick on the bolt opposite the last one, which seats more easily.
        public const int Beat=300;   // Ticks from one surge of the sea to the next.
        public const int Warn=60;    // Ticks of warning before a surge.
        public const int Surge=50;   // Ticks a surge lasts.
        public const int Kick=20;    // Ticks into the surge when it shoves the plate. The gap forgives a slow connection.

        static readonly int[] digit={1,3,9,27}; // What one step of each bolt adds to the byte.
        // plate: the byte above. bolt: 0 to 3.
        public static int Level(int plate,int bolt)=>plate==0?0:(plate-1)/digit[bolt]%3;
        public static int Opposite(int bolt)=>3-bolt;
        public static int Lowest(int plate)
        {
            int low=Tight;
            for(int b=0;b<Bolts;b++)low=Math.Min(low,Level(plate,b));
            return low;
        }
        // No bolt may get ahead of the loosest one, or the plate tips and weeps.
        public static bool Turns(int plate,int bolt)=>plate!=0 && Level(plate,bolt)<Tight && Level(plate,bolt)==Lowest(plate);
        // Which bolt the player means, or -1. near: the cosine of each bolt's angle off the middle of the view. current: the bolt
        // so far, or -1. held: the button is down. Then the bolt being turned stays, so it can't jump from bolt to bolt by itself.
        // Before the press, a bolt that still needs turning wins, even further from the middle.
        public static int Aim(int plate,int current,bool held,float[] near)
        {
            if(held && current>=0 && Turns(plate,current) && near[current]>.7f)return current;
            int best=-1;float most=.9f; // most: the best score so far. A bolt that is done must be within 26 degrees.
            for(int b=0;b<Bolts;b++)
            {
                float score=near[b]+(b==current?.002f:0); // The current one wins a close call.
                if(!held && Turns(plate,b) && near[b]>.7f)score+=1; // 45 degrees will do for one that needs turning.
                if(score>most){most=score;best=b;}
            }
            return best;
        }
        public static byte Tighten(int plate,int bolt)=>(byte)(plate+digit[bolt]);
        // A surge works one of the tightest bolts back a step. A plate with every bolt loose stays as it is.
        public static byte Loosen(int plate)
        {
            int worst=-1,most=0; // worst: bolt that gives. most: its tightness.
            for(int b=0;b<Bolts;b++)if(Level(plate,b)>most){most=Level(plate,b);worst=b;}
            return worst<0?(byte)plate:(byte)(plate-digit[worst]);
        }
        // until: Danger.Until, which counts down one a tick on the host and reaches every guest. Ticks left of this beat.
        public static int Phase(int until)=>(until%Beat+Beat)%Beat;
        public static bool Surging(int until)=>Phase(until)<Surge;
        public static bool Warning(int until)=>Phase(until)>=Surge && Phase(until)<Surge+Warn;
        public static bool Kicks(int until)=>Phase(until)==Surge-Kick;
    }

    public sealed partial class Watch
    {
        int fouls;                                 // Clogs so far this trip.
        int stuckTicks;                            // Ticks the hook has pulled without the strand moving.
        bool slipped;                              // The hook came off. Let go before pulling again.
        readonly int[] lastBolt={-1,-1};           // Bolt turned last on each side's plate, or -1.
        readonly byte[] helpers=new byte[2];       // Crew slots that turned a bolt on each side's plate, as bits.
        readonly int[] boltOf=new int[6];          // Bolt each crew slot is turning.
        readonly int[] atPlate=new int[6];         // Ticks each crew slot still counts as working at a plate after stopping.

        void ResetRepairs()
        {
            fouls=stuckTicks=0;slipped=false;
            lastBolt[0]=lastBolt[1]=-1;
            Array.Clear(helpers,0,2);Array.Clear(boltOf,0,6);Array.Clear(atPlate,0,6);
        }
        // slot: crew slot that empties. Its next owner did not help with these plates.
        void LeaveRepairs(int slot)
        {
            atPlate[slot]=0;
            for(int n=0;n<2;n++)helpers[n]&=(byte)~(1<<slot);
        }

        // Fouls the intake now, without the run at full throttle, for a tutorial.
        public void Foul(){heat=Readings.Heat=70;Readings.Clear=0;Readings.Blocked=Weed.Number(Fishing.TripSeed,fouls++);}
        // i: crew slot at the hatch, or -1. cmd: that player's input. True when the last strand comes out.
        bool PullWeed(int i,Command cmd)
        {
            if(Readings.Blocked==0){Readings.Clear=0;return false;}
            int strand=Weed.Strand(Readings.Clear),pull=Weed.Pull(Readings.Clear);
            bool hooked=i>=0 && cmd.Panel>=Weed.Hook;
            if(!hooked || !cmd.Has(Buttons.Work))
            {
                pull=Math.Max(0,pull-Weed.Sag);stuckTicks=0;slipped=false;
            }
            else if(!slipped)
            {
                int off=Math.Abs(cmd.Panel-Weed.Hook-Weed.Give(Readings.Blocked,strand));
                int limit=Weed.Limit(off,Weed.Near+Rank(i,Talent.ClearIntake));
                if(pull<limit){pull=Math.Min(limit,pull+Weed.Rise);stuckTicks=0;}
                else {pull=Math.Max(limit,pull-Weed.Sag);stuckTicks++;}
                if(pull>=Weed.Full){strand++;pull=0;slipped=true;}
                else if(stuckTicks>=Weed.Patience){pull=0;slipped=true;}
            }
            Readings.Clear=(byte)(strand*Weed.Full+pull);
            if(strand<Weed.Strands)return false;
            Readings.Clear=0;
            return true;
        }

        // i: crew slot. cmd: that player's input.
        void Work(int i,Command cmd)
        {
            ref var s=ref Crew[i];
            int side=Danger.Nearby(s.Pos);
            if(atPlate[i]>0)atPlate[i]--;
            if(side==0 || !Risk.Water.Open(side) || !CrewRules.Available(s,Box.Owner,Line.User) || Fishing.Busy(s.Id))
            {s.Repair=0;atPlate[i]=0;return;}
            int plate=Readings.Plate(side);
            if(!cmd.Has(Buttons.Work)){s.Repair=0;return;}
            atPlate[i]=100;
            if(plate==0)
            {
                if(s.Patch==0)return;
                s.Patch=0;lastBolt[side-1]=-1;helpers[side-1]=0;
                Readings.SetPlate(side,1);
                return;
            }
            int bolt=cmd.Panel-Plate.First;
            // Nobody can turn a wrench while they lean on the plate.
            if(bolt<0 || bolt>=Plate.Bolts || s.Braced!=0 || !Plate.Turns(plate,bolt)){s.Repair=0;return;}
            if(boltOf[i]!=bolt){boltOf[i]=bolt;s.Repair=0;}
            int last=lastBolt[side-1];
            int turned=s.Repair+(last>=0 && bolt==Plate.Opposite(last)?Plate.Across:Plate.Rate);
            if(turned<Plate.Turn){s.Repair=(byte)turned;return;}
            s.Repair=0;lastBolt[side-1]=bolt;helpers[side-1]|=(byte)(1<<i);
            plate=Plate.Tighten(plate,bolt);
            Readings.SetPlate(side,(byte)plate);
            if(plate<Plate.Sealed)return;
            for(int k=0;k<Crew.Length;k++)
                if((helpers[side-1]&1<<k)!=0)Duties[k]?.Credit(Contribution.Repair);
            Assist(side==Bilge.Port ? Signal.Port:Signal.Starboard);
            Risk.Water.Holes&=(byte)~side;
            Readings.SetPlate(side,0);
        }

        // Once a tick, after everyone has worked. A surge loosens a plate that someone works on and nobody leans on.
        void StepPlates()
        {
            for(int side=1;side<=2;side++)
            {
                int plate=Readings.Plate(side);
                if(plate==0)continue;
                if(!Risk.Water.Open(side)){Readings.SetPlate(side,0);continue;}
                if(!Plate.Kicks(Risk.Until))continue;
                bool worked=false,held=false; // worked: someone was at a bolt lately. held: someone leans on the plate.
                for(int i=0;i<Crew.Length;i++)
                {
                    var s=Crew[i];
                    if(s.Id==0 || s.Mode!=Mode.Deck || Danger.Nearby(s.Pos)!=side)continue;
                    worked|=atPlate[i]>0;held|=s.Braced!=0;
                }
                if(worked && !held)Readings.SetPlate(side,Plate.Loosen(plate));
            }
        }
    }
}
