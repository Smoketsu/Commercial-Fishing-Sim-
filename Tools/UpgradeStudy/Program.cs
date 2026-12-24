using System;
using System.Collections.Generic;
using System.Linq;
using System.Threading.Tasks;

namespace Minnow
{
    // Studies how fast a crew can buy each boat and tool. Quotas, offers, prices and shop rules are the game's own code.
    // How well people fish is assumed: every such number is in Skill, Gears or Sail below, so a playtest can replace it.
    // Prints CSV. First argument: companies per row (default 2000). "check" compares the money rules with the game's real ledger.
    public static class UpgradeStudy
    {
        // How well a crew works. All assumed.
        sealed class Skill
        {
            public string Name;      // Shown in the table.
            public int Load;         // Column of Gear.Minutes this crew uses: 0 strong, 1 normal, 2 weak.
            public double Sail;      // Sailing time, as a multiple of the scripted helmsman's.
            public double Dock;      // Minutes a day to cast off, tie up and look around.
            public double Port;      // Minutes ashore between two days: sale, wages, shop and desk.
            public double Lost;      // Chance that a day's boat and catch are lost. Doubled in rough or freezing weather.
            public double Late;      // Chance that a day ends with a tow: half the money and nothing toward the quota.
            public double Grade;     // Share of the price lost to fish iced too slowly.
        }
        static readonly Skill[] Skills={
            new Skill{Name="strong",Load=0,Sail=1.15,Dock=1,  Port=3,Lost=.005,Late=.01,Grade=.02},
            new Skill{Name="normal",Load=1,Sail=1.4, Dock=1.5,Port=4,Lost=.03, Late=.05,Grade=.05},
            new Skill{Name="weak",  Load=2,Sail=1.8, Dock=2.5,Port=6,Lost=.08, Late=.12,Grade=.10}};

        // One way of fishing. Full, Price and Lead's game part come from the rules; Minutes are assumed, from the scripted time named beside each.
        sealed class Gear
        {
            public int Full;         // Fish in a full load.
            public double Lead;      // Share of the time that passes before the first fish is aboard.
            public double[] Minutes; // Minutes at the ground for two players to land a full load: strong, normal, weak. Finding fish is included.
            public double[] Solo;    // The same for one player and the hired deckhand, who works at the script's pace.
        }
        static readonly Dictionary<string,Gear> Gears=new Dictionary<string,Gear>{
            ["Mackerel"]=new Gear{Full=24,Lead=.05,Minutes=new[]{7.0,13,22},Solo=new[]{12.0,14,18}},          // Script 3 min. Solo script 9.6.
            ["Pollock"]=new Gear{Full=24,Lead=.05,Minutes=new[]{9.0,16,26},Solo=new[]{13.0,16,20}},           // Script 5.
            ["Net"]=new Gear{Full=24,Lead=.15,Minutes=new[]{7.0,12,20},Solo=new[]{6.0,9,14}},                 // Script 3.4, two sets.
            ["Line"]=new Gear{Full=3,Lead=.8,Minutes=new[]{7.0,10,14},Solo=new[]{7.0,8,10}},                  // Script 5.4, one line. Rods fill the rest of the day.
            ["Squid"]=new Gear{Full=24,Lead=.08,Minutes=new[]{18.0,26,40},Solo=new[]{31.0,33,36}},            // Script 16. Solo script 24 to 31.
            ["Tuna"]=new Gear{Full=1,Lead=1,Minutes=new[]{8.0,13,20},Solo=new[]{8.0,11,15}},                  // Script 5 to 6, one fish.
            ["Ring"]=new Gear{Full=48,Lead=.12,Minutes=new[]{6.0,11,19},Solo=new[]{5.0,8,13}},                // Script 2.
            ["Shrimp"]=new Gear{Full=36,Lead=.4,Minutes=new[]{8.0,14,24},Solo=new[]{8.0,11,16}},              // Script 3.7 for nine boxes.
            ["Pots"]=new Gear{Full=80,Lead=.5,Minutes=new[]{11.0,16,24},Solo=new[]{11.0,14,18}}};             // Script 8, four baskets.
        const double Hands=.18;      // Speed gained by each player after the second. From the 0.7.1 economy study, assumed there too.
        const double Spread=.25;     // Day-to-day swing in fishing time, as the standard deviation of its logarithm. Assumed.
        const double First=1.5;      // The first day with a kind of gear takes this much longer. Assumed.

