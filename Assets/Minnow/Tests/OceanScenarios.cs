using System;
using System.Collections.Generic;
using System.Numerics;
using V=System.Numerics.Vector3;
namespace Minnow
{
    public static partial class Scenarios
    {
        sealed class TestWater : ISea
        {
            public float Level;
            public float Height(V p)=>Level;
        }
        static Frame Ship(float z,float speed,float x=0,float roll=0)
        {
            V o=new V(x,.8f,z);
            return new Frame(o,Quaternion.CreateFromAxisAngle(V.UnitZ,roll),V.UnitZ*speed,V.Zero,o-V.UnitY*.85f);
        }
        static void LaunchControl()
        {
            Check(Hydro.DriveFactor(1,0,.2f)==1.2f,"No launch assist");
            foreach(float speed in new[]{-4f,0,2,5,7})
            {
                foreach(float gas in new[]{-.55f,0,.2f,.25f})
                    Check(Hydro.DriveFactor(gas,speed,.2f)==1,"Docking or reverse assist");
                Check(Hydro.DriveFactor(1,speed,0)==1,"Stock setting");
            }
            float prior=1.2f;
            for(float v=0;v<10;v+=.02f)
            {
                float f=Hydro.DriveFactor(.85f,v,.2f);
                Check(f<=prior+.000001f && f>=1 && (v<6.5f || f==1),"Cruise fade");
                prior=f;
            }
        }
        static void RudderBurst()
        {
            Check(MathF.Abs(Hydro.RudderFlow(7.2f,1)-(7.2f+1.35f))<.05f,"Top speed turning changed");
            Check(Hydro.RudderFlow(0,1)>.5f*Hydro.RudderFlow(7.2f,1),"A burst at rest does not swing her");
            Check(Hydro.RudderFlow(2,-.55f)<2 && Hydro.RudderFlow(-1,-.55f)<-1,"Astern power");
            foreach(float speed in new[]{-4f,-1,0,1,2,5,7}) // Boat speed ahead, m/s.
            {
                Check(Hydro.RudderFlow(speed,0)==speed,"Coasting steers by speed alone");
                float prior=speed; // Flow at the lever setting before this one.
                for(float gas=.05f;gas<=1;gas+=.05f)
                {
                    float flow=Hydro.RudderFlow(speed,gas);
                    Check(flow>prior,"More throttle, less rudder");
                    prior=flow;
                }
            }
        }
        static void BrakeWash()
        {
            // Exercise the braking interval around 22.4 s of the GearWake capture.
            // Measure actual foam footprints, independent of the signed lever.
            foreach(int hz in new[]{25,50,60,120})
            {
                var fx=new SailingWater();
                var water=new TestWater();
                float z=0;
                float Behind(Frame f)
                {
                    float peak=0;
                    for(int j=0;j<fx.Count;j++)
                    {
                        var patch=fx.Patches[j];
                        V p=f.Local(patch.Position);
                        if(patch.Jet && MathF.Abs(p.X)<.5f && p.Z< -fx.Transom-.5f)
                            peak=MathF.Max(peak,patch.Foam);
                    }
                    return peak;
                }
                for(int i=0;i<=6*hz;i++)
                {
                    float t=i/(float)hz,speed=3.25f-1.21f*t;
                    z+=speed/hz;
                    var f=Ship(z,speed);
                    fx.Step(f,water,t,1,t<.5f?.52f:-.55f,1);
                    if(MathF.Abs(speed)<1 && t>1)
                        Check(Behind(f)>.08f,"Bare transom while braking at "+hz+" Hz");
                    if(speed< -2)Check(Behind(f)==0,"Braking foam followed sustained reverse");
                }
                var stationary=Ship(z,0);
                fx.Step(stationary,water,6.02f,1,-.55f,1);
                Check(Behind(stationary)>0,"No low-speed boil");
                water.Level=-3;
                fx.Step(stationary,water,6.04f,1,-.55f,1);
                Check(Behind(stationary)==0,"Dry prop made braking foam");
                water.Level=float.NaN;
                fx.Step(stationary,water,6.06f,1,-.55f,1);
                Check(Behind(stationary)==0 && fx.Wash==0,"Missing prop sample left braking foam");
                water.Level=0;
                fx.Step(stationary,water,6.08f,2,0,1);
                Check(fx.Count==0,"Tow retained braking foam");
            }
        }
        static void PropWash()
        {
            BrakeWash();
            var a=new SailingWater();
            for(int i=0;i<50;i++)a.Step(Ship(0,0),sea,i*.02f,0,1,0);
            Check(a.Stations==0 && a.Wash>.95f && a.Patches[0].Position.Z< -5.5f,"Standing wash");
            for(int i=50;i<100;i++)a.Step(Ship(0,0),sea,i*.02f,0,-.55f,0);
            Check(a.Wash<-.5f && a.Patches[3].Position.Z> -5.5f,"Astern jet");
            for(int i=100;i<200;i++)a.Step(Ship(i*.1f,5),sea,i*.02f,0,0,0);
            Check(a.Stations>=9 && MathF.Abs(a.Wash)<.001f && a.Hiss>.5f,"Coasting wake");
            for(int i=200;i<650;i++)a.Step(Ship(20,0),sea,i*.02f,0,0,0);
            Check(a.Stations>0 && a.Drops==0 && MathF.Abs(a.Wash)<.001f,"Track lost with engine cut");
            for(int i=650;i<1410;i++)a.Step(Ship(20,0),sea,i*.02f,0,0,0);
            Check(a.Stations==0 && a.Count==0 && a.Drops==0,"Residual wake");
        }
        static void WakeContinuity()
        {
            var a=new SailingWater();
            for(int i=0;i<240;i++)a.Step(Ship(i*.12f,6,800),sea,i*.02f,1,.85f,0);
            int n=a.Stations;
            Check(n>=27 && n<30,"Station spacing");
            a.Step(Ship(29,6,800),sea,4.85f,1,.85f,0);
            Check(a.Stations>=n,"Packet gap cleared trail");
            a.Step(Ship(29,6,800),sea,4.8f,1,.85f,0);
            Check(a.Stations>=n,"Minor clock reversal");
            a.Step(Ship(29,6,800),sea,4.9f,2,.85f,0);
            Check(a.Stations==1 && a.Drops==0,"Epoch cut");
            a.Step(Ship(0,6),sea,4.92f,2,.85f,0);
            Check(a.Stations==1,"Teleport");
            a.Step(Ship(0,0),sea,8,2,0,0);
            Check(a.Stations==0,"Stale display");
            for(int i=0;i<18000;i++)
            {
                float t=i*.02f,yaw=t*.3f;
                V p=new V(20*(1-MathF.Cos(yaw)),.8f,20*MathF.Sin(yaw));
                var q=Quaternion.CreateFromAxisAngle(V.UnitY,yaw);
                a.Step(new Frame(p,q,V.Transform(V.UnitZ*6,q),V.UnitY*.3f,p),sea,t+10,3,.9f,1);
                Check(a.Count<=a.Patches.Length && a.Drops<=256 && a.Stations<=SailingWater.Capacity,"Unbounded trail");
            }
            Check(a.Stations>=40 && a.Drops>0,"Turn trail missing");
            bool behind=false;
            for(int j=0;j<a.Count;j++)
            {
                var p=a.Patches[j];
                if(p.Lane!=2 || p.Age<8 || p.Age>12)continue;
                behind|=V.Dot(p.Forward,a.Patches[0].Forward)<-.65f;
            }
            Check(behind,"History rotated with ship");
            a.Clear();
            Check(a.Stations+a.Drops+a.Count==0,"Reset");
            foreach(int hz in new[]{25,50,60,120})
            {
                a.Clear();
                a.Wind=V.Zero;
                for(int i=0;i<=30*hz;i++)
                {
                    float t=i/(float)hz;
                    a.Step(Ship(6*t,6),sea,t,4,.7f,0);
                }
                Check(a.Stations>=136 && a.Stations<=138,"Cruise history at "+hz+" Hz");
                Check(a.Count<=170,"Cruise projection budget");
                int rows=0;
                float width=0,oldest=0;
                for(int j=0;j<a.Count;j++)
                {
                    var p=a.Patches[j];
                    if(p.Lane==0)continue;
                    Check(p.Age>=0 && p.Age<24 && p.Width>0 && p.Foam>=0,"Invalid strip");
                    Check(!p.Join || (j>=3 && a.Patches[j-3].Lane==p.Lane),"Strip crosses lanes");
                    if(p.Lane!=2)continue;
                    Check(MathF.Abs(p.Position.Z-(174.5f-6*p.Age))<.03f,"Track drift");
                    Check(p.Width>=width,"Wash contracted");
                    width=p.Width;oldest=p.Age;rows++;
                }
                Check(oldest>22 && rows>35,"Short cruise trail");
                a.Step(Ship(179.95f,-2),sea,30.02f,4,-.5f,0);
                int starts=0;
                for(int j=0;j<a.Count;j++)
                    if(a.Patches[j].Lane==2 && !a.Patches[j].Join)starts++;
                Check(starts==2,"Reversal bridged separate wakes");
            }
        }
        static void WiperSweep()
        {
            foreach(int rate in new[]{25,50,60,120})
            {
                var w=new WetGlass();
                float dt=1f/rate;
                for(int i=0;i<rate;i++)w.Step(dt,V.Zero,0);
                Check(!w.Wet && w.X== -WetGlass.Travel,"Dry wipe");
                for(int i=0;i<rate/2;i++)w.Step(dt,V.One,.13f);
                Check(w.Wet && !w.Sweeping && w.Count>0,"No visible deposit before wipe");
                int Middle(int pane)
                {
                    int n=0;
                    for(int y=65;y<190;y++)
                    for(int x=30;x<162;x++)
                        if(w.Film[WetGlass.Stride*y+pane*WetGlass.Width+x]>0)n++;
                    return n;
                }
                for(int p=0;p<3;p++)Check(Middle(p)>120,"Missed front pane");
                float far=w.X;
                for(int i=0;i<rate*4;i++)
                {
                    w.Step(dt,V.Zero,-.12f);
                    far=MathF.Max(far,w.X);
                    float travel=WetGlass.BladeY(w.X)-WetGlass.Mount;
                    Check(MathF.Abs(w.X)<=WetGlass.Travel &&
                        MathF.Abs(WetGlass.BladeY(w.X))+WetGlass.HalfBlade<WetGlass.HalfHeight &&
                        MathF.Abs(travel*travel+w.X*w.X-WetGlass.Arm*WetGlass.Arm)<.00001f,
                        "Blade left pane or arm length changed");
                    if(w.Sweeping)
                    {
                        int col=(int)((w.X+WetGlass.HalfWidth)*WetGlass.Width/(2*WetGlass.HalfWidth));
                        for(int p=0;p<3;p++)
                        for(int y=65;y<190;y++)
                            Check(w.Film[y*WetGlass.Stride+p*WetGlass.Width+col]==0,"Missed glass behind blade");
                    }
                }
                Check(far>.33f && w.X== -WetGlass.Travel && w.Cycles==2 && !w.Sweeping,"Sweep range or park");
                for(int p=0;p<3;p++)Check(Middle(p)<30,"Runoff obscures sightline");
                w.Step(.24f,V.One,0);
                Check(!w.Wet && w.Count==0 && Array.TrueForAll(w.Film,h=>h==0),"Glass survived clock cut");
            }
        }
        static void OverBow()
        {
            foreach(int rate in new[]{25,50,120})
            {
                var fx=new SailingWater();
                var water=new TestWater{Level=1.68f};
                float dt=1f/rate;
                int i=0;
                void Step(int epoch=1,float severity=1)
                {
                    fx.Step(Ship(i*dt*5,5),water,i*dt,epoch,1,severity);
                    i++;
                }
                for(int j=0;j<rate;j++)Step();
                Check(fx.Overwash==0 && fx.Flecks==0,"Water below lip");
                water.Level=2.3f;
                for(int j=0;j<rate/2;j++)Step();
                Check(fx.Shelter>0 && fx.Overwash>.5f && fx.Flecks>0 &&
                    fx.Flecks<=fx.Spindrift.Length,"Missing or unbounded breaker");
                int mid=SailingWater.Columns*(SailingWater.Rows/2)+SailingWater.Columns/2;
                Check(fx.Sheet[mid].Opacity>.8f,"Crest did not cross forepeak");
                var hull=Ship((i-1)*dt*5,5);
                foreach(var p in fx.Sheet)Check(hull.Local(p.Position).Z>4.75f,"Sheet entered cabin");
                for(int j=0;j<fx.Flecks;j++)
                    Check(hull.Local(fx.Spindrift[j].Position).Z>4.75f,"Spray entered cabin");
                water.Level=0;
                for(int j=0;j<2*rate;j++)Step();
                Check(fx.Overwash==0 && fx.Flecks==0 && fx.Shelter==0,"Runoff did not clear");
                water.Level=2.3f;
                for(int j=0;j<rate/2;j++)Step();
                water.Level=float.NaN;
                Step();
                Check(fx.Overwash==0 && fx.Flecks==0 && fx.Shelter==0,"Lost projection retained sheet");
                water.Level=2.3f;
                Step();
                Check(fx.Overwash==0 && fx.Flecks==0,"False breaker on reacquisition");
                Step();Step(2);
                Check(fx.Overwash==0 && fx.Flecks==0 && !fx.Glass.Wet,"Cut retained old breaker");
                for(int j=0;j<rate;j++)Step(2,.5f);
                Check(fx.Overwash==0 && fx.Shelter==0,"Ordinary sea changed");
            }
        }
        sealed class MissingStrip : ISea
        {
            public int Queries;
            public float Height(V p)
            {
                Queries++;
                return p.Z>-.6f && p.Z<1.3f && p.X<0?float.NaN:0;
            }
        }
        static void ContactGeometry()
        {
            var fx=new SailingWater();
            var gap=new MissingStrip();
            fx.Step(Ship(0,6),gap,0,1,.7f,0);
            Check(gap.Queries==45,"Extra display probes");
            int left=0,right=0;
            for(int i=0;i<SailingWater.Ribs;i++)
            {
                if(fx.ValidRib[i])left++;
                if(fx.ValidRib[i+SailingWater.Ribs])right++;
            }
            Check(left>0 && left<right && right==SailingWater.Ribs,"Projection gap bridged");
            for(int i=1;i<=100;i++)fx.Step(Ship(i*.12f,6),sea,i*.02f,1,.7f,0);
            int fans=0;
            for(int k=0;k<fx.Drops;k++)if(fx.Spray[k].Fan)fans++;
            Check(fans>0 && fans<fx.Drops,"Spray breakup");
            for(int side=0;side<2;side++)
            {
                int rib=side*SailingWater.Ribs+8;
                var root=fx.Contact[rib*SailingWater.Across+2];
                int row=(side*SailingWater.PeelRows+8)*SailingWater.PeelWidth;
                var tip=fx.Peel[row+SailingWater.PeelWidth-1];
                Check(fx.Peel[row].Position==fx.Contact[rib*SailingWater.Across+1].Position &&
                    fx.Peel[row+1].Position==root.Position,"Detached bow sheet");
                Check(MathF.Abs(tip.Position.X)>MathF.Abs(root.Position.X) && tip.Position.Y>root.Position.Y,"Sheet folded inward");
            }
            // Sweep both rails through a heavy roll. Every rendered spray
            // strip must start on the matching contact strip, at both roll extremes.
            int[] attached=new int[2];
            for(int i=1;i<=400;i++)
            {
                float t=2+i*.02f,roll=.48f*MathF.Sin(t*1.6f);
                fx.Step(Ship(6*t,6,0,roll),sea,t,1,.7f,1);
                for(int side=0;side<2;side++)
                for(int j=0;j<SailingWater.PeelRows;j++)
                {
                    int rib=side*SailingWater.Ribs+j;
                    if(!fx.ValidRib[rib])continue;
                    int row=(side*SailingWater.PeelRows+j)*SailingWater.PeelWidth;
                    if(fx.Peel[row+1].Foam<=0)continue;
                    if(MathF.Abs(roll)>.35f)attached[side]++;
                    for(int k=0;k<2;k++)
                        Check(fx.Peel[row+k].Position==fx.Contact[rib*SailingWater.Across+k+1].Position,
                            "Rolling spray root detached");
                }
            }
            Check(attached[0]>0 && attached[1]>0,"No spray at peak roll");
            fx.Clear();
            Check(!Array.Exists(fx.ValidRib,v=>v) && fx.Drops==0 && fx.Flow==0,"Stale contact on cut");
            fx.DrawContact=false;fx.SprayScale=0;
            for(int i=0;i<50;i++)fx.Step(Ship(i*.12f,6),sea,i*.02f,2,.7f,0);
            Check(!Array.Exists(fx.ValidRib,v=>v) && fx.Drops==0,"Disabled contact");
        }
        // White water under Ocean's clear noon and its clear night, as bright as the camera shows it.
        static void NightFoam()
        {
            const float lens=9.19f;                         // How many times more light the camera lets in at night, 3.2 stops.
            V day=SailingWater.FoamRadiance(72000,.8f,V.One,10),night=SailingWater.FoamRadiance(500,.72f,V.One,10,500/72000f)*lens;
            Check(day==SailingWater.FoamRadiance(72000,.8f,V.One,10,1),"the day has all of its skylight");
            Check(night.Y>.02f*day.Y && night.Y<.1f*day.Y,"dim at night, but not gone: "+night.Y/day.Y);
        }
        // Every region away from home has water of its own, inside what HDRP takes, and no two could be mistaken for each other.
        static void RegionWater()
        {
            var seen=new List<SeaLook>(); // Looks so far.
            foreach(var region in Region.All)
            {
                var look=SeaLook.Of(region.Id);
                Check(look==SeaLook.Of(region.Id),region.Name+" is a new object each time, which would repaint the sea every frame");
                bool Share(V v)=>V.Min(v,V.Zero)==V.Zero && V.Max(v,V.One)==V.One; // All three between 0 and 1.
                Check(V.Min(look.Color,V.Zero)==V.Zero && Share(look.Through) && Share(look.Glow) && look.Down>0 && look.Ripple>0 && look.Ripple<=1.5f && look.Foam>0,region.Name+" is out of range");
                foreach(var other in seen)Check(V.Distance(other.Color,look.Color)>.05f && V.Distance(other.Through,look.Through)>.05f,region.Name+" looks like another region");
                seen.Add(look);
            }
            const int size=128;            // As in Ocean.Streaks.
            var calm=SeaLook.Streaks(size,24);
            int still=0;                   // Points inside a calm streak.
            float step=0,seam=0;           // Largest change to the next point, inside the square and over its edge.
            for(int i=0;i<calm.Length;i++)
            {
                Check(calm[i]>=.299f && calm[i]<=1,"Ripples out of range");
                if(calm[i]<.65f)still++;
                float change=Math.Abs(calm[i]-calm[i%size==size-1?i-size+1:i+1]);
                if(i%size==size-1)seam=Math.Max(seam,change);else step=Math.Max(step,change);
            }
            Check(still>calm.Length/10 && still<calm.Length/3,"Too few or too many calm streaks");
            Check(seam<=step,"The streaks show an edge where they repeat");
        }
        static void SurfLines()
        {
            foreach(var region in Region.All)
            {
                var rows=Surf.Rows(region.Id);
                bool Wet(V p,float pad)=>Region.WaterOf(region.Id) is IPracticeWater water?water.Clearance(p)>=pad:InletShore.Home(p,true,pad);
                Check(rows.Count>200 && rows[0].First,region.Name+" has no surf");
                float most=0;                  // Hardest hit place.
                int wrong=0;                   // Rows whose own point is out at sea.
                int start=0;                   // First row of this strip.
                for(int i=0;i<rows.Count;i++)
                {
                    var r=rows[i];
                    Check(Math.Abs(r.Out.Length()-1)<.001f && r.Strength>=0 && r.Strength<=1,region.Name+" has a bad row");
                    V chart=r.At;              // The row's place on the charted outline. An iceberg's surf lies on its ice, inside its circle.
                    for(int b=0;b<IceStrait.Bergs.Length && region.Id==RegionId.IceStrait;b++)
                    {
                        var berg=IceStrait.Bergs[b];V way=r.At-berg.Point;
                        if(way.Length()>berg.Radius)continue;
                        Check(Math.Abs(way.Length()-IceStrait.BergReach(b,way))<.01f,$"The surf of berg {b} is off its ice");
                        chart=berg.Point+V.Normalize(way)*berg.Radius;
                    }
                    Check(Wet(chart+r.Out,.5f),region.Name+" has surf on land");
                    bool reef=region.Id==RegionId.NoioBay && NoioBay.Map.Depth(chart) is >.6f and <5 && NoioBay.Map.Clearance(chart)>5; // One of her breakers, over a shallow reef.
                    if(Wet(chart,.05f) && !reef)wrong++;
                    Check(r.First || V.Distance(r.At,rows[i-1].At)<=Surf.Step*1.25f,region.Name+" has surf across a gap"); // Along an iceberg's slanted edges the rows lie a little farther apart.
                    if(r.First)start=i;
                    else if(i-start>2 && V.Distance(r.At,rows[start].At)<.01f)Check(Math.Abs(r.Along-rows[start].Along)<.01f,region.Name+" has a seam in its surf");
                    if(V.Distance(r.At,Harbor.Berth)<60)Check(r.Strength<=.31f,region.Name+" has surf in the harbor");
                    most=Math.Max(most,r.Strength);
                }
                Check(wrong==0,region.Name+" has surf away from its coast");
                Check(most>.7f,region.Name+" has no open coast");
            }
        }
        static void WetShoulder()
        {
            ContactGeometry();
            var a=new SailingWater();
            var water=new TestWater();
            a.Step(Ship(0,5),water,0,1,0,0);
            water.Level=.07f;
            a.Step(Ship(.1f,5),water,.02f,1,0,0);
            Check(a.Slap>.5f && a.Drops>0,"Plunge");
            water.Level=.14f;
            a.Step(Ship(.2f,5),water,.04f,1,0,0);
            Check(a.Slap==0,"Repeated slap");
            water.Level=float.NaN;
            a.Step(Ship(.3f,5),water,.06f,1,0,0);
            Check(a.Hiss==0 && a.Wash==0,"Fallback splash");
            water.Level=0;
            a.Step(Ship(.4f,5,0,.4f),water,.08f,1,0,0);
            Check(a.Slap==0,"False impact on re-acquisition");
            int wet=0,dry=0;
            for(int i=0;i<a.Count;i++)
            {
                var p=a.Patches[i];
                if(p.Position.Z<1 || p.Position.Z>5.6f)continue;
                if(p.Position.X<0)wet++;else dry++;
            }
            Check(wet>dry,"Dry shoulder as strong as wet side");
        }
    }
}
