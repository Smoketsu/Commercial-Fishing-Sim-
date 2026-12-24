using System;
using System.Collections.Generic;
using Q=System.Numerics.Quaternion;
using V=System.Numerics.Vector3;

namespace Minnow
{
    // Water skiing behind the boat. What matters most: a guest feels their own ride without being pulled back by the host.
    public static partial class Scenarios
    {
        // A boat on flat water at speed m/s. turn: how fast she turns, radians a second. Starts far from any land.
        static Frame Towing(Frame f,float speed,float turn)
        {
            var course=V.Normalize(Fishery.Flat(f.Direction(V.UnitZ)))*speed;
            return new Frame(f.Origin,f.Rotation,course,new V(0,turn,0),f.Centre).Advance(Motor.Dt);
        }
        static Frame OpenSea=>new Frame(new V(0,.8f,0),Q.Identity,new V(0,0,6),V.Zero,new V(0,.8f,0));
        static void OnBoats(Action run)
        {
            try{foreach(var b in new[]{Boat.TinMinnow,Boat.BlueHeron,Boat.Northbound}){Deck.Use(b);run();}}
            finally{Deck.Use(Boat.TinMinnow);}
        }
        static V BoardSpot=>Array.Find(Deck.Stations,x=>x.Kind==Fixture.Board).Point;

        static void SkiRide()=>OnBoats(()=>
        {
            var w=new Watch();w.Join(1);w.Join(6); // 6 rides the shortest rope.
            var keys=new Command[6];var f=OpenSea;float speed=5;
            void Run(int ticks,float x=0,Buttons press=0)
            {
                for(int i=0;i<ticks;i++)
                {
                    keys[1]=new Command{Seq=1,X=x,Keys=i==0?press:0};
                    var next=Towing(f,speed,0);
                    // No land in this water: the shore is tested elsewhere.
                    Motor.Step(ref w.Crew[1],keys[1],f,next,sea,0);f=next;
                }
            }
            ref var s=ref w.Crew[1];
            // The board can be reached on foot, and only a moving boat tows.
            Check(!Deck.Blocked(BoardSpot,1.78f,0) || Deck.Boat==Boat.TinMinnow,"standing room "+Deck.Boat);
            s.Board(BoardSpot+(Deck.Big?V.Zero:new V(.3f,0,.75f)));
            Check(!Deck.Blocked(s.Pos,1.78f,0) && Deck.Nearby(s.Pos,s.Mode,0)==Fixture.Board,"board station "+Deck.Boat);
            var still=new Frame(f.Origin,f.Rotation,V.Zero,V.Zero,f.Centre);
            w.Act(1,ActionKey.Use,still);Check(s.Mode==Mode.Deck,"not at rest");
            w.Act(1,ActionKey.Use,Towing(f,-speed,0));Check(s.Mode==Mode.Deck,"not astern");
            w.Act(1,ActionKey.Use,Towing(f,speed,0));Check(s.Mode==Mode.Ski,"away");
            w.Act(1,ActionKey.Use,Towing(f,speed,0));Check(s.Rescue==0,"a double press does not end the ride");
            Run(450);
            Check(!Ski.Down(s) && Ski.Paid(s) && s.Pos.Y==0 && MathF.Abs(s.Pos.X-Ski.Cleat.X)<.5f,"settles behind the boat "+s.Pos);
            // Carving swings out past the wake and comes back on its own.
            Run(200,1);Check(!Ski.Down(s) && s.Pos.X>Ski.Ridge(s.Pos.Z)+1 && s.Pos.X-Ski.Cleat.X<Ski.Length(6),"carves out "+Deck.Boat+s.Pos);
            // Letting go before touching down lands it. Holding the edge does not.
            float top=0;int flying=0;
            void Cross(bool hold)
            {
                top=0;flying=0;bool jumped=false;
                for(int i=0;i<260;i++)
                {
                    bool lip=!jumped && MathF.Abs(MathF.Abs(w.Crew[1].Pos.X)-Ski.Ridge(w.Crew[1].Pos.Z))<.4f; // On the wave now.
                    Run(1,hold || !jumped?-1:0,lip?Buttons.Jump:0);jumped|=lip;
                    if(w.Crew[1].Pos.Y>0)flying++;else if(jumped)break;
                    top=MathF.Max(top,w.Crew[1].Pos.Y);
                }
            }
            Cross(false);
            Check(top>.8f && top<2.6f && flying>35 && !Ski.Down(s),"a jump off the wake "+top+" "+flying);
            Run(200,1);Cross(true);
            Check(Ski.Down(s),"lands on an edge and falls");
            Run(20,0,Buttons.Jump);Check(Ski.Down(s),"not up at once");
            Run(60);Run(1,0,Buttons.Jump);Check(!Ski.Down(s),"up again");
            Run(150);Check(!Ski.Down(s),"stays up");
            // A boat that stops sinks the rider, then brings them home without anyone's help.
            speed=0;for(int i=0;i<900 && s.Mode!=Mode.Deck;i++)Run(1);
            Check(s.Mode==Mode.Deck && V.Distance(s.Pos,Deck.Landing)<.01f && s.Lift==0 && s.Rescue==0 && s.Recovery==0 && s.SignalTicks==0,"home "+s.Mode);
            // And they can come home whenever they like.
            speed=5;f=Towing(f,speed,0);s.Board(BoardSpot+(Deck.Big?V.Zero:new V(.3f,0,.75f)));
            w.Act(1,ActionKey.Use,f);Run(200);w.Act(1,ActionKey.Use,f);
            Run(400);Check(s.Mode==Mode.Deck,"reeled in");
            // Leaving the game in the middle of a ride leaves nobody behind.
            s.Board(BoardSpot+(Deck.Big?V.Zero:new V(.3f,0,.75f)));w.Act(1,ActionKey.Use,f);
            Check(s.Mode==Mode.Ski && w.ReleaseSeat(2).Mode==Mode.Deck,"left");
        });

