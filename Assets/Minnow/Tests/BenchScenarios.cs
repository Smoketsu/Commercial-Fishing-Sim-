using System;
using System.Linq;
using Minnow.Heron;
using V=System.Numerics.Vector3;
using F=System.Numerics.Vector2;
using Chore=Minnow.Heron.Job;

namespace Minnow
{
    // The games at the Blue Heron's three benches: sort, gut, ice. See BenchGames.cs.
    public static partial class Scenarios
    {
        // A player's hand on one bench. Moves it with ordinary input.
        sealed class Worker
        {
            readonly HeronTrip t;readonly int i;int seq;
            public Worker(HeronTrip trip,int slot,int bench){t=trip;i=slot;t.Stand((ulong)slot+1,-1.35f,5.17f+1.5f*bench);}
            // Looks at a place on a bench of this height for some ticks. down: with the button held.
            public void To(F at,float top,bool down=true,int ticks=1)
            {
                var d=at-new F(t.W.Crew[i].Pos.X,t.W.Crew[i].Pos.Z+HeronHull.Mid);
                while(ticks-->0)
                {
                    t.Inputs[i]=new Command{Seq=++seq,Yaw=MathF.Atan2(d.X,d.Y)*57.29578f,Pitch=MathF.Atan2(SortTable.Eye-top-SortTable.Over,d.Length())*57.29578f,Keys=down?Buttons.Reel:0};
                    t.Run(1);
                }
            }
            public void Off(int ticks=10){t.Inputs[i]=new Command{Seq=++seq,Yaw=90};t.Run(ticks);} // Looks away from the bench.
        }

        static void BenchSort()=>OnHeron(()=>
        {
            // Fish go forward and nowhere else, rubbish goes over the side and nowhere else, on a table that rolls 9 degrees as well.
            foreach(float roll in new[]{0f,9,-9})
                foreach(int id in new[]{1,2,3})
                {
                    var table=new FishTable();var w=new HeronWatch{Fitted=true,Trawl=new HeronTrawl()};
                    table.Load(4,id);int junk=table.Count-4;
                    Check(junk==(id==3?2:1) && table.Strays[4].On==(id!=2) && table.Strays[5].On==(id!=1),"a can, a crab or both, box "+id);
                    for(int n=0;n<1500;n++)
                    {
                        table.Step(w,new F(-9.81f*MathF.Sin(roll/57.3f),0));
                        Check(table.Count==4+junk && table.Strays.All(s=>!s.On || s.At.X>ShrimpTable.Left && s.At.X<ShrimpTable.Right && s.At.Y>ShrimpTable.Aft && s.At.Y<ShrimpTable.Fore),"nothing leaves by itself");
                    }
                }
            var t=new HeronTrip(3);t.Haul();var trawl=t.Ship.Trawl;var fish=trawl.Fish;var plant=t.Ship.Plant;
            int raw=plant.Raw,aboard=Raw(t.Ship);t.Run(1);
            Check(raw>=4 && fish.Busy && !trawl.Table.Busy && !trawl.Shuck.Busy,"a box lies on the table");
            t.Stand(1,-1.35f,5.17f);Check(!t.Do(1,Chore.Sort) && plant.Context(0)==Chore.None,"a key press sorts none of it");
            var me=new Worker(t,0,0);
            // A swing with fish 0 in the hand. way: where to, metres in six ticks.
            void Swing(int k,F way)
            {
                var s=fish.Strays[k];var from=s.At-SortTable.Way(s.Yaw)*.08f;
                me.To(from,ShrimpTable.Top,false);me.To(from,ShrimpTable.Top);Check(fish.Strays[k].Seat==0,"took "+k);
                Check(Seen(t).Plant.Trawl.Fish.Strays[k].Seat==0,"on every screen");
                for(int n=1;n<=6;n++)me.To(from+way*(n/6f),ShrimpTable.Top);
                me.To(from+way,ShrimpTable.Top,false);me.Off(40);
            }
            Swing(0,new F(-.4f,0));Check(fish.Strays[0].On && fish.Strays[0].At.X>ShrimpTable.Left,"a fish flicked to the side stays aboard");
            int bad=Enumerable.Range(4,2).First(k=>fish.Strays[k].On),all=fish.Count; // A piece of rubbish.
            Swing(bad,new F(0,.4f));Check(fish.Strays[bad].On && fish.Strays[bad].At.Y<ShrimpTable.Fore && fish.Count==all,"rubbish never goes on to the next bench");
            Swing(bad,new F(-.4f,0));Check(!fish.Strays[bad].On,"over the side it goes");
            Swing(1,new F(0,.5f));Check(!fish.Strays[1].On && fish.Strays.Count(s=>s.On)==all-2,"and a fish goes forward");
            Check(ShipGuide.Hint(Seen(t),0).StartsWith("Hold LMB  Grab a fish"),"words: "+ShipGuide.Hint(Seen(t),0));
            int was=plant.Sorted;t.Bench(1,0);Check(plant.Sorted==was+1 && plant.Raw==raw-1 && Raw(t.Ship)==aboard-4,"the whole box moves on, and the next one comes");
            // A crab bites from the front.
            fish.Load(4,2);me.Off(1);var c=fish.Strays[5];me.To(c.At+SortTable.Way(c.Yaw)*.1f,ShrimpTable.Top,false);me.To(c.At+SortTable.Way(c.Yaw)*.1f,ShrimpTable.Top);
            Check(fish.Hurt(0) && Seen(t).Plant.Trawl.Fish.Hurt(0) && ShipGuide.Hint(Seen(t),0).StartsWith("Pinched"),"pinched: "+ShipGuide.Hint(Seen(t),0));
        });

