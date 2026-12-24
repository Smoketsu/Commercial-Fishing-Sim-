using System;
using System.Collections.Generic;
using System.IO;
using System.Linq;
using System.Numerics;
using System.Text.Json;
using Minnow.Editor;
using Minnow;

// Validate the exact triangle streams consumed by Unity. Optionally export for Blender.
var boat=new Loft();
int total=0, batches=0;
foreach(var part in boat.Parts)
{
    int count=0;
    foreach(var batch in part.Value.Faces)
    {
        var faces=batch.Value;
        var uv=part.Value.UVs[batch.Key];
        var normals=part.Value.Normals[batch.Key];
        for(int j=0;j<faces.Count;j++)
        {
            if(!float.IsFinite(uv[j].LengthSquared()) || !(MathF.Abs(normals[j].Length()-1)<.001f))
                throw new Exception($"Broken surface basis {part.Key}/{batch.Key}");
        }
        batches++;
        for(int i=0;i<faces.Count;i+=3)
        {
            Vector3 a=faces[i],b=faces[i+1],c=faces[i+2];
            float area=Vector3.Cross(b-a,c-a).Length();
            if(!float.IsFinite(area) || area<1e-8f)
                throw new Exception($"Invalid triangle in {part.Key}");
            Vector2 u=uv[i+1]-uv[i],v=uv[i+2]-uv[i];
            if(MathF.Abs(u.X*v.Y-u.Y*v.X)<1e-11f)
                throw new Exception($"Collapsed UV in {part.Key}/{batch.Key} at {a}");
            count++;
        }
    }
    Console.WriteLine($"{part.Key,-19} {count,6} triangles");
    total+=count;
}
Console.WriteLine($"{total} triangles / {boat.Parts.Count} meshes / {batches} submeshes");
// A triangle must fit entirely in one reserved box. Testing vertices in
// isolation would miss a long bar spanning both sides of the doorway.
var stowage=new[]{"Deck stowage","Port glove","Starboard glove","Outer cuff peg","Inner cuff peg","Spare shackles","Whipped spare line"};
var bridge=new[]{"Bridge keepsakes","Coffee mug","Coffee","Vacuum flask"}; // On the console. The last three are loose.
foreach(string name in stowage.Concat(bridge))
{
    var group=boat.Parts[name];
    if(name=="Bridge keepsakes" || name=="Deck stowage")
    {
        var labels=group.Faces[Finishes.Print];
        if(labels.Count==0 || group.PrintUV.Count!=labels.Count ||
            group.PrintUV.Any(t=>t.X<=0 || t.X>=1 || t.Y<=0 || t.Y>=1))
            throw new Exception($"Invalid crew artwork in {name}");
    }
    foreach(var points in group.Faces.Values)
    {
        for(int k=0;k<points.Count;k+=3)
        {
            float side=Math.Sign(points[k].X+group.Pivot.X);
            for(int i=k;i<k+3;i++)
            {
                var p=points[i]+group.Pivot;
                bool fits=Array.IndexOf(bridge,name)>=0 ?
                    p.X>=-1.26f && p.X<=-.46f && p.Y>=1.05f && p.Y<=1.45f && p.Z>=3.4f && p.Z<=4.29f :
                    side*p.X>=.7f && side*p.X<=1.39f && p.Y>=.15f && p.Y<=1.10f && p.Z>=.6f && p.Z<=.86f;
                if(!fits) throw new Exception($"Fitting outside {name} bounds at {p}");
            }
        }
    }
    Console.WriteLine($"PASS  {name} clearances and artwork UVs");
}

// ShipView swings the wheel and lid about local Z, the throttle about X.
// Bound the full sweep using the wheel radius and the two invariant axes.
var wheel=boat.Parts["Wheel"];
float radius=wheel.Faces.Values.SelectMany(v=>v).Max(v=>new Vector2(v.X,v.Y).Length());
static Vector3[] AtRest(Loft.Group group) =>
    group.Faces.Values.SelectMany(points=>points).Select(v=>v+group.Pivot).ToArray();
