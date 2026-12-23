using System;
using System.Diagnostics;
using System.Linq;
using System.Numerics;
using Minnow;
using Minnow.Editor;

static class Bench
{
    static void CheckMainland(InletArt art,InletArt far)
    {
        InletArt.Part Ground(InletArt a)=>a.Parts.Single(p=>p.Name=="Western ranges • mainland");
        var terrain=Ground(art);
        if(!terrain.Points.SequenceEqual(Ground(far).Points) || terrain.Range<9000)
            throw new Exception("Mainland lost on detail change");
        // Validate the actual surface triangle stream rather than just the height function.
        // Every 1 m station along the former west wall must have dry terrain immediately
        // inland. Every exposed bend of the collision profile must meet its visible mesh.
        var v=terrain.Points;
        float minHeight=float.PositiveInfinity;
        for(int z=-158;z<=-61;z++)
        {
            float height=float.NegativeInfinity;
            for(int i=0;i<v.Count;i+=3)
            {
                var a=v[i];var b=v[i+1]-a;var c=v[i+2]-a;
                float x=-137.01f-a.X,y=z-a.Z;
                float det=b.X*c.Z-b.Z*c.X;
                if(Math.Abs(det)<1e-6f)continue;
                float s=(x*c.Z-y*c.X)/det,t=(y*b.X-x*b.Z)/det;
                if(s<-.0001f || t<-.0001f || s+t>1.0001f)continue;
                height=Math.Max(height,a.Y+s*b.Y+t*c.Y);
            }
            if(!(height>0))throw new Exception("Wet seam at "+z);
            minHeight=Math.Min(height,minHeight);
        }
        for(int i=0;i<InletMainland.Count;i++)
        {
            Vector3 p=InletMainland.Point(i);
            if(!v.Any(q=>Math.Abs(q.X-p.X)<.001f && Math.Abs(q.Z-p.Z)<.001f && q.Y>0))
                throw new Exception("Missing shore bend "+p);
        }
        Console.WriteLine($"Mainland | {InletMainland.Count} bends | 98 dry seam samples | minimum {minHeight:F2} m above still water");
    }
    static void CheckTimber(InletArt art,InletArt far)
    {
        if(art.MainlandTrees!=far.MainlandTrees || art.ForestPatches!=far.ForestPatches ||
           art.MainlandTrees<4500 || art.ForestPatches==0)throw new Exception("Forest coverage or LOD mismatch");
        var tris=CanopyChecks.Check(art,far);
        int low=int.MaxValue,high=0,checks=0,reducedPeak=0;
        for(int j=0;j<=26*24;j++)
        {
            Vector3 hull=new Vector3(-66,.8f,133-6.1f*j/24);
            if(!InletShore.Open(hull,true,10))throw new Exception("Pilot route clearance");
            // Upper estimate before frustum culling on the southbound track.
            int trees=0,reduced=0;
            var eye=hull-Vector3.UnitZ*2.57f+Vector3.UnitY*1.63f;
            foreach(var tree in art.Forest)
            {
                float d=Vector3.DistanceSquared(eye,tree.root);
                if(d<=1800*1800)trees+=tris[tree.model*2+(d>76*76?1:0)];
                if(d<=900*900)reduced+=tris[tree.model*2+(d>34*34?1:0)];
            }
            reducedPeak=Math.Max(reduced,reducedPeak);
            low=Math.Min(low,trees);high=Math.Max(high,trees);
        }
        foreach(var source in new[]{art,far})
        foreach(var part in source.Parts)
        {
            if(!part.Name.StartsWith("Intertidal") && !part.Name.StartsWith("High tide"))continue;
            foreach(var p in part.Points)
            {
                checks++;
                if(p.X>InletMainland.East(p.Z)+.001f)
                    throw new Exception("Ledge beyond solid shore "+p);
            }
        }
        Console.WriteLine($"Forest | {art.MainlandTrees} stems in {art.ForestPatches} stands | {low} to {high} forest triangles along helm track | {reducedPeak} reduced peak | {art.ShoreRocks} ledges | {checks} edge vertices");
    }
    public static void Run(InletArt art)
    {
        var far=new InletArt(true);
        CheckTimber(art,far);
        AirChecks.Run(art);
        CrewChecks.Run();
        CheckMainland(art,far);
        int colors=art.Parts.Concat(far.Parts).SelectMany(p=>p.Paint).Distinct().Count();
        if(colors>4096)throw new Exception("Palette capacity");
        for(int i=0;i<far.Parts.Count;i++)
        {
            var a=art.Parts[i];var b=far.Parts[i];
            if(a.Name!=b.Name || a.Parent!=b.Parent || a.Origin!=b.Origin || a.Motion!=b.Motion)
                throw new Exception("LOD mismatch "+a.Name);
            if(a.Name=="Upper lane • clapboards")
            {
                // Every foundation uses its own world elevation at both detail levels.
                var basements=a.Points.Where((p,j)=>a.Paint[j/3]==0x726c5d);
                if(!basements.SequenceEqual(b.Points.Where((p,j)=>b.Paint[j/3]==0x726c5d)))
                    throw new Exception("House moved during LOD change");
            }
        }
        int saved=art.Parts.Zip(far.Parts,(a,b)=>Math.Max(0,a.Paint.Count-b.Paint.Count)).Sum();
        Console.WriteLine($"{colors} palette entries. Far meshes remove {saved} triangles before culling.");
        int pods=0,whales=0,seal=0,cove=0,quiet=0,empty=0;
        var m=new InletMotionSet();
        for(int seed=0;seed<256;seed++)
        {
            var f=new InletFrame{Seed=seed,AtSea=true,Hull=new Vector3(0,0,-4)};
            int last=-1,silence=0;
            int storm=Danger.Start(seed).Until/50;
            bool head=false,shelf=false;
            for(int k=0;k<12600;k++)
            {
                f.Time=f.Shift=k*.1f;
                f.Storm=f.Time>=storm && f.Time<storm+45;
                f.Fish.Hold.Clock=k*5;
                if(k>=900)f.Fish.Hold.FirstLanding=4500;
                m.Sample(f);
                bool visible=false;
                for(int i=0;i<3;i++)
                {
                    var a=m.Surface[i];
                    if(!a.Active || a.Contact<=.05f)continue;
                    if(!InletShore.Open(a.Point,true,1) || f.Clearance(a.Point)<=0)
                        throw new Exception($"Unsafe {seed} {f.Time} {i} {a.Point}");
                    visible=true;
                }
                if(visible && m.Pass.Slot!=last)
                {
                    if(m.Pass.Kind==Crossing.Whale)whales++;else pods++;
                    last=m.Pass.Slot;
                }
                if(visible)silence=0;else quiet=Math.Max(quiet,++silence);
                if(!head && m.Surface[4].Contact>.15f)seal++;
                head=m.Surface[4].Contact>.15f;
                bool up=m.Surface[3].Point.Y>-.21f && m.Surface[3].Point.X<55;
                if(up && !shelf)cove++;
                shelf=up;
            }
            if(last<0)empty++;
        }
        Console.WriteLine($"256 days | {pods} pods | {whales} whales | {seal} near seal surfaces | {cove} shelf surfaces | {empty} quiet days | longest cetacean gap {quiet*.1:F1}s");
        // The cove's seal must go over the rock's edge, never through its wall, and a seal's head must not jump as a boat circles it.
        for(float t=0;t<106;t+=.05f)
        {
            var p=Inlet.Seal(new InletFrame{AtSea=true,Time=t,Hull=new Vector3(0,0,-4)},0).Point-Inlet.Shelf;
            if(p.X>-1.2f && p.Y<.8f)throw new Exception($"Seal in the rock at {t}: {p}");
        }
        float past=0; // Turn of the head half a degree earlier, radians.
        for(int k=0;k<=720;k++)
        {
            var calm=new InletFrame{AtSea=true,Time=20};
            while(Inlet.Seal(calm,1).Contact<.9f)         // Until it watches from the surface.
                if((calm.Time+=.5f)>89)throw new Exception("The seal never surfaced in one full cycle");
            var from=Inlet.Seal(calm,1).Point;
            calm.Hull=from+40*new Vector3(MathF.Sin(k*MathF.PI/360),0,MathF.Cos(k*MathF.PI/360));
            float look=Inlet.Seal(calm,1).Look;
            if(k>0 && Math.Abs(look-past)>.05f)throw new Exception($"Seal's head jumps {look-past} at {k/2f} degrees");
            past=look;
        }
        Console.WriteLine("Seals: over the rock's edge, and heads turn without a jump");
        foreach(int crew in new[]{2,6})
        {
            int drops=0,reads=0,joins=0;float maxError=0,phase=0;
            var rng=new Random(279);
            for(int id=1;id<crew;id++)
            {
                var guest=new InletMotionSet();
                int seen=-1;
                for(int k=0;k<1800;k++)
                {
                    // 25 Hz publication, one-way 50 ms plus jitter, observations at 50 Hz.
                    // Skip ten seconds and reconstruct from first returning snapshot.
                    if(k>=250 && k<750){seen=-1;continue;}
                    if(k%2==0)
                    {
                        if(rng.NextDouble()<.02)drops++;
                        else{if(seen<0 && k>=750)joins++;seen=k;}
                    }
                    if(seen<0)continue;
                    float age=.05f+(float)rng.NextDouble()*.024f-.012f+(k-seen)*.02f;
                    var f=new InletFrame{AtSea=true,Seed=8,Time=54+seen*.02f};
                    guest.Sample(f);m.Sample(f);
                    if(m.Surface[0].Point!=guest.Surface[0].Point)throw new Exception("Different shared pose");
                    f.Time+=age;m.Sample(f);
                    if(m.Surface[0].Active && guest.Surface[0].Active)
                    {
                        maxError=Math.Max(maxError,Inlet.Range(m.Surface[0].Point,guest.Surface[0].Point));
                        phase=Math.Max(phase,age);
                    }
                    reads++;
                }
            }
            Console.WriteLine($"{crew} crew | {reads} matching observations | {drops} drops | {joins} rejoins | max lag {phase*1000:F1} ms, {maxError:F3} m XZ");
        }
        foreach(bool dock in new[]{true,false})
        {
            var f=new InletFrame{AtSea=true,Buyer=true,Seed=8,Hull=dock?Harbor.Berth:Vector3.Zero};
            long[] ticks=new long[12000];long alloc=0;
            int peak=0,peakWater=0;
            bool[] active=new bool[art.Parts.Count];
            for(int j=-4000;j<ticks.Length;j++)
            {
                f.Time=f.Shift=(dock?0:54)+(j+4000)%2100/60f;
                long before=GC.GetAllocatedBytesForCurrentThread(),start=Stopwatch.GetTimestamp();
                m.Sample(f);
                int shown=0,water=0;
                for(int i=0;i<active.Length;i++)
                {
                    var part=art.Parts[i];
                    var p=m.Pose(part.Motion,part.Id,part.Origin,f);
                    active[i]=p.Visible && (part.Parent<0?Vector3.Distance(p.Position,f.Hull)<part.Range:active[part.Parent]);
                    if(!active[i])continue;
                    if(p.Water>=0)water|=1<<p.Water;
                    shown++;
                }
                if(j<0)continue;
                ticks[j]=Stopwatch.GetTimestamp()-start;
                alloc+=GC.GetAllocatedBytesForCurrentThread()-before;
                peak=Math.Max(peak,shown);peakWater=Math.Max(peakWater,BitOperations.PopCount((uint)water));
            }
            Array.Sort(ticks);
            Console.WriteLine($"{(dock?"Quay":"Grounds")} 12k evaluations | median {ticks[6000]*1e6/Stopwatch.Frequency:F2} us, p95 {ticks[11400]*1e6/Stopwatch.Frequency:F2} us | {alloc} B | {peak} pieces | {peakWater} sample groups");
        }
    }
}
