using System;
using System.IO;
using System.Collections.Generic;
using System.Text.Json;
using Minnow;
using V=System.Numerics.Vector3;

sealed partial class InteractionBench
{
    // Select a genuine first-thrash slip. The catcher raises hands during the warning,
    // with no throw request, target lock or position change after the initial setup.
    public static void SlipCapture(string file)
    {
        for(int seed=1;seed<=200;seed++)
        {
            var b=new InteractionBench(2,false);
            b.Place(0,new V(0,0,-4.23f),0);
            b.Place(1,new V(0,0,-2.13f),180);
            var host=b.w;
            host.Fishing.TripSeed=seed;
            host.Crew[1].Gloves=1;
            host.Fishing.A=new Rod{Phase=RodPhase.Loose,Fish=310,Revision=6,Timer=44,
                Point=host.Crew[0].Pos+new V(.16f,.052f,.43f)};
            Require(host.FishRequest(1,FishAction.GrabFish,0,6,b.hull),"Grip from deck");
            var frames=new List<object>();
            int slip=-1,caught=-1;
            for(int t=0;t<=275;t++)
            {
                if(t==153)Require(b.Hand(1,HandAction.Raise,1),"Hands up");
                if(t>0)b.Step();
                var r=host.Fishing.A;
                Require(r.Fish==310 && host.Fishing.Pending==1 && host.Fishing.Hold.Total==0,"Identity or reservation");
                if(t<=FishGrip.Safe) Require(r.Owner==1 && FishGrip.Strength(r)==0,"Safe interval");
                if(t==FishGrip.Safe+FishGrip.Peak && r.Phase!=RodPhase.Thrown)break;
                if(r.Phase==RodPhase.Thrown && slip<0)slip=t;
                if(r.Owner==2 && caught<0)caught=t;
                var pose=new CatchPose(r,0,t*Motor.Dt,r.Timer*Motor.Dt);
                object Person(int i)
                {
                    var s=host.Crew[i];
                    return new {pos=Vec(s.Pos),yaw=s.Yaw,glove=s.Gloves,pose=s.Hands.ToString(),reach=Vec(Watch.HandsAt(s))};
                }
                frames.Add(new{t,phase=r.Phase.ToString(),owner=r.Owner,age=r.Timer,r.Fish,r.Revision,
                    p=Vec(r.Phase==RodPhase.Thrown ? b.hull.Local(r.Point):r.Point),
                    shift=Vec(FishGrip.Shift(r)),power=FishGrip.Strength(r),rot=Rot(pose.Body),
                    tail=Rot(pose.Rear),fin=Rot(pose.Fin),crew=new[]{Person(0),Person(1)},lid=host.Fishing.Lid,
                    count=host.Fishing.Hold.Count,hit=host.Fishing.Event(0)});
            }
            if(slip<0)continue;
            Require(caught>slip && host.Fishing.A.Owner==2,"Receiver missed");
            Console.WriteLine($"PASS  grip seed {seed}, slip tick {slip}, catch tick {caught}, hook 310");
            File.WriteAllText(file,JsonSerializer.Serialize(frames));
            return;
        }
        throw new Exception("No slip recorded");
    }
}
