using System;
using System.Collections.Generic;
using System.IO;
using System.Linq;
using Minnow.Heron;
using V=System.Numerics.Vector3;
using F=System.Numerics.Vector2;
using Chore=Minnow.Heron.Job;

namespace Minnow
{
    // Shrimping aboard the Blue Heron: the net along the bottom, the sorting table, and what the buyer pays.
    public static partial class Scenarios
    {
        static int FirstShrimp(HeronTrip t)=>Array.FindIndex(t.W.Grounds.Groups,g=>g.Species==ShrimpGround.Kind);
        static HeronTrip Shrimping(int seed=83) // Shrimp net fitted and in the water, nothing caught yet.
        {
            var t=new HeronTrip(2,seed);
            t.Stand(1,.3f,1.45f);t.Must(1,Chore.FitTrawl,true);t.Must(1,Chore.FitShrimp,true);
            t.Must(1,Chore.Net);t.Run(420);
            return t;
        }
        // Tows across a patch of shrimp. pace: speed in metres a second for a depth of water in metres, or null for a skipper who watches the readout.
        static void TowMud(HeronTrip t,int patch,Func<float,float> pace)
        {
            var at=t.W.Grounds.Groups[patch].Center-V.UnitZ*40;float speed=1.2f;
            t.Ship.Trawl.Shoot(Hull(at-V.UnitZ*HeronTrawl.Warp));
            while(at.Z<t.W.Grounds.Groups[patch].Center.Z+55)
            {
                var trawl=t.Ship.Trawl;
                // The readout is all this skipper knows. They change speed by a tenth of a metre a second each second.
                if(pace==null)speed=Math.Clamp(speed+(trawl.Above<1.5f?.1f:trawl.Above>2.5f?-.1f:0)*Motor.Dt,.7f,2);
                else speed=pace(Soundings.Depth(at));
                at.Z+=speed*Motor.Dt;t.Hull=Hull(at,speed);t.Run(1);
            }
        }
        // Way to look, in degrees, from feet to a place on the table.
        static Command LookAt(V feet,F at,int seq,bool down)
        {
            var d=at-new F(feet.X,feet.Z);
            return new Command{Seq=seq,Yaw=MathF.Atan2(d.X,d.Y)*57.29578f,
                Pitch=MathF.Atan2(ShrimpTable.Eye-ShrimpTable.Top-ShrimpTable.Over,d.Length())*57.29578f,Keys=down?Buttons.Reel:0};
        }
        // One person, seat who, clears the table with mouse and button alone. Returns seconds for every box on it.
        static float PickClean(HeronTrip t,out int thrown,int who=1)
        {
            t.Stand((ulong)who+1,-1.4f,5.17f);
            var table=t.Ship.Trawl.Table;var feet=t.W.Crew[who].Pos+V.UnitZ*HeronHull.Mid;
            thrown=0;int ticks=0,seq=0,step=0,left=table.Count;var from=F.Zero;
            for(;t.Ship.Plant.Raw>0;ticks++)
            {
                Check(ticks<30000,"the table is never clean");
                int k=Array.FindIndex(table.Strays,s=>s.On && s.Air==0);
                var cmd=LookAt(feet,new F(-2.3f,5.2f),++seq,false);
                if(k>=0)
                {
                    var s=table.Strays[k];
                    if(s.Seat==who){from.X-=2.5f*Motor.Dt;cmd=LookAt(feet,from,seq,++step<10);} // A quick swing to port, then let go.
                    else
                    {
                        from=s.At-new F(MathF.Sin(s.Yaw),MathF.Cos(s.Yaw))*.08f;step=0; // From behind.
                        cmd=LookAt(feet,from,seq,ticks%20==0);
                    }
                }
                t.Inputs[who]=cmd;t.Run(1);
                if(table.Count<left)thrown+=left-table.Count;
                left=table.Count;
            }
            t.Inputs[who]=default;
            return ticks*Motor.Dt;
        }

