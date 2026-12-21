using System;
using Minnow;
using V=System.Numerics.Vector3;
using Q=System.Numerics.Quaternion;
sealed class Walkthrough:ISea
{
    public float Height(V p)=>0;
    static void Main()
    {
        if(Plotter.TablePrompt(true,false,false,null)!="Hold N  Open chart and sonar" ||
           Plotter.TablePrompt(true,true,true,null)!="" ||
           Plotter.TablePrompt(true,false,true,"Crew 2")!="Chart in use by Crew 2" ||
           Plotter.TablePrompt(false,false,false,null)!="Hold N  Scan ahead" ||
           Plotter.TablePrompt(false,false,true,null)!="Release N  Stop scanning")
            throw new Exception("Table prompt regression");
        foreach(float acceleration in new[]{.8f,1.3f,2f})
        foreach(int lag in new[]{0,4,8,12,15,18})
            new Walkthrough().Run(acceleration,lag);
    }
    void Run(float acceleration,int lag)
    {
        var w=new Watch();w.Join(1);w.Join(2);w.EnableGrounds(GroundsCrew.Seed);
        var skipper=new GroundsCrew(true);var mate=new GroundsCrew(false);
        var keys=new Command[6];var past=new Sailor[2400];var link=new InputWindow();
        var plots=new PlotState[2400];
        float speed=0,heading=GroundsCrew.Heading;
        V point=GroundsCrew.StartPoint(w.Grounds);
        Frame Hull()=>new Frame(point+V.UnitY*.8f,Q.CreateFromAxisAngle(V.UnitY,heading*MathF.PI/180),
            Soundings.Unit(heading)*speed,V.Zero,point);
        var hull=Hull();
        int prompt=0,mark=0,lead=0,release=0;
        for(int i=0;i<past.Length;i++)
        {
            past[i]=w.Crew[1];
            plots[i]=w.Mate.Display;
            int seen=Math.Max(0,i-lag);
            var sailor=past[seen-seen%2];
            var p=plots[seen-seen%10];
            keys[0]=skipper.Step(i+1,i,w.Crew[0],hull,w.Throttle,w.Mate.Display,false);
            if(skipper.TakeWheel)w.Act(0,ActionKey.Use,hull);
            bool open=w.Readings.Navigator==2;
            var cmd=mate.Step(i+1,i,sailor,hull,w.Throttle,p,open);
            if(!cmd.Valid || !keys[0].Valid)throw new Exception("Invalid input");
            link.Push(cmd);keys[1]=link.Take();
            if(cmd.Panel==0 && Deck.Nearby(sailor.Pos,sailor.Mode,0)==Fixture.Chart && mark==0)prompt++;
            if(mate.Edit.HasValue && w.PlotRequest(2,mate.Edit.Value,0,default,p.Revision,p.Lease,p.Focus.Number,hull))
            {
                if(mate.Edit==Plot.Mark)mark=i;
                if(mate.Edit==Plot.Lead)lead=i;
            }
            // A bounded surge stand-in for the portable check. Unity drives the real vessel.
            speed+=(w.Throttle*acceleration+Hydro.Drag(speed))*Motor.Dt;
            heading+=w.Rudder*speed*.15f;
            point+=Soundings.Unit(heading)*speed*Motor.Dt;
            var next=Hull();w.Tick(keys,hull,next,this);hull=next;
            if(mate.Released && w.Readings.Navigator==0){release=i;break;}
        }
        Console.WriteLine($"surge={acceleration} lag={lag} helm={w.Pilot} prompt={prompt} mark={mark} intercept={lead} release={release} deck={w.Crew[1].Pos}");
        if(w.Pilot!=1 || prompt<100 || mark==0 || lead<=mark || release<=lead ||
            w.Mate.Display.MarkNumber==0 || skipper.RouteAt<0)throw new Exception("Incomplete rehearsal");
    }
}
