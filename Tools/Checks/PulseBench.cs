using System;
using System.Collections.Generic;
using System.Numerics;
using Minnow;
using V=System.Numerics.Vector3;

static class PulseBench
{
    enum Plan { Held, Short, Fast, Long, Jitter, Reference, LoadOnly, Beginner, StraightPump, TrackPump, HudOnly }
    sealed class Water : ISea
    {
        public float Time;
        public bool Waves;
        public float Height(V p)=>Waves ? .35f*MathF.Sin(1.7f*Time+.28f*p.X):0;
    }
    static readonly int[] distances={5,8,11,15,19};
    public static void Run()
    {
        Console.WriteLine("Water,Plan,Rail,Break,Escape,Timeout,Median,Slowest");
        foreach(string condition in new[]{"Flat","Swell","Toward","Away"})
        {
            int mostBlind=0;
            double straight=0,quickBlind=double.MaxValue; // Median seconds: pumping without aiming, and the fastest blind plan.
            foreach(Plan plan in Enum.GetValues<Plan>())
            {
                var water=new Water{Waves=condition=="Swell"};
                var times=new List<int>();
                int broken=0,escaped=0,timeout=0;
                for(int rail=0;rail<6;rail++)
                for(int d=0;d<5;d++)
                for(int id=1;id<=22;id++)
                for(byte bait=0;bait<2;bait++)
                {
                    int sign=rail<3 ? -1:1;
                    Frame Hull(float t)
                    {
                        float speed=condition=="Toward" ? sign*.6f:condition=="Away" ? -sign*.6f:0;
                        var p=new V(speed*t,.8f+(water.Waves ? .21f*MathF.Sin(1.7f*t):0),0);
                        var q=Quaternion.CreateFromAxisAngle(V.UnitZ,water.Waves ? .14f*MathF.Sin(1.8f*t):0);
                        return new Frame(p,q,V.UnitX*speed,V.Zero,p);
                    }
                    water.Time=0;
                    var socket=Hull(0).World(Deck.Socket(rail));
                    var r=new Rod{Phase=RodPhase.Fighting,Owner=1,Fish=id,Bait=bait,Tension=.26f,
                        Point=socket+V.UnitX*(sign*distances[d])};
                    r.DepthMm=(short)MathF.Round((r.LeaderLength+.145f)*1000);
                    r.Point.Y=water.Height(r.Point)-r.Depth;
                    r.Payout=V.Distance(socket,r.Point);
                    FightState rState=default;
                    var guide=new FightGuide();
                    var cmd=new Command{Yaw=sign*90};
                    var rng=new Random(rail*1000+id*20+bait+d);
                    int edge=0,k=0;
                    bool winding=false,up=false;
                    for(;k<2250 && r.Phase==RodPhase.Fighting;k++)
                    {
                        switch(plan)
                        {
                            case Plan.Held: cmd.Keys=Buttons.Reel;break;
                            case Plan.Short: cmd.Keys=k%20<10 ? Buttons.Reel:0;break;
                            case Plan.Fast: cmd.Keys=k%25<15 ? Buttons.Reel:0;break;
                            case Plan.Long: cmd.Keys=k%50<25 ? Buttons.Reel:0;break;
                            case Plan.Jitter:
                                if(k==edge) {winding=!winding;edge+=15+rng.Next(-4,5);}
                                cmd.Keys=winding ? Buttons.Reel:0;break;
                            case Plan.Reference:
                                cmd.Keys=r.Surge ? (r.Slack>.08f ? 0:Buttons.Ease):Buttons.Reel;break;
                            case Plan.HudOnly:
                                // A slower reader sees just the displayed arrow and action.
                                if(k%10==0)
                                {
                                    guide.Observe(r,cmd.Pitch,r.Tension);
                                    cmd.Keys=guide.Hint==RodHint.Ease ? Buttons.Ease:Buttons.Reel;
                                }
                                cmd.Yaw+=guide.Turn*.55f;
                                cmd.Pitch=Math.Clamp(cmd.Pitch+(guide.Hint==RodHint.Raise ? -.63f:.63f),0,16);
                                break;
                            default:
                                // Sample the gauge five times per second. No access to ID, clock or future motion.
                                if(k%10==0)
                                {
                                    if(plan==Plan.LoadOnly)
                                        cmd.Keys=r.Tension>.63f ? Buttons.Ease:Buttons.Reel;
                                    else
                                        cmd.Keys=r.Surge || r.Tension>.72f ? Buttons.Ease:Buttons.Reel;
                                    if(plan==Plan.TrackPump)
                                        cmd.Yaw+=Math.Clamp(r.Pull*16,-8,8);
                                    if(plan>=Plan.StraightPump)
                                        up=cmd.Keys==Buttons.Reel && r.Slack<.1f && (up ? cmd.Pitch>0:cmd.Pitch>=15);
                                }
                                if(plan>=Plan.StraightPump) cmd.Pitch=Math.Clamp(cmd.Pitch+(up ? -.8f:.8f),0,16);
                                break;
                        }
                        water.Time=(k+1)*Motor.Dt;
                        FishFight.Step(ref r,ref rState,rail,Hull(water.Time),cmd,water);
                        if(!float.IsFinite(r.Tension+r.Point.LengthSquared()+r.Payout)) throw new Exception("Invalid state");
                    }
                    if(r.Phase==RodPhase.Alongside) times.Add(k);
                    else if(r.Phase==RodPhase.Broken) broken++;
                    else if(r.Phase==RodPhase.Escaped) escaped++;
                    else if(r.Phase==RodPhase.Fighting) timeout++;
                    else throw new Exception("Unexpected exit "+r.Phase);
                }
                times.Sort();
                int n=times.Count;
                double median=n==0 ? double.NaN:(times[(n-1)/2]+times[n/2])*.01;
                double worst=n==0 ? double.NaN:times[^1]*.02;
                if(plan>=Plan.Short && plan<=Plan.Jitter) {mostBlind=Math.Max(mostBlind,n);quickBlind=Math.Min(quickBlind,median);}
                if(plan==Plan.StraightPump) straight=median;
                // Clicking without looking may land most fish, so that beginners can. Reading the fish must land no fewer, in two thirds of the time.
                if(plan==Plan.TrackPump && !(median<straight && n>=mostBlind && median*1.5<quickBlind))
                    throw new Exception("No tracking advantage in "+condition);
                if(plan==Plan.HudOnly && !(n>=mostBlind && median*1.5<quickBlind))
                    throw new Exception("Displayed cues failed to beat blind winding in "+condition);
                Console.WriteLine(FormattableString.Invariant($"{condition},{plan},{n},{broken},{escaped},{timeout},{median:F2},{worst:F2}"));
            }
        }
    }
}