        static void ShrimpTow()=>OnHeron(()=>
        {
            var t=Shrimping();var trawl=t.Ship.Trawl;int first=FirstShrimp(t);
            Check(t.W.Grounds.Groups.Count(g=>g!=null && g.Species==ShrimpGround.Kind)==ShrimpGround.All.Length && t.Ship.SchoolRange>0,"grounds are stocked and shown");
            foreach(var g in ShrimpGround.All)
            {
                for(int a=0;a<360;a+=30)
                {
                    float deep=Soundings.Depth(g.Point+Soundings.Unit(a)*ShrimpGround.Radius);
                    Check(deep>14 && deep<34,"a depth she can tow at, "+deep);
                }
                Check(InletShore.Open(g.Point,true,30),"open water at "+g.Point);
            }
            // Fast lifts the net over the shrimp. Slow puts it in the mud. A skipper who watches the readout fills it.
            TowMud(t,first,_=>2);
            Check(trawl.Bag==0 && !trawl.Snagged && trawl.Above>HeronTrawl.Band,"too fast, metres off the bottom "+trawl.Above);
            Check(ShipGuide.Net(Seen(t)).Contains("Too fast"),"and the readout says so");
            TowMud(t,first,_=>.7f);
            Check(trawl.Bag==0 && trawl.Snagged && ShipGuide.Net(Seen(t)).StartsWith("Snagged"),"too slow, stuck in the mud");
            var caught=new List<int>(); // Scoops from each patch.
            for(int k=first;k<first+ShrimpGround.All.Length;k++){var day=Shrimping();TowMud(day,k,null);caught.Add(day.Ship.Trawl.Bag);}
            Console.WriteLine("      scoops from one tow of each patch: "+string.Join(", ",caught));
            Check(caught.All(n=>n>=6),"a careful skipper catches on every patch");
            Check(t.W.Grounds.Captured==0,"they still belong to the sea");
            // From the winch to the shrimp, with the mouth where the warp really leaves it: no snag while the slack runs out.
            var fresh=Shrimping();trawl=fresh.Ship.Trawl;var ground=fresh.W.Grounds.Groups[first].Center;var start=ground-V.UnitZ*60;
            fresh.Hull=Hull(start);fresh.Stand(1,.3f,1.45f);fresh.Ship.Plant.NetPhase=0;fresh.Run(1);fresh.Must(1,Chore.Net);
            float going=1.5f;int stuck=0,early=0;bool said=false; // Boat speed, ticks snagged, and ticks before the net is at its depth.
            while(start.Z<ground.Z+55)
            {
                if(trawl.Slack && fresh.Ship.Plant.NetPhase==2)
                {
                    string line=ShipGuide.Net(Seen(fresh));Check(line=="Rope slack   Tow on","while the rope is slack: "+line);said=true;
                }
                if(trawl.Deep>1)going=Math.Clamp(going+(trawl.Above<1.5f?.1f:trawl.Above>2.5f?-.1f:0)*Motor.Dt,.7f,2);else early++;
                start.Z+=going*Motor.Dt;fresh.Hull=Hull(start,going);fresh.Run(1);if(trawl.Snagged)stuck++;
            }
            Check(stuck==0 && trawl.Bag>=6 && early>500,$"a tow from the drum: {trawl.Bag} scoops, snagged {stuck} ticks, slack for {early}");
            Check(said && !trawl.Slack,"the rope runs out, and then it is tight");
            // A little too slow, it slides over the mud and still catches. The tester held 2.8 knots in 20 m of water.
            foreach(float held in new[]{1.35f,1.44f,1.6f})
            {
                var calm=Shrimping();TowMud(calm,first,_=>held);
                Check(!calm.Ship.Trawl.Snagged && calm.Ship.Trawl.Bag>=6,$"{held} m/s all the way: {calm.Ship.Trawl.Bag} scoops, {calm.Ship.Trawl.Above:F1} m up, snagged {calm.Ship.Trawl.Snagged}");
            }
            // The ordinary trawl passes over the same shrimp.
            var other=Trawling();TowMud(other,first,null);
            Check(other.Ship.Trawl.Bag==0 && !other.Ship.Trawl.Snagged,"only the shrimp net reaches them");
        });