float chartEdge=bridge.SelectMany(k=>AtRest(boat.Parts[k])).Max(v=>v.X);
float wheelGap=wheel.Pivot.X-radius-chartEdge;
float leverGap=AtRest(boat.Parts["Throttle"]).Min(v=>v.X)-chartEdge;
float lidGap=stowage.SelectMany(k=>AtRest(boat.Parts[k])).Min(v=>v.Z)-AtRest(boat.Parts["Ice lid"]).Max(v=>v.Z);
if(MathF.Min(wheelGap,MathF.Min(leverGap,lidGap))<=0)
    throw new Exception("New fittings enter a moving part's sweep envelope");
Console.WriteLine($"PASS  Sweep clearance in metres: wheel {wheelGap:F3}, lever {leverGap:F3}, lid {lidGap:F3}");

// Project the top of each vertex's entire circular travel onto the glass.
// A full rotation is conservative even at maximum rudder. Measure the bottom
// of the status tiles (row 372) from the fixed pilot position.
var monitor=boat.Parts["Helm glass"];
float bottom=AtRest(monitor).Min(v=>v.Y);
float lowerEdge=bottom+(monitor.Pivot.Y-bottom)*2*(HelmFace.Height-372)/HelmFace.Height;
for(int preset=0;preset<3;preset++)
{
    var eye=Deck.Pilot+Vector3.UnitY*Deck.Eye(preset);
    float highest=wheel.Faces.Values.SelectMany(v=>v).Max(v=>
        eye.Y+(wheel.Pivot.Y+new Vector2(v.X,v.Y).Length()-eye.Y)
        *(monitor.Pivot.Z-eye.Z)/(wheel.Pivot.Z+v.Z-eye.Z));
    if(highest>=lowerEdge) throw new Exception($"Wheel masks status strip at {eye.Y:F2} m");
    Console.WriteLine($"PASS  Wheel clears status strip by {(lowerEdge-highest)*1000:F1} mm at {eye.Y:F2} m");
}

// At all angles the outboard edge must stay inboard of the gunwale.
var kit=Loft.Tackle();
var lid=boat.Parts["Ice lid"];
if(lid.Pivot!=IceStation.Hinge) throw new Exception("Lid pivot drift");
var tray=AtRest(kit.Parts["Tray"]);
if(MathF.Abs(tray.Min(v=>v.Y)+IceStation.Tray.Y-IceStation.Seat)>.0001f)
    throw new Exception("Unsupported tray");
