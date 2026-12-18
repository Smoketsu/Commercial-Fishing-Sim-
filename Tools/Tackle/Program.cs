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

// Demonstration timeline for art review only. It exercises the real motion curves
// without running a game, a water solver or a network session.
float[] Vec(V p)=>new[]{p.X,p.Y,p.Z};
float[] Rot(Q q)=>new[]{q.X,q.Y,q.Z,q.W};
object Frame(int i)
{
    float t=i/24f,cast=t-.5f,bite=t-2.4f,fight=t-3.05f,land=t-7.2f;
    RodPhase phase=land>=0 ? RodPhase.Alongside:fight>=0 ? RodPhase.Fighting:
        bite>=0 ? RodPhase.Dip:cast>=0 ? RodPhase.Waiting:RodPhase.Ready;
    float age=land>=0 ? land:fight>=0 ? fight:bite>=0 ? bite:Max(0,cast);
    bool surge=fight>=2.7f && fight<4;
    float load=.26f+.12f*Math.Clamp(fight,0,2.7f)-.32f*Math.Clamp(fight-2.7f,0,1.3f);
    float turns=1.4f*(Math.Clamp(fight,0,2.7f)+Math.Clamp(fight-4,0,.15f));
    var m=new RodMotion(phase,age,t,load,turns,surge);
    Q rot=m.Aim;
    V tip=m.Grip+V.Transform(m.Tip(),rot);
    if(!float.IsFinite(tip.LengthSquared()) || m.Tip().Length()>2.05f) throw new Exception("Invalid blank");
    return new {t,phase=phase.ToString(),age,grip=Vec(m.Grip),aim=Rot(rot),left=Vec(m.Left),
        crank=Rot(m.Crank),rotor=Rot(m.Rotor),rear=Rot(m.Rear),fin=Rot(m.Fin),tip=Vec(tip),
        joints=Enumerable.Range(0,RodMotion.Sections).Select(j=>Rot(m.Joint(j))),
        m.Flight,m.Whip,m.Side,m.Surface};
}
var frames=Enumerable.Range(0,216).Select(Frame).ToArray();
if(args.Length>0)
{
    var parts=kit.Parts.ToDictionary(p=>p.Key,p=>p.Value.Faces.Select(b=>{
        var (metal,gloss)=Loft.GearFinish(b.Key);
        return new {colour=b.Key,metal,gloss,points=b.Value.Select(Vec),normals=p.Value.Normals[b.Key].Select(Vec)};
    }));
    File.WriteAllText(args[0],JsonSerializer.Serialize(new{parts,frames,axle=Vec(RodMotion.Axle),drum=Vec(RodMotion.Drum),
        fore=RodMotion.Fore,section=RodMotion.Section,tail=RodMotion.TailJoint,fin=RodMotion.FinJoint}));
}
