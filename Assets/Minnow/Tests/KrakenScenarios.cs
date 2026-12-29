using System;
using System.Linq;
using Minnow.Heron;
using Chore=Minnow.Heron.Job;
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
        // The hull where the kraken has it now, as Vessel.Carry makes it.
        static Frame OnPath(Kraken k)
        {
            var (place,turn)=k.Path(k.Aloft);
            return new Frame(place,turn,k.Speed(k.Aloft),V.Zero,place);
        }
        static void KrakenPlaces()=>OnHeron(()=>
        {
            var deck=Walk(Deck.Landing,false);
            var k=new Kraken{Stage=KrakenStage.Grip};
            for(int i=0;i<Kraken.Most;i++)k[i]=new KrakenPatch{Left=1};
            for(int i=0;i<Kraken.Most;i++)
            {
                var spots=deck.Keys.Select(c=>new V(c.x*cell,0,c.z*cell)).Where(p=>k.At(p)==i).ToList(); // Those nearer to another patch don't count.
                Check(spots.Count*cell*cell>1,"Little room to pry at patch "+i+": "+spots.Count*cell*cell+" m2");
            }
            Check(k.At(Kraken.Stand(2)+V.UnitY*HeronDeck.Floor)<0,"Pried from the hold");
            k.B=default;Check(k.At(Kraken.Stand(1)+V.UnitX*.5f)==2,"A patch without suckers hides the next one");
        });
        static void KrakenLetsGo()=>OnHeron(()=>
        {
            // Where a player pries at each patch: the spot nearest its middle that can be walked to.
            var k=new Kraken{Stage=KrakenStage.Grip};
            for(int i=0;i<Kraken.Most;i++)k[i]=new KrakenPatch{Left=1};
            var clear=Walk(Deck.Landing,false).Keys.Select(c=>new V(c.x*cell,0,c.z*cell)).ToList();
            var spots=Enumerable.Range(0,Kraken.Most).Select(i=>clear.Where(p=>k.At(p)==i).OrderBy(p=>V.Distance(p,Kraken.Stand(i))).First()).ToArray();
            foreach(int players in new[]{1,2,3,4,6})
            {
                var w=Grabbed(players,out var f);
                Lie(w,f,Kraken.Warning-1);
                Check(w.Kraken.Stage==KrakenStage.Warning && w.Blows.Hits.Count==0,"It grabbed before the warning was over");
                Lie(w,f,1);
                var (patches,each)=Kraken.Size(players);
                Check(w.Kraken.Stage==KrakenStage.Grip && w.Kraken.Suckers==patches*each,"Wrong suckers for "+players);
                // Everybody runs to a patch and pries there until it is off. A run of 3 seconds comes first, and again at every change.
                int ticks=0;var goal=new int[6];var walk=new int[6]; // goal: patch of each player. walk: ticks they still run.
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
                        w.Crew[i].Board(spots[goal[i]]);
                        keys[i]=new Command{Seq=ticks,Keys=Buttons.Reel};
                    }
                    Lie(w,f,1,keys);
                }
                Check(w.Kraken.Stage==KrakenStage.Leaving && ticks>900 && ticks<2600,players+" players needed "+ticks*Motor.Dt+" s"); // Some time to spare, and never a walkover.
                Check(w.Risk.Water.Holes==(ticks>Kraken.NextLeak?3:ticks>Kraken.FirstLeak?1:0),"Wrong leaks after "+ticks);
                Check(w.Blows.Hits.Count==2 && w.Blows.Hits.All(h=>h.Groove>0),"Wrong dents");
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
            // Only the Blue Heron, not on top of other trouble, not again in the quiet time, and only where it can throw her into deep water.
            w=new Watch{Bed=p=>open};w.Join(1);w.Risk.Enabled=1;w.Risk.Water.Holes=1;
            Check(!w.CallKraken(f),"It came to a leaking boat");
            w.Risk.Water.Holes=0;w.Risk.Until=5000;
            Check(!w.CallKraken(f),"It came with a squall 100 seconds away");
            w.Risk.Until=-3000;w.Kraken=new Kraken{Stage=KrakenStage.Over,Left=9};
            Check(!w.CallKraken(f),"It came in the quiet time");
            w.Kraken.Left=0;w.Bed=p=>Kraken.Deep-1;
            Check(!w.CallKraken(f),"It came where she can't be thrown");
            w.Bed=p=>open;Check(w.CallKraken(f),"It stays away without a reason");
            // Driven into shallow water in the warning, she isn't thrown either.
            w=Grabbed(1,out f);w.Bed=p=>Kraken.Deep-1;
            Lie(w,f,Kraken.Warning+Kraken.Hold);
            Check(w.Kraken.Stage==KrakenStage.Leaving,"No deep water, and it is "+w.Kraken.Stage);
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
            Check(ticks==Kraken.Lift+Kraken.Flight+1,"Took "+ticks+" ticks");
            end=f.Origin;
            Check(MathF.Abs(Inlet.Range(from,end)-Kraken.Farthest)<.1f && highest>80 && highest<150 && fastest<75,"Flew "+Inlet.Range(from,end)+" m, "+highest+" m high, at "+fastest+" m/s");
            Check(Kraken.Sight>MathF.Sqrt((highest+6)*6378100/2),"The sea ends below the horizon"); // 6: the highest eyes on deck. 6378100: radius of the sky's round earth. Both in metres.
            Check(f.Direction(V.UnitY).Y>.999f && MathF.Abs(end.Y-HeronHull.Float)<.05f,"Landed at "+end.Y+" m, leaning "+f.Direction(V.UnitY).Y);
            Check(w.Crew[0].Mode==Mode.Deck && w.Crew[2].Mode==Mode.Helm && w.Pilot==3 && w.Crew[3].Mode==Mode.Down,"Those who held on are "+w.Crew[0].Mode+", "+w.Crew[2].Mode+" and "+w.Crew[3].Mode);
            Check(w.Crew[1].Mode is Mode.Air or Mode.Swim,"Who let go is "+w.Crew[1].Mode);
            Check(w.Risk.Water.Holes==3 && w.Blows.Hits.Count==5 && w.Blows.Hits.Count(h=>h.Groove==0)==3,"Wrong damage");
            f=Hull(end);Lie(w,f,150,keys);
            float off=Inlet.Range(w.Crew[1].Pos,end);          // Metres from the boat.
            Check(w.Crew[1].Mode==Mode.Swim && off>8 && off<60,"Who let go is "+w.Crew[1].Mode+" "+off+" m off");
            Lie(w,f,Danger.Exposure+10,keys);
            Check(w.Crew[1].Mode==Mode.Deck,"Not back on deck after the usual time");
            Check(w.Kraken.Busy && !w.Kraken.Here,"No quiet time after the throw");
            w.Reset();Check(w.Kraken.Stage==KrakenStage.Away,"It outlived the trip");
        });
        // One player who does nothing at all is thrown, comes back, and still has time to close the seams.
        static void KrakenAlone()=>OnHeron(()=>
        {
            var w=Grabbed(1,out var f);
            w.Crew[0].Board(new V(2.5f,0,-6));
            int back=0;                                        // Ticks from the landing until they are on deck again.
            bool flew=false,swam=false;                        // Whether they were seen in the air and in the water.
            for(int t=0;t<Kraken.Warning+Kraken.Hold+Kraken.Lift+Kraken.Flight+1+Kraken.Calm;t++)
            {
                var next=f;                                    // The hull after this tick. It follows the path, as Vessel.Carry makes it.
                if(w.Kraken.Carries)next=OnPath(w.Kraken);
                else if(f.Velocity!=V.Zero)next=Hull(f.Origin); // Down again, and still.
                w.Tick(new Command[6],f,next,sea);f=next;
                flew|=w.Crew[0].Mode==Mode.Air;swam|=flew && w.Crew[0].Mode==Mode.Swim;
                Check(w.Risk.End==Loss.None,"She sank after "+t+" ticks, "+w.Kraken.Stage);
                if(w.Kraken.Stage==KrakenStage.Over && w.Crew[0].Mode!=Mode.Deck)back++;
            }
            Check(flew && swam && back>1700 && back<2000 && w.Crew[0].Mode==Mode.Deck,"Back after "+back+" ticks, "+w.Crew[0].Mode);
            Check(!w.Kraken.Busy && w.Risk.Water.Holes==3 && w.Risk.Water.Total<=Kraken.Brim+4,"Water "+w.Risk.Water.Total);
            Lie(w,f,2000);
            Check(w.Risk.End==Loss.Flood,"Nobody patches her, and she never sinks");
        });
        // The button that pries does nothing else, until it is pressed again.
        static void KrakenButton()=>OnHeron(()=>
        {
            var w=Grabbed(1,out var f);
            Lie(w,f,Kraken.Warning);
            var spot=new V(-1.4f,0,-4.7f);                     // In reach of the patch at the port rail and of the sorting table.
            var keys=new Command[6];
            bool Works(){keys[0].Seq++;Lie(w,f,1,keys);return w.Ship.Plant.Crew[0].Input.Has(Buttons.Reel);} // One tick. The gear on deck sees the button.
            w.Crew[0].Board(spot);keys[0].Keys=Buttons.Reel;
            Check(!Works() && w.Kraken.Prying==1 && keys[0].Has(Buttons.Reel),"The table takes the button too");
            w.Kraken.B=default;                                // That patch is off.
            Check(!Works() && w.Kraken.Prying==0,"The table takes the button when the patch is gone");
            w.Crew[0].Board(new V(0,0,-2.5f));Check(!Works(),"The button works again elsewhere");
            keys[0].Keys=0;Works();keys[0].Keys=Buttons.Reel;
            Check(Works(),"A new press does nothing");
            // Walking into reach with the button down, just before the last sucker comes off: the table or the arm has it, never both.
            w.Kraken.B=new KrakenPatch{Left=1,Pried=Kraken.Pop-1};w.Crew[0].Board(new V(-1.34f,0,-3.09f));
            keys[0]=new Command{Seq=keys[0].Seq,Z=-1,Keys=Buttons.Reel};
            Check(Works() && w.Kraken.Prying==0 && w.Kraken.At(w.Crew[0].Pos)==1,"Both have the button, or they didn't walk into reach");
            w.Kraken.B.Pried=Kraken.Pop-1;                     // It slipped back while nobody pried.
            Check(!Works() && w.Kraken.Prying==1 && w.Kraken.B.Left==0 && !Works(),"The arm doesn't take the button over");
            w.Reset();w.Crew[0].Board(spot);Check(Works(),"It keeps the button on a new trip");
        });
        // Nothing goes from a flying boat into the sea, and nobody stays on a line behind her.
        static void KrakenAloft()=>OnHeron(()=>
        {
            var t=new HeronTrip(5);var w=t.W;
            w.Bed=p=>open;
            var ahead=Hull(t.Hull.Origin,Ski.Least+2);         // Fast enough for a skier.
            Ski.Start(ref w.Crew[4],ahead);
            V rider=w.Crew[4].World(ahead);
            w.Kraken=new Kraken{Stage=KrakenStage.Grip,Left=1,From=t.Hull.Origin,A=new KrakenPatch{Left=1}};
            w.Tick(t.Inputs,ahead,ahead,sea);
            Check(w.Kraken.Stage==KrakenStage.Lift && w.Crew[4].Mode==Mode.Swim && V.Distance(rider,w.Crew[4].Pos)<3 && w.Crew[4].Progress==0,"The skier is "+w.Crew[4].Mode);
            w.Crew[0].Board(Deck.Pilot);w.Crew[0].Mode=Mode.Helm;w.Pilot=1;
            t.Stand(2,.3f,1.45f);
            w.Crew[2].Board(new V(2.8f,0,-6.6f));              // At the board for the skis.
            w.Line=new Ring{State=RingMode.Held,User=4};w.Crew[3].Board(new V(1.9f,0,-7.5f));
            void Try(ActionKey board)                          // board: skis or a lure.
            {
                w.Act(0,ActionKey.DropAnchor,ahead);w.Act(2,board,ahead);w.Act(3,ActionKey.Throw,ahead);
            }
            Try(ActionKey.Use);Check(w.Crew[2].Mode==Mode.Deck,"Off the boat in the air: "+w.Crew[2].Mode);
            Try(ActionKey.Trail);Check(w.Anchored==AnchorState.Up,"The anchor drops in the air");
            t.Run(1);                                          // Lies still, as in the lift, so that the winch would run.
            Check(w.Kraken.Carries && !t.Do(2,Chore.Net),"The net goes out in the air");
            Check(w.Crew[2].Mode==Mode.Deck,"Off the boat in the air: "+w.Crew[2].Mode);
            Check(w.Line.State==RingMode.Held,"The ring is thrown in the air");
            w.Kraken=default;
            Check(t.Do(2,Chore.Net),"The net stays in when she floats");
            Try(ActionKey.Trail);Check(w.Crew[2].Mode==Mode.Trail,"No lure when she floats");
            w.Crew[2].Board(w.Crew[2].Pos);Try(ActionKey.Use);
            Check(w.Anchored==AnchorState.Dropping && w.Crew[2].Mode==Mode.Ski && w.Line.State==RingMode.Flying,"Something stays refused when she floats");
            w.Kraken=new Kraken{Stage=KrakenStage.Lift,Left=9};w.Tick(t.Inputs,ahead,ahead,sea);
            Check(w.Anchored==AnchorState.Up,"The anchor holds her in the air");
        });
        // She isn't thrown while the bottom or the launch holds her, because either would pull her back.
        static void KrakenGrounded()=>OnHeron(()=>
        {
            var w=Grabbed(1,out var f);
            w.DigIn(f.Origin);Lie(w,f,1);
            Check(w.Kraken.Stage==KrakenStage.Over && !w.Kraken.Busy && w.Blows.Hits.Count==0,"Dug in, and it still comes");
            foreach(bool tow in new[]{false,true})
            {
                w=Grabbed(1,out f);Lie(w,f,Kraken.Warning+Kraken.Hold-1);
                if(tow)w.Tug.Stage=TowStage.Tying;else w.DigIn(f.Origin);
                Lie(w,f,1);
                Check(w.Kraken.Stage==KrakenStage.Leaving,(tow?"On the line":"Dug in")+", and it is "+w.Kraken.Stage);
            }
            // She only rests on a shoal, and it lifts her in the tick before the launch would begin to tie on. The launch goes home.
            w=Grabbed(1,out f);Lie(w,f,Kraken.Warning);
            V shoal=f.Origin;w.Bed=p=>Inlet.Range(p,shoal)<30?1:open; // One metre of water within 30 m of her.
            Lie(w,f,300);
            Check(w.Stuck==250 && !w.Held && w.Kraken.Stage==KrakenStage.Grip,"She doesn't rest on the shoal");
            Check(w.Safety(1,SafetyAction.CallTow,w.Crew[0].Revision,f),"No launch comes");
            bool near=false;                                   // The launch ties on in the second tick from now, if she still lies there.
            for(int t=0;t<6000 && !near;t++)
            {
                w.Kraken.Left=100;Lie(w,f,1);                  // It holds her as long as the launch needs.
                var ahead=w.Tug;                               // A copy that runs two ticks ahead.
                ahead.Step(f,false,w.Bottom);near=ahead.Stage==TowStage.Backing;
                ahead.Step(f,false,w.Bottom);near&=ahead.Stage==TowStage.Tying;
            }
            w.Kraken.Left=1;Lie(w,f,1);
            Check(near && w.Kraken.Stage==KrakenStage.Lift && w.Tug.Stage==TowStage.Backing && w.Stuck>0,"The launch is "+w.Tug.Stage+", the kraken "+w.Kraken.Stage);
            for(int t=0;t<Kraken.Lift+Kraken.Flight+500;t++)
            {
                var next=w.Kraken.Carries?OnPath(w.Kraken):Hull(f.Origin);
                w.Tick(new Command[6],f,next,sea);f=next;
                Check(w.Tug.Stage is TowStage.Leaving or TowStage.None && w.Tug.Pull(f)==V.Zero && !w.Held,"The launch is "+w.Tug.Stage+" after "+t+" ticks");
            }
            Check(w.Kraken.Stage==KrakenStage.Over && Inlet.Range(f.Origin,shoal)>400,"Not thrown");
        });
        // The junk hook and the lure don't stay in the sea when she is lifted. Junk that is aboard stays.
        static void KrakenLines()=>OnHeron(()=>
        {
            foreach(var phase in new[]{JunkPhase.Thrown,JunkPhase.Hooked,JunkPhase.Aboard})
            {
                var w=Grabbed(1,out var f);
                Lie(w,f,Kraken.Warning+Kraken.Hold-1);
                w.Junk=new Junk{Phase=phase,Kept=3,User=1,Left=200,Rope=9};
                Trail.Begin(ref w.Crew[0],0,f);
                Lie(w,f,1);
                Check(w.Kraken.Stage==KrakenStage.Lift && w.Junk.Kept==3 && w.Junk.Phase==(phase==JunkPhase.Aboard?phase:JunkPhase.None),phase+" became "+w.Junk.Phase);
                Check(w.Crew[0].Mode==Mode.Deck,"The lure is still out");
            }
        });
        // A moving squall whose middle she is thrown through does nothing to her, and is over then.
        static void KrakenSquall()=>OnHeron(()=>
        {
            foreach(bool aloft in new[]{false,true})
            {
                var w=Grabbed(1,out var f);w.Kraken=default;
                w.Fishing.TripSeed=Enumerable.Range(1,99).First(n=>new StormFront(n,0).Active);
                w.Risk=Danger.Start(w.Fishing.TripSeed);w.Risk.Until=0;
                f=Hull(w.Risk.Plan(w.Fishing.TripSeed).Center+V.UnitX*20,7);
                w.Crew[0].Board(new V(2.5f,0,-6));w.Throttle=1;
                var keys=new Command[6];keys[0]=new Command{Seq=1,Keys=Buttons.Brace};
                if(aloft)w.Kraken=new Kraken{Stage=KrakenStage.Flight,Left=300,From=f.Origin,Turn=f.Rotation,Way=V.UnitZ,Far=450};
                w.Box.Mode=ToteMode.Deck;w.Box.Velocity=V.Zero;
                Lie(w,f,1,keys);
                Check(w.Risk.HitNow && w.Risk.Spent,"No squall here");
                Check(w.Box.Velocity.Length()>2!=aloft && (!aloft || w.Risk.Water.Holes==0),(aloft?"Hit in the air":"Not hit on the water")+", tote at "+w.Box.Velocity.Length()+" m/s");
            }
        });
        // Who comes aboard during the flight gets a moment to take hold, and a short silence on the line isn't letting go.
        static void KrakenNewcomers()=>OnHeron(()=>
        {
            var w=Grabbed(3,out var f);
            w.Kraken=new Kraken{Stage=KrakenStage.Flight,Left=400,From=f.Origin,Turn=f.Rotation,Way=V.UnitZ,Far=450};
            var keys=new Command[6];
            var rail=new V(2.5f,0,-6);                         // On deck, outside.
            void Press(int i,Buttons held)=>keys[i]=new Command{Seq=keys[i].Seq+1,Keys=held};
            w.Crew[0].Board(rail);w.Crew[1].Board(new V(2.5f,0,-3));
            w.Crew[2].Mode=Mode.Swim;w.Crew[2].Pos=f.World(new V(9,-1,0));w.Crew[2].Exposed=(ushort)(w.ExposureLimit(2)-20);
            Press(0,Buttons.Brace);Press(1,Buttons.Brace);Lie(w,f,1,keys);
            keys[0]=default;                                   // Nothing comes from them any more. The other one lets go.
            Press(1,0);Lie(w,f,1,keys);
            Check(w.Crew[0].Mode==Mode.Deck && w.Crew[1].Mode==Mode.Air,"Silent is "+w.Crew[0].Mode+", let go is "+w.Crew[1].Mode);
            Lie(w,f,Kraken.Lost-2,keys);Check(w.Crew[0].Mode==Mode.Deck,"Thrown after a short silence");
            Lie(w,f,2,keys);Check(w.Crew[0].Mode==Mode.Air,"A lost player holds on for good");
            int a=w.Join(11),b=w.Join(12);
            w.Crew[a].Board(rail);w.Crew[b].Board(new V(2.5f,0,-3));
            Lie(w,f,Kraken.Welcome-1,keys);
            Check(w.Crew[a].Mode==Mode.Deck && w.Crew[b].Mode==Mode.Deck,"Thrown as they joined");
            Press(a,Buttons.Brace);Lie(w,f,2,keys);
            Check(w.Crew[a].Mode==Mode.Deck && w.Crew[b].Mode==Mode.Air,"Who took hold is "+w.Crew[a].Mode+", who didn't is "+w.Crew[b].Mode);
            Check(w.Crew[2].Mode==Mode.Swim,"Put back on a flying boat");
            while(w.Kraken.Carries)Lie(w,f,1,keys);
            Lie(w,f,1,keys);Check(w.Crew[2].Mode==Mode.Deck,"Not put back after the landing");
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
                        // shallow: a place where the kraken can't be called or she can hardly float. She may drift there in the grip.
                        bool shallow=Soundings.Depth(f.Origin)<Kraken.Deep || Region.Coast!=null && Region.Coast(f.Origin)<20 || Region.Bare!=null && Region.Bare(f.Origin)<20;
                        if(!shallow)tried++;
                        w.Kraken=new Kraken{Stage=KrakenStage.Grip,Left=1,From=f.Origin,A=new KrakenPatch{Left=1}};
                        w.Tick(new Command[6],f,f,sea);
                        if(shallow && w.Kraken.Stage==KrakenStage.Leaving)continue; // No safe place in reach.
                        Check(w.Kraken.Stage==KrakenStage.Lift,"Not lifted");
                        V land=f.Origin+w.Kraken.Way*w.Kraken.Far;
                        if(!shallow && w.Kraken.Far<Kraken.Farthest)shorter++;
                        Check(w.Kraken.Far>=(shallow?Kraken.Step:150),region.Name+": thrown only "+w.Kraken.Far+" m from "+f.Origin);
                        Check(Inlet.Range(land,Harbor.Berth)>=Kraken.Berth,region.Name+": lands at the pier");
                        for(int i=0;i<8;i++)
                        {
                            var p=land+new V(MathF.Sin(i*MathF.PI/4),0,MathF.Cos(i*MathF.PI/4))*Kraken.Room;
                            Check(Soundings.Depth(p)>=Kraken.Deep,region.Name+": lands in "+Soundings.Depth(p)+" m at "+p);
                        }
                    }
                    if(region.Id==RegionId.GullInlet){var w=new Watch();w.Join(1);Check(w.CallKraken(Hull(V.Zero)),"It can't be called where a practice starts");}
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
            // A groove is longer than wide and deeper with every press, and it survives the trip to a guest.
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
            Check(MathF.Abs(dent.Along.Y)>.99f && dent.Sink(dent.Middle+V.UnitY*1.2f)>.05f && dent.Sink(dent.Middle+V.UnitZ*1.2f)<.02f,"The groove does not run up the side");
            var copy=HullBlows.Read(blows.Write(7),out int epoch);
            Check(copy!=null && epoch==7 && copy.Hits[0].Groove==Kraken.Groove && copy.Hits[0].Energy==blows.Hits[0].Energy,"The guest sees another dent");
        }
    }
}
