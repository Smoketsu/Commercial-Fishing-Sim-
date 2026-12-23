using System;
using V=System.Numerics.Vector3;

namespace Minnow
{
    public static partial class Scenarios
    {
        // One round of rock paper scissors, from the question to the slap.
        static void SlapRules()
        {
            var input=new Command[6];
            void Step(Watch w,int ticks)
            {
                for(int n=0;n<ticks;n++)
                {
                    for(int i=0;i<6;i++)input[i]=default;
                    w.StepSlap(input,Level);w.Tick(input,Level,Level,sea);
                }
            }
            Watch Playing()
            {
                var w=Pair();
                Check(w.AskSlap(1,2) && w.AskSlap(2,1) && w.Slap.Phase==SlapPhase.Choosing,"Agreed");
                return w;
            }
            // Both must agree, and no third person can answer for them or push in.
            var t=Pair();t.Join(3);t.Crew[2].Board(new V(.6f,0,-1.7f));
            Check(t.AskSlap(1,2) && !t.PickSlap(1,HandSign.Rock) && !t.AskSlap(3,1) && !t.AskSlap(1,2) && t.Slap.Phase==SlapPhase.Asked,"Consent");
            Step(t,SlapRound.Ask);
            Check(t.Slap.Phase==SlapPhase.None && t.Crew[1].Mode==Mode.Deck,"No answer, no slap");
            t.Crew[1].Mode=Mode.Helm;
            Check(!t.AskSlap(1,2),"Left the helm alone");
            t.Crew[1].Mode=Mode.Deck;t.SetPranks(false);
            Check(!t.AskSlap(1,2),"Pranks off");

            for(var a=HandSign.Rock;a<=HandSign.Scissors;a++)
            for(var b=HandSign.Rock;b<=HandSign.Scissors;b++)
            {
                var w=Playing();
                Check(w.PickSlap(1,a) && !w.PickSlap(1,b) && w.PickSlap(2,b),"One pick each");
                for(int n=0;n<SlapRound.Count;n++)
                {
                    var seen=w.Slap.Seen;
                    Check(seen.SignA==HandSign.None && seen.SignB==HandSign.None && seen.Winner==0,"Pick given away");
                    var before=w.Crew[1].Pos;
                    for(int i=0;i<6;i++)input[i]=new Command{Seq=n+1,Z=1,Yaw=90,Keys=Buttons.Sprint|Buttons.Jump};
                    w.StepSlap(input,Level);w.Tick(input,Level,Level,sea);
                    Check(w.Crew[1].Pos==before && w.Crew[1].Mode==Mode.Deck,"Ran from the slap");
                }
                ulong winner=a==b ? 0:a==HandSign.Rock && b==HandSign.Scissors || a==HandSign.Paper && b==HandSign.Rock ||
                    a==HandSign.Scissors && b==HandSign.Paper ? 1ul:2ul;
                Check(w.Slap.Phase==SlapPhase.Shown && w.Slap.Seen.SignA==a && w.Slap.Seen.SignB==b && w.Slap.Winner==winner,"Result "+a+" "+b);
                Step(w,SlapRound.Show);
                if(winner==0)
                {
                    Check(w.Slap.Phase==SlapPhase.Choosing && w.Slap.Ready==0 && w.PickSlap(1,a),"Draw goes again");
                    continue;
                }
                int loser=winner==1 ? 1:0;
                var from=w.Crew[loser].Pos;
                Step(w,SlapRound.Slap-SlapRound.After);
                Check(w.Crew[loser].Mode==Mode.Air && w.Crew[1-loser].Mode==Mode.Deck,"Sent flying");
                Step(w,100);
                Check(w.Slap.Phase==SlapPhase.None && w.Crew[loser].Thrown==0 && V.Distance(from,w.Crew[loser].World(Level))>1.2f,"Came down "+loser+w.Crew[loser].World(Level)+w.Crew[loser].Mode);
            }
            // Walking off or not picking in time calls it off.
            var off=Playing();off.PickSlap(1,HandSign.Rock);off.Crew[1].Board(new V(0,0,2));Step(off,1);
            Check(off.Slap.Phase==SlapPhase.None,"Walked off");
            off=Playing();off.PickSlap(1,HandSign.Rock);Step(off,SlapRound.Choose);
            Check(off.Slap.Phase==SlapPhase.None && off.Crew[1].Mode==Mode.Deck,"Too slow");
            // Starting practice again during the count drops the slap.
            off=Playing();off.PickSlap(1,HandSign.Rock);off.PickSlap(2,HandSign.Paper);Step(off,1);off.Reset();
            Check(off.Slap.Phase==SlapPhase.None,"Reset");
        }
        // In port the loser flies over the planks, and can walk or swim again afterwards.
        static void SlapInPort()
        {
            foreach(float side in new[]{-1f,1f}) // Which way the loser flies, along the quay and towards the water.
            {
                var hull=Docked();var w=Pair();var input=new Command[6];
                V winner=Quayside.Head+new V(0,0,side>0 ? 1.9f:4),loser=winner+(side>0 ? V.UnitX*.8f:V.UnitZ*.8f);
                Quayside.Place(ref w.Crew[0],winner);Quayside.Place(ref w.Crew[1],loser);
                Check(w.AskSlap(1,2) && w.AskSlap(2,1) && w.PickSlap(1,HandSign.Paper) && w.PickSlap(2,HandSign.Rock),"Round ashore");
                for(int n=0;n<SlapRound.Count+SlapRound.Show+SlapRound.Slap+100;n++)
                {
                    w.StepSlap(input,hull);
                    for(int i=0;i<2;i++)Quayside.Step(ref w.Crew[i],input[i],hull,sea,false);
                }
                ref var s=ref w.Crew[1];
                Check(s.Thrown==0 && V.Distance(s.Pos,loser)>2.5f && s.Mode==(side>0 ? Mode.Swim:Mode.Ashore),"Slapped ashore "+s.Mode+" "+s.Pos);
                var rest=s.Pos;
                for(int n=0;n<25;n++)Quayside.Step(ref s,new Command{Z=1,Yaw=0},hull,sea,false);
                Check(V.Distance(rest,s.Pos)>.3f,"Control given back");
            }
        }
        // On the Blue Heron's raised side deck the loser's head hits the low roof. They must still get control back.
        static void SlapUnderRoof()=>OnHeron(()=>
        {
            var hull=Docked();
            foreach(int yaw in new[]{0,45,90}) // Which way the slap sends them, in degrees.
            {
                V start=hull.World(new V(-2.5f,1.08f,4.5f)); // Where the loser stands, with 2.2 m of headroom.
                var s=new Sailor{Id=1};Quayside.Place(ref s,start); // The loser.
                s.Velocity=Motor.Wish(new Command{Yaw=yaw,Z=1})*SlapRound.Away+V.UnitY*SlapRound.Up;s.Thrown=1;
                float top=start.Y; // Highest the feet get. A free flight gains 1.5 m.
                for(int n=0;n<100;n++){Quayside.Step(ref s,default,hull,sea,false);top=MathF.Max(top,s.Pos.Y);}
                Check(top-start.Y<.6f && s.Mode==Mode.Ashore && s.Thrown==0,"Control back under a low roof "+yaw+" "+hull.Local(s.Pos));
            }
        });
    }
}
