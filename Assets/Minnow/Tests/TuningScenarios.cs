using System;
using V=System.Numerics.Vector3;

namespace Minnow
{
    // Tuning the engine: notes to hit in time, one or two players, and a boat that runs a little faster.
    public static partial class Scenarios
    {
        static void TuneEngine()=>OnBoats(()=>
        {
            var w=new Watch();for(ulong id=1;id<4;id++)w.Join(id);
            w.HatchOpen=true;
            var keys=new Command[6];var f=OpenSea;
            var hands=new TuneHands[3];
            // One tick for each of who, who plays well or presses nothing.
            void Run(int ticks,bool good,params int[] who)
            {
                for(int n=0;n<ticks;n++)
                {
                    foreach(int i in who)
                    {
                        float clock=w.Fishing.Hold.Clock;
                        if(keys[i].Panel!=Tuning.Panel)hands[i].Begin(clock);
                        hands[i].Pass(clock);
                        if(good && EngineBeat.Hit(hands[i].Next) && hands[i].Next*EngineBeat.Step<=clock)hands[i].Press(EngineBeat.Lane(hands[i].Next),clock);
                        else if(good && !EngineBeat.Hit(hands[i].Next) && hands[i].Next*EngineBeat.Step<=clock)hands[i].Next++;
                        keys[i]=new Command{Seq=1,Pitch=40};
                        Tuning.Pack(ref keys[i],hands[i]);
                        Check(keys[i].Valid,"valid order");
                    }
                    w.Tick(keys,f,f,sea);
                }
            }
            void Place(int i)=>w.Crew[i].Board(Deck.Boat==Boat.TinMinnow?Deck.Hatch+new V(.6f,0,0):Deck.Hatch);
            for(int i=0;i<3;i++)Place(i);
            Check(w.Boost==1,"as usual");
            Run(500,true,0);
            Check(w.Valves.First==1 && w.Valves.Second==0 && hands[0].Bad==0 && w.Valves.Share is >.3f and <.8f,$"alone {w.Valves.Share} after {hands[0].Good}");
            // A second one makes it quicker. There is no place for a third.
            Run(400,true,0,1,2);
            Check(w.Valves.Second==2 && !w.Valves.Has(3),"two at the most");
            Check(w.Valves.Tune==Tuning.Full && MathF.Abs(w.Boost-1-Tuning.Gain)<.001f && w.Valves.Bangs==0,"perfect");
            // Left alone it goes slowly.
            keys[0]=keys[2]=default;Run(50,true,1);
            Check(w.Valves.First==2 && w.Valves.Second==0 && w.Valves.Tune==Tuning.Full,"the other one stays");
            keys[1]=default;Run(3000,true);
            Check(w.Valves.First==0 && w.Valves.Share is >.6f and <.7f,"rests "+w.Valves.Share);
            // Whoever comes back starts afresh, and missing everything makes her backfire.
            int before=w.Valves.Tune;Run(1,false,0);Check(w.Valves.Tune==before,"old notes are not news");
            Run(500,false,0);
            Check(w.Valves.Bangs is >1 and <8 && w.Valves.Share<.4f,"backfires "+w.Valves.Bangs);
            // The weed comes first, and a choked engine is no faster.
            w.Readings.Blocked=3;Run(1,true,0);Check(w.Valves.First==0,"fouled");
            w.Readings.Blocked=0;Run(1,true,0);Check(w.Valves.First==1,"clear again");
            w.Risk.Water.Holes=1;Run(1,true,0);Check(w.Valves.First==0,"a leak comes first");w.Risk.Water=default;
            Run(1,true,0);w.Leave(1);Check(w.Valves.First==0,"gone with the player");
            w.Readings.Red=1;Check(w.Boost==1,"choked");
            w.Reset();Check(w.Valves.Tune==0,"a new day");
        });
        // The notes can be played, and only by someone who hits the right button in time.
        static void TuneNotes()
        {
            int last=-9,notes=0;                 // Step of the note before, and how many there are.
            var used=new int[EngineBeat.Lanes];
            for(int s=0;s<EngineBeat.Length*2;s++)
                if(EngineBeat.Hit(s))
                {
                    Check(EngineBeat.Lane(s)<EngineBeat.Lanes,"a button for "+s);
                    Check((s-last)*EngineBeat.Step>TuneHands.Slack*2,"time between two notes at "+s);
                    last=s;notes++;used[EngineBeat.Lane(s)]++;
                }
            Check(notes>60 && !Array.Exists(used,n=>n<6),"every button is needed");
            // rest: how far off they are, ticks. mash: they press all four at every note.
            float Play(float rest,bool mash)
            {
                var h=new TuneHands();h.Begin(0);float share=0;int step=h.Next;
                for(float t=0;t<EngineBeat.Length*2*EngineBeat.Step;t+=.8f) // Frames of a sixtieth of a second.
                {
                    int good=h.Good,bad=h.Bad;
                    h.Pass(t);
                    if(step*EngineBeat.Step+rest<=t)
                    {
                        if(EngineBeat.Hit(step))for(int l=0;l<EngineBeat.Lanes;l++)if(mash || l==EngineBeat.Lane(step))h.Press(l,t);
                        step++;
                    }
                    share=Math.Clamp(share+(h.Good-good)*Tuning.Good-(h.Bad-bad)*Tuning.Bad,0,1);
                }
                return share;
            }
            Check(Play(0,false)==1 && Play(5,false)==1 && Play(-5,false)==1,"a little early or late is fine");
            Check(Play(9,false)<.1f,"too late");
            Check(Play(0,true)<.2f,"all buttons at once gets nowhere");
            // Totals that start over on the way lose nothing.
            Check(Tuning.NewGood(1,299)==2 && Tuning.NewBad(0,79)==1 && Tuning.NewGood(5,5)==0,"wraps");
        }
    }
}