var load=tray.Concat(AtRest(kit.Parts["TrayCap"])).Concat(AtRest(kit.Parts["Flakes"])).ToList();
// The points of a painted fish, 1 long with its nose at the origin and toward +Z, as FishBake reads them.
static Vector3[] Painted(string species)=>Whole(species).Points;
// The same with its triangles, three point numbers for each.
static (Vector3[] Points,int[] Triangles) Whole(string species)
{
    var root=Path.GetDirectoryName(typeof(Loft).Assembly.Location)!;
    while(!Directory.Exists(Path.Combine(root,"Assets")))root=Path.GetDirectoryName(root)!;
    using var r=new BinaryReader(File.OpenRead(Path.Combine(root,"Assets/Minnow/Marine/Art",species+".bytes")));
    int count=r.ReadInt32(),faces=r.ReadInt32();r.ReadBytes(14*12);
    var points=new Vector3[count];
    for(int i=0;i<count;i++){float x=r.ReadSingle(),y=r.ReadSingle(),z=r.ReadSingle();points[i]=new Vector3(z,y,-x);r.ReadBytes(24);}
    var triangles=new int[faces*3];
    for(int i=0;i<faces;i++){for(int j=0;j<3;j++)triangles[i*3+j]=r.ReadInt32();r.ReadInt32();}
    return (points,triangles);
}
// A bent tail shows no gap, and the rounded joint inside stays under the skin of a straight one. Lengths are shares of a fish's length.
foreach(var species in new[]{"Pollock","PollockShoal","Herring","HerringShoal","AtlanticMackerel"})
{
    var (points,triangles)=Whole(species);
    const float stalk=RodMotion.TailJoint/.42f,fin=RodMotion.FinJoint/.42f; // The joints, on the usual length in metres.
    (Vector3[] Points,int[] Triangles) Part(float from,float to){var p=FishCut.Part(points,points,new Vector2[points.Length],triangles,from,to,4);return (p.Points,p.Triangles);}
    // How far out the skin lies from a point, or -1 where there is none. from, way: the point and the direction to look in. turn: what the shape turned round the joint.
    static float Out((Vector3[] Points,int[] Triangles) shape,Vector3 from,Vector3 way,float turn,float joint)
    {
        var back=Quaternion.CreateFromAxisAngle(Vector3.UnitY,-turn);var pivot=new Vector3(0,0,-joint);
        from=Vector3.Transform(from-pivot,back)+pivot;way=Vector3.Transform(way,back);
        float far=-1;
        for(int i=0;i<shape.Triangles.Length;i+=3)
        {
            Vector3 a=shape.Points[shape.Triangles[i]],e=shape.Points[shape.Triangles[i+1]]-a,f=shape.Points[shape.Triangles[i+2]]-a;
            var n=Vector3.Cross(e,f);float d=Vector3.Dot(n,way);
            if(d==0)continue;
            float t=Vector3.Dot(n,a-from)/d;
            if(t<=far)continue;
            var q=from+way*t-a;                                                    // Where the line meets the face's plane, then its shares of the two edges.
            float u=Vector3.Dot(Vector3.Cross(q,f),n)/n.LengthSquared(),v=Vector3.Dot(Vector3.Cross(e,q),n)/n.LengthSquared();
            if(u>=-1e-4f && v>=-1e-4f && u+v<=1.0001f)far=t;
        }
        return far;
    }
    foreach(var (front,rear,joint,bend) in new[]{(Part(-1,stalk),Part(stalk,2),stalk,.91f),(Part(-1,fin),Part(fin,2),fin,1.16f)}) // bend: the largest, radians.
    {
        int seen=0;float proud=0;                                                 // Lines looked along, and how far the joint stands out.
        for(float y=-.14f;y<.205f;y+=.01f)                                        // Belly fins to back fin.
        for(float angle=-1;angle<=1;angle+=.05f)
        foreach(int side in new[]{-1,1})
        {
            var from=new Vector3(0,y,-joint);var way=new Vector3(side*MathF.Cos(angle),0,MathF.Sin(angle));
            float whole=Out((points,triangles),from,way,0,joint);
            proud=MathF.Max(proud,MathF.Max(Out(front,from,way,0,joint),Out(rear,from,way,0,joint))-MathF.Max(whole,0));
            if(whole<0)continue;                                                  // No fish at this height.
            // Only at heights that both ends of the joint have, or the end of a fin would look like a gap.
            if(Enumerable.Range(-20,41).Any(k=>Out((points,triangles),from,new Vector3(side*MathF.Cos(k*.05f),0,MathF.Sin(k*.05f)),0,joint)<0))continue;
            foreach(float turn in new[]{-bend,-bend/2,bend/2,bend})
            {
                var behind=Vector3.Transform(way,Quaternion.CreateFromAxisAngle(Vector3.UnitY,-turn)); // The same direction, as the rear part sees it.
                if(behind.Z<0 && behind.X*side<.5f)continue;                       // Straight back through the tail, and out between its fins.
                seen++;
                if(Out(front,from,way,0,joint)<0 && Out(rear,from,way,turn,joint)<0)throw new Exception($"{species} opens at its tail: joint {joint:F2}, bend {turn:F2}, height {y:F2}, angle {angle:F2}");
            }
        }
        if(seen<100 || proud>.002f)throw new Exception($"{species} joint {joint:F2}: {seen} lines, stands out {proud:F4}");
        Console.WriteLine($"PASS  {species} tail joint {joint:F2} closed along {seen} lines, stands out {proud*420:F2} mm");
    }
}
// Together, so that all fit. The two points are the corners round the Atlantic pollock's Astra model, 1 long: measure them again when Pollock.fbx changes. The Alaska pollock is slimmer.
var specimen=Painted("AtlanticMackerel").Append(new Vector3(.0922f,.1712f,-1)).Append(new Vector3(-.0909f,-.1489f,0)).ToArray();
// Four fish of any size lie inside the tray. big: length of the largest fish that goes in it, a pollock of 1.5 times the usual .483 m.
const float usual=.42f,big=.725f;
float under=AtRest(kit.Parts["TrayCap"]).Where(v=>MathF.Abs(v.X)<.29f).Min(v=>v.Y); // Lower side of the cover.
foreach(var size in new[]{new[]{usual,usual,usual,usual},new[]{.483f,.483f,.483f,.483f},new[]{usual/2,usual/2,usual/2,usual/2},new[]{big,usual/2,usual*1.2f,usual},new[]{big,big,big,big}})
{
    float last=float.MinValue;
    for(int k=0;k<4;k++)
    {
        var fish=specimen.Select(p=>IceStation.Fish(k,size[0],size[1],size[2],size[3])+new Vector3(p.Y,-p.X,p.Z)*size[k]).ToArray();
        if(fish.Min(p=>p.Y)<-.0416f || fish.Max(p=>p.Y)>=under || fish.Max(p=>MathF.Abs(p.X))>=.30f || fish.Max(p=>MathF.Abs(p.Z))>=.40f ||
           fish.Min(p=>p.X)<=last && size.Sum()<1.87f) // Longer than that together, they are too wide to lie clear of each other, and their fins overlap.
            throw new Exception($"Fish {k} of {size[k]} m clips neighbour, tray or cover: {fish.Min(p=>p.X)-last} {fish.Min(p=>p.Y)} {fish.Max(p=>p.Y)-under} {fish.Max(p=>MathF.Abs(p.X))} {fish.Max(p=>MathF.Abs(p.Z))}");
        last=fish.Max(p=>p.X);
        load.AddRange(fish);
    }
}
if(load.Any(v=>MathF.Abs(v.X)>=IceStation.Width/2 || MathF.Abs(v.Z)>=IceStation.Length/2))
    throw new Exception("Load exceeds opening");
