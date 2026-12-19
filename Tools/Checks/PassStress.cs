using System;
using Minnow;
using V=System.Numerics.Vector3;
using Q=System.Numerics.Quaternion;

sealed partial class InteractionBench
{
    sealed class Flat : ISea { public float Height(V p)=>0; }

    // Extreme off-axis shots include crouching at the forepeak, a partially
    // open lid, both ballast positions and a continuously rotating deck.
    public static void Stress()
    {
        var rng=new Random(96);
        var sea=new Flat();
        int deck=0,water=0,ice=0,longest=0;
        for(int i=0;i<5000;i++)
        {
            var h=new Frame(new V(1,.7f,2),Q.CreateFromYawPitchRoll(2f,.16f,.18f),
                new V(2,0,-1),new V(.13f,.2f,.18f),new V(1,0,2));
            var host=new Watch();
            host.Join(1);host.Join(2);host.Cargo=rng.Next(-1,2);
            V p;
            do {p=new V((float)rng.NextDouble()*3.8f-1.9f,0,(float)rng.NextDouble()*9.8f-5.13f);}
            while(Deck.Blocked(p,1.78f,host.Cargo));
            host.Crew[0].Board(p);host.IceOpen=i%2==0;host.Fishing.Lid=(byte)rng.Next(24);
            var cmd=new Command[6];
            host.Crew[0].Yaw=cmd[0].Yaw=rng.Next(360);
            host.Crew[0].Pitch=cmd[0].Pitch=rng.Next(-75,79);
            host.Fishing.A=new Rod{Phase=RodPhase.Held,Fish=91,Owner=1,Revision=8};
            Require(host.HandRequest(1,HandAction.Wind,1,2,0,8,91,h),"Wind");
            void Advance()
            {
                var n=h.Advance(Motor.Dt);
                host.Tick(cmd,h,n,sea);
                h=n;
            }
            cmd[0].Keys=i%2==1 ? Buttons.Duck:0;
            for(int j=rng.Next(36);j>0;j--)Advance();
            Require(host.HandRequest(1,HandAction.Release,2,2,0,8,91,h),"Release "+i);
            int ticks=0;
            while(ticks<350 && host.Fishing.A.Phase==RodPhase.Thrown) {Advance();ticks++;}
            longest=Math.Max(longest,ticks);
            var f=host.Fishing;
            Require(f.Hold.Total+f.Pending+f.Hold.Escaped==1,"Lost reservation "+i);
            if(f.A.Phase==RodPhase.Loose && f.A.Fish==91) deck++;
            else if(f.Hold.Escaped==1)water++;
            else if(f.Hold.Total==1)ice++;
            else throw new Exception($"Stuck {i} from {p} at {h.Local(f.A.Point)}");
        }
        Console.WriteLine($"PASS  5000 stress throws, {deck} deck, {water} sea, {ice} tray, maximum {longest} ticks");
    }
}