        // Minutes out and home for the scripted helmsman, averaged over the grounds a contract can name. Measured with Tools/CampaignTrial day.
        static double Sail(RegionId place,MarketFish fish,bool tin)=>(place,fish,tin) switch{
            (RegionId.GullInlet,MarketFish.Mackerel,true)=>1.8,(RegionId.GullInlet,MarketFish.Mackerel,_)=>2.5,
            (RegionId.GullInlet,MarketFish.Herring,true)=>1.9,(RegionId.GullInlet,MarketFish.Herring,_)=>2.5,
            (RegionId.GullInlet,MarketFish.Cod,_)=>2.8,(RegionId.GullInlet,MarketFish.Halibut,_)=>3.8,
            (RegionId.GullInlet,MarketFish.JonahCrab,_)=>6.3,(RegionId.GullInlet,MarketFish.Shrimp,_)=>2.9,
            (RegionId.GullInlet,MarketFish.Squid,_)=>2.2,(RegionId.GullInlet,MarketFish.Tuna,_)=>4.4,
            (RegionId.GullInlet,MarketFish.Pollock,true)=>3.5,(RegionId.GullInlet,MarketFish.Pollock,_)=>4.3,
            (RegionId.BellBank,_,true)=>3.2,(RegionId.BellBank,_,_)=>3.7,(RegionId.NeedleSound,_,_)=>3.4,
            (RegionId.IceStrait,MarketFish.Pollock,true)=>2.7,(RegionId.IceStrait,MarketFish.Pollock,_)=>3.2,
            (RegionId.IceStrait,MarketFish.Herring,true)=>5.6,(RegionId.IceStrait,MarketFish.Herring,_)=>6.3,
            (RegionId.IceStrait,MarketFish.Cod,_)=>4,(RegionId.IceStrait,_,_)=>9.1,(RegionId.WhiteShelf,_,_)=>11.1,
            (RegionId.TheSounding,MarketFish.Herring,true)=>7.2,(RegionId.TheSounding,MarketFish.Herring,_)=>8.2,
            (RegionId.TheSounding,MarketFish.Cod,_)=>7.7,(RegionId.TheSounding,MarketFish.Halibut,_)=>8.4,
            (RegionId.TheSounding,MarketFish.Salmon,true)=>9.9,(RegionId.TheSounding,MarketFish.Salmon,_)=>10.9,
            _=>throw new ArgumentException(place+" "+fish)};

        static string GearOf(MarketFish fish,bool tin)=>fish switch{
            MarketFish.Mackerel or MarketFish.Pollock=>tin?fish.ToString():"Ring",MarketFish.Herring or MarketFish.Salmon=>tin?"Net":"Ring",
            MarketFish.Cod or MarketFish.Halibut=>"Line",MarketFish.Squid=>"Squid",MarketFish.Tuna=>"Tuna",MarketFish.Shrimp=>"Shrimp",_=>"Pots"};

        // Which purchases a crew wants, in order.
        sealed class Plan
        {
            public string Name;                          // Shown in the table.
            public Installation[] Want;                  // Gear to buy, first choice first.
        }
        static readonly Plan[] Plans={
            new Plan{Name="net then boats",Want=new[]{Installation.Northbound,Installation.Heron,Installation.Net}},
            new Plan{Name="boats only",Want=new[]{Installation.Northbound,Installation.Heron}},
            new Plan{Name="everything",Want=new[]{Installation.Northbound,Installation.Heron,Installation.Net,Installation.LineKit}},
            new Plan{Name="line kit then boats",Want=new[]{Installation.Northbound,Installation.Heron,Installation.LineKit}},
            new Plan{Name="no Northbound",Want=new[]{Installation.Heron,Installation.Net}},
            new Plan{Name="skip Blue Heron",Want=new[]{Installation.Northbound,Installation.Net}}};