float top=IceStation.Tray.Y+load.Max(v=>v.Y);
float clearance=100, railGap=100;
for(int angle=0;angle<=IceStation.OpenAngle;angle++)
{
    var rotation=Quaternion.CreateFromAxisAngle(Vector3.UnitZ,angle*MathF.PI/180);
    foreach(var vertices in lid.Faces.Values)
    foreach(var vertex in vertices)
    {
        var p=lid.Pivot+Vector3.Transform(vertex,rotation);
        railGap=MathF.Min(railGap,p.X+2.20f);
        if(p.X>=IceStation.X-IceStation.Width/2) clearance=MathF.Min(clearance,p.Y-top);
    }
}
if(clearance<=0 || railGap<=0) throw new Exception($"Lid sweep: {clearance}, rail {railGap}");
Console.WriteLine($"PASS  88 lid poses, tray + 4 fish + ice + cap envelope, min vertex margin {clearance*1000:F1} mm, rail {railGap*1000:F1} mm");
foreach(var part in kit.Parts.Where(p=>p.Key.StartsWith("Hold ")))
    if(AtRest(part.Value).Any(v=>v.Y>.03f || MathF.Abs(v.X)>.30f || MathF.Abs(v.Z)>.30f))
        throw new Exception("Proud locker "+part.Key);
int printed=0;
foreach(var p in boat.Parts.Concat(kit.Parts).Concat(Loft.HarborTug().Parts))
{
    if(!p.Value.Faces.TryGetValue(Finishes.Livery,out var face)) continue;
    bool gear=kit.Parts.ContainsKey(p.Key);
    if(face.Count!=p.Value.LiveryUV.Count) throw new Exception("Label length "+p.Key);
    for(int i=0;i<face.Count;i+=3)
    {
        Vector2 Point(int j)
        {
            var q=p.Value.LiveryUV[i+j];
            if(gear) q=Loft.GearInk(q);
            if(!(q.X>0 && q.X<1 && q.Y>(gear ? .125f:0) && q.Y<1)) throw new Exception("Label bounds "+p.Key);
            return q;
        }
        var u=Point(1)-Point(0);var v=Point(2)-Point(0);
        if(MathF.Abs(u.X*v.Y-u.Y*v.X)<1e-11f) throw new Exception("Label UV "+p.Key);
    }
    printed++;
}
if(printed!=16) throw new Exception($"Expected 16 marked meshes including gear and relief tug, got {printed}");
Console.WriteLine("PASS  Livery, moving gear and recovery labels");
Console.WriteLine($"Kit lids: {kit.Parts.Where(p=>p.Key.StartsWith("Hold ") || p.Key=="TrayCap").Sum(p=>p.Value.Faces.Values.Sum(f=>f.Count/3))} triangles");
if(kit.Parts.Values.SelectMany(g=>g.Faces.Keys).Where(k=>k!=Finishes.Livery).Distinct().Count()>32) throw new Exception("Gear palette overflow");

