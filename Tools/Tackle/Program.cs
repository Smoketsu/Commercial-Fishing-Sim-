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
            var point=part.Value.UVs[batch.Key][i];
            if(batch.Key==Finishes.Livery)
            {
                var q=Loft.GearInk(point);
                if(!(q.X>0 && q.X<1 && q.Y>.125f && q.Y<1)) throw new Exception("Gear label outside atlas");
            }
            else
            {
                var uv=point*Loft.GearUVScale;
                if(!(Abs(uv.X)<.49f && Abs(uv.Y)<.49f)) throw new Exception("Palette spill in "+part.Key);
            }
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

// Project an egg round each glove, including the moving crank hand. The detailed glove
// bends in Unity, so its own vertices are not here. Reserve
// the whole dial square and report the closest gap in 850-high HUD units.
if(args.Length>0 && args[0]=="--clearance")
{
    // Points on the egg, metres from the middle of the hold. middle, half: its centre and half its size,
    // a tenth larger than the simple gloves this check was made for. i, z, r: point, its height and the width there, as shares.
    V[] Egg(V middle,V half)=>Enumerable.Range(0,200).Select(i=>{float z=1-(i+.5f)/100,r=Sqrt(1-z*z);return middle+half*new V(r*Cos(i*2.4f),r*Sin(i*2.4f),z);}).ToArray();
    var gloves=new[]{Egg(new V(.012f,.004f,-.01f),new V(.058f,.057f,.064f)),Egg(new V(-.017f,-.003f,-.004f),new V(.06f,.048f,.048f))}; // Right, left.
    int count=0,overlaps=0;
    foreach(float aspect in new[]{4f/3,16f/10,16f/9,1.85f,1.90f,2f,21f/9})
    foreach(float fov in new[]{55f,62,68,78,105})
    {
        const float h=850;
        float w=h*aspect,x=FightDial.Left(w,h),y=FightDial.Top(w,h);
        float zoom=h*.5f/Tan(fov*PI/360),gap=float.MaxValue;
        foreach(float side in new[]{-1f,0,1})
        foreach(float height in new[]{0f,1})
        foreach(float load in new[]{.03f,.54f,.98f,1.19f})
        foreach(float tug in new[]{0f,.25f,.5f,.75f,1}) // How hard the fish pulls, see RailPlayback.Tug.
        for(int j=0;j<60;j++)
        {
            float time=j*.02f;
            var pose=new RodMotion(RodPhase.Fighting,time,time,load,1.4f*time,load>.5f,side,0,height,false,tug);
            FightFraming.Rig(pose,fov,aspect,true,new V(3*side,-2,6),out var grip,out var aim);
            for(int hand=0;hand<2;hand++)
            {
                V centre=hand==0 ? grip:grip+V.Transform(pose.Left,aim);
                float right=0,top=h;
                foreach(var vertex in gloves[hand])
                {
                    var pt=centre+V.Transform(vertex,aim);
                    right=Max(right,w*.5f+pt.X*zoom/pt.Z);
                    top=Min(top,h*.5f-pt.Y*zoom/pt.Z);
                }
                // Include the needle protrusion and outline at both limits.
                float distance=Max(x-right,top-y-FightDial.Scale*FightDial.Size)-10;
                gap=Min(gap,distance);
                if(distance<0) overlaps++;
            }
            count++;
        }
        Console.WriteLine($"Aspect {aspect:F3} FOV {fov} minimum gap {gap:F1}");
    }
    Console.WriteLine($"{count} poses, {overlaps} possible glove overlaps");
    if(overlaps!=0) throw new Exception("Dial clearance");
    return;
}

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
bool hybrid=args.Length>1 && args[1]=="hybrid";
using var overlay=hybrid ? new Overlay(args[0]+".rgba"):null;
bool feeding=args.Length>1 && args[1]=="feeding";
int wait=0;
if(feeding)
{
    int start=155;
    var candidate=host.Fishing;
    // Pick a real cast time that demonstrates the double tap. Never force host state.
    while(true)
    {
        candidate.Hold.Clock=start;
        var plan=new Rod{Revision=candidate.A.Revision+2};
        candidate.PlanCast(ref plan,0);
        if(plan.Style==Approach.DoubleTap) {wait=plan.Timer;break;}
        start++;
        if(start>195) throw new Exception("No double tap");
    }
    for(int i=0;i<start-150;i++) Step();
    Console.WriteLine($"Casting on tick {start}");
}
Ask(FishAction.Take);
void Step()=>host.Tick(keys,hull,hull,sea);
int lead=hybrid ? 55:0;
if(!feeding) {Ask(FishAction.Cast);wait=host.Fishing.A.Timer;for(int j=0;j<wait-lead;j++) Step();}
var guide=new FightGuide();
var response=guide;
int runStart=-1;
float drag=0;
var view=new RailPlayback();
var focus=new FightFraming();
var frames=new System.Collections.Generic.List<object>();
int tick=feeding ? -150:0;
for(int i=feeding ? -72:0;i<480;i++)
{
    while(tick<i*50/24)
    {
        if(tick==(hybrid ? lead+37:20)+(feeding ? wait:0)) Ask(FishAction.Strike);
        var rod=host.Fishing.A;
        if(hybrid)
        {
            // A short late reaction to the first run, then recover on the gauge.
            if(rod.Phase==RodPhase.Fighting)
            {
                guide.Observe(rod,keys[0].Pitch,rod.Tension);
                if(rod.Timer%10==0) response=guide;
                if(rod.Surge && runStart<0) runStart=rod.Timer;
                keys[0].Yaw+=response.Turn*.55f;
                keys[0].Pitch=Math.Clamp(keys[0].Pitch+(response.Hint==RodHint.Raise ? -.63f:.63f),0,16);
                keys[0].Keys=runStart<0 || rod.Timer-runStart<12 ? Buttons.Reel:
                    response.Hint==RodHint.Ease ? Buttons.Ease:Buttons.Reel;
            }
            else if(rod.Phase==RodPhase.Waiting) keys[0].Pitch=12;
            else if(rod.Phase==RodPhase.Alongside) keys[0].Keys=0;
        }
        else keys[0].Keys=rod.Phase!=RodPhase.Fighting ? 0:rod.Surge ? Buttons.Ease:Buttons.Reel;
        Step();
        tick++;
    }
    if(feeding && i==0)
    {
        Ask(FishAction.Cast);
        if(host.Fishing.A.Style!=Approach.DoubleTap || host.Fishing.A.Timer!=wait)
            throw new Exception("Changed bite plan");
    }
    var r=host.Fishing.A;
    if(r.Phase==RodPhase.Broken) throw new Exception("Preview broke line");
    float t=i/24f;
    var m=view.Sample(r,0,host.Fishing.Hold.Clock,1/24f,true,r.Winding!=0,keys[0].Pitch);
    drag+=view.Drag*PI/6;
    var eye=hybrid ? Q.CreateFromYawPitchRoll((keys[0].Yaw+90)*PI/180,keys[0].Pitch*PI/180,0):Q.CreateFromAxisAngle(V.UnitX,.245f+.022f*Sin(t*1.85f));
    var grip=m.Grip;
    var aim=m.Aim;
    float field=78;
    if(hybrid)
    {
        var target=Relative(r.Point)+V.UnitY*(r.Depth*.76f);
        focus.Step(V.Transform(target,Q.Inverse(eye)),V.Transform(target,Q.CreateFromAxisAngle(V.UnitY,-(keys[0].Yaw+90)*PI/180)),r.Phase==RodPhase.Fighting,1/24f);
        eye*=focus.Rotation*FightFraming.Drawn(V.Transform(target,Q.Inverse(eye*focus.Rotation)),view.Tug);
        field=focus.VerticalFov(78);
        FightFraming.Rig(m,field,16f/9,r.Phase==RodPhase.Fighting,V.Transform(Relative(view.Point),Q.Inverse(eye)),out grip,out aim);
    }
    V FromEye(V p)=>V.Transform(p,eye);
    V tip=FromEye(grip+V.Transform(m.Tip(),aim));
    float lift=r.Phase==RodPhase.Alongside ? RodMotion.Ramp(view.Age/.48f):0;
    V point=V.Lerp(Relative(view.Point),FromEye(new V(-.205f+.04f*m.Whip,.19f,1.04f)),lift);
    if(hybrid && (r.Phase==RodPhase.Dip || r.Phase==RodPhase.Waiting))
        point+=new BaitMotion(r,0,view.Age,t,V.UnitX).Float;
    else if(r.Phase==RodPhase.Dip) point.Y+=-.145f+.05f*m.Surface;
    Q swim=Q.CreateFromAxisAngle(V.UnitY,PI/2)*view.Swim;
    var display=eye*Q.CreateFromYawPitchRoll(0,-1.22f-.15f*m.Surface,-1.07f-.49f*m.Whip);
    var body=Rot(Q.Slerp(swim,display,lift));
    if(Abs(body.Sum(x=>x*x)-1)>.001f) throw new Exception("Invalid body pose at "+i);
    var arc=new LineArc(tip,point,view.Slack);
    var spl=view.Splash;
    overlay?.Write(r,guide.Turn);
    if(i%12==0)Console.WriteLine($"{i} {r.Phase} {r.Tension:F2} slack {r.Slack:F2} depth {r.Depth:F2} pull {r.Pull:F2}  pos {point.X:F1},{point.Z:F1}");
    var dial=new FightDial.Layout(850*16f/9,850,r.Tension);
    frames.Add(new System.Collections.Generic.Dictionary<string,object>{
        ["badge"]=new[]{dial.BadgeRight*540/850,dial.BadgeY*540/850},
        ["hybrid"]=hybrid,["label"]=guide.Label,["turn"]=guide.Turn,["mark"]=view.OwnerMark,
        ["warning"]=r.Warning,["drag"]=view.Drag,["tug"]=view.Tug,["loose"]=view.Slack,["t"]=t,["phase"]=r.Phase.ToString(),["age"]=view.Age,["eye"]=Rot(eye),
        ["fov"]=field,["grip"]=Vec(grip),["aim"]=Rot(aim),["left"]=Vec(m.Left),
        ["crank"]=Rot(m.Crank),["rotor"]=Rot(hybrid ? m.Rotor*Q.CreateFromAxisAngle(V.UnitZ,drag):m.Rotor),["rear"]=Rot(m.Rear),["fin"]=Rot(m.Fin),["tip"]=Vec(tip),
        ["joints"]=Enumerable.Range(0,RodMotion.Sections).Select(j=>Rot(m.Joint(j))).ToArray(),
        ["arc"]=Enumerable.Range(0,LineArc.Steps+1).Select(j=>Vec(arc.At(j))).ToArray(),
        ["scaleLight"]=view.ScaleLight,["body"]=body,["mouth"]=Vec(point),["impact"]=Vec(Relative(spl.Centre)),
        ["foam"]=Vec(spl.Foam),["wash"]=Vec(spl.Wash),["spray"]=Vec(spl.Spray),["Wake"]=view.Wake,
        ["Slack"]=r.Slack,["Depth"]=r.Depth,["Pull"]=r.Pull,["Tension"]=r.Tension,
        ["Surge"]=r.Surge,["Winding"]=r.Winding,["Payout"]=r.Payout,["lift"]=lift
    });
    if(feeding && i<wait*.48f+42)
    {
        var row=(System.Collections.Generic.Dictionary<string,object>)frames[^1];
        var state=host.Fishing;
        float seconds=state.Hold.Clock*Motor.Dt;
        var bait=new BaitMotion(r,0,view.Age,seconds,state.Centre(0)-r.Point);
        V Dir(V d)=>new V(d.Z,d.Y,-d.X);
        var centre=Relative(state.Centre(0));
        var water=Relative(view.Point);
        var bob=V.Lerp(tip-V.UnitY*.28f,water+Dir(bait.Float),m.Flight)+V.UnitY*(2.1f*Sin(m.Flight*PI));
        row["bob"]=Vec(bob);
        row["hook"]=Vec(bob+Dir(bait.Hook-bait.Float));
        row["lean"]=bait.Lean;
        row["visitor"]=bait.Visitor;
        row["tap"]=bait.Tap;
        row["probe"]=Vec(water+Dir(bait.Fish.Mouth));
        row["probeRot"]=Rot(Q.CreateFromAxisAngle(V.UnitY,PI/2)*bait.Fish.Body);
        row["probeRear"]=Rot(bait.Fish.Rear);
        row["probeFin"]=Rot(bait.Fish.Fin);
        row["seconds"]=seconds;
        row["centre"]=Vec(centre);
        row["school"]=Enumerable.Range(0,state.Port.Count(0)).Select(j=>{
            var member=FeedingMotion.Member(seconds,0,j,state.Port);
            return new {pos=Vec(centre+Dir(member.Mouth)),body=Rot(Q.CreateFromAxisAngle(V.UnitY,PI/2)*member.Body),
                rear=Rot(member.Rear),fin=Rot(member.Fin)};
        }).ToArray();
        row["birds"]=Enumerable.Range(0,3).Select(j=>{
            var pos=FeedingMotion.Bird(seconds,0,j,state.Port);
            var d=FeedingMotion.Bird(seconds+.04f,0,j,state.Port)-pos;
            var boil=FeedingMotion.Boil(seconds,0,j,state.Port);
            return new {pos=Vec(centre+Dir(pos)),body=Rot(FeedingMotion.Facing(Dir(d),.42f*Sin(seconds*2+j))),
                wing=.34f*Sin(seconds*9+j),at=Vec(centre+Dir(boil.Centre)),spray=Vec(boil.Spray),foam=Vec(boil.Foam)};
        }).ToArray();
    }
    if(lift>=1 && view.Age>1.6f) break;
}
if(host.Fishing.A.Phase!=RodPhase.Alongside) throw new Exception("Fish did not reach the rail");
Ask(FishAction.Lift);
bool landing=args.Length>1 && args[1]=="landing";
if(landing) frames.Clear();
keys[0]=default;
for(int k=0;k<=300;k++)
{
    if(k==136) Ask(FishAction.GrabFish);
    if(k==156) keys[0].X=.62f;
    if(k==176) {keys[0].X=0;keys[0].Z=.58f;}
    if(k==206) {keys[0]=new Command{Yaw=-90};host.Act(0,ActionKey.OpenIce,hull);}
    if(k==248) Ask(FishAction.Deposit);
    var r=host.Fishing.A;
    if(landing && k%2==0)
    {
        var p=new CatchPose(r,0,host.Fishing.Hold.Clock*Motor.Dt,r.Timer*Motor.Dt);
        frames.Add(new{tick=k,phase=r.Phase.ToString(),mouth=Vec(p.Mouth),body=Rot(p.Body),
            tail=Rot(p.Rear),fork=Rot(p.Fin),feet=Vec(host.Crew[0].Pos),open=host.IceOpen,count=host.Fishing.Hold.Total});
    }
    Step();
}
if(host.Fishing.Hold.Total!=1) throw new Exception("Catch count");
Console.WriteLine($"Recorded {frames.Count} poses and one verified lift");
if(feeding) frames.RemoveAll(x=>!((System.Collections.Generic.Dictionary<string,object>)x).ContainsKey("school"));
if(args.Length>0)
{
    var parts=kit.Parts.ToDictionary(p=>p.Key,p=>p.Value.Faces.Select(b=>{
        var (metal,gloss)=Loft.GearFinish(b.Key);
        var ink=b.Key==Finishes.Livery ? p.Value.LiveryUV.Select(q=>new[]{q.X,q.Y}) : null;
        return new {colour=b.Key,metal,gloss,ink,points=b.Value.Select(Vec),normals=p.Value.Normals[b.Key].Select(Vec)};
    }));
    File.WriteAllText(args[0],JsonSerializer.Serialize(new{parts,frames,axle=Vec(RodMotion.Axle),drum=Vec(RodMotion.Drum),
        fore=RodMotion.Fore,section=RodMotion.Section,tail=RodMotion.TailJoint,fin=RodMotion.FinJoint}));
}

sealed class Still : ISea {public float Height(V p)=>0;}