        static void BenchGut()=>OnHeron(()=>
        {
            var t=new HeronTrip(3);t.Haul();t.Bench(1,0);t.Run(2);
            var gut=t.Ship.Trawl.Gut;var plant=t.Ship.Plant;
            Check(gut.Busy && gut.Left==GutBench.ByHand,"a box on the board");
            var box=t.Ship.Trawl.Benches[1]; // What lies there. Loading it again starts it over.
            var me=new Worker(t,0,1);Check(!t.Do(1,Chore.Cut) && plant.Context(0)==Chore.None,"a key press guts none of them");
            // Cuts from one place on the line to another. beside: metres beside it, a new number for each tick.
            void Draw(float from,float to,int ticks,Func<float> beside=null)
            {
                for(int n=0;n<=ticks && !gut.Hurt(0);n++)me.To(gut.Line(from+(to-from)*n/ticks)+new F(beside?.Invoke()??0,0),gut.Top);
            }
            var off=gut.Line(0)+new F(0,.08f);me.To(off,gut.Top,false);me.To(off,gut.Top);Check(gut.Seat<0,"the knife goes in at the ring only");
            me.Off();Draw(0,.5f,15);
            Check(gut.Seat==0 && MathF.Abs(gut.Cut-.5f)<.05f && Seen(t).Plant.Trawl.Gut.Seat==0 && MathF.Abs(Seen(t).Plant.Trawl.Gut.Cut-gut.Cut)<.01f,"half done, on every screen: "+gut.Cut);
            Check(ShipGuide.Hint(Seen(t),0)=="Draw the knife along the line","words: "+ShipGuide.Hint(Seen(t),0));
            me.Off();Check(gut.Seat<0 && gut.Cut>.45f,"letting go keeps the cut");
            Draw(gut.Cut,1.1f,15);Check(gut.Left==GutBench.ByHand-1 && gut.Now==(gut.Left>0?1:4) && gut.Cut==0,"one gutted, and after the last one by hand the machine does the rest");
            // Off the line the knife slips, and that fish starts over.
            gut.Load(gut.Box,box);me.Off();Draw(0,.6f,15);me.To(gut.Line(.6f)+new F(.06f,0),gut.Top);
            Check(gut.Hurt(0) && gut.Seat<0 && gut.Cut==0 && gut.Now==0 && ShipGuide.Hint(Seen(t),0).StartsWith("The knife slipped"),"slipped");
            me.Off(60);
            // Somebody else may go on with it, and only one has the knife in.
            Draw(0,.4f,10);var mate=new Worker(t,1,1);t.Stand(2,-1.35f,7.1f);
            mate.To(gut.Line(.4f),gut.Top,false);mate.To(gut.Line(.4f),gut.Top);Check(gut.Seat==0,"one knife at a time");
            me.Off();mate.To(gut.Line(.4f),gut.Top,false);mate.To(gut.Line(gut.Cut),gut.Top);Check(gut.Seat==1,"then the other one");mate.Off();
            int was=plant.Cut;t.Bench(1,1);Check(plant.Cut==was+1 && plant.Sorted==0 && !gut.Busy,"on to the ice");
            // Every size of every kind: an unsteady hand manages it, and with a big fish a straight pull does not.
            box=new BenchBox();var dice=new Random(5);int slips=0,cuts=0;
            t.Bench(1,0);t.Run(2);me=new Worker(t,0,1);int id=gut.Box;
            void Again(){gut.Load(id,box);me.Off(45);} // A new box under the same number, before the gutted one moves on.
            foreach(var kind in new[]{MarketFish.Mackerel,MarketFish.Herring,MarketFish.Pollock,MarketFish.Salmon,MarketFish.Skipjack})
                for(int size=0;size<=FishMark.Steps;size+=31)
                {
                    box.Kind=kind;box.Fish.Clear();for(int k=0;k<4;k++)box.Fish.Add(new FishMark(size,100));
                    for(int k=0;k<2;k++)                     // 1.2 cm to either side.
                    {
                        Again();Draw(0,1.1f,35,()=>.012f*(2*(float)dice.NextDouble()-1));cuts++;if(gut.Now==0)slips++;
                    }
                    Again();var a=gut.Line(0);var b=gut.Line(1);float length=b.Y-a.Y;
                    for(int n=0;n<=3;n++)me.To(a+(b-a)*(n*.4f),gut.Top);           // Four frames of a slow computer, straight from end to end.
                    Check(gut.Hurt(0)==length>.2f && (gut.Now==0)==length>.2f,$"{kind} {size}: a straight pull over {length:F2} m, now {gut.Now} cut {gut.Cut} seat {gut.Seat} hurt {gut.Hurt(0)}");
                    // One jump to far beyond the gills, as after a long frame, is no way round the belly either. On a big fish the knife slipped, so it starts at the vent again.
                    Again();me.To(a,gut.Top,false);me.To(a,gut.Top);me.To(a+(b-a)*8.3f,gut.Top);
                    Check(gut.Hurt(0)==length>.2f && (gut.Now==0)==length>.2f,$"{kind} {size}: one jump over {length:F2} m, now {gut.Now} seat {gut.Seat} hurt {gut.Hurt(0)}");
                }
            Check(slips==0,$"{slips} of {cuts} cuts slipped");
        });

