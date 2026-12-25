using System;
using System.Numerics;
using V=System.Numerics.Vector3;

namespace Minnow
{
    public static partial class Scenarios
    {
        static void InputAfterOutage()
        {
            var stream=new InputWindow();
            stream.Push(new Command{Seq=1,Z=1});
            Check(stream.Take().Seq==1,"Missing first move");
            stream.Push(new Command{Seq=50000});
            Check(stream.Take().Seq==1,"Accepted unrelated sequence");
            for(int n=0;n<200;n++) stream.Take();
            int jumps=0;
            for(int n=202;n<222;n++)
            {
                for(int k=n-2;k<=n;k++) stream.Push(new Command{Seq=k,X=1,Keys=k==202 ? Buttons.Jump:0});
                var step=stream.Take();
                Check(step.X==1 && step.Seq>=n-2,"Movement stuck after four-second outage");
                if(step.Has(Buttons.Jump)) jumps++;
            }
            Check(jumps==1,"Lost or repeated jump after recovery");
        }
        // The host's game stands still while a region loads. It counts no steps then, but the guests go on numbering 50 moves a second,
        // and most of those packets are lost. The guest has to walk again soon after, still with one move a step.
        static void InputAfterFreeze()
        {
            foreach(int gap in new[]{100,129,130,250,3000}) // Numbers the guest counted while the host stood still.
            {
                var stream=new InputWindow();
                int sent=0,last=0,still=0,jumps=0; // The guest's newest number, the last one played, steps without a move, and jumps played.
                Command Turn(bool freeze)
                {
                    if(freeze)sent+=gap;
                    sent++;
                    for(int k=Math.Max(1,sent-2);k<=sent;k++)stream.Push(new Command{Seq=k,Z=1,Keys=k==60+gap ? Buttons.Jump:0});
                    return stream.Take();
                }
                for(int n=0;n<50;n++)last=Turn(false).Seq;
                Check(last==50,"every move before the freeze");
                for(int n=0;n<100;n++)
                {
                    var step=Turn(n==0);
                    if(step.Z==0)still++;
                    if(step.Has(Buttons.Jump))jumps++;
                    Check(step.Seq==0 || step.Seq>=last,"an old move after a freeze");
                    if(step.Seq!=0)last=step.Seq;
                }
                Check(sent-last<=5,$"a guest is locked out after {gap} moves the host never saw: at {last} of {sent}");
                Check(still<=2 && jumps==1,"stands still for long, or loses or repeats a jump");
            }
            // One stray number changes nothing while the player is being heard.
            var heard=new InputWindow();
            for(int k=1;k<=20;k++){heard.Push(new Command{Seq=k,X=1});if(k==10)heard.Push(new Command{Seq=90000});Check(heard.Take().Seq==k,"a stray number took over");}
        }
        static void LateMoves()
        {
            // After a few steps without a move, the limit has grown by those steps, so the player's next number is never past it.
            for(int empty=0;empty<=6;empty++) // Steps in a row without a move.
            {
                var stream=new InputWindow();
                stream.Push(new Command{Seq=1});stream.Take();
                for(int n=0;n<empty;n++)stream.Take();
                stream.Push(new Command{Seq=129+empty,Keys=Buttons.Jump});
                Check(stream.Take().Has(Buttons.Jump),$"a jump is lost after {empty} empty steps");
            }
            // Moves share a place in the buffer with those 64 numbers later. An old one that arrives last must not take it.
            var late=new InputWindow();
            late.Push(new Command{Seq=70,X=1});late.Push(new Command{Seq=6,X=-1});
            Command played=default; // The move the host played last.
            for(int n=0;n<5;n++)played=late.Take();
            Check(played.Seq==70 && played.X==1,$"move {played.Seq} played instead of 70");
        }

        static void SharedStationTime()
        {
            var w=new Watch();w.Join(1);w.Join(2);w.StartTrip(16);
            var input=new Command[6];
            var pos=w.Fishing.Centre(0)-V.UnitZ*15+V.UnitY;
            var f=new Frame(pos,Quaternion.Identity,V.Zero,V.Zero,pos);
            for(int i=0;i<2;i++)
            {
                w.Crew[i].Board(new V(-.79f,0,2.8f));
                w.Duties[i]=new Duty(new Training());
            }
            input[1].Panel=1;
            w.Tick(input,f,f,sea);
            input[0].Panel=1;
            for(int i=0;i<160;i++) w.Tick(input,f,f,sea);
            Check(w.Readings.Navigator==2 && w.Duties[1].Ticks==161 && w.Duties[0].Ticks==0,
                "Two operators credited for one chart");
            input[1].Panel=0;
            w.Tick(input,f,f,sea);
            Check(w.Readings.Navigator==1 && w.Duties[0].Ticks==1 && w.Readings.Confidence<2,"Chart handoff");
            w.Reset();w.HatchOpen=true;w.Throttle=1;
            for(int i=0;i<2;i++)
            {
                w.Crew[i].Board(Deck.Hatch);
                w.Duties[i]=new Duty(new Training());
                input[i].Panel=1;
            }
            for(int i=0;i<250;i++) w.Tick(input,f,f,sea);
            Check(w.Readings.Engineer==1 && w.Duties[0].Ticks>0 && w.Duties[1].Ticks==0,"Double engine credit");
        }

        static void VacatedChart()
        {
            var w=new Watch();w.Join(1);w.StartTrip(16);
            var pos=w.Fishing.Centre(0)-V.UnitZ*15+V.UnitY;
            var f=new Frame(pos,Quaternion.Identity,V.Zero,V.Zero,pos);
            w.Crew[0].Board(new V(-.79f,0,2.8f));
            var input=new Command[6];input[0].Panel=1;
            for(int i=0;i<150;i++) w.Tick(input,f,f,sea);
            Check(w.Call(1,Anchor.School1,Order.Look),"Missing contact");
            w.Leave(1);
            Check(w.Join(9)==0 && !w.Call(9,Anchor.School1,Order.Look),"Reused seat inherited a sonar mark");
        }

        static void OffManifestRelief()
        {
            var p=Staff(3);
            var ids=p.Book.Members.ConvertAll(m=>m.Profile);
            Check(p.Choose(1,p.Book.Revision,false,2) && p.Choose(1,p.Book.Revision,true,1),"Officers");
            Check(p.Depart(2,p.Book.Revision) && p.Tick(default,Loss.Flood) &&
                p.Pay(2,p.Book.Revision,new int[3]),"First day");
            // A restart clears live connections but retains the officers.
            foreach(var a in p.Book.Members) a.Peer=0;
            p=new Payday(p.Book,_=>{},14);
            Check(p.Join(ids[0],"Host",1)==0 && p.Join(ids[1],"Captain",2)==1 &&
                p.Depart(2,p.Book.Revision) && p.Tick(default,Loss.Wipe),"New manifest");
            Check(p.Join(ids[2],"Mate",5)==2,"Return ashore");
            p.Leave(2);
            Check(p.Book.Captain==0 && !p.Pay(5,p.Book.Revision,new int[2]) &&
                p.Pay(1,p.Book.Revision,new int[2]),"Off-manifest mate inherited payroll");
        }
    }
}
