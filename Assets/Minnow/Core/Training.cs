using System;

namespace Minnow
{
    // The jobs a sailor can train. Saves and receipts keep these numbers. 1 was the First mate, whose sonar
    // skills are now the captain's, so nothing may use 1 for another job.
    public enum Job : byte { Captain=0, Engineer=2, Deckhand=3 }
    public enum Talent : byte
    {
        SoftDock, SteadyTurn, FineThrottle, FishSign, WideSweep, DeepScan,
        ColdStart, ClearIntake, EarlyWarning, LightTouch, QuickStrike, BuoyHook
    }
    // What a player buys for themselves. Saved as bits, so new ones go at the end.
    [Flags] public enum Gear : byte { Boots=1, Coat=2, DeckBoots=4, Suit=8, SteelReel=16, BigReel=32 }
    /// <summary>One thing the outfitter sells to a player, paid from their own wallet.</summary>
    public sealed class CrewGear
    {
        public readonly Gear Item;          // Its bit in Training.Kit.
        public readonly Gear After;         // What the player must own first, or 0. The better one then works in its place.
        public readonly int Price;          // Dollars.
        public readonly string Name,Effect; // What the outfitter calls it, and what it does.
        CrewGear(Gear item,Gear after,int price,string name,string effect){Item=item;After=after;Price=price;Name=name;Effect=effect;}
        public static readonly CrewGear[] All={ // The numbers in Effect are worked out in Training. Change both together.
            new CrewGear(Gear.Boots,0,50,"Grip boots","20% less shove in a severe squall"),
            new CrewGear(Gear.DeckBoots,Gear.Boots,250,"Deck boots","40% less shove in a severe squall"),
            new CrewGear(Gear.Coat,0,75,"Insulated coat","Back on deck 5 seconds sooner"),
            new CrewGear(Gear.Suit,Gear.Coat,350,"Survival suit","Back on deck 10 seconds sooner"),
            new CrewGear(Gear.SteelReel,0,100,"Steel reel","Rod winds 10% faster, line 10% stronger"),
            new CrewGear(Gear.BigReel,Gear.SteelReel,500,"Big-game reel","Rod winds 20% faster, line 20% stronger"),
        };
        /// <summary>The gear with this bit, or null.</summary>
        public static CrewGear Of(int item)=>Array.Find(All,o=>(int)o.Item==item);
    }
    [Flags] public enum Contribution : byte { Fish=1, Mark=2, Repair=4, Signal=8, Intake=16, Box=32, Release=64 } // Release: let a protected fish go alive.

    public sealed class Training
    {
        public const int Sonar=1; // The row of sonar skills. The captain trains it with the steering row, row 0.
        public static readonly Job[] Jobs={Job.Captain,Job.Engineer,Job.Deckhand}; // Every job, in the order of Names.
        public static readonly string[] Names={"Captain","Chief engineer","Deckhand"};
        public static string Name(int job)=>Names[Array.IndexOf(Jobs,(Job)job)];
        public static readonly string[] Skills={"Soft Dock","Steady Turn","Fine Throttle","Fish Sign","Wide Sweep","Deep Scan",
            "Cold Start","Clear Intake","Early Warning","Light Touch","Quick Strike","Buoy Hook"};
        static readonly int[] Thresholds={0,60,130,210,300,400,505,615,730,850,975,1105,1240,1380,1525,1675,1835,2005,2190,2400};
        // XP: experience of each job in this run. Best: highest level each job ever had. Both by Job number; place 1 stays 0 and 1.
        public readonly int[] XP=new int[4];
        public readonly byte[] Best=new byte[]{1,1,1,1};
        // One selection per row: 0 steering, 1 sonar, 2 engine, 3 deck. Pick: the skill's column. Rank zero refunds the whole selection.
        public readonly byte[] Pick=new byte[4],Rank=new byte[4];
        public Job Focus;
        public Gear Kit;
        public static int Cost(int rank)=>rank switch {0=>0,1=>1,2=>2,3=>4,4=>6,_=>int.MaxValue};
        public int Level(int j)
        {
            int n=1;
            while(n<20 && XP[j]>=Thresholds[n]) n++;
            return n;
        }
        public int Points(int j)=>Math.Min(18,Level(j)-1);
        // The job that trains a row, and the points of job j that are not spent yet.
        public static int JobOf(int row)=>row==Sonar ? (int)Job.Captain:row;
        public int Free(int j)=>Points(j)-Cost(Rank[j])-(j==(int)Job.Captain ? Cost(Rank[Sonar]):0);
        // Can this row change to that skill and rank? The points of the row's present rank come back first.
        public bool CanSet(int row,int column,int rank)=>row>=0 && row<4 && column>=0 && column<3 &&
            Cost(rank)<=Free(JobOf(row))+Cost(Rank[row]);
        public int Bonus(Talent t)
        {
            int j=(int)t/3;
            return Pick[j]==(int)t%3 ? Rank[j]:0;
        }
        public bool Has(Gear g)=>(Kit&g)!=0;
        int Better(Gear first,Gear second)=>Has(second)?2:Has(first)?1:0; // 0 without either, 2 with the better one.
        public int ReelStep=>Better(Gear.SteelReel,Gear.BigReel);
        public int LineRank=>Bonus(Talent.LightTouch)+2*ReelStep;         // Each rank lets the rod line take 5% more.
        public float Crank=>1+.1f*ReelStep;                               // What the winding speed of the rod is multiplied by.
        public float Shove=>1-.2f*Better(Gear.Boots,Gear.DeckBoots);      // Share of a severe squall's shove that reaches the player.
        public int Warmth=>250*Better(Gear.Coat,Gear.Suit);               // Ticks sooner that the player is back on deck from the water.
        public int Award(int value)
        {
            int j=(int)Focus;
            int earned=Math.Min(value,2400-XP[j]);
            XP[j]+=earned;
            Best[j]=(byte)Math.Max((int)Best[j],Level(j));
            return earned;
        }
        // Turns a save with a First mate into one without. The experience is added to the captain's, up to the usual cap.
        // Both rows keep their skills. If the captain's points can't pay for both, the sonar skill drops to the rank they can pay for.
        // Returns whether anything changed.
        internal bool FoldMate()
        {
            const int c=(int)Job.Captain;
            bool trained=(int)Focus==Sonar; // Was training as First mate.
            if(trained) Focus=Job.Captain;
            if(XP[Sonar]==0 && Best[Sonar]==1) return trained; // Nothing learned as First mate, or already done.
            XP[c]=Math.Min(2400,XP[c]+XP[Sonar]);XP[Sonar]=0;
            Best[c]=(byte)Math.Max(Level(c),Math.Max(Best[c],Best[Sonar]));Best[Sonar]=1;
            while(Rank[Sonar]>0 && Free(c)<0) Rank[Sonar]--;
            return true;
        }
        public void ResetRun()
        {
            Kit=0;
            for(int j=0;j<4;j++) {XP[j]=0;Rank[j]=Pick[j]=0;}
        }
    }

