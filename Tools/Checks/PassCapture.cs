using System;
using System.IO;
using System.Collections.Generic;
using System.Text.Json;
using Minnow;
using V=System.Numerics.Vector3;
using Q=System.Numerics.Quaternion;

sealed partial class InteractionBench
{
    static float[] Vec(V p)=>new[]{p.X,p.Y,p.Z};
    static float[] Rot(Q q)=>new[]{q.X,q.Y,q.Z,q.W};
    public static void Capture(string path)
    {
        var samples=new List<object>();
        foreach(string scene in new[]{"relay","direct","lid","bare","grip"})
        {
            var b=new InteractionBench(2,false);var w=b.w;
            bool direct=scene=="direct" || scene=="lid";
            if(direct)
            {
                b.Place(0,new V(-1.64f,0,-3.43f),0,1);
                b.Place(1,new V(-.6f,0,-1.3f),-40);
                if(scene=="lid"){w.IceOpen=false;w.Fishing.Lid=0;}
                else w.Fishing.Hold.Land();
            }
            if(scene=="grip" || scene=="relay")w.Crew[1].Gloves=1;
            int end=scene=="relay" ? 182:scene=="lid" ? 153:90;
            for(int t=0;t<end;t++)
            {
                if(t==7 && !direct) Require(b.Hand(1,HandAction.Raise,1),"Ready");
                if(t==16) Require(b.Hand(0,HandAction.Wind,1),"Wind");
                if(t==20) Require(b.Hand(0,HandAction.Release,2),"Throw");
                if(t==31 && (scene=="bare" || scene=="grip")) Require(b.Hand(1,HandAction.Lower,2),"Late");
                if(scene=="relay")
                {
                    var d=IceStation.Tray-w.Crew[1].Pos;
                    float turn=Math.Clamp((t-48)/26f,0,1);
                    b.keys[1].Yaw=-90+turn*(90+MathF.Atan2(d.X,d.Z)*180/MathF.PI);
                    b.keys[1].Pitch=turn*6.8f;
                    if(t==72)Require(b.Hand(1,HandAction.Wind,2),"Relay grip");
                    if(t==108)Require(b.Hand(1,HandAction.Release,3),"Relay throw");
                }
                if(scene=="lid" && t>65 && w.Fishing.A.Phase==RodPhase.Loose)
                {
                    V gap=Fishery.Flat(w.Fishing.A.Point-w.Crew[1].Pos);
                    b.keys[1].Yaw=MathF.Atan2(gap.X,gap.Z)*180/MathF.PI;
                    b.keys[1].Z=gap.Length()>.8f ? 1:0;
                    if(t>=95 && w.FishRequest(2,FishAction.GrabFish,0,w.Fishing.A.Revision,b.hull))b.keys[1].Z=0;
                }
                b.Step();
                var r=w.Fishing.A;
                var pose=new CatchPose(r,0,b.tick*Motor.Dt,r.Timer*Motor.Dt);
                V p=r.Phase==RodPhase.Thrown ? b.hull.Local(r.Point):r.Point;
                object Crew(int i)
                {
                    var s=w.Crew[i];
                    return new {pos=Vec(s.Pos),yaw=s.Yaw,pitch=s.Pitch,glove=s.Gloves,pose=s.Hands.ToString(),reach=Vec(Watch.HandsAt(s))};
                }
                samples.Add(new{scene,t,phase=r.Phase.ToString(),owner=r.Owner,p=Vec(p),rot=Rot(pose.Body),tail=Rot(pose.Rear),
                    fin=Rot(pose.Fin),crew=new[]{Crew(0),Crew(1)},count=w.Fishing.Hold.Count,lid=w.Fishing.Lid,
                    hit=w.Fishing.Event(0)});
            }
            Console.WriteLine($"{scene} {w.Fishing.A.Phase} owner={w.Fishing.A.Owner} count={w.Fishing.Hold.Count}");
            Require(scene switch {"relay"=>w.Fishing.Hold.Count==1,"direct"=>w.Fishing.Hold.Count==2,
                "bare"=>w.Fishing.A.Phase==RodPhase.Loose,_=>w.Fishing.A.Owner==2},"Preview outcome");
        }
        File.WriteAllText(path,JsonSerializer.Serialize(samples));
    }
}
