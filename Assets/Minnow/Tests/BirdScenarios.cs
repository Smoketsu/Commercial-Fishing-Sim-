using System;
using System.Collections.Generic;
using System.Linq;
using V=System.Numerics.Vector3;

namespace Minnow
{
    // The wild birds of each region.
    public static partial class Scenarios
    {
        static readonly RegionId[] birdPlaces=(RegionId[])Enum.GetValues(typeof(RegionId));
        static List<Sighting> BirdsNear(BirdLife life,V p,float range,float time,V boat)
        {
            var found=new List<Sighting>();life.Near(p,range,time,boat,found);return found;
        }
        // Host and guests see the same birds, whichever way each of them came, and every bird keeps its own number.
        static void BirdsShared()
        {
            foreach(var place in birdPlaces)
            {
                var host=new BirdLife(place,41);var guest=new BirdLife(place,41);
                V here=Harbor.Berth+new V(300,0,150);
                BirdsNear(host,here+new V(700,0,0),380,3,here); // The host has been somewhere else first.
                var a=BirdsNear(host,here,380,60,here);var b=BirdsNear(guest,here,380,60,here);
                Check(a.Count==b.Count && a.Zip(b,(x,y)=>x.Id==y.Id && x.Kind==y.Kind && x.Point==y.Point).All(x=>x),$"{place}: host and guest differ");
                Check(a.Select(x=>x.Id).Distinct().Count()==a.Count,$"{place}: two birds share a number");
                Check(!host.Matches(place,42) && host.Matches(place,41),"new trip");
            }
        }
        // Birds are the region's own, keep out of cliffs and hulls, never look like a feeding flock, and never crowd the computer.
        static void BirdsClear()
        {
            foreach(var place in birdPlaces)
            {
                var roll=BirdRoll.Of(place);
                Check(roll.Tries>0 && roll.Tries<=(roll.Colony.Length>0?2:4),$"{place}: {roll.Tries} flocks a square would share numbers");
                int most=0,none=0,looks=0;                         // Most birds in one look, looks without any, and looks.
                foreach(int seed in new[]{1,77})
                {
                    var life=new BirdLife(place,seed);
                    for(int x=0;x<6;x++)for(int z=0;z<4;z++)
                    {
                        V boat=Harbor.Berth+new V(x*230,0,z*230-200);float time=x*97+z*31;
                        if(life.Depth(boat)<=0)continue;
                        var seen=BirdsNear(life,boat,380,time,boat);
                        looks++;most=Math.Max(most,seen.Count);if(seen.Count==0)none++;
                        foreach(var bird in seen)
                        {
                            if(bird.Kind==BirdKind.BrownPelican && V.Distance(bird.Point,Harbor.Berth)<300)continue; // See PelicansWait.
                            Check(bird.Rare?bird.Kind==roll.Rare:roll.Common.Contains(bird.Kind) || roll.Colony.Contains(bird.Kind),$"{place}: a {bird.Kind} does not live here");
                            Check(MathF.Abs(bird.Heading.Length()-1)<.001f,"heading");
                            V flat=Fishery.Flat(bird.Point);
                            if(bird.Afloat){Check(V.Distance(flat,boat)>25,$"{place}: a {bird.Kind} sits under the hull");continue;}
                            if(bird.Perched){Check(V.Distance(flat,Harbor.Berth)>25,$"{place}: a {bird.Kind} sits in the crew's way");continue;}
                            bool harbor=(bird.Id>>28&1)==1 && !bird.Rare;  // One of the harbor's gulls, which may cross docks and low shore.
                            Check(harbor?bird.Point.Y>=BirdLife.High && V.Distance(flat,Harbor.Berth)<180:life.Depth(flat)>0,$"{place}: a {bird.Kind} flies through land at {flat}");
                            var way=BirdType.Of(bird.Kind).Way;
                            if(way==BirdWay.Soar && !roll.Colony.Contains(bird.Kind))Check(bird.Point.Y>=BirdLife.High,$"{place}: a {bird.Kind} circles as low as over fish");
                            if(way!=BirdWay.Soar && V.Distance(flat,boat)<12)Check(bird.Point.Y>12,$"{place}: a {bird.Kind} flies into the boat");
                        }
                    }
                }
                Console.WriteLine($"      {place}: up to {most} birds in sight, none in {none} of {looks} places");
                Check(most<=140 && none*4<=looks,$"{place}: {most} birds at once, {none} of {looks} places empty");
            }
        }
        // A bird that sits exactly where the boat's middle is still gets out of the way.
        static void BirdsMakeWay()
        {
            var life=new BirdLife(RegionId.BellBank,3);V far=new V(9000,0,9000);
            var sitting=BirdsNear(life,Harbor.Berth+new V(300,0,100),600,4,far).First(b=>b.Afloat);
            V spot=Fishery.Flat(sitting.Point);
            var moved=BirdsNear(life,spot,600,4,spot).First(b=>b.Id==sitting.Id);
            Check(V.Distance(Fishery.Flat(moved.Point),spot)>25,"a bird stayed under the middle of the boat");
        }
        // Every trip has its rarities, on water the boat can reach.
        static void BirdsRare()
        {
            foreach(var place in birdPlaces)for(int seed=0;seed<40;seed++)
            {
                var life=new BirdLife(place,seed);
                var flocks=BirdsNear(life,Harbor.Berth,1300,5,Harbor.Berth).Where(b=>b.Rare).Select(b=>b.Id>>5).Distinct().Count();
                Check(flocks==BirdLife.Rarities,$"{place}, seed {seed}: {flocks} rarities");
                int gulls=BirdsNear(life,Harbor.Berth,400,5,Harbor.Berth).Where(b=>!b.Rare && !b.Afloat && !b.Perched && (b.Id>>28&1)==1).Select(b=>b.Id>>5).Distinct().Count();
                Check(gulls==BirdRoll.Of(place).Harbor.Length,$"{place}, seed {seed}: {gulls} flocks at the harbor");
            }
        }
        // Seward's gulls sit on top of piles and roofs that are really there, and float where nothing is built.
        static void BirdsPerched()
        {
            var roll=BirdRoll.Of(RegionId.TheSounding);
            var tops=new float[roll.Perches.Length,9];                         // Highest surface at each perch and at eight points round it, metres above the berth.
            for(int i=0;i<roll.Perches.Length;i++)for(int k=0;k<9;k++)tops[i,k]=-99;
            void Look(List<V> points)                                          // points: three for each triangle, world metres.
            {
                for(int t=0;t<points.Count;t+=3)
                {
                    V a=points[t]-Harbor.Berth,b=points[t+1]-Harbor.Berth,c=points[t+2]-Harbor.Berth;
                    float x0=MathF.Min(a.X,MathF.Min(b.X,c.X)),x1=MathF.Max(a.X,MathF.Max(b.X,c.X)),z0=MathF.Min(a.Z,MathF.Min(b.Z,c.Z)),z1=MathF.Max(a.Z,MathF.Max(b.Z,c.Z));
                    foreach(var raft in roll.Rafts.Append(roll.Pod.Value))
                        Check(MathF.Max(a.Y,MathF.Max(b.Y,c.Y))<-1 || x0>raft.X+7 || x1<raft.X-7 || z0>raft.Z+7 || z1<raft.Z-7,"something is built where gulls float at "+raft);
                    float area=(b.X-a.X)*(c.Z-a.Z)-(c.X-a.X)*(b.Z-a.Z);        // Twice the triangle's, seen from above.
                    if(MathF.Abs(area)<1e-7f)continue;
                    for(int i=0;i<roll.Perches.Length;i++)
                    {
                        V p=roll.Perches[i];
                        if(p.X<x0-.3f || p.X>x1+.3f || p.Z<z0-.3f || p.Z>z1+.3f)continue;
                        for(int k=0;k<9;k++)
                        {
                            float x=p.X+(k==8?0:.3f*MathF.Sin(k*MathF.PI/4)),z=p.Z+(k==8?0:.3f*MathF.Cos(k*MathF.PI/4));
                            float v=((x-a.X)*(c.Z-a.Z)-(c.X-a.X)*(z-a.Z))/area,w=((b.X-a.X)*(z-a.Z)-(x-a.X)*(b.Z-a.Z))/area; // The point's shares of b and c.
                            if(v>=0 && w>=0 && v+w<=1)tops[i,k]=MathF.Max(tops[i,k],a.Y+v*(b.Y-a.Y)+w*(c.Y-a.Y));
                        }
                    }
                }
            }
            foreach(var part in new SoundingArt().Pieces)Look(part.Points);
            foreach(var part in new SoundingLand().Pieces)Look(part.Points);
            for(int i=0;i<roll.Perches.Length;i++)
            {
                Check(MathF.Abs(tops[i,8]-roll.Perches[i].Y)<.05f,$"perch {i} is at {roll.Perches[i].Y}, the scenery at {tops[i,8]}");
                for(int k=0;k<8;k++)Check(tops[i,k]<roll.Perches[i].Y+.05f,$"perch {i} is inside something");
            }
            for(int seed=0;seed<40;seed++)
            {
                var near=BirdsNear(new BirdLife(RegionId.TheSounding,seed),Harbor.Berth,130,5,Harbor.Berth).Where(b=>(b.Id>>28&1)==1 && !b.Rare).ToList();
                int perched=near.Count(b=>b.Perched),afloat=near.Count(b=>b.Afloat && b.Kind!=BirdKind.BrownPelican); // How many sit, on something or on the water.
                Check(perched>=5 && afloat>=2*roll.Rafts.Length,$"seed {seed}: {perched} perched and {afloat} afloat");
                Check(near.Select(b=>b.Id).Distinct().Count()==near.Count,"two birds share a number");
            }
        }
        // A feeding flock stays over its school, and some of it is always diving or about to.
        static void BirdsFeeding()
        {
            var life=new BirdLife(RegionId.NeedleSound,5);V school=new V(500,0,-120);var seen=new List<Sighting>();float low=99;
            for(float t=0;t<20;t+=.1f)
            {
                seen.Clear();life.Feed(70001,school,t,seen);
                Check(seen.Count==10 && seen.Select(b=>b.Id).Distinct().Count()==10,"ten birds");
                foreach(var b in seen){Check(V.Distance(Fishery.Flat(b.Point),school)<13 && b.Point.Y>.2f,"over the school");low=MathF.Min(low,b.Point.Y);}
            }
            Check(low<.6f,"they reach the water");
            seen.Clear();life.Feed(3,school,0,seen,30); // A big flock, as over skipjack.
            Check(seen.Count==30 && seen.Select(b=>b.Id).Distinct().Count()==30 && seen.Max(b=>b.Point.Y)>18,"thirty birds, some of them high up");
            var bay=new BirdLife(RegionId.NoioBay,5);
            for(int ground=0;ground<NoioFish.Sea.Length;ground++)
            {
                seen.Clear();bay.Feed(ground,school,0,seen,30);
                Check(seen.Count(b=>BirdType.Of(b.Kind).Span>1.4f)==20,"big birds show each skipjack school from afar");
            }
            Check(BirdsNear(life,school,380,3,school).All(b=>b.Id<1<<29),"feeding birds have numbers of their own");
        }
        // Every kind has its row, its real size and all its colors.
        static void BirdShapes()
        {
            Check(BirdType.All.Length==Enum.GetValues(typeof(BirdKind)).Length,"a row for each kind");
            for(int i=0;i<BirdType.All.Length;i++)
            {
                var type=BirdType.All[i];var shape=new BirdShape(type);
                Check((int)type.Kind==i && type.Colors.Length==BirdShape.Paints,$"{type.Name}: row");
                float length=shape.Body.Max(p=>p.Z)-shape.Body.Min(p=>p.Z),span=2*(shape.Shoulder.X+shape.Wing.Max(p=>p.X));
                Check(MathF.Abs(length-type.Length)<.01f && MathF.Abs(span-type.Span)<.01f,$"{type.Name}: {length} long, {span} wide");
                // Unity hides a triangle seen from behind. A body and a bill whose sides all face outward enclose a positive volume,
                // and every wing part has a face up and a face down.
                float body=0,bill=0,up=0,down=0;
                V chin=shape.Body[shape.Body.Count-1];                              // The tip of the bill.
                for(int k=0;k<shape.Body.Count;k+=3)
                {
                    float part=V.Dot(shape.Body[k]-chin,V.Cross(shape.Body[k+1]-chin,shape.Body[k+2]-chin));
                    if(shape.BodyPaint[k]!=BirdShape.Paint.Bill)body+=part;
                    else {V n=V.Cross(shape.Body[k+1]-shape.Body[k],shape.Body[k+2]-shape.Body[k]),mid=(shape.Body[k]+shape.Body[k+1])/2;bill+=n.X*mid.X>0?0:1;}
                }
                Check(body>0 && bill==0,$"{type.Name}: inside out");
                for(int k=0;k<shape.Wing.Count;k+=3)
                {
                    float n=V.Cross(shape.Wing[k+1]-shape.Wing[k],shape.Wing[k+2]-shape.Wing[k]).Y;
                    if(shape.WingPaint[k]==BirdShape.Paint.Wing)Check(n>0,$"{type.Name}: wing upside down");
                    if(n>0)up+=n;else down-=n;
                }
                Check(MathF.Abs(up-down)<1e-4f,$"{type.Name}: wing {up} up and {down} down");
                var root=shape.Wing.Where(p=>p.X<.0001f).ToList();                 // The wing's end at the body.
                Check(root.Max(p=>p.Y)-root.Min(p=>p.Y)>.04f*type.Length,$"{type.Name}: wing as thin as paper from the front");
                var soft=BirdShape.Soft(shape.Body);                               // Shading directions of the body's corners.
                Check(soft.Length==shape.Body.Count && soft.All(n=>MathF.Abs(n.Length()-1)<.001f),$"{type.Name}: shading");
                Check(new BirdShape(type,true).Body.Max(p=>p.Y)>shape.Body.Max(p=>p.Y)*1.2f,$"{type.Name}: holds its head up on the water");
                Check(shape.Body.Count==shape.BodyPaint.Count && shape.Wing.Count==shape.WingPaint.Count,$"{type.Name}: colors");
            }
        }
    }
}