        static void ShrimpSorting()=>OnHeron(()=>
        {
            // A box with a crab in the middle of the table. Its claws point forward.
            var t=new HeronTrip(2);var table=t.Ship.Trawl.Table;
            t.Stand(1,-1.4f,5.17f);var feet=t.W.Crew[0].Pos+V.UnitZ*HeronHull.Mid;int seq=0;
            ushort drawn=65400; // Running total the player sends, milliseconds. Starts over during the test.
            void Put(bool crab){table.Load(4,crab?1:0,crab?0:1,0);table.Strays[0].At=new F(-2.4f,5.1f);table.Strays[0].Yaw=0;}
            void Look(F at,bool down,int ticks=1){while(ticks-->0){var cmd=LookAt(feet,at,++seq,down);cmd.Drawn=drawn;t.Inputs[0]=cmd;t.Run(1);}}
            Put(true);t.Run(1);
            Check(t.Ship.Plant.Context(0)==Chore.None && ShipGuide.Hint(Seen(t),0).Contains("flick"),"no key sorts it");
            Look(new F(-2.4f,5.16f),false);Look(new F(-2.4f,5.16f),true);
            Check(table.Hurt(0) && table.Strays[0].Seat<0 && ShipGuide.Hint(Seen(t),0).StartsWith("Pinched"),"the claws pinch");
            Look(new F(-2.9f,5.6f),false,80);Check(!table.Hurt(0),"it stops hurting");
            Put(true);Look(new F(-2.4f,5.02f),false);Look(new F(-2.4f,5.02f),true,130);
            Check(table.Hurt(0) && table.Strays[0].On,"a crab held for too long pinches too");
            for(int n=0;n<90;n++){Look(table.Strays[0].At-new F(MathF.Sin(table.Strays[0].Yaw),MathF.Cos(table.Strays[0].Yaw))*.08f,true);Check(table.Strays[0].Seat<0,"the button is still down from before");}
            // Nor does a button held while looking away. Hands on a patch pick up nothing.
            Put(false);t.Inputs[0]=new Command{Seq=++seq,Keys=Buttons.Reel};t.Run(2);Look(new F(-2.4f,5.1f),true,2);Check(table.Strays[0].Seat<0,"looked away and back");
            Look(new F(-2.4f,5.1f),false);t.W.Crew[0].Patch=1;Look(new F(-2.4f,5.1f),true,2);Check(table.Strays[0].Seat<0,"busy with a patch");
            t.W.Crew[0].Patch=0;Look(new F(-2.4f,5.1f),false);
            // Somebody who leaves the crew lets go.
            Look(new F(-2.4f,5.1f),true,2);Check(table.Strays[0].Seat==0,"held");table.Leave(0);Check(table.Strays[0].Seat<0 && !table.Hurt(0),"their place is free again");
            Put(true);
            Look(new F(-2.9f,5.6f),false,80);
            // Whatever the player's height, the hand is where their crosshair meets the table.
            foreach(float eye in new[]{1.45f,1.63f,1.85f})
                foreach(float far in new[]{.4f,.9f,1.4f}) // Metres from the feet to the spot.
                {
                    float seen=MathF.Atan2(eye-ShrimpTable.Top-ShrimpTable.Over,far)*57.29578f;
                    var spot=ShrimpTable.Aim(V.Zero,0,ShrimpTable.Level(seen,eye));
                    Check(spot!=null && MathF.Abs(spot.Value.Y-far)<.002f,$"eyes at {eye} m, {far} m away");
                }
            // On a leaning boat too: the camera takes 12% of the lean, the table all of it. The crosshair's ray, followed in the world, meets the hand.
            foreach(float roll in new[]{-12f,-5f,5f,12f})
                foreach(float way in new[]{230f,270f,300f}) // Camera's yaw, degrees.
                {
                    var hull=Hull(V.Zero,0,roll);                                                   // The boat.
                    var level=System.Numerics.Quaternion.CreateFromAxisAngle(V.UnitY,hull.Heading*.017453293f); // Her heading without the lean.
                    var cam=System.Numerics.Quaternion.Slerp(level,hull.Rotation,.12f);             // The camera's horizon.
                    var aim=ShrimpTable.Turn(way,30,System.Numerics.Quaternion.Inverse(hull.Rotation)*cam);
                    var spot=ShrimpTable.Aim(V.Zero,aim.Yaw,aim.Pitch);
                    var ray=ShrimpTable.Turn(way,30,cam);                                           // The crosshair in the world.
                    var to=hull.Direction(new V(spot.Value.X,ShrimpTable.Top+ShrimpTable.Over-ShrimpTable.Eye,spot.Value.Y)); // From the eye to the hand.
                    float off=MathF.Abs(MathF.IEEERemainder(MathF.Atan2(to.X,to.Z)*57.29578f-ray.Yaw,360))+MathF.Abs(-MathF.Asin(to.Y/to.Length())*57.29578f-ray.Pitch);
                    Check(off<.05f,$"roll {roll}, yaw {way}: the hand is {off} degrees off the crosshair");
                }
            // Letting go gently leaves it on the table. A quick swing sends it over the side, from well inside the rim.
            Put(true);Look(new F(-2.4f,5.02f),false);Look(new F(-2.4f,5.02f),true,3);
            Check(table.Strays[0].Seat==0 && Seen(t).Plant.Trawl.Table.Strays[0].Seat==0,"held from behind, on every screen");
            Look(new F(-2.4f,5.02f),false,40);Check(table.Count==1,"put down again");
            Put(false);Look(new F(-2.4f,5.02f),false);Look(new F(-2.4f,5.1f),true,2);
            for(int n=1;n<8;n++)Look(new F(-2.4f-.05f*n,5.1f),true);
            Look(new F(-2.8f,5.1f),false,24);
            Check(table.Count==0,"flicked over the side");
            // Drawn at 50, 25 or 10 frames a second, a slow hand puts it down and a quick one throws it. every: ticks for each frame.
            foreach(int every in new[]{1,2,5})
                foreach(float pace in new[]{.6f,2.5f}) // Metres a second to port, let go on the way.
                {
                    Put(false);Look(new F(-2.1f,5.1f),false,10);table.Strays[0].At=new F(-2.1f,5.1f);Look(new F(-2.1f,5.1f),true,10);
                    for(int n=0;n<11;n++)Look(new F(-2.1f-pace*Motor.Dt*(n/every*every),5.1f),n<10);
                    Check(table.Strays[0].Seat<0 && table.Strays[0].Air>0==pace>1,$"{pace} m/s at {50/every} frames a second");
                }
            // The screen freezes for this many ticks, and then all of the mouse's movement comes at once. The player lets go in the next frame.
            foreach(int ticks in new[]{5,13,25}) // 0.1, 0.26 and 0.5 seconds.
                foreach(float pace in new[]{.9f,2.5f}) // Metres a second to port.
                {
                    Put(false);Look(new F(-1.95f,5.1f),false,10);table.Strays[0].At=new F(-1.95f,5.1f);Look(new F(-1.95f,5.1f),true,ticks+6);
                    var jump=LookAt(feet,new F(-1.95f-pace*Motor.Dt*ticks,5.1f),++seq,true);jump.Drawn=drawn+=(ushort)(ticks*20); // All of it in one command.
                    if(pace>1 && ticks>13)continue; // That far is past the rim.
                    t.Inputs[0]=jump;t.Run(1);
                    jump.Seq=++seq;jump.Drawn=drawn+=20;jump.Keys=0;t.Inputs[0]=jump;t.Run(1);
                    Check(table.Strays[0].Seat<0 && table.Strays[0].Air>0==pace>1,$"{pace} m/s after a frame of {ticks} ticks");
                }
            // The host freezes instead, or packets are lost, and it skips most of a guest's commands. Then the guest lets go, still moving.
            foreach(float pace in new[]{.9f,2.5f}) // Metres a second to port.
            {
                var mail=new InputWindow();int sent=0; // The guest's commands at the host, and how many there are.
                void Send(float x,bool down){var cmd=LookAt(feet,new F(x,5.1f),++sent,down);cmd.Drawn=drawn+=20;mail.Push(cmd);}
                void Tick(){var cmd=mail.Take();cmd.Seq=++seq;t.Inputs[0]=cmd;t.Run(1);}
                Put(false);table.Strays[0].At=new F(-1.95f,5.1f);
                for(int n=0;n<20;n++){Send(-1.95f,n>9);Tick();}
                Check(table.Strays[0].Seat==0,"the guest holds it");
                for(int n=1;n<=18;n++)Send(-1.95f-pace*Motor.Dt*n,n<14); // Let go at the first command that isn't skipped.
                for(int n=0;n<6;n++)Tick();
                Check(table.Strays[0].Seat<0 && table.Strays[0].Air>0==pace>1,$"{pace} m/s after the host froze");
            }
            // The boat rolls 8 degrees each way in 5 seconds and the mouse is still. The hand follows the crosshair, but letting go at any moment throws nothing.
            // Nor does the correction starting while they hold it. wait: ticks from the grab to letting go. late: the correction starts just before that.
            t.Stand(1,-.85f,4.9f);var stand=t.W.Crew[0].Pos+V.UnitZ*HeronHull.Mid;float swing=0; // Where they stand now, and how far the hand moved.
            foreach(bool late in new[]{false,true})
                for(int wait=8;wait<270;wait+=9)
                {
                    var spot=new F(-2.2f,5.55f);Put(false);t.Inputs[0]=LookAt(stand,spot,++seq,false);t.Run(1); // About 1.5 m from the feet.
                    for(int n=0;n<=wait+30 && (n<=wait || table.Strays[0].Air==0);n++)
                    {
                        var hull=Hull(V.Zero,0,8*MathF.Sin(n*Motor.Dt*2*MathF.PI/5));var cmd=LookAt(stand,spot,++seq,n<wait); // The boat, and the camera's own angles.
                        var cam=System.Numerics.Quaternion.Slerp(System.Numerics.Quaternion.Identity,hull.Rotation,.12f);
                        var aim=ShrimpTable.Turn(cmd.Yaw,cmd.Pitch,System.Numerics.Quaternion.Inverse(hull.Rotation)*cam);
                        if(!late || n>=wait-1){cmd.HandYaw=MathF.IEEERemainder(aim.Yaw-cmd.Yaw,360);cmd.HandPitch=aim.Pitch-cmd.Pitch;}
                        Check(cmd.Valid,"a command the host accepts");
                        if(n==0)table.Strays[0].At=spot;
                        t.Inputs[0]=cmd;t.Run(1);
                        if(n==0)Check(table.Strays[0].Seat==0,"held on a rolling deck");
                        if(n<wait)swing=Math.Max(swing,(table.Strays[0].At-spot).Length());
                    }
                    Check(table.Strays[0].Seat<0 && table.Strays[0].Air==0 && table.Count==1,$"the roll throws it, let go after {wait} ticks, late {late}");
                }
            Check(swing>.15f,"the hand moves with the crosshair, "+swing);
            // A step back from the table, for a short player on a level boat and an average one on a boat that leans 8 degrees. The camera's own angles
            // point past the reach there, but a real flick still throws and a gentle move still puts it down. eye: metres. lean: degrees.
            t.Stand(1,-.8f,5.17f);stand=t.W.Crew[0].Pos+V.UnitZ*HeronHull.Mid;
            foreach(var (eye,lean) in new[]{(1.47f,0f),(1.63f,8f),(1.63f,-8f)})
                foreach(float pace in new[]{.7f,2.5f}) // Metres a second to port.
                {
                    var tilted=Hull(V.Zero,0,lean).Rotation; // The deck.
                    var back=System.Numerics.Quaternion.Inverse(tilted)*System.Numerics.Quaternion.Slerp(System.Numerics.Quaternion.Identity,tilted,.12f); // Camera to deck.
                    void Sweep(F at,bool down) // One tick with the hand on at, whatever that takes of the camera.
                    {
                        var want=LookAt(stand,at,++seq,down);var d=at-new F(stand.X,stand.Z);
                        float dip=MathF.Atan2(eye-ShrimpTable.Top-ShrimpTable.Over,d.Length())*57.29578f; // Pitch from their own eyes, in deck directions.
                        var cam=ShrimpTable.Turn(want.Yaw,dip,System.Numerics.Quaternion.Inverse(back));
                        t.Inputs[0]=new Command{Seq=seq,Yaw=cam.Yaw,Pitch=cam.Pitch,HandYaw=MathF.IEEERemainder(want.Yaw-cam.Yaw,360),HandPitch=ShrimpTable.Level(dip,eye)-cam.Pitch,Keys=want.Keys};
                        t.Run(1);
                    }
                    Put(false);Sweep(new F(-2.3f,5.1f),false);table.Strays[0].At=new F(-2.3f,5.1f);
                    for(int n=0;n<8;n++)Sweep(new F(-2.3f,5.1f),true);
                    Check(table.Strays[0].Seat==0,"held from a step back");
                    for(int n=1;n<=10;n++)Sweep(new F(-2.3f-pace*Motor.Dt*n,5.1f),n<10);
                    Check(table.Strays[0].Seat<0 && table.Strays[0].Air>0==pace>1,$"eyes {eye}, lean {lean}: {pace} m/s");
                }
            // Two steps while letting go move the hand, but throw nothing. side, on: keys held.
            foreach(var (side,on) in new[]{(1f,0f),(0f,1f),(0f,-1f)})
            {
                t.Stand(1,-1.1f,5.17f);stand=t.W.Crew[0].Pos+V.UnitZ*HeronHull.Mid;Put(false);table.Strays[0].At=new F(-2.3f,5.1f);
                for(int n=0;n<13;n++)
                {
                    var cmd=LookAt(stand,new F(-2.3f,5.1f),++seq,n>0 && n<12);
                    if(n>10){cmd.X=side;cmd.Z=on;}
                    t.Inputs[0]=cmd;t.Run(1);if(n==10)Check(table.Strays[0].Seat==0,"held before the step");
                }
                Check(table.Strays[0].Seat<0 && table.Strays[0].Air==0 && table.Count==1,$"a step throws it, keys {side} {on}");
            }
            t.Stand(1,-1.4f,5.17f);
            Check(!new Command{Seq=1,Pitch=80,HandPitch=11}.Valid && !new Command{Seq=1,HandYaw=float.NaN}.Valid,"a wild correction is refused");
            // A click while the hand sweeps past only picks it up and puts it down.
            Put(false);for(int n=0;n<8;n++)Look(new F(-2.05f-.05f*n,5.1f),n==7);
            Check(table.Strays[0].Seat==0,"grabbed in passing");Look(new F(-2.42f,5.1f),false);
            Check(table.Strays[0].Air==0 && table.Count==1,"and not thrown");
            // Holding the button down does not collect what the hand passes over.
            Put(false);Look(new F(-2.9f,5.6f),true,5);Look(new F(-2.4f,5.1f),true,3);
            Check(table.Strays[0].Seat<0,"each grab is a new press");
            // One that crosses the rim on the last tick of its flight, 22 after the flick, still goes over.
            t.Inputs[0]=default;Put(true);table.Strays[0].At=new F(-2,5.1f);table.Strays[0].Speed=new F(-2,0);table.Strays[0].Air=22;
            t.Run(45);Check(table.Count==0,"over the rim on the last tick");
            // A crab let go in a corner crawls out by itself, so there is room behind it. A fish stays.
            t.Inputs[0]=default;
            foreach(float x in new[]{ShrimpTable.Left+.1f,ShrimpTable.Right-.1f})
                foreach(float z in new[]{ShrimpTable.Aft+.1f,ShrimpTable.Fore-.1f})
                {
                    Put(true);table.Strays[0].At=new F(x,z);t.Run(50);var spot=table.Strays[0].At;
                    Check(spot.X>ShrimpTable.Left+.29f && spot.Y>ShrimpTable.Aft+.29f && spot.Y<ShrimpTable.Fore-.29f,"room behind a crab from "+x+" "+z);
                }
            // Ten minutes of heavy rolling with nobody there: they slide about but stay on the table, and the box is never clean.
            t.Inputs[0]=default;t.W.Crew[0].Board(new V(2.6f,0,-4));table.Load(4,2,2,3);
            var at=t.Hull.Origin;float moved=0;var start=table.Strays[0].At;
            for(int n=0;n<30000;n++)
            {
                t.Hull=Hull(at,0,14*MathF.Sin(n*.021f));t.Run(1);
                Check(table.Count==4 && table.Strays.All(s=>s.At.X>ShrimpTable.Left && s.At.X<ShrimpTable.Right &&
                    s.At.Y>ShrimpTable.Aft && s.At.Y<ShrimpTable.Fore),"off the table at tick "+n);
                moved=Math.Max(moved,(table.Strays[0].At-start).Length());
            }
            Check(moved>.3f,"the roll slides them");
        });

