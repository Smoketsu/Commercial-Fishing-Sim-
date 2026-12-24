using System;
using V=System.Numerics.Vector3;

namespace Minnow
{
    // Plays both repair games well, for tests and scripted runs.
    public static class RepairHand
    {
        // cmd: last tick's input, changed to this tick's. w: the boat. Lets go for a tick after each strand.
        public static void Clear(ref Command cmd,Watch w)
        {
            int strand=Weed.Strand(w.Readings.Clear);
            bool pull=Weed.Pull(w.Readings.Clear)>0 || !cmd.Has(Buttons.Work);
            cmd.Panel=(byte)(Weed.Hook+Weed.Give(w.Readings.Blocked,strand));
            cmd.Keys=pull?Buttons.Work:0;
        }
        // slot: who works. Leans through every surge, otherwise goes round the bolts, the opposite one first.
        public static void Seal(ref Command cmd,Watch w,int slot)
        {
            int side=Danger.Nearby(w.Crew[slot].Pos),plate=side==0?0:w.Readings.Plate(side);
            int bolt=Math.Clamp(cmd.Panel-Plate.First,0,Plate.Bolts-1);
            if(!Plate.Turns(plate,bolt))bolt=Plate.Opposite(bolt);
            for(int b=0;b<Plate.Bolts && !Plate.Turns(plate,bolt);b++)bolt=b;
            cmd.Panel=(byte)(Plate.First+bolt);
            cmd.Keys=Plate.Surging(w.Risk.Until)?Buttons.Brace:Buttons.Work;
        }
    }

    public static partial class Scenarios
    {
        static void WeedGives()
        {
            var seen=new bool[Weed.Steps+1]; // Every angle some strand gave at.
            for(int foul=1;foul<256;foul++)
                for(int strand=0;strand<Weed.Strands;strand++)
                {
                    int give=Weed.Give(foul,strand);
                    Check(give>=Weed.Near && give<=Weed.Steps-Weed.Near,"The hook reaches both sides of every strand");
                    seen[give]=true;
                }
            Check(Array.FindAll(seen,x=>x).Length>=40,"Strands give at many different angles");
            var r=new Rig();var w=r.W;
            w.PracticeIntake();w.Throttle=1;r.Step(500);w.Throttle=0;
            int clog=w.Readings.Blocked; // This clog's number.
            Check(clog!=0,"Foul");
            Check(Weed.Number(0,0)==clog && Weed.Number(810,0)!=Weed.Number(811,0) && Weed.Number(int.MinValue,300)!=0,"Every trip clogs its own way");
            w.HatchOpen=true;w.Crew[0].Board(Deck.Hatch);
            int first=Weed.Give(clog,0),wrong=first>30?first-20:first+20;
            Check(new Command{Seq=1,Panel=Weed.Hook+Weed.Steps}.Valid && !new Command{Seq=1,Panel=Weed.Hook+Weed.Steps+1}.Valid &&
                new Command{Seq=1,Panel=Plate.First+3}.Valid && !new Command{Seq=1,Panel=Plate.First+4}.Valid,"Only real angles and bolts are accepted");
            // The wrong angle shows how far off it is, then the hook slips and only this strand starts again.
            r.Keys[0]=new Command{Panel=(byte)(Weed.Hook+wrong),Keys=Buttons.Work};r.Step(20);
            Check(w.Readings.Clear==Weed.Limit(20,Weed.Near),"A wrong angle holds part way");
            r.Step(60);Check(w.Readings.Clear==0,"The hook slips");
            r.Keys[0].Panel=(byte)(Weed.Hook+first);r.Step(60);Check(w.Readings.Clear==0,"It stays off until the player lets go");
            r.Keys[0].Keys=0;r.Step();r.Keys[0].Keys=Buttons.Work;r.Step(20);
            Check(Weed.Strand(w.Readings.Clear)==1,"First strand");
            // Leaving keeps the strands that are out, and another player can finish.
            r.Keys[0]=default;r.Step(200);w.Leave(1);r.Step();
            Check(w.Readings.Clear==Weed.Full && w.Readings.Blocked==clog,"Loose strands stay out");
            w.Crew[1].Board(Deck.Hatch);
            int ticks=0; // How long a perfect player takes for the last two.
            while(w.Readings.Blocked!=0 && ++ticks<300){RepairHand.Clear(ref r.Keys[1],w);r.Step();}
            Check(ticks<60 && w.Readings.Clear==0 && w.Readings.Heat==0,"Another player finishes the job");
        }