        // What became of one crew.
        sealed class Run
        {
            public readonly Dictionary<Installation,(int day,int contract,double hours,int tries)> Got=new(); // When each was first bought, over all companies of the crew.
            public int Failed;                           // Companies lost.
            public int FirstFail;                        // Contract on which the first company was lost. 0: never.
            public string FirstFailJob="";               // Gear of that contract.
            public readonly List<string> FailJobs=new(); // Gear and place of each lost contract.
            public int Dry;                              // Days on which the company could not pay the full wage.
            public int Paid;                             // Days worked in all.
            public int CashAtEnd;                        // Dollars held at the end.
            public (int day,double hours) Dressed;       // When everyone could have boots and a coat, from one company's wages. 0: never.
            public double Income;                        // Dollars sold in all.
            public readonly Dictionary<string,(double money,int days)> ByGear=new(); // Dollars and days for each gear.
            public readonly int[] Purse={-1,-1};         // Company's cash when the Blue Heron, and then the Northbound, first went on sale, in the first company that got there. -1: never.
            public readonly int[] Rich=new int[2];       // Day on which a company first held the price of each. 0: never.
            public int CashAt10=-1;                      // Cash after contract ten of the first company. -1: it did not get there.
            public List<Step> Trace;                     // Every day, for the ledger check. Null in the study.
            public bool Alive5,Alive10;                  // The first company cleared five, and ten, contracts.
        }
        sealed class Step                                // One day for the ledger check.
        {
            public Contract Job;public int Fish,Rods,Gross,Cash,Banked; // Contract, fish of its kind, rod fish, dollars sold, and the books after wages.
            public Installation[] Bought;                // Bought after this day.
        }
        sealed class Case                                // One row of the study.
        {
            public int Crew;public Skill Skill;public Plan Plan;public int Wage=25; // Players, how well they work, what they buy, dollars each a day.
            public double Slow=1;                        // Makes all fishing this much slower, to test the assumptions.
            public bool Greedy;                          // Signs the job that pays most, without asking whether it survives a lost day.
            public double Gain=Hands;                    // Speed gained by each extra player.
            public int Days=150;                         // Days after which the study stops.
        }

        // Fishing minutes for a full load, before the day's luck.
        static double Need(Case c,string gear)
        {
            var g=Gears[gear];
            return (c.Crew==1?g.Solo[c.Skill.Load]:g.Minutes[c.Skill.Load]/(1+c.Gain*(c.Crew-2)))*c.Slow;
        }
        // Dollars landed in a time at the ground, and the minutes used. need: minutes for a full load. rod: the same for rods, used after the longline.
        static (int cents,double used) Land(string gear,MarketFish fish,double time,double need,double rod)
        {
            var g=Gears[gear];double lead=g.Lead*need;
            int Fish(Gear k,double t,double full){double l=k.Lead*full;return t>=full?k.Full:t<=l?0:(int)(k.Full*(t-l)/(full-l));}
            if(gear=="Tuna")return (time>=need?CommercialHold.Price(fish):0,Math.Min(time,need)); // One fish a day. The game allows three, but the scripts rarely land a second.
            int cents=Fish(g,time,need)*CommercialHold.Price(fish);
            if(gear!="Line")return (cents,Math.Min(time,need));
            // One line, then rods for the five boxes that are left.
            double rest=time-need;if(rest<=0)return (cents,time);
            return (cents+Math.Min(20,Fish(Gears["Mackerel"],rest,rod))*2500,Math.Min(time,need+rod*20/24));
        }