        // A whole trip for two: patches of shrimp towed, sorted, iced and stowed behind latched racks. commit: puts each box in a company's books.
        // Returns the scoops caught.
        static int LandShrimp(HeronTrip t,int patches,Func<CargoItem[],bool> commit)
        {
            var trawl=t.Ship.Trawl;var plant=t.Ship.Plant;int first=FirstShrimp(t);
            for(int k=first;k<first+patches && !t.Ship.Full;k++)TowMud(t,k,null);
            int bag=trawl.Bag,before=t.W.Grounds.Captured;
            t.Hull=Hull(t.Hull.Origin);t.Stand(2,2.6f,5);t.Run(1);t.Must(1,Chore.Net);t.Run(720);
            Check(trawl.Landed && trawl.Bag==bag && t.W.Grounds.Captured==before+bag,"cod end on deck");
            ClearDeck(t,2,true,out int most);
            Check(most<1150,"packet of "+most+" bytes");
            int boxes=plant.Raw+plant.Sorted;
            Check(Raw(t.Ship)==bag && !t.Do(1,Chore.Sort),"all in boxes, and a key press sorts none of them");
            float seconds=PickClean(t,out int thrown);
            Console.WriteLine($"      {bag} scoops in {boxes} boxes, {thrown} crabs and fish thrown out in {seconds:F0} s by a script that never misses, packet up to {most} bytes");
            Check(plant.Sorted==boxes && thrown>=boxes,"every box is picked clean");
            Check(trawl.ShrimpNext && Seen(t).Plant.Trawl.ShrimpNext,"every screen shows shrimp on the bench");
            for(int n=0;n<boxes;n++)
            {
                t.Stand(1,-1.3f,6.67f);t.Must(1,Chore.Cut);t.Stand(1,-1.3f,8.17f);t.Must(1,Chore.Pack);
                t.Lower(1);t.Shelve(2,n<8?1:3);
            }
            foreach(int b in new[]{1,3})if(!plant.Shut[b]){t.Stand(2,-.6f,HeronDeck.BayZ[b],true);t.Must(2,Chore.Release,true);}
            t.Run(60);
            Check(!trawl.ShrimpNext,"the benches are empty");
            Check(t.Ship.Stow(commit) && t.Ship.Booked==boxes,"every box is booked");
            return bag;
        }