    // Transient host activity is keyed by manifest seat, never by a recycled peer ID.
    public sealed class Duty
    {
        public readonly Training Skills;
        public Duty(Training skills){Skills=skills;}
        public int Ticks {get;private set;}
        public int Contributions {get;private set;}
        Contribution counted;
        int active,quiet;
        // Host-side observations only. No activity is a prompt to ask the
        // player about downtime, since voice and planning are not measured.
        public int GhostTicks {get;private set;}
        public int EngineTicks {get;private set;}
        public int LongestQuiet {get;private set;}
        internal void BreakObservation()=>quiet=0;
        internal void Observe(bool ghost,bool engine)
        {
            if(ghost) GhostTicks++;
            if(engine) EngineTicks++;
        }
        public void Credit(Contribution type)
        {
            if((counted&type)==0 && Contributions<2) {Contributions++;counted|=type;}
            active=150;
        }
        public void Step(bool working)
        {
            if(working) active=150;
            if(active>0){active--;Ticks++;quiet=0;}
            else LongestQuiet=Math.Max(LongestQuiet,++quiet);
        }
        public int Earned=>Reward(Ticks,Contributions);
        public static int Reward(int ticks,int count)
        {
            int n=Math.Clamp(ticks,0,Harbor.DayTicks);
            return Math.Min(100,Math.Min(n*5/3000,n*4/3000+8*Math.Clamp(count,0,2)));
        }
    }

    public sealed partial class Payday
    {
        readonly Duty[] duties=new Duty[18];
        public Duty LastDuty(int seat)=>Book.Stage==TripStage.Settlement &&
            seat>=0 && seat<duties.Length ? duties[seat]:null;
        public Duty WorkFor(ulong actor)
        {
            int i=Book.Seat(actor);
            if(i<0 || Book.Stage!=TripStage.Sailing) return null;
            return duties[i]??=new Duty(Book.Members[i].Training);
        }
        public bool Outfit(ulong actor,int revision,PortAction action,int j,int column=0,int rank=0)
        {
            int i=Book.Seat(actor);
            if(i<0 || Frozen || revision!=Book.Revision || !Book.LockerOpen) return false;
            var next=PortCodec.Copy(Book);
            var member=next.Members[i];
            var t=member.Training;
            if(action==PortAction.Train)
            {
                if(j!=(byte)j || Array.IndexOf(Training.Jobs,(Job)j)<0 || (int)t.Focus==j) return false;
                t.Focus=(Job)j;
            }
            else if(action==PortAction.Spec)
            {
                if(!t.CanSet(j,column,rank) || (t.Pick[j]==column && t.Rank[j]==rank)) return false;
                t.Pick[j]=(byte)column;t.Rank[j]=(byte)rank;
            }
            else if(action==PortAction.Buy)
            {
                var item=CrewGear.Of(j);
                if(item==null || t.Has(item.Item) || item.After!=0 && !t.Has(item.After) || member.Wallet<item.Price) return false;
                member.Wallet-=item.Price;
                t.Kit|=(Gear)j;
            }
            else return false;
            return Commit(next);
        }
        void SettleTraining(Company next)
        {
            var d=next.Last;
            d.Awards=new int[d.Crew.Length];
            for(int k=0;k<d.Crew.Length;k++)
            {
                int seat=d.Crew[k];
                var t=next.Members[seat].Training;
                d.Awards[k]=(int)t.Focus*1000+t.Award(duties[seat]?.Earned??0);
            }
        }
    }
}
