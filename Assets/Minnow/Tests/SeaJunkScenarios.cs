using System;
using V=System.Numerics.Vector3;
using Q=System.Numerics.Quaternion;

namespace Minnow
{
    // Sea junk: it comes by, a hook catches it, pulling in the calm brings it aboard, and prying opens it.
    public static partial class Scenarios
    {
        static Frame Cruise(Frame f,float speed)=>new Frame(f.Origin+V.UnitZ*speed*Motor.Dt,Q.Identity,V.UnitZ*speed,V.Zero,f.Centre+V.UnitZ*speed*Motor.Dt);
        // One host tick of sea junk at this boat speed, m/s.
        static void Drift(Watch w,ref Frame f,float speed,int ticks=1)
        {
            for(int t=0;t<ticks;t++){var was=f;f=Cruise(f,speed);w.StepJunk(was,f,sea);}
        }
        // The garden gnome: off the roof, thrown, caught, dropped, lost at sea, and always back.
        static void GnomeThrown()=>OnBoats(()=>
        {
            var w=new Watch();w.Join(1);w.Join(2);
            var f=OpenSea;
            void Face(int i,V at){V d=at-w.Crew[i].Pos;w.Crew[i].Yaw=MathF.Atan2(d.X,d.Z)*57.29578f;w.Crew[i].Pitch=-MathF.Atan2(d.Y-1.6f,Fishery.Flat(d).Length())*57.29578f;}
            // Two places on open deck, 3 to 4 m apart with nothing between them. The first can also see the roof.
            V top=SeaJunk.Shelf(GnomeToss.Roof)+V.UnitY*.45f;V a=default,b=default;bool found=false;
            bool Stand(V q)=>Deck.Supported(q) && !Deck.Indoors(q) && !Deck.Blocked(q,1.78f,0,.5f) && MathF.Abs(Deck.Floor(q))<.01f && Deck.Nearby(q,Mode.Deck,0)==Fixture.None;
            for(float x=-Deck.Width/2+.5f;x<Deck.Width/2 && !found;x+=.3f)for(float z=-Deck.Length/2+.5f;z<Deck.Length/2 && !found;z+=.3f)
            {
                a=new V(x,0,z);if(!Stand(a) || V.Distance(a+V.UnitY*1.6f,top)>=GnomeToss.High)continue;
                for(int k=0;k<24 && !found;k++)
                {
                    float turn=k*MathF.PI/12;b=a+new V(MathF.Sin(turn),0,MathF.Cos(turn))*3.4f;
                    found=Stand(b);
                    for(int q=1;q<12;q++)found&=!Deck.Blocked(V.Lerp(a,b,q/12f)+V.UnitY*.5f,1.6f,0,.35f);
                }
            }
            Check(found,"room to throw on "+Deck.Boat);
            w.Crew[0].Board(a);w.Crew[1].Board(b);
            Face(0,top);
            Check(!w.ActGnome(1,JunkAct.Take,f),"no gnome yet");
            w.StartJunk(1<<GnomeToss.Roof,1);
            w.Crew[0].Yaw+=90;Check(!w.ActGnome(1,JunkAct.Take,f),"not without looking at it");w.Crew[0].Yaw-=90;
            void Grab(){w.StartJunk(1<<GnomeToss.Roof,1);w.Crew[0].Hands=HandPose.Idle;w.Crew[0].Board(a);w.Crew[1].Board(b);w.Crew[1].Protected=0;Face(0,top);
                Check(w.ActGnome(1,JunkAct.Take,f) && w.Gnome.Body.Owner==1 && w.Crew[0].Hands==HandPose.Gnome,"off the roof of "+Deck.Boat);}
            Grab();
            Check(!w.ActGnome(2,JunkAct.Take,f) && !w.ActGnome(2,JunkAct.Toss,f),"it is in somebody's hands");
            Drift(w,ref f,5,20);Check(w.Gnome.Body.Mode==ToteMode.Held,"carried");
            // Thrown at a mate who looks away.
            bool Throw(float yaw)
            {
                w.Crew[1].Yaw=yaw;Face(0,b+V.UnitY*1.1f);
                return w.ActGnome(1,JunkAct.Toss,f);
            }
            V d=b-a;float away=MathF.Atan2(d.X,d.Z)*57.29578f;
            Check(Throw(away) && w.Crew[0].Hands==HandPose.Idle,"thrown");
            Drift(w,ref f,5,60);
            Check(w.Gnome.Hits==1 && w.Gnome.Struck==2 && w.Crew[1].Mode==Mode.Down,$"down goes the mate on {Deck.Boat}: {w.Crew[1].Mode} at {b}, thrown from {a}, gnome {w.Gnome.Body.Mode} {w.Gnome.Body.Point}");
            Drift(w,ref f,5,100);Check(w.Gnome.Body.Mode!=ToteMode.Flight && w.Gnome.Hits==1,"it hits once");
            // Facing it and pressing the key in time, they catch it. Pressing too early, or with their back to it, they do not.
            Grab();Throw(away+180);Drift(w,ref f,5,3);
            Check(w.ActGnome(2,JunkAct.Take,f),"reaches out");Drift(w,ref f,5,60);
            Check(w.Gnome.Body.Owner==2 && w.Crew[1].Mode==Mode.Deck,"caught");
            w.Act(1,ActionKey.Drop,f);Drift(w,ref f,5,60);
            Check(w.Gnome.Body.Mode==ToteMode.Deck && w.Crew[1].Hands==HandPose.Idle,"put down");
            Check(w.ActGnome(2,JunkAct.Take,f)==V.Distance(w.Gnome.Body.Point,b)<GnomeToss.Near,"and up again");
            Grab();Throw(away);Drift(w,ref f,5,3);w.ActGnome(2,JunkAct.Take,f);Drift(w,ref f,5,60);
            Check(w.Crew[1].Mode==Mode.Down,"not with their back to it");
            // With pranks off, or braced, it is only a bump.
            Grab();w.SetPranks(false);Throw(away);Drift(w,ref f,5,60);w.SetPranks(true);
            Check(w.Gnome.Struck==2 && w.Crew[1].Mode==Mode.Deck,"no pranks, no fall");
            // Overboard, it is back on the roof soon. Whoever holds it and falls lets go.
            Grab();w.Gnome.Body.Release(f,V.Zero);w.Crew[0].Hands=HandPose.Idle;
            w.Gnome.Body.Point=f.World(new V(Deck.Width/2+3,2,0));
            Drift(w,ref f,5,60);Check(w.Gnome.Body.Mode==ToteMode.Floating,"in the sea "+w.Gnome.Body.Mode);
            Drift(w,ref f,5,150);
            Check(w.Gnome.Out==0 && (w.Junk.Kept>>GnomeToss.Roof&1)==1,"home again "+w.Gnome.Body.Mode);
            Grab();w.Crew[0].KnockDown();Drift(w,ref f,5,2);
            Check(w.Gnome.Body.Mode!=ToteMode.Held && w.Gnome.Body.Owner==0,"lets go");
            Grab();w.Leave(1);w.Join(1);Drift(w,ref f,5,3);Check(w.Gnome.Body.Owner==0,"left the game");
        });
        // The disco ball: switched from the deck, the same beat for everybody, and moves in time.
        static void DiscoParty()=>OnBoats(()=>
        {
            var w=new Watch();w.Join(1);w.Join(2);
            var f=OpenSea;
            // Somewhere on open deck to look up at a find from.
            void Look(int prize)
            {
                V top=SeaJunk.Shelf(prize)+V.UnitY*.45f;
                for(float z=Deck.Length/2;z>-Deck.Length/2;z-=.25f)
                {
                    V q=new V(top.X,0,z);if(z>top.Z-1 || !Deck.Supported(q) || Deck.Indoors(q) || Deck.Blocked(q,1.78f,0))continue;
                    w.Crew[0].Board(q);V d=top-q;
                    w.Crew[0].Yaw=MathF.Atan2(d.X,d.Z)*57.29578f;w.Crew[0].Pitch=-MathF.Atan2(d.Y-1.6f,Fishery.Flat(d).Length())*57.29578f;return;
                }
            }
            w.StartJunk(1<<GnomeToss.Roof,1);Look(Disco.Roof);
            Check(!w.SwitchParty(1,f),"no ball yet");
            w.StartJunk(1<<GnomeToss.Roof|1<<Disco.Roof,1);
            Check(!GnomeToss.Offer(w.Gnome,w.Junk,w.Crew[0],f,true) && w.SwitchParty(1,f) && w.Party.On==1,"music on "+Deck.Boat);
            Check(!w.SwitchParty(1,f),"the switch does not chatter");
            Look(GnomeToss.Roof);Check(GnomeToss.Offer(w.Gnome,w.Junk,w.Crew[0],f,true),"the gnome is still within reach");
            Check(GnomeToss.Meant(w.Gnome,w.Crew[0],f),"looking right at it comes before the job at hand");
            for(float x=-Deck.Width/2;x<Deck.Width/2;x+=.25f)for(float z=-Deck.Length/2;z<Deck.Length/2;z+=.25f) // A level look never takes E from a job.
            {
                V q=new V(x,0,z);if(!Deck.Supported(q))continue;
                var s=w.Crew[0];s.Board(q);s.Pitch=0;V d=SeaJunk.Shelf(GnomeToss.Roof)-q;s.Yaw=MathF.Atan2(d.X,d.Z)*57.29578f;
                Check(!GnomeToss.Meant(w.Gnome,s,f),"level look at "+q+" on "+Deck.Boat);
            }
            Drift(w,ref f,5,50);Check(w.Party.Since==50,"in time "+w.Party.Since);
            Check(w.Dance(2,(int)DanceMove.Flip) && w.Party.Move(1)==DanceMove.Flip && w.Party.Move(0)==DanceMove.Miss,"a flip");
            byte step=w.Party.Step(1);
            Check(!w.Dance(2,1) && !w.Dance(2,9) && !w.Dance(7,1),"not twice at once, and no strangers");
            Drift(w,ref f,5,Disco.Again);Check(w.Dance(2,(int)DanceMove.Flip) && w.Party.Step(1)!=step,"the same move again is news");
            for(int n=0;n<40;n++){Drift(w,ref f,5,Disco.Again);w.Dance(1,n%5);w.Dance(2,2);Check(w.Party.Move(0)==(DanceMove)(n%5) && w.Party.Move(1)==DanceMove.Point,"places keep apart");}
            w.Crew[1].KnockDown();Drift(w,ref f,5,Disco.Again);Check(!w.Dance(2,1),"not flat on their back");
            Look(Disco.Roof);Check(w.SwitchParty(1,f) && w.Party.On==0 && !w.Dance(1,1),"music off");
            Check(Disco.OnBeat(0) && Disco.OnBeat(3.6f) && Disco.OnBeat(15.95f) && !Disco.OnBeat(.25f) && !Disco.OnBeat(7.75f),"the beat");
            Check(Disco.Next(1)==DanceMove.Clap && Disco.Next(7)==DanceMove.Flip && Disco.Next(8)==DanceMove.Clap,"the routine");
        });
        // The button marked DO NOT PRESS on the Northbound's bridge.
        static void RavePressed()
        {
            // The lamps brighten at most twice in any second, also where the tune starts over, and with fewer flashes never.
            float Turn(float a,float b){float d=MathF.Abs(a-b);return MathF.Min(d,1-d);} // Between two places on the wheel of colours.
            float At(int n)=>n%(16*50)/50f;            // Seconds into the tune at step n, of which there are 50 a second.
            var flashes=new System.Collections.Generic.Queue<int>(); // Steps of the last second in which the light grew or the colour jumped.
            int most=0;                                  // Most of them in one second.
            for(int n=1;n<=2*16*50;n++)                  // Twice through the tune.
            {
                float now=At(n),was=At(n-1);
                if(Rave.Glow(now,false)>Rave.Glow(was,false)+.01f || Rave.Shade(now,false)!=Rave.Shade(was,false))flashes.Enqueue(n);
                while(flashes.Count>0 && flashes.Peek()<=n-50)flashes.Dequeue();
                most=Math.Max(most,flashes.Count);
                Check(Rave.Glow(now,false) is >=Rave.Low and <=1 && Rave.Glow(now,true)==Rave.Glow(was,true) && Turn(Rave.Shade(now,true),Rave.Shade(was,true))<.01f,"steady at "+now);
            }
            Check(most==2,most+" flashes in one second");
            OnNorthbound(()=>
            {
                var w=new Watch();w.Join(1);w.Join(2);var f=OpenSea;
                // feet: where to stand, looking at the button from there. turn: degrees that they look past it.
                void Face(V feet,float turn=0)
                {
                    V d=Rave.Button-feet;w.Crew[0].Board(feet);
                    w.Crew[0].Yaw=MathF.Atan2(d.X,d.Z)*57.29578f+turn;w.Crew[0].Pitch=-MathF.Atan2(d.Y-1.6f,Fishery.Flat(d).Length())*57.29578f;
                }
                V beside=new V(2.35f,NorthboundHull.RaveBox.Y-.82f,NorthboundHull.RaveBox.Z);
                Check(Deck.Supported(beside) && !Deck.Blocked(beside,1.78f,0),"room to stand");
                foreach(var (feet,turn,why) in new[]{(beside,60f,"looking away"),(beside-V.UnitX*1.6f,0f,"across the bridge"),(beside-V.UnitY*NorthboundHull.RaveBox.Y,0f,"the deck below")})
                {
                    Face(feet,turn);Check(!w.PressRave(1,f),why);
                }
                Face(beside);w.StartJunk(0,1); // Nothing on the roof yet, so there is no disco ball.
                Check(!w.PressRave(3,f) && w.PressRave(1,f) && w.Party.On==Rave.On && w.Party.User==1,"pressed");
                Check(!w.PressRave(1,f),"the button does not chatter");
                Drift(w,ref f,5,50);Check(w.Party.On==Rave.On && w.Party.Since==50 && w.Dance(2,1),"everybody dances "+w.Party.Since);
                Check(w.PressRave(1,f) && w.Party.On==0 && !w.Dance(1,1),"and stops");
                w.StartJunk(1<<Disco.Roof,1);w.Party=new Party{On=1};Drift(w,ref f,5,50);
                Check(w.PressRave(1,f) && w.Party.On==Rave.On && w.Party.Since==0,"it takes over from the disco ball");
                w.Crew[0].KnockDown();Drift(w,ref f,5,50);Check(!w.PressRave(1,f),"not flat on their back");
            });
            var other=new Watch();other.Join(1);other.Crew[0].Board(Rave.Button-V.UnitY*1.6f-V.UnitX*.5f);other.Crew[0].Yaw=90;
            Check(!other.PressRave(1,OpenSea),"only on the Northbound");
        }
        // On a guest's screen a bad connection must not blink the party on and off.
        static void PartyStalls()
        {
            var gate=new PartyGate();var on=new Party{On=Rave.On};
            bool shown=false;int starts=0;               // Whether it showed in the last frame, and how often it came on.
            // seconds: how long. fresh: whether news from the host comes in. At 50 frames a second.
            void Run(float seconds,bool fresh)
            {
                for(int n=0;n<seconds*50;n++)
                {
                    gate.Step(fresh,.02f);bool now=gate.Show(on).On!=0;
                    Check(fresh || !now,"off at once in a break");
                    if(now && !shown)starts++;
                    shown=now;
                }
            }
            Run(3,true);Check(shown && starts==1,"on after steady news");
            for(int k=0;k<40;k++){Run(.1f,false);Run(.4f,true);}
            Check(!shown && starts==1,"a stall every half second keeps it off, "+starts);
            Run(PartyGate.Settle-.6f,true);Check(!shown,"not back too early");
            Run(.5f,true);Check(shown && starts==2,"back once the news is steady");
            for(int k=0;k<10;k++){Run(.1f,false);Run(2.5f,true);}
            Check(starts==12,"and never twice in two seconds, "+starts);
            Run(.1f,false);on=default;Run(3,true);Check(!shown && starts==12,"somebody stopped it during the break");
        }
        // The trophy goes to the heaviest catch of the day, from a rod, the ski, the lure or the flamingo.
        static void TrophyWon()
        {
            var w=new Watch();for(ulong id=1;id<4;id++)w.Join(id);
            var f=Under(5);w.StartJunk(31,7);
            Check(w.Cup.User==0 && !w.Claim(9,CatchKind.Rod),"nobody yet, and no strangers");
            // Whoever lands the heavier one has it. A lighter one changes nothing.
            ushort best=0;ulong who=0;int changes=0;
            for(int n=0;n<60;n++)
            {
                ulong id=(ulong)(n%3+1);bool won=w.Claim(id,(CatchKind)(n%3));
                Check(won==(w.Cup.Best>best),"only a heavier one wins");
                if(won){Check(w.Cup.User==id,"goes to who caught it");best=w.Cup.Best;who=id;changes++;}
                else Check(w.Cup.User==who && w.Cup.Best==best,"stays");
            }
            Check(changes>1 && best<=85,$"{changes} changes, {w.Cup.Words}");
            Check(w.Claim(2,CatchKind.Shark) && w.Cup.Best>=320 && !w.Claim(1,CatchKind.Rod),"a shark beats every fish");
            for(double luck=0;luck<=1;luck+=.05)foreach(CatchKind k in Enum.GetValues(typeof(CatchKind)))Check(Cup.Weigh(k,luck) is >=5 and <=1150,"weight");
            // It comes off the lure and the ski by itself, once for each catch.
            w.StartJunk(31,7);
            var post=Array.Find(Deck.Stations,x=>x.Kind==Fixture.Board).Point;
            w.Crew[0].Board(post);w.Act(0,ActionKey.Trail,f);
            while(Trail.Prize(w.Crew[0])!=Haul.Fish)w.Crew[0].Recovery++;
            w.Crew[0].MissingGrip=Trail.Home;w.Crew[0].SignalTicks=Trail.Fly;
            Drift(w,ref f,5);Check(w.Cup.User==1 && w.Cup.Kind==CatchKind.Lure,"off the lure "+w.Cup.User);
            best=w.Cup.Best;Drift(w,ref f,5,60);Check(w.Cup.Best==best,"weighed once");
            w.Crew[1].Mode=Mode.Ski;for(int n=0;n<40;n++){w.Crew[1].Lift++;Drift(w,ref f,5);}
            Check(w.Cup.User==2 && w.Cup.Kind==CatchKind.Grab,"off the ski");
            w.Leave(2);Drift(w,ref f,5);Check(w.Cup.User==0 && w.Cup.Best>0,"back on the roof when they leave");
            w.StartJunk(31,8);Check(w.Cup.Best==0,"a new day");
        }
        static void JunkAboard()=>OnBoats(()=>
        {
            var w=new Watch();w.Join(1);w.Join(2);
            var f=OpenSea;
            w.StartJunk(0,5);
            Drift(w,ref f,0,SeaJunk.First*2);
            Check(w.Junk.Phase==JunkPhase.None,"nothing comes to a boat that lies still");
            Drift(w,ref f,6,SeaJunk.First);
            Check(w.Junk.Phase==JunkPhase.Adrift && w.Junk.Spotter==0,"junk ahead "+w.Junk.Phase);
            // Looking at it marks it for everybody.
            V feet=Array.Find(Deck.Stations,x=>x.Kind==Fixture.Board).Point; // Open deck near the stern.
            w.Crew[1].Board(feet);w.Crew[0].Yaw=180;     // The other one looks back.
            for(int t=0;t<400 && w.Junk.Spotter==0;t++)
            {
                V to=f.Local(w.Junk.Point)-feet;
                w.Crew[1].Yaw=MathF.Atan2(to.X,to.Z)*57.29578f;w.Crew[1].Pitch=0;
                Drift(w,ref f,6);
            }
            Check(w.Junk.Spotter==2,"spotted by whoever looks "+w.Junk.Spotter);
            // Within reach, one aimed throw hooks it, from any open deck beside the rail.
            V stand=default;
            for(float x=Deck.Width/2-.7f;x>0 && stand==default;x-=.2f)for(float z=Deck.Length*.4f;z>-Deck.Length/2 && stand==default;z-=.25f)
            {
                V q=new V(x,0,z);
                if(Deck.Supported(q) && !Deck.Blocked(q,1.6f,0) && !Deck.Indoors(q) && Deck.Nearby(q,Mode.Deck,0)==Fixture.None)stand=q;
            }
            Check(stand!=default,"room at the rail");
            w.Crew[1].Board(stand);
            w.Junk.Point=f.World(new V(Deck.Width/2+6,0,stand.Z));w.Junk.Point.Y=0;
            Check(!w.ActJunk(2,JunkAct.Tug,w.Junk.Number,f) && !w.ActJunk(2,JunkAct.Throw,w.Junk.Number-1,f),"nothing to pull yet");
            w.Crew[1].Yaw=-90;
            Check(w.ActJunk(2,JunkAct.Throw,w.Junk.Number,f),"throw");
            Drift(w,ref f,0,200);
            Check(w.Junk.Phase==JunkPhase.Adrift,"thrown the wrong way, it misses "+w.Junk.Phase);
            bool hooked=false;                           // Some angle between low and high must catch it.
            for(int up=-30;up<=45 && !hooked;up+=5)
            {
                w.Crew[1].Yaw=90;w.Crew[1].Pitch=-up;
                Check(w.ActJunk(2,JunkAct.Throw,w.Junk.Number,f),"throw again");
                for(int t=0;t<200 && w.Junk.Phase==JunkPhase.Thrown;t++)Drift(w,ref f,0);
                hooked=w.Junk.Phase==JunkPhase.Hooked;
            }
            Check(hooked,"an aimed hook catches");
            // Too fast, the rope runs out. Slow, it does not.
            float rope=w.Junk.Rope;
            Drift(w,ref f,7,50);Check(w.Junk.Rope>rope+1,"a fast boat costs rope");
            rope=w.Junk.Rope;Drift(w,ref f,3,50);Check(w.Junk.Rope==rope,"a slow one does not");
            Check(V.Distance(w.Junk.Point,w.Junk.Rail)<rope+3,"on the rope");
            // Pulling only in the calm brings it aboard without a slip.
            w.Crew[1].Board(w.Junk.Rail-V.UnitX*.6f);
            for(int t=0;t<4000 && w.Junk.Phase==JunkPhase.Hooked;t++)
            {
                if(w.Junk.Diving==0)w.ActJunk(2,JunkAct.Tug,w.Junk.Number,f);
                Drift(w,ref f,3);
            }
            Check(w.Junk.Phase==JunkPhase.Aboard && w.Junk.Slips==0,"aboard "+w.Junk.Phase);
            Check(Deck.Supported(w.Junk.Point) && !Deck.Blocked(w.Junk.Point,.9f,0,.2f),"stands on open deck");
            foreach(var s in w.Crew)Check(s.Id==0 || V.Distance(s.Pos,w.Junk.Point)>SeaJunk.Room-.01f,"on somebody's feet "+w.Junk.Point);
            // The same all along both rails, with the thrower right at the rail or in the middle.
            foreach(int side in new[]{-1,1})for(float z=-Deck.Length/2+1;z<Deck.Length*.4f;z+=.5f)for(float x=.4f;x<Deck.Width/2;x+=.4f)
            {
                V q=new V(side*(Deck.Width/2-x),0,z);if(!Deck.Supported(q))continue;q.Y=Deck.Floor(q);
                if(Deck.Blocked(q,1.6f,0) || Deck.Indoors(q) || MathF.Abs(q.Y)>.5f)continue;
                w.Crew[1].Board(q);
                w.Junk=new Junk{Phase=JunkPhase.Hooked,Number=w.Junk.Number,Rail=new V(side*(Deck.Width/2-.1f),q.Y,z),Point=new V(side*(Deck.Width/2+1),-1,z),Rope=1,Left=50};
                w.StepJunk(f,f,sea);
                float room=V.Distance(q,w.Junk.Point);V b=w.Junk.Point;
                Check(w.Junk.Phase==JunkPhase.Aboard && room>SeaJunk.Room-.01f,"lands clear of "+q+" at "+b);
                Check(Fishery.Flat(b-w.Box.Point).Length()>SeaJunk.Room-.01f,$"in the fish crate {b} from {q}, crate {w.Box.Point}");
                Check(Fishery.Flat(b-new V(side*-.4f,0,0)-w.Box.Point).Length()>SeaJunk.Room-.01f,$"the lid opens on the fish crate {b} from {q}, crate {w.Box.Point}");
                Check(V.Distance(b,w.Junk.Rail)<4.5f && Deck.Supported(b) && !Deck.Blocked(b,1.6f,0) && !Deck.Indoors(b),$"lands on open deck {b} from {q}, rail {w.Junk.Rail}, {Deck.Supported(b)} {!Deck.Blocked(b,1.6f,0)} {!Deck.Indoors(b)}");
            }
            Check(w.Junk.Prize==default,"nobody knows what is in it");
            w.Crew[1].Board(w.Junk.Point);
            for(int t=0;t<400 && w.Junk.Phase==JunkPhase.Aboard;t++){w.ActJunk(2,JunkAct.Pry,w.Junk.Number,f);Drift(w,ref f,3);}
            Check(w.Junk.Phase==JunkPhase.Opened,"open");
            Check((int)w.Junk.Prize>=SeaJunk.Keepers || (w.Junk.Kept>>(int)w.Junk.Prize&1)==1,"kept");
            for(int i=0;i<SeaJunk.Keepers;i++){V s=SeaJunk.Shelf(i);Check(s.Y>2 && MathF.Abs(s.X)<Deck.Width/2,"on the roof "+s);}
        });
        static void JunkPulls()
        {
            // Beside a rod both keys show. A job that uses E, or two jobs at once, keep their own words.
            Check(SeaJunk.Join("E  Pull","R  Take rod 4")=="E  Pull     R  Take rod 4" && SeaJunk.Join("E  Pull","")=="E  Pull" && SeaJunk.Join("E  Pull",null)=="E  Pull","joined prompt");
            Check(SeaJunk.Join("E  Pull","Hold is full. Return to port")=="E  Pull" && SeaJunk.Join("Wait, it is diving","R  Take rod 4")=="Wait, it is diving","plain words");
            Check(SeaJunk.Join("E  Pull","E  Open ice chest")==null && SeaJunk.Join("E  Pull","P  Start pump     T  Take patch")==null,"another job first");
            var w=new Watch();w.Join(1);
            var f=OpenSea;
            void Hook() // On the rope beside the boat, with player 1 at the rail.
            {
                w.Crew[0].Board(new V(1.6f,0,-1));
                w.Junk=new Junk{Phase=JunkPhase.Hooked,Number=3,Rail=new V(2.2f,0,-1),Point=new V(10,-.8f,-1),Rope=9,Left=100};
            }
            Hook();
            int pulls=0;for(int t=0;t<50;t++){if(w.ActJunk(1,JunkAct.Tug,3,f))pulls++;Drift(w,ref f,0);}
            Check(pulls==(50+SeaJunk.Breath-1)/SeaJunk.Breath,"mashing is no faster "+pulls);
            // Pulling against dives: a late press is forgiven, then three slips let it go. It can be hooked again.
            Hook();w.Junk.Left=1;Drift(w,ref f,0);
            Check(w.Junk.Diving==1,"dives");
            Drift(w,ref f,0,10);Check(w.ActJunk(1,JunkAct.Tug,3,f) && w.Junk.Slips==0,"forgiven");
            for(int t=0;t<2000 && w.Junk.Phase==JunkPhase.Hooked;t++){if(w.Junk.Diving==1)w.ActJunk(1,JunkAct.Tug,3,f);Drift(w,ref f,0);}
            Check(w.Junk.Phase==JunkPhase.Adrift,"three slips");
            // Racing away with it on the rope loses it.
            Hook();Drift(w,ref f,8,1200);Check(w.Junk.Phase==JunkPhase.None,"lost");
            // Over many pieces everything comes out, the roof fills, and each piece ends by itself.
            var seen=new int[8];w.StartJunk(0,11);
            for(int n=0;n<200;n++)
            {
                w.Junk.Phase=JunkPhase.None;f=OpenSea;
                Drift(w,ref f,6,SeaJunk.Rest+SeaJunk.First);
                if(w.Junk.Phase!=JunkPhase.Adrift)continue;
                w.Junk.Phase=JunkPhase.Aboard;w.Junk.Point=new V(1,0,-1);w.Junk.Left=SeaJunk.Dry;w.Junk.Hits=SeaJunk.Lid-1;
                w.Crew[0].Board(w.Junk.Point);Drift(w,ref f,0,SeaJunk.Breath);
                Check(w.ActJunk(1,JunkAct.Pry,w.Junk.Number,f),"open one");
                seen[(int)w.Junk.Prize]++;
                Check((w.Crew[0].Mode==Mode.Down)==(w.Junk.Prize==JunkPrize.Glove),"only the glove hits");
                if(w.Junk.Prize==JunkPrize.Smaller){Drift(w,ref f,0,101);Check(w.Junk.Phase==JunkPhase.Aboard && w.Junk.Small==1,"a box in a box");}
                Drift(w,ref f,0,SeaJunk.Dry+SeaJunk.Show);
                Check(w.Junk.Phase==JunkPhase.None,"over");
            }
            Check(w.Junk.Kept==31 && Array.TrueForAll(seen,x=>x>0),"everything turns up "+string.Join(",",seen));
        }
    }
}
