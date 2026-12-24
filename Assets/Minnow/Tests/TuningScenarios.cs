using System;
using V=System.Numerics.Vector3;

namespace Minnow
{
    // Tuning the engine: two needles, one or two players, and a boat that runs a little faster.
    public static partial class Scenarios
    {
        static void TuneEngine()=>OnBoats(()=>
        {
            var w=new Watch();for(ulong id=1;id<4;id++)w.Join(id);
            w.HatchOpen=true;
            var keys=new Command[6];var f=OpenSea;
            float lag=0;                    // Ticks that a player's view of the engine is behind.
            // Turns the valves of crew member i as a player would. good: they keep the needles in the middle, or else in the red.
            void Turn(int i,bool good)
            {
                float t=w.Fishing.Hold.Clock+1-lag;
                keys[i]=new Command{Seq=1,Pitch=40};
                Tuning.Pack(ref keys[i],good?-Tuning.Push(0,t):1,good?-Tuning.Push(1,t):1);
                Check(keys[i].Valid,"valid order");
            }
            void Run(int ticks,params int[] who){for(int n=0;n<ticks;n++){foreach(int i in who)Turn(i,true);w.Tick(keys,f,f,sea);}}
            void Place(int i)=>w.Crew[i].Board(Deck.Boat==Boat.TinMinnow?Deck.Hatch+new V(.6f,0,0):Deck.Hatch);
            for(int i=0;i<3;i++)Place(i);
            Check(w.Boost==1,"as usual");
            Run(500,0);
            Check(w.Valves.First==1 && w.Valves.Second==0 && w.Valves.Turns(1,0) && w.Valves.Turns(1,1) && w.Valves.Share is >.5f and <.6f,"alone "+w.Valves.Tune);
            // A second one takes the right valve. There is no place for a third.
            Run(500,0,1,2);
            Check(w.Valves.Second==2 && !w.Valves.Turns(1,1) && w.Valves.Turns(2,1) && !w.Valves.Has(3),"one valve each");
            Check(w.Valves.Tune==Tuning.Full && MathF.Abs(w.Boost-1-Tuning.Gain)<.001f,"perfect");
            // Left alone it goes slowly, and the one who stays has both valves.
            keys[0]=keys[2]=default;Run(50,1);
            Check(w.Valves.First==2 && w.Valves.Second==0 && w.Valves.Tune==Tuning.Full,"the other one stays");
            keys[1]=default;Run(3000);
            Check(w.Valves.First==0 && w.Valves.Share is >.6f and <.7f,"rests "+w.Valves.Share);
            // Rough hands make her backfire.
            byte bangs=w.Valves.Bangs;
            for(int n=0;n<400;n++){Turn(0,false);w.Tick(keys,f,f,sea);}
            Check(w.Valves.Bangs>bangs && w.Valves.Share<.5f,"backfires "+w.Valves.Bangs);
            // The weed comes first, and a choked engine is no faster.
            w.Readings.Blocked=3;Run(1,0);Check(w.Valves.First==0,"fouled");
            w.Readings.Blocked=0;Run(1,0);Check(w.Valves.First==1,"clear again");
            w.Risk.Water.Holes=1;Run(1,0);Check(w.Valves.First==0,"a leak comes first");w.Risk.Water=default;
            Run(1,0);w.Leave(1);Check(w.Valves.First==0,"gone with the player");
            w.Readings.Red=1;Check(w.Boost==1,"choked");
            w.Reset();Check(w.Valves.Tune==0,"a new day");
        });
        // Nobody can leave the valves alone, everybody can reach the green, and a slow connection does not spoil it.
        static void TuneNeedles()
        {
            float most=0,best=0;int ticks=30000;
            for(int n=0;n<2;n++)
            {
                for(float valve=-1;valve<=1;valve+=.05f)
                {
                    int green=0;            // Ticks in the green with the valve left there.
                    for(int t=0;t<ticks;t++)if(MathF.Abs(Tuning.Needle(n,valve,t))<=Tuning.Green)green++;
                    best=MathF.Max(best,green/(float)ticks);
                }
                for(int t=0;t<ticks;t++)
                {
                    most=MathF.Max(most,MathF.Abs(Tuning.Push(n,t)));
                    Check(MathF.Abs(Tuning.Push(n,t+1)-Tuning.Push(n,t))<.2f,"no needle leaps");
                }
            }
            Check(most<.95f,$"always in reach {most}");
            float idle=best*best;           // At most this share of the time with both green, for someone who found the best places and lets go.
            Check(idle/Tuning.Rise<(1-idle)/Tuning.Slip,$"never tunes itself {best}");
            // A player who answers a jump after a third of a second, over a link of 200 ms.
            int both=0;
            for(int t=100;t<ticks;t++)
                if(MathF.Abs(Tuning.Needle(0,-Tuning.Push(0,t-27),t))<=Tuning.Green && MathF.Abs(Tuning.Needle(1,-Tuning.Push(1,t-27),t))<=Tuning.Green)both++;
            float share=both/(float)ticks;  // Of the time with both needles in the green.
            Check(share>.6f,$"a slow player still gets somewhere {share}");
        }
    }
}