if(args.Length==1)
{
    float[] Blender(Vector3 v)=>new[]{v.X,v.Z,v.Y};
    var data=boat.Parts.ToDictionary(p=>p.Key,p=>new {
        pivot=Blender(p.Value.Pivot),
        maps=p.Value.Faces.Keys.ToDictionary(k=>k,k=>Finishes.Map(k)),
        uv=p.Value.UVs.ToDictionary(q=>q.Key,q=>q.Value.Select(t=>new[]{t.X,t.Y})),
        normals=p.Value.Normals.ToDictionary(q=>q.Key,q=>q.Value.Select(Blender)),
        faces=p.Value.Faces.ToDictionary(q=>q.Key,q=>q.Value.Select(v=>Blender(v+p.Value.Pivot)))
    });
    File.WriteAllText(args[0],JsonSerializer.Serialize(data));
}

// Each fan segment has a matching triangle on the other side of the glass.
// Measure perpendicular to the pane to account for the windshield rake.
var pane=boat.Parts["Pilothouse"].Faces["30617B"];
if(pane.Count==0 || pane.Count%6!=0) throw new Exception("Missing glass surface");
for(int i=0;i<pane.Count;i+=6)
{
    var normal=Vector3.Normalize(Vector3.Cross(pane[i+1]-pane[i],pane[i+2]-pane[i]));
    for(int j=3;j<6;j++)
    {
        var thickness=MathF.Abs(Vector3.Dot(normal,pane[i+j]-pane[i]));
        if(thickness<.0035f || thickness>.0041f) throw new Exception($"Glazing separation {thickness} m");
    }
}
Console.WriteLine($"PASS  {pane.Count/6} paired pane segments clear of coincident faces");

// Segment vs. triangle, two-sided. Test geometry, not the intentionally sealed collision windows.
static bool Hits(Vector3 start,Vector3 delta,Vector3 a,Vector3 b,Vector3 c)
{
    Vector3 p=Vector3.Cross(delta,c-a);
    float det=Vector3.Dot(b-a,p);
    if(MathF.Abs(det)<1e-8f) return false;
    float u=Vector3.Dot(start-a,p)/det;
    if(u<0 || u>1) return false;
    Vector3 q=Vector3.Cross(start-a,b-a);
    float v=Vector3.Dot(delta,q)/det;
    if(v<0 || u+v>1) return false;
    float t=Vector3.Dot(c-a,q)/det;
    return t>0 && t<1;
}
// Check both skins on a grid around every port. At the open throat the
// centreline also needs to clear the actual bars, rail structure and grates.
var hull=boat.Parts["Welded hull"];
int panels=0;
foreach(int side in new[]{-1,1})
{
    Vector3 ray=side*.26f*Vector3.UnitX;
    for(int bay=0;bay<Loft.Ports.Length;bay++)
    {
        bool drain=bay<Loft.Drains;
        float z=Loft.Ports[bay];
        Vector3 centre=new Vector3(side*2.13f,drain ? .071f : .38f,z);
        foreach(var group in new[]{hull,boat.Parts["Working deck"]})
            foreach(var mesh in group.Faces.Values)
                for(int i=0;i<mesh.Count;i+=3)
                    if(Hits(centre,ray,mesh[i],mesh[i+1],mesh[i+2]))
                        throw new Exception($"Blocked passage at {centre}");
        var skin=hull.Faces[Finishes.Shell];
        foreach(float offset in new[]{-.222f,-.101f,.012f,.106f,.223f})
            foreach(float height in new[]{.034f,.093f,.176f,.218f,.262f,.353f,.389f,.509f})
            {
                var p=new Vector3(centre.X,height,z+offset);
                bool open=MathF.Abs(offset)<.14f && (drain ? height<.132f : height>.302f && height<.45f);
                int count=0;
                for(int i=0;i<skin.Count;i+=3)
                    if(Hits(p,ray,skin[i],skin[i+1],skin[i+2])) count++;
                if(count!=(open ? 0 : 2)) throw new Exception($"Unexpected skin count {count} at {p}");
                panels++;
            }
    }
}
Console.WriteLine($"PASS  {2*Loft.Ports.Length} open passages and {panels} plating probes");