        // trace: keep every day of the first company, for the ledger check.
        static Run Play(Case c,int seed,bool trace=false,Guid fixedId=default)
        {
            var luck=new Random(seed);var r=new Run();if(trace)r.Trace=new List<Step>();var known=new HashSet<string>(); // known: gear this crew has used before.
            double hours=0;int days=0;                   // Over all companies.
            double Normal()=>Math.Sqrt(-2*Math.Log(1-luck.NextDouble()))*Math.Cos(2*Math.PI*luck.NextDouble());
            while(days<c.Days)
            {
                var bytes=new byte[16];luck.NextBytes(bytes);var id=trace?fixedId:new Guid(bytes); // The company's id decides its offers.
                int seats=Math.Max(2,c.Crew),cash=200,period=1,wallet=0;
                var own=new List<Installation>();bool Owns(Installation x)=>own.Contains(x);
                var job=Contract.Classic(Harbor.Target(seats));
                for(;;)
                {
                    int banked=0;
                    for(int d=1;d<=job.Days;d++)
                    {
                        bool tin=!Owns(Installation.Heron) && !Owns(Installation.Northbound);
                        string gear=GearOf(job.Fish,tin);
                        double swing=Math.Exp(Spread*Normal())*(known.Add(gear)?First:1);
                        double sail=Sail(job.Region,job.Fish,tin)*c.Skill.Sail+c.Skill.Dock;
                        var (cents,used)=Land(gear,job.Fish,Math.Max(0,21-sail),Need(c,gear)*swing,Need(c,"Mackerel")*swing);
                        double danger=c.Skill.Lost*(job.Weather is TripWeather.Rough or TripWeather.Freezing?2:1),fate=luck.NextDouble();
                        int gross=(int)(cents*(1-c.Skill.Grade)/100+.5);bool late=false;
                        if(fate<danger)gross=0;else if(fate<danger+c.Skill.Late){gross/=2;late=true;}
                        if(!late)banked+=gross;
                        days++;r.Paid++;hours+=((gross==0||late?21:Math.Min(21,sail+used))+c.Skill.Port)/60;
                        cash+=gross;r.Income+=gross;
                        var (m,n)=r.ByGear.GetValueOrDefault(gear);r.ByGear[gear]=(m+gross,n+1);
                        int pay=Math.Min(c.Wage,cash/c.Crew);if(pay<c.Wage)r.Dry++;
                        cash-=pay*c.Crew;wallet+=pay;
                        if(wallet>=125 && r.Dressed.day==0)r.Dressed=(days,hours);
                        int owned=own.Count;                 // Gear before this day's shopping.
                        for(int k=0;k<2;k++)if(r.Rich[k]==0 && cash>=Commercial.Cost(k==0?Installation.Heron:Installation.Northbound))r.Rich[k]=days;
                        if(trace)
                        {
                            int unit=CommercialHold.Price(job.Fish),fish=gear=="Line"?0:gear is "Mackerel" or "Pollock"?0:(gross*100+unit/2)/unit;
                            if(gear=="Line")while(fish<3 && gross*100-fish*unit>0 && (gross*100-fish*unit)%2500!=0)fish++;
                            r.Trace.Add(new Step{Job=job,Fish=fish,Rods=(gross*100-fish*unit)/2500,Gross=gross,Cash=cash,Banked=banked});
                        }
                        if(d<job.Days)Shop(d);
                        if(trace)r.Trace[^1].Bought=own.Skip(owned).ToArray();
                    }
                    if(banked<job.Target)
                    {
                        r.Failed++;string g=GearOf(job.Fish,!Owns(Installation.Heron) && !Owns(Installation.Northbound));
                        r.FailJobs.Add(g);if(r.FirstFail==0){r.FirstFail=period;r.FirstFailJob=g;}
                        if(trace)return r;
                        break;
                    }
                    if(r.Failed==0){if(period>=5)r.Alive5=true;if(period>=10)r.Alive10=true;}
                    if(period==2 && r.Purse[0]<0)r.Purse[0]=cash;
                    if(period==4 && r.Purse[1]<0)r.Purse[1]=cash;
                    if(period==10 && r.Failed==0)r.CashAt10=cash;
                    // The desk keeps the offers from when the contract was cleared, and restocks after each purchase.
                    int was=cash;var had=own.ToList();int before=own.Count;
                    Shop(0);
                    if(trace)r.Trace[^1].Bought=own.Skip(before).ToArray();
                    if(days>=c.Days)break;
                    var bought=own.Skip(before).Select(x=>new Purchase(0,0,0,x,Commercial.Cost(x)));
                    job=Choose(Contracts.Desk(id,period+1,seats,was,x=>had.Contains(x),bought),period+1);
                    period++;

                    // day: days of the contract that are done, or 0 once it is cleared.
                    void Shop(int day)
                    {
                        foreach(var x in c.Plan.Want)
                        {
                            int cleared=day==0?period:period-1;
                            if(cash<Commercial.Cost(x) || !Commercial.Allowed(x,cleared,Owns))continue;
                            // The same test as Commercial.Strands: never lose the gear for a job whose quota is still owed.
                            bool Can(Func<Installation,bool> o)=>CatchPlan.All.Any(p=>p.Fish==job.Fish && p.Ready(o));
                            if(day>0 && banked<job.Target && Can(Owns) && !Can(y=>y==x || Owns(y)))continue;
                            cash-=Commercial.Cost(x);own.Add(x);
                            if(!r.Got.ContainsKey(x))r.Got[x]=(days,day==0?period:period-1,hours,r.Failed+1);
                        }
                    }
                }
                r.CashAtEnd=cash;

                // The job the crew signs: among those it expects to clear even after losing a day, the one that pays most a day. Then among those
                // it expects to clear with a sixth to spare. Otherwise the safest.
                Contract Choose(Contract[] desk,int next)
                {
                    bool tin=!Owns(Installation.Heron) && !Owns(Installation.Northbound);
                    double Daily(Contract o)
                    {
                        string g=GearOf(o.Fish,tin);
                        double time=Math.Max(0,21-Sail(o.Region,o.Fish,tin)*c.Skill.Sail-c.Skill.Dock);
                        return Land(g,o.Fish,time,Need(c,g),Need(c,"Mackerel")).cents/100.0*(1-c.Skill.Grade);
                    }
                    var able=desk.Where(o=>Contracts.PlanFor(o,next,cash,Owns)?.Ready(Owns)==true).ToArray();
                    if(able.Length==0)throw new Exception("nothing to sign");
                    var spare=able.Where(o=>Daily(o)*(o.Days-1)>=o.Target).ToArray();
                    if(spare.Length>0 && !c.Greedy)return spare.OrderByDescending(Daily).First();
                    var safe=able.Where(o=>Daily(o)*o.Days>=o.Target*1.17).ToArray();
                    return safe.Length>0?safe.OrderByDescending(Daily).First():able.OrderByDescending(o=>Daily(o)*o.Days/o.Target).First();
                }
            }
            return r;
        }