        // The rubber duck off the roof: one for the whole crew, and a bounce that good timing makes higher.
        static void SkiDuck()
        {
            var w=new Watch();w.Join(1);w.Join(2);w.Join(3);var f=OpenSea;
            Ski.Start(ref w.Crew[1],f);Ski.Start(ref w.Crew[2],f);
            void Run(int i,int ticks,float x=0,Buttons press=0)
            {
                for(int k=0;k<ticks;k++)
                {
                    var next=Towing(f,6,0);
                    Motor.Step(ref w.Crew[i],new Command{Seq=1,X=x,Keys=press},f,next,sea,0);f=next;
                }
            }
            Run(1,450);
            w.Act(1,ActionKey.Duck,f);Check(w.Crew[1].Duck==0,"no duck before the crew finds one");
            w.StartJunk(1<<(int)JunkPrize.Duck,1);
            w.Act(1,ActionKey.Duck,f);w.Act(2,ActionKey.Duck,f);
            Check(Ski.OnDuck(w.Crew[1]) && !Ski.OnDuck(w.Crew[2]),"one rider has it");
            w.Act(0,ActionKey.Duck,f);Check(w.Crew[0].Duck==0,"not on deck");
            // press: how many ticks before each landing Space goes down, or -1 for never, or 0 for hammering it. Returns the highest bounce, metres.
            float Bounces(int press)
            {
                w.Crew[1].Velocity.Y=Ski.Hop;w.Crew[1].Pos.Y=0;w.Crew[1].ShoveCooldown=0;
                float top=0;
                for(int t=0;t<600;t++)
                {
                    var s=w.Crew[1];
                    float down=s.Velocity.Y+MathF.Sqrt(s.Velocity.Y*s.Velocity.Y+2*9.81f*s.Pos.Y);down/=9.81f*Motor.Dt; // Ticks until it lands.
                    bool now=press==0?t%3==0:press>0 && s.Pos.Y>0 && s.Velocity.Y<0 && down<press;
                    if(press>=0 && s.Pos.Y==0 && s.Velocity.Y==0)now=false; // It lies still: this is about bounces, not jumps.
                    Run(1,1,0,now?Buttons.Jump:0);top=MathF.Max(top,w.Crew[1].Pos.Y);
                }
                return top;
            }
            float lazy=Bounces(-1),good=Bounces(8),mash=Bounces(0);
            Check(lazy<.4f && w.Crew[1].Mode==Mode.Ski,"left alone it settles "+lazy);
            Check(good>3.5f && good<4.4f,"well timed it goes up and up "+good);
            Check(mash<good*.8f,$"hammering the key is worse: {mash} against {good}");
            // It forgives a crooked landing that throws a rider off the board, but not from the very top.
            void Drop(float speed){w.Crew[1].Recovery=0;w.Crew[1].Pos.Y=.05f;w.Crew[1].Velocity.Y=-speed;Run(1,3,1);}
            Drop(5);Check(!Ski.Down(w.Crew[1]),"a crooked landing");
            Drop(8.5f);Check(Ski.Down(w.Crew[1]) && w.Crew[1].Height>1.7f,"off it from the top");
            w.Crew[1].Recovery=0;
            w.Act(1,ActionKey.Duck,f);Check(w.Crew[1].Duck==0,"back to the board");
            w.Act(2,ActionKey.Duck,f);Check(Ski.OnDuck(w.Crew[2]),"the next one takes it");
            w.Crew[2].Board(Deck.Landing);Check(w.Crew[2].Duck==0 && !Array.Exists(w.Crew,Ski.OnDuck),"home, and the duck is back on the roof");
        }