        // The drawn water stays between the wall and the floor, and tightening the plate shuts it off.
        static void LeakSprays()
        {
            const float floor=.37f;                          // Tin Minnow's: from the middle of the leak down to the deck, metres.
            int Count(bool plate,float force)                // Drops seen over two seconds.
            {
                int seen=0;
                for(float time=0;time<2;time+=.05f)          // Seconds.
                    for(int n=0;n<LeakWater.Drops;n++)
                    {
                        if(!LeakWater.Drop(n,time,plate,force,floor,out var at,out var way,out float radius))continue;
                        seen++;
                        Check(at.X>=0 && at.X<2.5f && at.Y>=-floor && at.Y<1 && Math.Abs(at.Z)<1.5f && radius>.001f && radius<.006f && way.Length()<8,"Drop astray at "+at);
                    }
                return seen;
            }
            int open=Count(false,1),loose=Count(true,1),tight=Count(true,.2f); // Drops without a plate, with a loose one and with an almost tight one.
            Check(open>loose && loose>2*tight && tight>0 && Count(true,0)==0,"Bolts do not choke the leak: "+open+" "+loose+" "+tight);
            for(int k=0;k<LeakWater.Streams;k++)
                for(int j=1;j<LeakWater.Links;j++)
                    Check((LeakWater.Stream(k,j,3,floor,out float girth)-LeakWater.Stream(k,j-1,3,floor,out _)).Length()<.12f && girth>0,"Stream in pieces");
        }
        // Both ways of holding a bar keep it in the palm, with the back of the hand on the other side.
        static void RepairGrip()
        {
            V bar=new V(.1f,-.4f,.5f),along=new V(1,.4f,0);  // Middle of the held bar and its direction.
            foreach(int side in new[]{-1,1})
            {
                var hand=SeaMotion.Palm.Round(side,bar,new V(0,-.6f,.8f),along*-side);
                var reach=bar-hand.Wrist;                    // From the wrist to the bar.
                Check(Math.Abs(V.Dot(hand.Forward,V.Normalize(along)))<.001f && V.Dot(reach,hand.Forward)>.08f && V.Dot(reach,hand.Up)<-.04f && hand.Up.Y>0,"Hand misses the bar on side "+side);
            }
            var suit=new Oilskins{Gloved=true};
            EngineeringMotion.Wrench(suit,bar,along,new V(-.15f,-.45f,.6f),V.UnitZ);
            Check(suit.Right.Curl>.9f && suit.Left.Curl<.3f && (suit.Right.Wrist-bar).Length()<.11f,"Fist off the wrench");
        }
        static void PlateBolts()
        {
            // Against the rail the view is nearly straight down, so the lower two bolts, already snug, are nearer its middle.
            int half=Plate.Tighten(Plate.Tighten(1,2),3);var near=new[]{.8f,.78f,.97f,.96f}; // half: that plate. near: see Plate.Aim.
            Check(Plate.Aim(half,-1,false,near)==0,"A bolt that needs turning comes first");
            Check(Plate.Aim(half,1,true,near)==1,"The bolt being turned stays");
            Check(Plate.Aim(Plate.Tighten(half,0),0,true,near)==2,"Holding on does not move to the next loose bolt");
            Check(Plate.Aim(half,-1,false,new[]{.6f,.6f,.8f,.8f})==-1,"Nothing in view");
            var r=new Rig();var w=r.W;
            w.Risk.Water.Holes=3;w.HatchOpen=true;
            int side=Bilge.Port;
            w.Crew[0].Board(Deck.Hatch);Check(w.Safety(1,SafetyAction.TakePatch,w.Crew[0].Revision,r.Hull),"Take a patch");
            w.Crew[0].Board(Danger.Seam(side));w.Crew[1].Board(Danger.Seam(side));
            r.Keys[1].Keys=Buttons.Work;r.Step(5);Check(w.Readings.PortPlate==0,"No plate without a patch");
            r.Keys[1]=default;w.Risk.Until=-4900; // Phase 200: well clear of the next surge.
            r.Keys[0]=new Command{Panel=Plate.First,Keys=Buttons.Work};r.Step();
            Check(w.Readings.PortPlate==1 && w.Crew[0].Patch==0,"The plate hangs and uses the patch");
            r.Step(34);Check(Plate.Level(w.Readings.PortPlate,0)==1,"One bolt snug");
            r.Step(40);Check(Plate.Level(w.Readings.PortPlate,0)==1,"A bolt cannot get ahead of the others");
            // Two players, no second patch needed. The opposite bolt is quicker.
            r.Keys[0].Panel=Plate.First+3;r.Keys[1]=new Command{Panel=Plate.First+1,Keys=Buttons.Work};r.Step(20);
            Check(Plate.Level(w.Readings.PortPlate,3)==1 && Plate.Level(w.Readings.PortPlate,1)==0,"The opposite bolt seats first");
            r.Keys[0]=r.Keys[1]=default;r.Step(40);
            Check(Plate.Lowest(w.Readings.PortPlate)==0 && Plate.Level(w.Readings.PortPlate,3)==1,"A stopped job stays as it was");
            // A surge with nobody leaning costs one step. Leaning costs nothing. Walking away costs nothing.
            int Kick(Command one,Command two)
            {
                w.Risk.Until=-4900;                // Phase 200, so the kick is 171 ticks away.
                r.Keys[0]=one;r.Keys[1]=two;
                int before=w.Readings.PortPlate;r.Step(175);return before-w.Readings.PortPlate;
            }
            var busy=new Command{Panel=Plate.First,Keys=Buttons.Work}; // Holds a bolt that cannot turn yet.
            var lean=new Command{Keys=Buttons.Brace};
            Check(Kick(busy,lean)==0,"One leans while the other works");
            Check(Kick(default,default)==0,"Nobody working, nothing lost");
            Check(Kick(busy,default)>0,"An unheld plate works loose");
            r.Keys[0]=r.Keys[1]=default;
            int ticks=0; // How long a perfect player takes from here.
            while(w.Risk.Water.Open(side) && ++ticks<900){RepairHand.Seal(ref r.Keys[0],w,0);r.Step();}
            Check(ticks<400 && w.Readings.PortPlate==0 && w.Risk.Water.Holes==Bilge.Starboard,"Sealed");
            // A new hole starts from nothing, and a reset leaves no plate behind.
            w.Crew[1].Board(Danger.Seam(2));w.Crew[1].Patch=1;r.Keys[0]=default;r.Keys[1]=busy;r.Step(5);
            Check(w.Readings.StarPlate==1,"Second plate");
            w.Risk.Water.Holes=0;r.Step();Check(w.Readings.StarPlate==0,"No plate without a hole");
            // Every byte a guest could be shown reads as four bolts, and a surge never tears a plate off.
            for(int plate=1;plate<=Plate.Sealed;plate++)
            {
                int back=1,weight=1; // back: the byte rebuilt from its bolts. weight: what one step of this bolt adds.
                for(int b=0;b<Plate.Bolts;b++,weight*=3)back+=Plate.Level(plate,b)*weight;
                Check(back==plate && Plate.Loosen(plate)>=1 && (plate==1)==(Plate.Loosen(plate)==plate),"Plate byte "+plate);
            }
        }
    }
}