        static double Mid(List<double> v,double q,int all){v.Sort();int i=(int)Math.Ceiling(q*all)-1;return i<v.Count?v[Math.Max(0,i)]:double.NaN;} // Quantile q over all runs. NaN: that share never got there.
        static string F(double x)=>double.IsNaN(x)?"":x.ToString("0.0");
        static void Row(string set,Case c,int runs)
        {
            var all=new Run[runs];Parallel.For(0,runs,i=>all[i]=Play(c,71001+i));
            string Item(Installation x)
            {
                var got=all.Where(r=>r.Got.ContainsKey(x)).Select(r=>r.Got[x]).ToArray();
                double Q(Func<(int day,int contract,double hours,int tries),double> f,double q)=>Mid(got.Select(f).ToList(),q,runs);
                return $"{100.0*got.Length/runs:0},{100.0*got.Count(g=>g.tries==1)/runs:0},{F(Q(g=>g.day,.1))},{F(Q(g=>g.day,.5))},{F(Q(g=>g.day,.9))},{F(Q(g=>g.contract,.5))},{F(Q(g=>g.hours,.1))},{F(Q(g=>g.hours,.5))},{F(Q(g=>g.hours,.9))}";
            }
            var dressed=all.Where(r=>r.Dressed.day>0).ToArray();
            var fails=all.SelectMany(r=>r.FailJobs).GroupBy(x=>x).OrderByDescending(g=>g.Count()).Take(3).Select(g=>g.Key+":"+g.Count());
            double Fail(int p)=>100.0*all.Count(r=>r.FirstFail==p)/runs;
            string byGear=string.Join(";",Gears.Keys.Select(k=>{double m=all.Sum(r=>r.ByGear.GetValueOrDefault(k).money);int n=all.Sum(r=>r.ByGear.GetValueOrDefault(k).days);return $"{k}:{(n>0?m/n:0):0}";}));
            Console.WriteLine(string.Join(",",set,c.Crew,c.Skill.Name,c.Plan.Name,c.Wage,c.Slow,c.Gain,Item(Installation.Net),Item(Installation.LineKit),Item(Installation.Heron),Item(Installation.Northbound),
                $"{Fail(1):0.0},{Fail(2):0.0},{Fail(3):0.0},{Fail(4):0.0},{Fail(5):0.0}",$"{100.0*all.Count(r=>r.Alive5)/runs:0.0},{100.0*all.Count(r=>r.Alive10)/runs:0.0}",
                $"{all.Average(r=>r.Failed):0.00},{100.0*all.Sum(r=>r.Dry)/all.Sum(r=>r.Paid):0.0},{F(Mid(dressed.Select(r=>(double)r.Dressed.day).ToList(),.5,runs))},{F(Mid(dressed.Select(r=>r.Dressed.hours).ToList(),.5,runs))}",
                string.Join(";",fails),byGear,string.Join(",",Enumerable.Range(0,2).Select(k=>$"{Mid(all.Where(r=>r.Purse[k]>=0).Select(r=>(double)r.Purse[k]).ToList(),.5,all.Count(r=>r.Purse[k]>=0)):0},{F(Mid(all.Where(r=>r.Rich[k]>0).Select(r=>(double)r.Rich[k]).ToList(),.5,runs))}")),
                $"{(all.Any(r=>r.CashAt10>=0)?Mid(all.Where(r=>r.CashAt10>=0).Select(r=>(double)r.CashAt10).ToList(),.5,all.Count(r=>r.CashAt10>=0)):double.NaN):0}",$"{Mid(all.Select(r=>(double)r.CashAtEnd).ToList(),.5,runs):0}"));
        }
        const string Cols="pct,firsttry,day10,day50,day90,contract50,hour10,hour50,hour90";
        // args: companies per row, then the sets to run (main plan wage pace hands greedy; all when none is named). Or "check".
        public static void Main(string[] args)
        {
            if(args.Length>0 && args[0]=="check"){LedgerCheck();return;}
            int runs=args.Length>0?int.Parse(args[0]):2000;
            bool On(string set)=>args.Length<2 || args.Contains(set);
            string Head(string x)=>string.Join(",",Cols.Split(',').Select(k=>x+"_"+k));
            Console.WriteLine("set,crew,skill,plan,wage,slow,gain,"+Head("net")+","+Head("line")+","+Head("heron")+","+Head("north")+",fail1,fail2,fail3,fail4,fail5,alive5,alive10,failed,dry,dress_day,dress_hour,failjobs,bygear,heron_purse,heron_rich,north_purse,north_rich,cash10,cash");
            if(On("main"))foreach(var s in Skills)for(int n=1;n<=6;n++)Row("main",new Case{Crew=n,Skill=s,Plan=Plans[0]},runs);
            if(On("plan"))foreach(var p in Plans.Skip(1))foreach(var s in Skills)foreach(int n in new[]{1,2,4,6})Row("plan",new Case{Crew=n,Skill=s,Plan=p},runs);
            if(On("wage"))foreach(int w in new[]{0,50,100})foreach(var s in Skills)foreach(int n in new[]{1,2,4,6})Row("wage",new Case{Crew=n,Skill=s,Plan=Plans[0],Wage=w},runs);
            if(On("pace"))foreach(double k in new[]{.75,1.25,1.5})foreach(int n in new[]{1,2,4,6})Row("pace",new Case{Crew=n,Skill=Skills[1],Plan=Plans[0],Slow=k},runs);
            if(On("hands"))foreach(int n in new[]{4,6})Row("hands",new Case{Crew=n,Skill=Skills[1],Plan=Plans[0],Gain=0},runs);
            if(On("greedy"))foreach(var s in Skills)foreach(int n in new[]{1,2,4,6})Row("greedy",new Case{Crew=n,Skill=s,Plan=Plans[0],Greedy=true},runs);
        }