        static void SkiFish()
        {
            // Put on the deck or the quay in the middle of a ride, a rider hands back every borrowed field.
            var moved=new Sailor{Id=1,Mode=Mode.Ski,Progress=9,Recovery=4,SignalTicks=300,Rescue=1,Lift=2,MissingGrip=3};
            moved.Board(V.Zero);
            Check(moved.Mode==Mode.Deck && moved.Progress==0 && moved.Recovery==0 && moved.SignalTicks==0 && moved.Rescue==0 && moved.Lift==0 && moved.MissingGrip==0,"moved while riding");
            var f=OpenSea;var s=new Sailor{Id=2};
            Ski.Start(ref s,f);
            int leaps=0,caught=0;bool was=false;
            for(int t=0;t<12000;t++)
            {
                bool up=Ski.Fish(s,f,out var p,out float hint);
                if(up && !was)leaps++;
                was=up;
                // Steers for the bubbles, straightens in the lane and grabs once the fish is near.
                float off=p.X-s.Pos.X;
                bool grab=up && V.Distance(p,s.Pos+V.UnitY)<2;
                Ski.Step(ref s,new Command{Seq=1,X=hint>0 || up?Math.Clamp(off,-1,1):0,Keys=grab?Buttons.Reel:0},f,f=Towing(f,6.5f,0));
                if(s.Lift>caught)caught=s.Lift;
            }
            Check(leaps>40 && caught>leaps/2 && caught<=leaps,$"a steady hand catches most fish: {caught}/{leaps}");
            // Clicking all the time from the middle does not.
            s=new Sailor{Id=2};Ski.Start(ref s,f);
            for(int t=0;t<12000;t++)Ski.Step(ref s,new Command{Seq=1,Keys=Buttons.Reel},f,f=Towing(f,6.5f,0));
            Check(s.Lift<caught*.7f,$"sitting still catches fewer: {s.Lift}");
        }