        static void BenchIce()=>OnHeron(()=>
        {
            var t=new HeronTrip(3);t.Haul();for(int n=0;n<2;n++){t.Bench(1,0);t.Bench(1,1);}
            t.Run(2);var ice=t.Ship.Trawl.Icing;var plant=t.Ship.Plant;
            Check(plant.Cut==2 && ice.Busy && !t.Do(1,Chore.Pack),"a box without ice stays on the bench");
            var me=new Worker(t,0,2);var heap=new F(IceBench.HeapX,IceBench.HeapZ);
            Check(!t.Do(1,Chore.Pack) && ShipGuide.Hint(Seen(t),0).StartsWith("Hold LMB on the ice"),"words: "+ShipGuide.Hint(Seen(t),0));
            void Shake(){for(int n=0;n<IceBench.Cells && ice.Scoop(0)>0;n++)for(int k=0;k<8 && ice.Busy && (ice.Cover>>n&1)==0;k++)me.To(IceBench.Cell(n),IceBench.Top);}
            Shake();Check(ice.Cover==0,"an empty scoop does nothing");
            me.To(heap,IceBench.Top,true,20);Check(ice.Scoop(0)==IceBench.Full && Seen(t).Plant.Trawl.Icing.Scoop(0)==IceBench.Full,"a full scoop, on every screen");
            Shake();Check(ice.Scoop(0)==0 && ice.Busy && ice.Cover!=0 && Seen(t).Plant.Trawl.Icing.Cover==ice.Cover,"one scoop is not enough: "+ice.Cover);
            // A mate takes the finished second box. First one that was iced before comes back in front, and the half iced one keeps its ice.
            int cover=ice.Cover;me.To(heap,IceBench.Top,true,20);Shake();Check(!ice.Busy && plant.Context(0)==Chore.Pack,"two are");
            t.Must(1,Chore.Pack);t.Run(2);Check(ice.Busy && ice.Cover==0 && plant.Cut==1,"the next one has none");
            var mate=new Worker(t,1,2);t.Stand(2,-1.35f,7.75f);mate.To(heap,IceBench.Top,true,20);
            for(int k=0;k<8;k++)mate.To(IceBench.Cell(0),IceBench.Top);
            for(int k=0;k<7;k++)mate.To(IceBench.Cell(1),IceBench.Top);
            Check(ice.Cover==1,"one part, and nearly a second one");mate.Off(1);t.Stand(1,-1.35f,8.5f);t.Must(1,Chore.Return);t.Run(2);
            Check(!ice.Busy && plant.Cut==2,"the one brought back is ready");t.Must(1,Chore.Pack);t.Run(2);
            Check(ice.Busy && ice.Cover==1,"and the other still has its ice");
            mate.To(heap,IceBench.Top,true,20);mate.To(IceBench.Cell(1),IceBench.Top);Check(ice.Cover==3,"also on the part that was nearly covered");
            // Ice that lands in the same tick as a box is put in front of it counts as well.
            for(int k=0;k<7;k++)mate.To(IceBench.Cell(2),IceBench.Top);
            t.Must(1,Chore.Return);mate.To(IceBench.Cell(2),IceBench.Top);mate.Off(1);t.Must(1,Chore.Pack);t.Run(2);
            Check(ice.Cover==7,"no ice is lost: "+ice.Cover);
            // Between the gutting bench and the ice only the one in reach counts.
            Check(HeronDeck.Bench(new V(-.86f,0,7.41f))==2 && HeronDeck.Bench(new V(-1.3f,0,7.3f))==1 && HeronDeck.Bench(new V(-1.3f,0,7.5f))==2 && HeronDeck.Bench(new V(0,0,7.41f))==-1,"the nearest bench in reach");
            Check(ShipGuide.Hint(Seen(t),1).StartsWith("Hold LMB"),"words: "+ShipGuide.Hint(Seen(t),1));
        });