// Two paints in one plane flicker in Unity. Look at the stern, bow and wheelhouse from outside, and into the doorway,
// and fail when the surface seen shares its place with another finish facing the same way.
// skins: every triangle of the wheelhouse, and of the hull and floor at either end, with its finish, facing and corners in deck metres.
var skins=new List<(string Finish,Vector3 Normal,Vector3 A,Vector3 B,Vector3 C)>();
foreach(string name in new[]{"Welded hull","Working deck","Pilothouse"})
    foreach(var batch in boat.Parts[name].Faces)
        for(int i=0;i<batch.Value.Count;i+=3)
        {
            Vector3 pivot=boat.Parts[name].Pivot,a=batch.Value[i]+pivot,b=batch.Value[i+1]+pivot,c=batch.Value[i+2]+pivot;
            if(name=="Pilothouse" || MathF.Min(a.Z,MathF.Min(b.Z,c.Z))<-4.9f || MathF.Max(a.Z,MathF.Max(b.Z,c.Z))>5.3f)
                skins.Add((batch.Key,Vector3.Normalize(Vector3.Cross(b-a,c-a)),a,b,c));
        }
int looks=0;                                        // Rays checked.
void Look(Vector3 from,Vector3 along)               // from: ray start in deck metres. along: unit direction.
{
    // seen: visible-side hits on this ray, with distance in metres.
    var seen=skins.Where(s=>Vector3.Dot(s.Normal,along)<-.001f && Hits(from,along*20,s.A,s.B,s.C))
        .Select(s=>(s.Finish,s.Normal,Far:Vector3.Dot(s.A-from,s.Normal)/Vector3.Dot(along,s.Normal))).OrderBy(s=>s.Far).ToList();
    looks++;
    if(seen.Count==0) return;
    var first=seen[0];                              // What the player sees.
    foreach(var s in seen)
        if(s.Finish!=first.Finish && s.Far-first.Far<.0005f && Vector3.Dot(s.Normal,first.Normal)>.9999f)
            throw new Exception($"{first.Finish} and {s.Finish} flicker at {from+along*first.Far}");
}
// Steps are 23 to 29 mm, offset so that no ray runs along a seam.
for(float x=-2.4137f;x<2.42f;x+=.0231f)
{
    for(float y=-1.713f;y<1.2f;y+=.0293f)
    {
        Look(new Vector3(x,y,-7),Vector3.UnitZ);
        Look(new Vector3(x,y,9),-Vector3.UnitZ);
    }
    for(float z=-5.5713f;z<-4.95f;z+=.0231f) Look(new Vector3(x,3,z),-Vector3.UnitY);
    for(float z=5.3013f;z<7.5f;z+=.0231f) Look(new Vector3(x,3,z),-Vector3.UnitY);
}
for(float y=.0137f;y<2.6f;y+=.0231f)
{
    for(float x=-1.5137f;x<1.6f;x+=.0231f) Look(new Vector3(x,y,.3f),Vector3.UnitZ);
    foreach(int side in new[]{-1,1})                // -1 port, 1 starboard.
    {
        for(float z=.7513f;z<1.05f;z+=.0231f) Look(new Vector3(0,y,z),side*Vector3.UnitX);
        for(float z=.7513f;z<4.9f;z+=.0231f) Look(new Vector3(side*4,y,z),-side*Vector3.UnitX);
    }
}
Console.WriteLine($"PASS  {looks} looks at stern, bow and wheelhouse without flickering surfaces");

for(int preset=0;preset<3;preset++)
{
    Vector3 eye=Minnow.Deck.Pilot+Vector3.UnitY*Minnow.Deck.Eye(preset);
    foreach(float direction in new[]{-.12f,0,.12f})
    {
        bool glass=false;
        foreach(var part in boat.Parts)
            foreach(var batch in part.Value.Faces)
            {
                var points=batch.Value;
                for(int k=0;k<points.Count;k+=3)
                {
                    if(!Hits(eye-part.Value.Pivot,new Vector3(direction,0,1)*12,points[k],points[k+1],points[k+2])) continue;
                    if(batch.Key!="30617B") throw new Exception($"Horizon at {eye} obstructed by {part.Key}");
                    glass=true;
                }
            }
        if(!glass) throw new Exception("Missing glass");
    }
    Console.WriteLine($"PASS  Three horizon rays from {eye.Y} m clear windshield and bow");
}