        // A guest with 120 ms each way and lost packets rides behind a boat that speeds up and weaves. They predict their own
        // ride exactly as SeaTrial does. Their place against the boat must match the host's without visible corrections.
        static void SkiPrediction()
        {
            var host=new Sailor{Id=2};var hull=OpenSea;Ski.Start(ref host,hull);
            var guest=host;var guessHull=hull;               // What the guest shows.
            var sent=new Command[4096];
            var up=new Queue<(int Due,int Seq)>();var down=new Queue<(int Due,Sailor Rider,Frame Hull)>();
            var dice=new Random(7);float worst=0,sum=0;int n=0,acked=0;
            const int delay=6;                               // Ticks each way.
            for(int t=1;t<4000;t++)
            {
                var c=sent[t]=new Command{Seq=t,X=MathF.Sin(t*.021f)>0?1:-1,Keys=t%97==0?Buttons.Jump:0};
                if(dice.NextDouble()>.03)up.Enqueue((t+delay,t));
                // Host: plays every command in order, as InputWindow does, up to the newest that arrived.
                int newest=acked;while(up.Count>0 && up.Peek().Due<=t)newest=Math.Max(newest,up.Dequeue().Seq);
                var next=Towing(hull,6+MathF.Sin(t*.01f),.35f*MathF.Sin(t*.008f));
                acked=Math.Max(acked,newest);
                if(acked>0){Ski.Step(ref host,sent[acked],hull,next);host.Ack=acked;}
                hull=next;
                if(t%2==0 && dice.NextDouble()>.03)down.Enqueue((t+delay,host,hull));
                // Guest: this tick, then any news from the host with their later commands played again.
                var ahead=guessHull.Advance(Motor.Dt);Ski.Step(ref guest,c,guessHull,ahead);guessHull=ahead;
                bool news=false;
                while(down.Count>0 && down.Peek().Due<=t)
                {
                    var (_,rider,at)=down.Dequeue();var old=guest;
                    guest=rider;guessHull=at;news=true;
                    for(int k=Math.Max(rider.Ack+1,t-24);k<=t;k++)
                    {ahead=guessHull.Advance(Motor.Dt);Ski.Step(ref guest,sent[k],guessHull,ahead);guessHull=ahead;}
                    if(t<400)continue;                       // The first seconds pay out the rope.
                    if(Ski.Down(old)==Ski.Down(guest)){float e=V.Distance(old.Pos,guest.Pos);worst=MathF.Max(worst,e);sum+=e;n++;}
                }
                if(news && guest.Mode!=Mode.Ski)throw new Exception("lost the rider");
            }
            Check(n>1000 && sum/n<.05f && worst<.65f,$"corrections stay unseen: mean {sum/n:F3} m, worst {worst:F2} m");
        }

        // Land stops a rider, and never ends up between them and the rope for long.
        static void SkiAshore()
        {
            var w=new Watch();w.Join(1);w.Join(2);var keys=new Command[6];
            var berth=Harbor.Berth;int falls=0;
            for(int k=0;k<8;k++)                             // Past the buyer's quay from eight sides.
            {
                float a=k*MathF.PI/4;var way=new V(MathF.Sin(a),0,MathF.Cos(a));
                var from=berth-way*60;from.Y=.8f;
                var f=new Frame(from,Q.CreateFromAxisAngle(V.UnitY,a),way*6,V.Zero,from);
                w.Crew[1].Board(Deck.Landing);Ski.Start(ref w.Crew[1],f);
                for(int t=0;t<900;t++)
                {
                    var next=Towing(f,6,0);keys[1]=new Command{Seq=1,X=t%200<100?1:-1};
                    w.Tick(keys,f,next,sea);f=next;
                    var s=w.Crew[1];
                    if(s.Mode!=Mode.Ski)break;
                    var p=Ski.World(f,s.Pos);
                    Check(float.IsFinite(p.X) && float.IsFinite(p.Z),"finite");
                    if(Ski.Down(s))falls++;
                }
            }
            Check(falls>0,"hitting land tips them over");
        }
    }
}
