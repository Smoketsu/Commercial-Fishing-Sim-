using System;
using System.Linq;
using Minnow.Heron;
using Q=System.Numerics.Quaternion;
using V=System.Numerics.Vector3;

namespace Minnow
{
    // The kraken's attack on the Blue Heron: the clock, the suckers, the throw and what it costs. See Docs/Kraken.md.
    public static partial class Scenarios
    {
        const float open=30; // Depth of the made-up sea in these tests, metres.
        // A Blue Heron with this many players at sea in open water, and the kraken on its way up. f: where she lies.
        static Watch Grabbed(int players,out Frame f)
        {
            var w=new Watch{Bed=p=>open};
            for(int i=1;i<=players;i++)w.Join((ulong)i);
            w.Reset();                                         // Fits the working deck.
            w.Risk.Practice(false);w.Risk.Until=-3000;         // Danger is on, without a squall.
            f=Hull(new V(300,0,900));
            Check(w.CallKraken(f),"It did not come");
            return w;
        }
        // Runs ticks with the boat still at f. inputs: what everybody presses, by crew slot.
        static void Lie(Watch w,Frame f,int ticks,Command[] inputs=null)
        {
            for(int t=0;t<ticks;t++)w.Tick(inputs ?? new Command[6],f,f,sea);
        }
        static void KrakenPlaces()=>OnHeron(()=>
        {
            var deck=Walk(Deck.Landing,false);
            for(int arm=0;arm<Kraken.Most;arm++)
            {
                var spots=deck.Keys.Select(c=>new V(c.x*cell,0,c.z*cell)).Where(p=>V.Distance(p,Kraken.Stand(arm))<=Kraken.Reach).ToList();
                Check(spots.Count*cell*cell>.5f,"Little room to pry at arm "+arm+": "+spots.Count*cell*cell+" m2");
                for(int other=0;other<arm;other++)Check(V.Distance(Kraken.Stand(arm),Kraken.Stand(other))>2*Kraken.Reach,"Arms "+arm+" and "+other+" share a place");
            }
        });
        static void KrakenLetsGo()=>OnHeron(()=>
        {
            foreach(int players in new[]{1,2,3,4,6})
            {
                var w=Grabbed(players,out var f);
                Lie(w,f,Kraken.Warning-1);
                Check(w.Kraken.Stage==KrakenStage.Warning && w.Blows.Hits.Count==0,"It grabbed before the warning was over");
                Lie(w,f,1);
                var (arms,each)=Kraken.Size(players);
                Check(w.Kraken.Stage==KrakenStage.Grip && w.Kraken.Suckers==arms*each,"Wrong arms for "+players);
                // Everybody runs to an arm and pries there until it is off. A run of 3 seconds comes first, and again at every change.
                int ticks=0;var goal=new int[6];var walk=new int[6]; // goal: arm of each player. walk: ticks they still run.
                for(int i=0;i<6;i++){goal[i]=-1;walk[i]=150;}
                while(w.Kraken.Stage==KrakenStage.Grip && ticks++<4000)
                {
                    var keys=new Command[6];
                    for(int i=0;i<players;i++)
                    {
                        if(goal[i]<0 || w.Kraken[goal[i]].Left==0)
                        {
                            goal[i]=Enumerable.Range(0,Kraken.Most).Select(a=>(i+a)%Kraken.Most).FirstOrDefault(a=>w.Kraken[a].Left>0);
                            walk[i]=150;
                        }
                        if(walk[i]>0){walk[i]--;continue;}
                        w.Crew[i].Board(Kraken.Stand(goal[i])+V.UnitX*(goal[i]==1?.1f:-.1f));
                        keys[i]=new Command{Seq=ticks,Keys=Buttons.Reel};
                    }
                    Lie(w,f,1,keys);
                }
                Check(w.Kraken.Stage==KrakenStage.Leaving && ticks>900 && ticks<2600,players+" players needed "+ticks*Motor.Dt+" s"); // Some time to spare, and never a walkover.
                Check(w.Risk.Water.Holes==(ticks>Kraken.NextLeak?3:ticks>Kraken.FirstLeak?1:0),"Wrong leaks after "+ticks);
                Check(w.Blows.Hits.Count==arms && w.Blows.Hits.All(h=>h.Groove>0),"Wrong dents");
                Lie(w,f,Kraken.Sinking);
                Check(w.Kraken.Stage==KrakenStage.Over && w.Kraken.Busy,"It did not leave");
                Lie(w,f,Kraken.Calm);
                Check(!w.Kraken.Busy,"The quiet time never ends");
            }
        });
        static void KrakenSuckers()=>OnHeron(()=>
        {
            var w=Grabbed(1,out var f);
            Lie(w,f,Kraken.Warning);
            var pry=new Command[6];pry[0]=new Command{Seq=1,Keys=Buttons.Reel};
            w.Crew[0].Board(new V(0,0,-2.5f));Lie(w,f,200,pry);
            Check(w.Kraken.Suckers==12 && w.Kraken.Prying==0,"Pried out of reach");
            w.Crew[0].Board(Kraken.Stand(0));Lie(w,f,Kraken.Pop-1,pry);
            Check(w.Kraken.A.Left==6 && w.Kraken.A.Pried==Kraken.Pop-1 && w.Kraken.Prying==1,"Work is not counted");
            Lie(w,f,Kraken.Pop/2+1);
            Check(w.Kraken.A.Left==6 && w.Kraken.A.Pried==0,"A sucker left half done did not stick again");
            Lie(w,f,Kraken.Pop,pry);
            Check(w.Kraken.A.Left==5 && w.Kraken.A.Pried==0,"The sucker did not come off");
            // Sailing off during the warning is free.
            w=Grabbed(1,out f);
            for(int t=0;t<700;t++){var next=Hull(f.Origin+V.UnitZ*.1f,5);w.Tick(new Command[6],f,next,sea);f=next;}
            Check(w.Kraken.Stage==KrakenStage.Over && !w.Kraken.Busy && w.Blows.Hits.Count==0,"It followed her");
            // Only the Blue Heron, and not on top of other trouble.
            w=new Watch{Bed=p=>open};w.Join(1);w.Risk.Enabled=1;w.Risk.Water.Holes=1;
            Check(!w.CallKraken(f),"It came to a leaking boat");
            Deck.Use(Boat.TinMinnow);w=new Watch{Bed=p=>open};w.Join(1);
            Check(!w.CallKraken(f),"It came to Tin Minnow");
        });
        static void KrakenThrow()=>OnHeron(()=>
        {
            var w=Grabbed(4,out var f);
            var plant=w.Ship.Plant;
            Lie(w,f,Kraken.Warning+Kraken.Hold-1);
            Check(w.Kraken.Stage==KrakenStage.Grip && w.Risk.Water.Holes==3 && w.Risk.End==Loss.None && w.Risk.Water.Total==Kraken.Brim,"Not held to the end");
            plant.NetPhase=2;w.Ship.Trawl.On=true;w.Throttle=1;
            w.Crew[0].Board(new V(2.5f,0,-6));                 // Holds Q.
            w.Crew[1].Board(new V(2.5f,0,-3));                 // Doesn't.
            w.Crew[2].Board(HeronHull.Pilot);w.Crew[2].Mode=Mode.Helm;w.Pilot=3;
            w.Crew[3].Board(HeronHull.Service);                // In the hold, not holding on.
            var keys=new Command[6];keys[0]=new Command{Seq=1,Keys=Buttons.Brace};
            Lie(w,f,1,keys);
            Check(w.Kraken.Stage==KrakenStage.Lift && w.Throttle==0 && plant.NetPhase==0 && w.Risk.Water.Total==0,"Not lifted");
            Check(MathF.Abs(w.Kraken.Far-Kraken.Farthest)<.01f,"Thrown "+w.Kraken.Far+" m");
            // The hull follows the path, as Vessel.Carry makes it.
            V from=f.Origin,end=V.Zero;float highest=0,fastest=0;int ticks=0;
            Frame At(float t){var (place,turn)=w.Kraken.Path(t);return new Frame(place,turn,w.Kraken.Speed(t),V.Zero,place);}
            while(w.Kraken.Carries && ticks++<1000)
            {
                var next=At(w.Kraken.Aloft);
                float turned=2*MathF.Acos(Math.Clamp(MathF.Abs(Q.Dot(f.Rotation,next.Rotation)),0,1))/Motor.Dt; // Radians a second.
                Check(turned<1.6f,"Turns at "+turned+" rad/s, more than the hull may");
                Check(V.Distance(f.Origin,next.Origin)<1.6f,"A jump of "+V.Distance(f.Origin,next.Origin)+" m in one tick");
                highest=MathF.Max(highest,next.Origin.Y);fastest=MathF.Max(fastest,next.Velocity.Length());
                w.Tick(keys,f,next,sea);f=next;
            }
            Check(ticks==Kraken.Lift+Kraken.Flight,"Took "+ticks+" ticks");
            end=f.Origin;
            Check(MathF.Abs(Inlet.Range(from,end)-Kraken.Farthest)<2 && highest>80 && highest<150 && fastest<75,"Flew "+Inlet.Range(from,end)+" m, "+highest+" m high, at "+fastest+" m/s");
            Check(f.Direction(V.UnitY).Y>.999f && MathF.Abs(end.Y-HeronHull.Float)<2,"Landed at "+end.Y+" m, leaning "+f.Direction(V.UnitY).Y);
            Check(w.Crew[0].Mode==Mode.Deck && w.Crew[2].Mode==Mode.Helm && w.Pilot==3 && w.Crew[3].Mode==Mode.Down,"Those who held on are "+w.Crew[0].Mode+", "+w.Crew[2].Mode+" and "+w.Crew[3].Mode);
            Check(w.Crew[1].Mode is Mode.Air or Mode.Swim,"Who let go is "+w.Crew[1].Mode);
            Check(w.Risk.Water.Holes==3 && w.Blows.Hits.Count==6 && w.Blows.Hits.Count(h=>h.Groove==0)==3,"Wrong damage");
            f=Hull(end);Lie(w,f,150,keys);
            float off=Inlet.Range(w.Crew[1].Pos,end);          // Metres from the boat.
            Check(w.Crew[1].Mode==Mode.Swim && off>8 && off<60,"Who let go is "+w.Crew[1].Mode+" "+off+" m off");
            Lie(w,f,Danger.Exposure+10,keys);
            Check(w.Crew[1].Mode==Mode.Deck,"Not back on deck after the usual time");
            Check(w.Kraken.Busy && !w.Kraken.Here,"No quiet time after the throw");
            w.Reset();Check(w.Kraken.Stage==KrakenStage.Away,"It outlived the trip");
        });
        // The throw ends in deep open water wherever she is, in every region.
        static void KrakenLandings()
        {
            Deck.Use(Boat.BlueHeron);
            try
            {
                foreach(var region in Region.All)
                {
                    Region.Use(region.Id);
                    int tried=0,shorter=0;                     // Places she could be, and those from which it throws less than all the way.
                    for(float x=-1500;x<=1500;x+=250)for(float z=-1500;z<=1500;z+=250)
                    {
                        var f=Hull(new V(x,0,z));
                        var w=new Watch();w.Join(1);
                        if(Soundings.Depth(f.Origin)<Kraken.Deep || Region.Coast!=null && Region.Coast(f.Origin)<20 || Region.Bare!=null && Region.Bare(f.Origin)<20)continue;
                        tried++;
                        w.Kraken=new Kraken{Stage=KrakenStage.Grip,Left=1,From=f.Origin,A=new KrakenArm{Left=1}};
                        w.Tick(new Command[6],f,f,sea);
                        Check(w.Kraken.Stage==KrakenStage.Lift,"Not lifted");
                        V land=f.Origin+w.Kraken.Way*w.Kraken.Far;
                        if(w.Kraken.Far<Kraken.Farthest)shorter++;
                        Check(w.Kraken.Far>=150,region.Name+": thrown only "+w.Kraken.Far+" m from "+f.Origin);
                        for(int i=0;i<24;i++)
                        {
                            var p=land+new V(MathF.Sin(i*MathF.PI/12),0,MathF.Cos(i*MathF.PI/12))*20;
                            Check(Soundings.Depth(p)>Shoals.Draft+2,region.Name+": lands in "+Soundings.Depth(p)+" m at "+p);
                        }
                    }
                    Check(tried>5,region.Name+": only "+tried+" places tried");
                    Check(shorter<=tried/4,region.Name+": "+shorter+" of "+tried+" throws fall short");
                }
            }
            finally{Region.Use(RegionId.GullInlet);Deck.Use(Boat.TinMinnow);}
        }
        // Loose crates are lost, those behind a closed gate and their books stay.
        static void KrakenCrates()=>OnHeron(()=>
        {
            var w=Grabbed(1,out var f);
            var plant=w.Ship.Plant;
            plant.Loose[3]=new FreeBox{On=true,Y=HeronDeck.Floor};
            Lie(w,f,Kraken.Warning+Kraken.Hold);
            Check(w.Kraken.Stage==KrakenStage.Lift && !plant.Loose.Any(b=>b.On),"Loose crates stayed");
        });
        // The one line about it in each stage.
        static void KrakenWords()
        {
            string Say(KrakenStage stage,float seconds,int suckers=0,bool safe=false)
            {
                var lines=new DangerLines();lines.Kraken(stage,seconds,suckers,safe,1);
                string text=lines.Count==0?"":lines.At(0).Text;
                Check(text.Split(new[]{' '},StringSplitOptions.RemoveEmptyEntries).Length<=9,"Too long: "+text); // 8 words, and one for the key.
                return text;
            }
            Check(Say(KrakenStage.Away,0)=="" && Say(KrakenStage.Over,9)=="","Words without a kraken");
            Check(Say(KrakenStage.Warning,24.2f)=="Something below in 25s: move away","Warning");
            Check(Say(KrakenStage.Grip,9.5f,7)=="Kraken: pop 7 suckers in 10s" && Say(KrakenStage.Grip,1,1)=="Kraken: pop one sucker in 1s","Grip");
            Check(PromptLine.HasKeys(PromptLine.Read(Say(KrakenStage.Lift,3))) && !PromptLine.HasKeys(PromptLine.Read(Say(KrakenStage.Flight,3,0,true))),"Q is only for those who don't hold on");
        }
        static void KrakenGrooves()
        {
            // A groove is long, narrow and deeper with every press, and it survives the trip to a guest.
            var blows=new HullBlows();
            var push=-V.UnitX;                                 // Into the starboard side.
            HullDent Dent()
            {
                var plate=new HullSkin{Parts=new[]{new System.Collections.Generic.List<int>{0,1,2,0,2,3}}};
                foreach(var p in new[]{new V(3.4f,-2,-9),new V(3.4f,1,-9),new V(3.4f,1,9),new V(3.4f,-2,9)}){plate.Points.Add(p);plate.Normals.Add(V.UnitX);plate.Uv.Add(default);}
                return HullDent.Bend(blows.Hits,new[]{plate})[0];
            }
            Check(blows.Add(new HullHit(new V(3.45f,-.3f,0),push,Kraken.First,Kraken.Groove)),"No groove");
            float first=Dent().Depth;
            for(int i=0;i<(Kraken.Hold-1)/Kraken.Squeeze;i++)blows.Add(new HullHit(new V(3.45f,-.3f,0),push,Kraken.More,Kraken.Groove));
            var dent=Dent();
            Check(blows.Hits.Count==1 && first>.12f && first<.2f && dent.Depth>.35f && dent.Depth<.44f,"Groove goes from "+first+" to "+dent.Depth+" m");
            Check(MathF.Abs(dent.Along.Y)>.99f && dent.Sink(dent.Middle+V.UnitY)>.05f && dent.Sink(dent.Middle+V.UnitZ)<.02f,"The groove does not run up the side");
            var copy=HullBlows.Read(blows.Write(7),out int epoch);
            Check(copy!=null && epoch==7 && copy.Hits[0].Groove==Kraken.Groove && copy.Hits[0].Energy==blows.Hits[0].Energy,"The guest sees another dent");
        }
    }
}