// Shadows: everything fixed is one shape, and every part of the boat is still in it.
{
    var still=boat.Shadow(Loft.Fixed,default);                 // corners of the shared shadow shape
    foreach(string name in Loft.Fixed)
    {
        var one=boat.Shadow(new[]{name},default);
        var drawn=AtRest(boat.Parts[name]);
        Vector3 Low(IEnumerable<Vector3> v)=>v.Aggregate(Vector3.Min);
        Vector3 High(IEnumerable<Vector3> v)=>v.Aggregate(Vector3.Max);
        // The keepsakes end in the mug's flat rubber pad, too thin to cast a shadow. The mug itself is a loose part.
        if(name!="Bridge keepsakes" && ((Low(one)-Low(drawn)).Length()>.05f || (High(one)-High(drawn)).Length()>.05f))throw new Exception($"Shadow of {name} is smaller than the part");
    }
    int before=Loft.Fixed.Sum(n=>boat.Parts[n].Faces.Values.Sum(v=>v.Count))/3,draws=Loft.Fixed.Sum(n=>boat.Parts[n].Faces.Count);
    Console.WriteLine($"PASS  Shared shadow of the fixed parts: {draws} draws and {before} triangles become 1 and {still.Count/3}");
}

if(args.Length==1)
{
    // A repeatable neutral, pure cross-drift observation for the preview.
    var face=new HelmFace(File.ReadAllBytes("Assets/Minnow/Art/Marine.bytes"));
    var readout=new HelmReadout();
    readout.Sample(new Frame(Harbor.Berth,Quaternion.Identity,new Vector3(1.2f,0,0),default,default),
        0,0,new Instruments{Heat=36},default,0,1,0);
    face.Paint(readout);
    using(var output=new BinaryWriter(File.Create(args[0]+"-Helm.tga")))
    {
        output.Write(new byte[]{0,0,2,0,0,0,0,0,0,0,0,0});
        output.Write((short)HelmFace.Width);output.Write((short)HelmFace.Height);
        output.Write((byte)32);output.Write((byte)8);
        var b=face.Pixels;
        for(int i=0;i<b.Length;i+=4) (b[i],b[i+2])=(b[i+2],b[i]);
        output.Write(b);
    }
    foreach(string key in new[]{"Plating","Hardware","Tread","Chart",Finishes.Tub,Finishes.Fender})
    {
        var m=new Finishes.Maps(key);
        int dark=255,light=0,rough=255,polished=0;
        for(int i=0;i<m.Colour.Length;i+=4)
        {
            dark=Math.Min(dark,m.Colour[i]);light=Math.Max(light,m.Colour[i]);
            rough=Math.Min(rough,m.Mask[i+3]);polished=Math.Max(polished,m.Mask[i+3]);
            if(m.Normal[i+2]<127 || m.Normal[i+3]!=255 || m.Colour[i+3]!=255)
                throw new Exception($"Invalid texture channels in {key}");
        }
        if(light-dark<45 || key!="Chart" && polished-rough<40)
            throw new Exception($"Missing surface variation on {key}");
        void Save(string type,byte[] bytes)
        {
            using var file=new BinaryWriter(File.Create(args[0]+"-"+key+"-"+type+".tga"));
            file.Write(new byte[]{0,0,2,0,0,0,0,0,0,0,0,0});
            file.Write((short)m.Width);file.Write((short)m.Height);file.Write((byte)32);file.Write((byte)8);
            for(int i=0;i<bytes.Length;i+=4) (bytes[i],bytes[i+2])=(bytes[i+2],bytes[i]);
            file.Write(bytes);
        }
        Save("Colour",m.Colour);Save("Mask",m.Mask);Save("Normal",m.Normal);
        Console.WriteLine($"Baked {key} {m.Width} x {m.Height}");
    }
}