        static void BenchPacket()=>OnHeron(()=>
        {
            // Three people at three benches at once, and how long a box takes a script that never misses.
            var t=new HeronTrip(3);t.Haul();var ship=t.Ship;var trawl=ship.Trawl;
            int[] ticks={t.Bench(1,0),t.Bench(1,1),t.Bench(1,2)};
            t.Bench(1,0);t.Bench(1,1);t.Bench(1,0);
            var hands=new[]{new BenchHand(),new BenchHand(),new BenchHand()};
            for(int i=0;i<3;i++)t.Stand((ulong)i+1,-1.3f,5.17f+1.5f*i);
            t.Must(3,Chore.Pack);t.Stand(3,.6f,8.67f);t.Must(3,Chore.Load);t.Stand(3,-1.3f,8.17f);t.Run(2);
            int raw=ship.Plant.Raw,most=0;
            for(int n=0;n<4000 && raw-ship.Plant.Raw<2;n++)
            {
                for(int i=0;i<3;i++){t.Inputs[i]=default;hands[i].Step(ref t.Inputs[i],trawl,i,i,t.W.Crew[i].Pos+V.UnitZ*HeronHull.Mid);}
                t.Run(1);
                byte[] data=ShipPacket.Write(ship,1);most=Math.Max(most,data.Length);
                var seen=Seen(t).Plant.Trawl;
                Check(seen.Fish.Busy==trawl.Fish.Busy && seen.Fish.Count==trawl.Fish.Count && seen.Gut.Now==trawl.Gut.Now && seen.Gut.Busy==trawl.Gut.Busy && seen.Icing.Cover==trawl.Icing.Cover && seen.Icing.Busy==trawl.Icing.Busy,"a guest sees the same");
                if(seen.Gut.Left>0)Check((seen.Gut.Line(.3f)-trawl.Gut.Line(.3f)).Length()<.001f && MathF.Abs(seen.Gut.Top-trawl.Gut.Top)<.001f,"and the same line");
            }
            Check(raw-ship.Plant.Raw==2,"all three benches work at once");
            Console.WriteLine($"      a box takes a script {ticks[0]*Motor.Dt:F1} s to sort, {ticks[1]*Motor.Dt:F1} s to gut and {ticks[2]*Motor.Dt:F1} s to ice, packet up to {most} bytes");
            // Somebody else takes the slot: nothing stays in their hand.
            trawl.Gut.Leave(1);Check(trawl.Gut.Seat!=1,"the knife is free");
            // Damaged packets are refused or read, and never throw.
            byte[] good=ShipPacket.Write(ship,1);
            for(int n=0;n<good.Length;n++)Check(!new ShipPacket().Read(good.Take(n).ToArray()),"cut at "+n);
            for(int n=15;n<good.Length;n++)foreach(byte wrong in new byte[]{255,127,65,31,7,0}){var bad=(byte[])good.Clone();bad[n]=wrong;var p=new ShipPacket();if(p.Read(bad))ShipGuide.Hint(p,0);}
        });
    }
}