        // Plays companies on the game's real ledger with fixed daily catches, and checks this file's money and shop rules against it.
        static void LedgerCheck()
        {
            static void Same(bool ok,string what){if(!ok)throw new Exception("differs from the game: "+what);}
            var berth=new Frame(Harbor.Berth+System.Numerics.Vector3.UnitY,System.Numerics.Quaternion.Identity,default,default,default); // Boat tied up.
            var away=new Frame(berth.Origin+System.Numerics.Vector3.UnitX*99,berth.Rotation,default,default,default);                    // Boat at sea.
            var fair=new Skill{Name="fair",Load=0,Sail=1,Dock=1,Port=3,Lost=.04}; // No towing or ageing, so every sale is a whole number of fresh fish.
            int days=0,bought=0,lost=0,best=0;                                   // What the check covered.
            Payday Start(int crew,Guid id)
            {
                var p=new Payday(new Company{Trade=new Commercial(id)},b=>{},1);
                for(int i=0;i<crew;i++)Same(p.Join(new Guid(i+1,1,1,new byte[8]),"Hand "+(i+1),(ulong)i+1)==i,"join");
                return p;
            }
            static Fishery Rods(int fish)
            {
                var f=default(Fishery);
                for(int i=0;i<fish;i++){f.Hold.Land();if(i%4==3){f.Hold.FrozenCents=f.Hold.CurrentCents;f.Hold.Latch();}}
                return f;
            }
            void Pay(Payday p,int crew,int wage){int each=Math.Min(wage,p.Book.Cash/crew);Same(p.Pay(1,p.Book.Revision,Enumerable.Repeat(each,crew).ToArray()),"wages");}
            foreach(int crew in new[]{1,2,3,4,5,6})for(int seed=1;seed<=25;seed++)
            {
                var id=new Guid(seed,(short)crew,7,new byte[8]);var plan=Plans[seed%Plans.Length];
                var run=Play(new Case{Crew=crew,Skill=fair,Plan=plan,Days=60},seed,true,id);
                var p=Start(crew,id);
                foreach(var s in run.Trace)
                {
                    int offer=0;                                                 // Place of the job on the game's desk.
                    if(p.Book.Continue){offer=Array.FindIndex(p.Book.Offers(),o=>o.Equals(s.Job));Same(offer>=0,"offers");}
                    Same(p.Depart(1,p.Book.Revision,offer) && p.Book.Contract.Equals(s.Job),"signing");
                    p.Observe(berth);p.Observe(away);
                    var load=Rods(s.Rods);
                    if(s.Gross==0){Same(p.Tick(load,Loss.Flood),"loss");lost++;}
                    else
                    {
                        bool crab=CommercialHold.Live(s.Job.Fish);int each=crab?20:s.Job.Fish==MarketFish.Tuna?1:4; // Animals in a box or basket.
                        for(int done=0,box=0;done<s.Fish;done+=each,box++)
                        {
                            int slot=crab?CommercialHold.LiveSlot+box:box;
                            var items=Enumerable.Range(0,Math.Min(each,s.Fish-done)).Select(k=>new CargoItem(1000+slot,k,1000+slot,k,s.Job.Fish,0,600,
                                crab?Custody.Well:Custody.Box,slot,crab?-1:0,supported:s.Job.Fish==MarketFish.Halibut)).ToArray();
                            Same(p.TransferCargo(p.Book.Generation,p.HoldRevision,ref load,items),$"stowing {s.Job.Fish}");
                        }
                        Same(p.SetLines(1,p.Book.Generation,p.Book.Lines,berth,true) && p.Bell(1,p.Book.Generation,p.Book.Lines,berth,load),"sale");
                    }
                    Pay(p,crew,25);
                    Same(p.Book.Last.Gross==s.Gross && p.Book.Banked==s.Banked && p.Book.Cash==s.Cash,$"books, {p.Book.Cash} and {s.Cash}");
                    foreach(var x in s.Bought??Array.Empty<Installation>()){Same(p.PurchaseFit(1,p.Book.Revision,p.Book.Generation,x,Commercial.Cost(x),y=>true),"buying "+x);bought++;}
                    // Nothing else the plan wants is on sale now for the money left.
                    Same(p.Book.Stage==TripStage.Failed || !plan.Want.Any(x=>p.Book.Trade.Offered(p.Book,x) && p.Book.Cash>=Commercial.Cost(x)),"a missed purchase");
                    days++;best=Math.Max(best,p.Book.Period);
                }
                Same(run.Failed==0 || p.Book.Stage==TripStage.Failed,"losing the company");
            }
            // A tow pays half and counts for nothing.
            var tow=Start(2,Guid.NewGuid());tow.Depart(1,tow.Book.Revision);tow.Observe(berth);tow.Observe(away);
            var full=Rods(24);while(!tow.Tick(full)){}
            Same(tow.Book.Last.Gross==300 && tow.Book.Banked==0,"tow");
            Console.WriteLine($"The study's books match the game's: 150 companies, {days} days, {bought} purchases, {lost} lost boats, up to contract {best}, and one tow.");
        }
    }
}