// Whoever throws the harpoon must see the tuna over the rail: from every place where TunaRig.AtRail allows a throw, with every
// eye height, wherever the fish swims and with the boat leaning. A ray to its shoulder and to points along its body must miss every triangle of the rail.
{
    var rail=new List<Vector3>();         // Corners of the boat's triangles near the starboard rail. Port is the mirror image.
    foreach(var part in boat.Parts.Values)foreach(var faces in part.Faces.Values)for(int i=0;i<faces.Count;i+=3)
    {
        var corners=new[]{faces[i]+part.Pivot,faces[i+1]+part.Pivot,faces[i+2]+part.Pivot};
        if(corners.Max(p=>p.X)>1.7f && corners.Max(p=>p.Y)>.2f && corners.Min(p=>p.Z)<1)rail.AddRange(corners);
    }
    bool Hidden(Vector3 eye,Vector3 to)   // Whether a triangle is in the way.
    {
        Vector3 d=to-eye;
        for(int i=0;i<rail.Count;i+=3)
        {
            Vector3 a=rail[i],e=rail[i+1]-a,g=rail[i+2]-a,p=Vector3.Cross(d,g),s=eye-a,q=Vector3.Cross(s,e); // The usual ray and triangle test.
            float det=Vector3.Dot(e,p);if(MathF.Abs(det)<1e-12f)continue;
            float u=Vector3.Dot(s,p)/det,v=Vector3.Dot(d,q)/det,t=Vector3.Dot(g,q)/det;
            if(u>=0 && v>=0 && u+v<=1 && t>0 && t<1)return true;
        }
        return false;
    }
    int steady=0;var afloat=new int[3];var hanging=new int[3]; // Looks at a fish that lies still, and for each eye height how many points of the harpooned and of the tied one are seen.
    var still=new Flat();int tries=0,aims=0;double body=0; // Calm water, looks taken, shoulders seen, and the sum of the shares of the body seen.
    foreach(int preset in new[]{0,1,2})foreach(float lean in new[]{-.12f,0,.12f}) // Radians.
    for(float x=1.8f;x<1.93f;x+=.05f)for(float z=-5.05f;z<-1.3f;z+=.25f)for(int tick=0;tick<449;tick+=56)
    {
        var feet=new Vector3(x,0,z);
        if(!TunaRig.AtRail(feet,TunaRig.Second) || Deck.Blocked(feet,1.78f,0))continue;
        var leaning=new Frame(new Vector3(0,.8f,0),Quaternion.CreateFromAxisAngle(Vector3.UnitZ,lean),default,default,default);
        Vector3 eye=feet+Vector3.UnitY*Deck.Eye(preset),fish=TunaRig.Alongside(TunaRig.Second,tick,leaning,still);
        tries++;if(!Hidden(eye,TunaRig.Shoulder(fish)))aims++;
        int seen=0;for(int k=-4;k<=4;k++)if(!Hidden(eye,fish+new Vector3(0,.1f,k*.25f)))seen++;
        body+=seen/9.0;
        if(tick>0)continue;                // The harpooned fish and the tied one lie still.
        Vector3 held=TunaRig.Held(TunaRig.Second),tied=TunaRig.Hang(TunaRig.Second,out var nose);
        held.Y+=(-TunaRig.Under-leaning.World(held).Y)/leaning.Direction(Vector3.UnitY).Y; // Afloat, as on the screen.
        steady++;
        for(int k=-4;k<=4;k++)
        {
            if(!Hidden(eye,held+new Vector3(0,.1f,k*.25f)))afloat[preset]++;
            if(!Hidden(eye,tied+nose*(k*.25f)+Vector3.UnitY*.08f))hanging[preset]++;
        }
    }
    float shoulder=aims/(float)tries,share=(float)(body/tries);
    Console.WriteLine($"Tuna from the rail: shoulder seen in {shoulder:P1} of {tries} looks, body {share:P1}");
    for(int i=0;i<3;i++)Console.WriteLine($"Eyes at {Deck.Eye(i):F2} m: harpooned fish {afloat[i]/(steady*3.0):P0}, tied fish {hanging[i]/(steady*3.0):P0}"); // 9 points in a third of the looks.
    if(afloat.Concat(hanging).Min()<steady*3*.85f)throw new Exception("The rail hides the harpooned or the tied tuna");
    if(tries<500 || shoulder<.95f || share<.95f)throw new Exception("The rail hides the tuna from the harpooner");
}
sealed class Flat:ISea{public float Height(Vector3 world)=>0;} // Calm water.