        static void ShrimpTrip()=>OnHeron(()=>
        {
            var t=Shrimping();var trawl=t.Ship.Trawl;var hold=new CommercialHold(1,12); // The company's own strict hold.
            int bag=LandShrimp(t,ShrimpGround.All.Length,box=>hold.Transfer(1,hold.Revision,t.W.Fishing.Hold.Clock,0,box));
            Check(hold.Aboard==bag && hold.Items.All(p=>p.Kind==MarketFish.Shrimp && p.Fresh==3750),"the whole bag is sold as shrimp, "+hold.Aboard);
            // Only a company with the Blue Heron is asked for it, and only where the grounds are.
            var offers=Enumerable.Range(0,300).SelectMany(n=>Contracts.Offers(new Guid(n,1,2,new byte[8]),4,4,600,x=>x==Installation.Heron)).ToArray();
            Check(offers.Any(o=>o.Fish==MarketFish.Shrimp) && offers.All(o=>o.Fish!=MarketFish.Shrimp || o.Region==RegionId.GullInlet),"offered in Gull Inlet");
            Check(!Enumerable.Range(0,300).SelectMany(n=>Contracts.Offers(new Guid(n,1,2,new byte[8]),2,4,0,x=>x==Installation.Net)).Any(o=>o.Fish==MarketFish.Shrimp),
                "not to Tin Minnow");
            // Damaged packets with a box on the table are refused or read, and never throw.
            trawl.Table.Load(4,2,2,1);byte[] data=ShipPacket.Write(t.Ship,2);
            for(int n=0;n<data.Length;n++)Check(!new ShipPacket().Read(data.Take(n).ToArray()),"cut at "+n);
            for(int n=15;n<80 && n<data.Length;n++){var bad=(byte[])data.Clone();bad[n]=255;new ShipPacket().Read(bad);}
        });
    }
}
