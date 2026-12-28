using System;
using System.Collections.Generic;
using System.Numerics;
using V=System.Numerics.Vector3;

namespace Minnow
{
    public static partial class Scenarios
    {
        static Frame Course(V p,V v)=>new Frame(p,Quaternion.Identity,v,V.Zero,p);
        static void FrontPassage()
        {
            const int seed=StormFront.PracticeSeed;
            var w=new Watch();
            var cmds=new Command[6];
            w.StartTrip(seed);
            w.Risk.Until=1;
            var clear=Course(new V(0,1,170),V.Zero);
            w.Tick(cmds,clear,clear,sea);
            Check(w.Risk.Until==0 && !w.Risk.Spent && !w.Risk.HitNow && w.Risk.Water.Holes==0,"Remote timer damage");
            var beam=Course(new V(0,1,33),V.UnitZ*4);
            w.Tick(cmds,beam,beam,sea);
            Check(w.Risk.HitNow && w.Risk.Spent && w.Risk.Water.Holes==3,"No broadside strike");
            w.Risk.Water=default;
            w.Tick(cmds,clear,clear,sea);
            w.Tick(cmds,beam,beam,sea);
            Check(!w.Risk.HitNow && w.Risk.Water.Holes==0 && w.Risk.Storm,"Repeated strike after repair");
            w.StartTrip(0);
            w.Risk.Until=1;
            w.Tick(cmds,beam,beam,sea);
            Check(!w.Risk.Plan(0).Active && !w.Risk.Spent && !w.Risk.Alert && !w.Risk.Storm &&
                w.Risk.Water.Total==0 && w.Risk.Enabled!=0,"Clear day or safety disabled");
        }
        static void FrontForecast()
        {
            var risk=default(Danger);
            risk.Practice(true);
            var east=Course(new V(8,1,33),V.UnitX*6.3f);
            var initial=risk.Plan(19);
            risk.Advance(19,east);
            Check(!risk.Alert && MathF.Abs(initial.Eta(east)-30.47f)<.1f,"Early warning");
            Check(MathF.Abs(initial.X-220.8f)<.001f && initial.Z==188,"Practice footprint");
            risk.Until=4000;
            initial=risk.Plan(19);
            risk.Advance(19,east);
            Check(risk.Alert && MathF.Abs(initial.Eta(east)-22.24f)<.1f,"Projected approach");
            var north=Course(east.Origin,V.UnitZ*6);
            risk.Advance(19,north);
            Check(!risk.Alert && float.IsPositiveInfinity(risk.Plan(19).Eta(north)),"Stale approach");
            var copy=risk;
            for(int i=0;i<500;i++)risk.Advance(19,north);
            copy.Until-=500;
            var after=risk.Plan(19);
            Check(after.Center==copy.Plan(19).Center && MathF.Abs(initial.Center.X-after.Center.X-44.176f)<.01f,
                "Joining peer or host time");
            risk.Practice(false);
            Check(!risk.Spatial && risk.Alert && risk.Until==Danger.Warning,"Drill change");
            Check(System.Runtime.InteropServices.Marshal.SizeOf<Danger>()==24,"Danger layout");
        }
        // The cloud is drawn far beyond the rain. A crew under it once lay on a flat sea.
        static void SeaUnderCloud()
        {
            // Along Gull Inlet's straight path the wave is drawn where it always was: on the leading edge of the core.
            foreach(int seed in new[]{2,StormFront.PracticeSeed})
            {
                var front=new StormFront(seed,3000);var boat=front.Center+new V(200*MathF.Sign(front.Speed),0,40); // In its way, about 95 m ahead of the core.
                float z=40/front.Z,edge=front.Center.X-boat.X+MathF.Sign(front.Speed)*front.X*MathF.Sqrt(StormFront.Core*StormFront.Core-z*z);
                Check(front.Active && MathF.Abs(front.Crest(Course(boat,V.Zero))-edge)<.1f,$"Seed {seed}: wave {front.Crest(Course(boat,V.Zero))}, edge {edge}");
            }
            // It moves evenly between two updates for a boat that overtakes the storm only a little faster.
            var storm=new StormFront(StormFront.PracticeSeed,0);
            var stern=storm.Center+V.UnitX*storm.X*StormFront.Core; // Hindmost point of the core when Danger.Until is 0. The storm goes west.
            foreach(float speed in new[]{4.41f,4.6f,5}) // Metres a second to the west. The storm makes 4.4.
            {
                Frame At(int until)=>Course(stern+V.UnitX*(speed-4.4f)*4-V.UnitX*speed*(-until*Motor.Dt),-V.UnitX*speed); // About 4 s behind the core when Until is 0.
                int hit=0;                                 // Danger.Until at the strike.
                while(hit>-3000 && !new StormFront(StormFront.PracticeSeed,hit).Dangerous(At(hit).Origin))hit--;
                Check(hit<-50 && hit>-3000,"Overtaking strike "+hit);
                for(float now=hit+250;now>hit+5;now-=.25f) // Until on screen, a quarter tick a frame.
                {
                    int next=hit+(int)MathF.Floor((now-hit)/5)*5; // Until in the update the picture leads to. One comes every 5 ticks.
                    float crest=new StormFront(StormFront.PracticeSeed,next).Crest(At(next),(now-next)*Motor.Dt);
                    Check(MathF.Abs(crest-4.4f*(now-hit)*Motor.Dt)<.25f,$"Overtaking at {speed} m/s: the wave is drawn {crest} m off, {(now-hit)*Motor.Dt} s before it strikes");
                }
            }
            // A boat 4 mm before the core is struck in 4 s when the storm gains a millimetre a second, and never when she keeps pace with it.
            foreach(int until in new[]{0,-2000,3000})      // The storm's middle 0, 176 and 264 m from the path's middle.
            {
                var front=new StormFront(StormFront.PracticeSeed,until);
                var bow=front.Center-V.UnitX*(front.X*StormFront.Core+.004f);
                Frame slow=Course(bow,-V.UnitX*4.399f),even=Course(bow,-V.UnitX*4.4f);
                Check(MathF.Abs(front.Eta(slow)-4)<.2f && front.Crest(slow)<20,$"Storm gaining 1 mm/s strikes in {front.Eta(slow)} s, wave {front.Crest(slow)} m off");
                Check(float.IsPositiveInfinity(front.Eta(even)) && front.Crest(even)==1000,$"Boat that keeps pace: strike in {front.Eta(even)} s");
            }
            var cell=new StormFront(StormFront.PracticeSeed,0);
            for(float side=0;side<=420;side+=20)           // Metres north of the squall's middle. The cloud covers the sky up to about 450.
            {
                var p=cell.Center+V.UnitZ*side;
                Check(cell.Sea(p)>.4f && cell.Wind(p)>.4f && cell.Wind(p)>=cell.Rain(p),$"Flat sea {side} m from the middle: {cell.Sea(p)}, wind {cell.Wind(p)}");
            }
            var far=cell.Center+V.UnitZ*650;               // Clear of the cloud.
            Check(cell.Sea(far)==0 && cell.Wind(far)==0,"Waves without a cloud");
            Check(cell.Sea(Harbor.Berth)==0 && cell.Wind(Harbor.Berth)==0,"Waves at the berth");
        }
        // Bell Bank's squalls once ran along Gull Inlet's path and met a boat only near the quay.
        static void BellBankSqualls()
        {
            try
            {
                Region.Use(RegionId.BellBank);
                foreach(var ground in HerringGround.All)
                {
                    var (days,wet,struck)=RoughDays(ground.Point);
                    Check(wet>=days*.95f && struck>=days/2,$"{ground.Name}: rain on {wet} and a wave on {struck} of {days} rough days");
                }
                // The warning allows for the path's slant. Both ways, for a boat lying still.
                var boat=Course(HerringGround.All[4].Point,V.Zero);
                int east=Contracts.DaySeed(2,TripWeather.Rough); // A squall that comes from the west. The practice one comes from the east.
                Check(new StormFront(east,0).Speed>0 && new StormFront(StormFront.PracticeSeed,0).Speed<0,"Both ways");
                foreach(int seed in new[]{east,StormFront.PracticeSeed})
                {
                    int until=45000;                       // Counts down like Danger.Until until the wave strikes.
                    while(until>-45000 && !new StormFront(seed,until).Dangerous(boat.Origin))until--;
                    float early=new StormFront(seed,until+1000).Eta(boat); // Foreseen 20 seconds ahead.
                    Check(until>-45000 && MathF.Abs(early-20)<.1f,$"Slanted path foreseen {early} s ahead, not 20");
                }
                WaveArrives(2000);
                var risk=default(Danger);
                risk.Practice(true,boat.Origin);
                Check(MathF.Abs(risk.Plan(0).Center.X-boat.Origin.X-440)<1,"Practice squall starts away from the boat");
            }
            finally{Region.Use(RegionId.GullInlet);}
        }
        // The drawn wave rolls up to the boat and is there when it strikes, on any steady course and whichever side of the storm she meets.
        // Tries every net ground of the region the game is in. enough: more strikes than this must come on its last path, or too little was tried.
        static void WaveArrives(int enough)
        {
            int strikes=0,steep=Region.Now.Squalls.Length-1; // Strikes on the last path, and its index. It is the steepest where there are several.
            foreach(var ground in HerringGround.All)
                for(int seed=0;seed<40;seed++)
                    foreach(float speed in new[]{0,2.5f,5,7}) // Metres a second.
                        for(int side=0;side<(speed==0?1:8);side++)
                        {
                            var v=new V(MathF.Sin(side*MathF.PI/4),0,MathF.Cos(side*MathF.PI/4))*speed;
                            float pace=new StormFront(seed,0).Speed; // East or west, metres a second.
                            int pass=(int)((Region.Now.Squalls[0].Point.X-ground.Point.X)/(pace*Motor.Dt)); // Danger.Until when the storm's middle passes the ground. The boat is on the ground then.
                            Frame At(int until)=>Course(ground.Point+v*((pass-until)*Motor.Dt),v);
                            int hit=pass+3000;         // The strike, sought from a minute before to a minute after.
                            while(hit>pass-3000 && !new StormFront(seed,hit).Dangerous(At(hit).Origin))hit-=5;
                            if(hit==pass+3000 || hit<=pass-3000)continue;
                            if(PathOf(seed)==steep)strikes++;
                            for(int left=1;left<=5;left++) // Seconds before the strike. The wave shows for about that long.
                            {
                                float crest=-MathF.Sign(pace)*new StormFront(seed,hit+50*left).Crest(At(hit+50*left)); // Metres still to roll.
                                float least=MathF.Abs(pace)*left,most=least+speed*left;
                                Check(crest>least-1 && crest<most+1,$"{ground.Name}, seed {seed}, course {side*45} at {speed} m/s: the wave is drawn {crest} m off, {left} s before it strikes");
                            }
                        }
            Check(strikes>enough,"Strikes "+strikes);
        }
        // Which of the region's paths this day's squall takes, as an index into Region.Squalls. They lie more than 130 m apart, and the day moves it 55 m south to 75 m north.
        static int PathOf(int seed)
        {
            float z=new StormFront(seed,0).Center.Z;
            return Array.FindIndex(Region.Now.Squalls,q=>z>q.Point.Z-56 && z<q.Point.Z+76);
        }
        // Four regions once had Gull Inlet's path, and their far grounds never got a squall.
        static void FarSqualls()
        {
            try
            {
                foreach(var id in new[]{RegionId.NeedleSound,RegionId.IceStrait,RegionId.WhiteShelf,RegionId.TheSounding})
                {
                    Region.Use(id);
                    var grounds=new List<(string name,V p,bool rods)>(); // rods: a rod school only. It lies off the paths more often.
                    foreach(var g in Region.Water.Bottom)grounds.Add((g.Name,g.Point,false));
                    foreach(var g in Region.Water.Herring)grounds.Add((g.Name,g.Point,false));
                    if(Region.Crab!=null)foreach(var g in Region.Crab)grounds.Add((g.Name,g.Point,false));
                    if(id==RegionId.TheSounding)foreach(var g in SalmonRun.Spots)grounds.Add((g.Name,g.Point,false));
                    foreach(var g in Region.Water.Banks)grounds.Add((g.Name,g.Point,true));
                    foreach(var g in grounds)
                    {
                        var (days,wet,struck)=RoughDays(g.p);
                        Check(wet>=days*(g.rods?.2f:.25f) && (g.rods || struck>=days*.15f),$"{id}, {g.name}: rain on {wet} and a wave on {struck} of {days} rough days");
                        Check(wet<=days*.8f,$"{id}, {g.name}: rain on {wet} of {days} rough days. The other paths are never taken");
                    }
                    if(id==RegionId.IceStrait)WaveArrives(400); // It has the steepest path.
                    // The paths come about equally often, and a day's path says nothing about the next day's.
                    const int span=3000;                   // Days tried, of seeds as far apart as a company's.
                    int ways=Region.Now.Squalls.Length,same=0; // Paths here, and days that took the path of the day before.
                    var taken=new int[ways];               // Days each path was taken.
                    for(int raw=0,last=-1;raw<span;raw++)  // last: path of the day before.
                    {
                        int way=PathOf(Contracts.DaySeed(raw*7919,id==RegionId.IceStrait?TripWeather.Freezing:TripWeather.Rough));
                        taken[way]++;if(way==last)same++;
                        last=way;
                    }
                    foreach(int n in taken)Check(MathF.Abs(n*ways/(float)span-1)<.1f,$"{id}: paths taken {string.Join(", ",taken)}");
                    Check(MathF.Abs(same*ways/(float)span-1)<.1f,$"{id}: the same path as the day before on {same} of {span} days");
                }
                // These three keep the one path they had.
                foreach(var (id,point,slant) in new[]{(RegionId.GullInlet,V.Zero,0f),(RegionId.BellBank,new V(650,0,364),.4f),(RegionId.NoioBay,V.Zero,0f)})
                {
                    var paths=Region.Of(id).Squalls;
                    Check(paths.Length==1 && paths[0].Point==point && paths[0].Slant==slant,"Squalls moved at "+id);
                }
            }
            finally{Region.Use(RegionId.GullInlet);}
        }
        // Lies at p from minute 3 to 18 of 300 rough days. The rest of a day goes on the way out and home.
        // days: days tried. wet: days with real rain there. struck: days with the big wave.
        static (int days,int wet,int struck) RoughDays(V p)
        {
            int days=0,wet=0,struck=0;
            for(int raw=0;raw<300;raw++,days++)
            {
                int seed=Contracts.DaySeed(raw*7919,TripWeather.Rough);
                int until=Danger.Start(seed).Until; // Ticks from casting off until the middle passes its path's Point.
                float rain=0;bool wave=false;      // The most rain so far, 0 to 1, and whether the wave has struck.
                for(int tick=9000;tick<54000;tick+=100)
                {
                    var cell=new StormFront(seed,until-tick);
                    rain=MathF.Max(rain,cell.Rain(p));wave|=cell.Dangerous(p);
                }
                if(rain>.3f)wet++;
                if(wave)struck++;
            }
            return (days,wet,struck);
        }
        static void FrontShelter()
        {
            int west=0,east=0,quiet=0;
            for(int seed=-100;seed<100;seed++)
            {
                var cell=new StormFront(seed,0);
                if(!cell.Active){quiet++;continue;}
                if(cell.Speed<0)east++;else west++;
                Check(cell.X>=208 && cell.X<=256 && cell.Z>=180 && cell.Z<=220,"Front dimensions");
                Check(!cell.Dangerous(Harbor.Berth) && cell.Swell(Harbor.Berth)==0,"Unsafe berth");
                var down=V.UnitX*MathF.Sign(cell.Speed)*30;
                var shelf=new V(77,0,-16);
                Check(cell.Exposure(shelf+down)<.45f && cell.Exposure(shelf-down)>.9f,"Wind shadow");
                var trail=cell.Center-V.UnitX*(1.4f*cell.X*MathF.Sign(cell.Speed));
                Check(cell.Rain(trail)==0 && cell.Swell(trail)>0,"No residual swell");
            }
            // Holding at the berth produces no countdown.
            var lee=new StormFront(StormFront.PracticeSeed,0);
            var idle=Course(Harbor.Berth,V.Zero);
            Check(float.IsPositiveInfinity(lee.Eta(idle)),"Berth warning");
            Check(east>50 && west>50 && quiet>20 && quiet<60,"Forecast variation");
        }
    }
}
