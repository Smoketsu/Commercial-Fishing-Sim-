using System;
using System.Linq;
using System.IO;
using System.Numerics;
using System.Text.Json;
using Minnow;
using Minnow.Editor;
using static System.MathF;
using Q=System.Numerics.Quaternion;
using V=System.Numerics.Vector3;

var kit=Loft.Tackle();
int total=0;
foreach(var part in kit.Parts)
{
    int count=0;
    foreach(var batch in part.Value.Faces)
    {
        var p=batch.Value;
        var n=part.Value.Normals[batch.Key];
        for(int i=0;i<p.Count;i++)
        {
            var uv=part.Value.UVs[batch.Key][i]*Loft.GearUVScale;
            if(!(Abs(uv.X)<.49f && Abs(uv.Y)<.49f)) throw new Exception("Palette spill in "+part.Key);
            if(!float.IsFinite(p[i].LengthSquared()) || !(Abs(n[i].Length()-1)<.001f))
                throw new Exception("Bad geometry in "+part.Key);
            if(i%3==0 && V.Cross(p[i+1]-p[i],p[i+2]-p[i]).LengthSquared()<1e-15f)
                throw new Exception("Zero area in "+part.Key);
        }
        count+=p.Count/3;
    }
    if(count==0) throw new Exception("Empty gear");
    Console.WriteLine($"{part.Key,-14} {count,5}");
    total+=count;
}
Console.WriteLine($"{total} triangles across {kit.Parts.Count} shared parts");

// Record a real Watch fight. Only the inputs, flat water and review camera are staged.
// Port rail in world space transformed to first-person +Z forward at the camera.
float[] Vec(V p)=>new[]{p.X,p.Y,p.Z};
float[] Rot(Q q)=>new[]{q.X,q.Y,q.Z,q.W};
V Relative(V p)=>new V(p.Z+1.5f,p.Y-2.43f,-p.X-1.65f);
var host=new Watch();
host.Reset();host.Join(1);
var hull=new Frame(V.UnitY*.8f,Q.Identity,V.Zero,V.Zero,V.UnitY*.8f);
var keys=new Command[6];
var sea=new Still();
host.Crew[0].Board(Deck.Casting(0));
host.Crew[0].Yaw=keys[0].Yaw=-90;
void Ask(FishAction a)
{
    if(!host.FishRequest(1,a,0,host.Fishing.A.Revision,hull)) throw new Exception("Rejected "+a);
}
Ask(FishAction.Take);Ask(FishAction.Cast);
void Step()=>host.Tick(keys,hull,hull,sea);
for(int j=0;j<150;j++) Step();
var view=new RailPlayback();
var frames=new System.Collections.Generic.List<object>();
int tick=0;
for(int i=0;i<480;i++)
{
    while(tick<i*50/24)
    {
        if(tick==20) Ask(FishAction.Strike);
        var rod=host.Fishing.A;
        // First take strain, then ease briefly during the run, retrieve the slack and land.
        keys[0].Keys=rod.Phase!=RodPhase.Fighting ? 0:
            rod.Surge && rod.Timer%200>=148 ? Buttons.Ease:Buttons.Reel;
        Step();
        tick++;
    }
    var r=host.Fishing.A;
    if(r.Phase==RodPhase.Broken) throw new Exception("Preview broke line");
    float t=i/24f;
    var m=view.Sample(r,0,host.Fishing.Hold.Clock,1/24f,true,r.Winding!=0);
    var eye=Q.CreateFromAxisAngle(V.UnitX,.245f+.022f*Sin(t*1.85f));
    V FromEye(V p)=>V.Transform(p,eye);
    V tip=FromEye(m.Grip+V.Transform(m.Tip(),m.Aim));
    float lift=r.Phase==RodPhase.Alongside ? RodMotion.Ramp(view.Age/.48f):0;
    V point=V.Lerp(Relative(view.Point),FromEye(new V(-.205f+.04f*m.Whip,.19f,1.04f)),lift);
    if(r.Phase==RodPhase.Dip) point.Y+=-.145f+.05f*m.Surface;
    Q swim=Q.CreateFromAxisAngle(V.UnitY,PI/2)*view.Swim;
    var display=eye*Q.CreateFromYawPitchRoll(0,-1.22f-.15f*m.Surface,-1.07f-.49f*m.Whip);
    var body=Rot(Q.Slerp(swim,display,lift));
    if(Abs(body.Sum(x=>x*x)-1)>.001f) throw new Exception("Invalid body pose at "+i);
    var arc=new LineArc(tip,point,view.Slack);
    var spl=view.Splash;
    if(i%12==0)Console.WriteLine($"{i} {r.Phase} {r.Tension:F2} slack {r.Slack:F2} depth {r.Depth:F2} pull {r.Pull:F2}  pos {point.X:F1},{point.Z:F1}");
    frames.Add(new System.Collections.Generic.Dictionary<string,object>{
        ["t"]=t,["phase"]=r.Phase.ToString(),["age"]=view.Age,["eye"]=Rot(eye),
        ["grip"]=Vec(m.Grip),["aim"]=Rot(m.Aim),["left"]=Vec(m.Left),
        ["crank"]=Rot(m.Crank),["rotor"]=Rot(m.Rotor),["rear"]=Rot(m.Rear),["fin"]=Rot(m.Fin),["tip"]=Vec(tip),
        ["joints"]=Enumerable.Range(0,RodMotion.Sections).Select(j=>Rot(m.Joint(j))).ToArray(),
        ["arc"]=Enumerable.Range(0,LineArc.Steps+1).Select(j=>Vec(arc.At(j))).ToArray(),
        ["body"]=body,["mouth"]=Vec(point),["impact"]=Vec(Relative(spl.Centre)),
        ["foam"]=Vec(spl.Foam),["wash"]=Vec(spl.Wash),["spray"]=Vec(spl.Spray),["Wake"]=view.Wake,
        ["Slack"]=r.Slack,["Depth"]=r.Depth,["Pull"]=r.Pull,["Tension"]=r.Tension,
        ["Surge"]=r.Surge,["Winding"]=r.Winding,["Payout"]=r.Payout,["lift"]=lift
    });
    if(lift>=1 && view.Age>1.6f) break;
}
if(host.Fishing.A.Phase!=RodPhase.Alongside) throw new Exception("Fish did not reach the rail");
Ask(FishAction.Lift);
if(host.Fishing.Hold.Total!=1) throw new Exception("Catch count");
Console.WriteLine($"Recorded {frames.Count} poses and one verified lift");
if(args.Length>0)
{
    var parts=kit.Parts.ToDictionary(p=>p.Key,p=>p.Value.Faces.Select(b=>{
        var (metal,gloss)=Loft.GearFinish(b.Key);
        return new {colour=b.Key,metal,gloss,points=b.Value.Select(Vec),normals=p.Value.Normals[b.Key].Select(Vec)};
    }));
    File.WriteAllText(args[0],JsonSerializer.Serialize(new{parts,frames,axle=Vec(RodMotion.Axle),drum=Vec(RodMotion.Drum),
        fore=RodMotion.Fore,section=RodMotion.Section,tail=RodMotion.TailJoint,fin=RodMotion.FinJoint}));
}

sealed class Still : ISea {public float Height(V p)=>0;}
