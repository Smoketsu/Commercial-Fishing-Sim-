using System;
using System.Collections.Generic;
using System.Threading.Tasks;
using static System.MathF;
using V=System.Numerics.Vector3;
using V2=System.Numerics.Vector2;
using V4=System.Numerics.Vector4;

namespace Minnow
{
    // One blow to a hull, from ice or anything else. The host decides it. Every player's game draws the same dent from it.
    // Drawing only: collision shapes and leaks do not read this. HullBlows keeps the hits of a trip.
    public readonly struct HullHit
    {
        public readonly V Point;      // Where it struck, deck metres. May be off the plating: the dent goes to the nearest plate.
        public readonly V Push;       // Way the striking thing moved, seen from the boat. One metre long, deck axes.
        public readonly float Energy; // Joules the plating has to take up.
        public readonly float Groove; // Half the length in metres of the groove that an arm presses, up and down the side. 0 for a round dent.
        public HullHit(V point,V push,float energy,float groove=0){Point=point;Push=push;Energy=energy;Groove=groove;}

        // motion: velocity of the striking thing seen from the boat, m/s. outward: straight out of the hull there, one metre long.
        // mass: kilograms that have to stop. That is the boat for a grounded iceberg, or the thing itself when it is much lighter.
        // Only the speed straight into the plates bends them. The rest slides along and scrapes.
        public static HullHit From(V point,V motion,V outward,float mass)
        {
            float into=Max(0,-V.Dot(motion,outward)),speed=motion.Length(); // Metres a second into the plating, and in all.
            return new HullHit(point,speed<1e-4f?-outward:motion/speed,.5f*mass*into*into);
        }
    }

    // One drawn mesh that can dent. Same layout as a Unity mesh, in deck metres.
    public sealed class HullSkin
    {
        public readonly List<V> Points=new List<V>(),Normals=new List<V>(); // Corners and which way each one faces.
        public readonly List<V2> Uv=new List<V2>();                         // Place of each corner in the paint picture.
        public readonly List<V4> Tangents=new List<V4>();                   // Way the paint picture runs at each corner. Empty when not needed.
        public List<int>[] Parts=Array.Empty<List<int>>();                  // Three corners a triangle, one list per material.
    }

    // Bends plating around one hit, and works out where paint is scraped off.
    public sealed class HullDent
    {
        const float Crush=2.5e6f;       // Joules that bend in one cubic metre of plating and frames. Trial value for a small steel ship.
        const float Spread=2.8f;        // Half width of a dent against its depth.
        const float Narrow=1.1f;        // Half width of a groove, metres. A little more than the arm that presses it.
        const float Cup=.6f,Row=.5f,Ring=.24f; // Metres between the marks of two suckers in a groove, from the groove's own middle to each row of them, and from the middle of a mark to its bright ring.
        const float Deepest=.45f;       // Metres, before the extra hollow between frames and the split. The Northbound's rooms begin 0.7 m inside her plates.
        const float Tears=.3f;          // Depth in metres from which the plating splits.
        const float Frame=.6f;          // Metres between the frames behind the plates.
        const float Margin=1.2f;        // Area the scar picture covers, against the dent itself.
        const float Reach=1.5f;         // Area that is reshaped, against the dent itself. Holds the raised rim.
        const int Pieces=150000;        // Most corners that one hit may add to one mesh. A real hit adds about a tenth of this.
        const float Plate=.15f;         // Narrower faces are trim. A dent is never centred on those.

        public readonly float Depth;    // Deepest point, metres.
        public readonly float Long,Wide;// Half length along the slide and half width across it, metres.
        public readonly V Middle;       // Centre on the undamaged plating, deck metres.
        public readonly V Out,Along,Across; // Straight out of the hull, the way it slid, and across that. One metre long each.
        readonly bool groove;           // It is a groove with the marks of suckers, not a round dent.
        readonly float slide;           // 0 for a square blow, near 1 for a glancing one.
        readonly float fine;            // Longest edge left inside the dent, metres.
        readonly bool across;           // The plating lies across the boat, as the stern does, so its frames are spaced sideways.
        readonly int seed;              // Same hit, same crumple, on every computer.

        // Half the processor cores, so that the game keeps running smoothly beside this work.
        public static readonly ParallelOptions Cores=new ParallelOptions{MaxDegreeOfParallelism=Math.Max(1,Environment.ProcessorCount/2)};

        // Dents every skin with all hits. Each dent finds its plate on the undamaged hull: a bent one is cut too fine to
        // tell plating from trim, and lies deeper than the thing that struck it.
        // Every skin must be its own object, because several threads change them at once.
        public static List<HullDent> Bend(IEnumerable<HullHit> hits,IReadOnlyCollection<HullSkin> skins)
        {
            var dents=new List<HullDent>();
            foreach(var hit in hits)dents.Add(new HullDent(hit,skins));
            Parallel.ForEach(skins,Cores,s=>{foreach(var dent in dents)dent.Refine(s);});
            foreach(var s in skins)Press(dents,s);
            return dents;
        }

        // skins: all drawn meshes near the hit, undamaged.
        public HullDent(HullHit hit,IEnumerable<HullSkin> skins)
        {
            float nearest=float.MaxValue; // Squared metres from the hit to the best plate so far.
            Out=V.UnitX;Middle=hit.Point;
            foreach(var s in skins)foreach(var part in s.Parts)for(int i=0;i<part.Count;i+=3)
            {
                V a=s.Points[part[i]],b=s.Points[part[i+1]],c=s.Points[part[i+2]],n=V.Cross(b-a,c-a);
                float area=n.Length(),edge=Sqrt(Max((b-a).LengthSquared(),Max((c-b).LengthSquared(),(a-c).LengthSquared()))); // Twice the area, and the longest side.
                if(area<Plate*edge)continue;
                n/=area;
                // Parts of the model are inside out, so out is simply away from the middle line of the boat.
                if(V.Dot(n,a-new V(0,-1,Math.Clamp(a.Z,-10,8)))<0)n=-n;
                if(n.Y>.7f || V.Dot(n,hit.Push)>.1f)continue; // Deck, or facing away.
                V at=Nearest(hit.Point,a,b,c);
                float gap=V.DistanceSquared(at,hit.Point);
                if(gap<nearest){nearest=gap;Middle=at;Out=n;}
            }
            V skim=hit.Push-Out*V.Dot(hit.Push,Out); // Part of the motion that runs along the plating.
            slide=Min(1,skim.Length());
            Along=slide>.05f?V.Normalize(skim):V.Normalize(V.Cross(Abs(Out.Y)>.9f?V.UnitX:V.UnitY,Out));
            Across=V.Cross(Out,Along);
            // A dish this shape holds about 1.4 x depth x half width squared.
            Depth=Min(Deepest,Cbrt(hit.Energy/Crush/(1.4f*Spread*Spread)));
            Wide=Depth*Spread;Long=Wide*(1+1.1f*slide);
            groove=hit.Groove>0;
            if(groove)
            {
                V up=V.UnitY-Out*Out.Y;         // Up along the plating.
                Along=up.LengthSquared()<.01f?Along:V.Normalize(up);Across=V.Cross(Out,Along);slide=0;
                Long=hit.Groove;Wide=Narrow;    // It gets deeper, never wider.
                Depth=Min(Deepest,hit.Energy/Crush/(1.4f*Long*Wide));
            }
            fine=Math.Clamp(Wide/12,.05f,.09f);
            across=Abs(Out.Z)>.8f;
            seed=(int)Round(Middle.X*50)*73856093^(int)Round(Middle.Y*50)*19349663^(int)Round(Middle.Z*50)*83492791;
        }

        // Closest point of triangle abc to p.
        static V Nearest(V p,V a,V b,V c)
        {
            V n=V.Normalize(V.Cross(b-a,c-a)),q=p-n*V.Dot(p-a,n); // q: p moved straight onto the triangle's plane.
            bool In(V u,V v)=>V.Dot(V.Cross(v-u,q-u),n)>=0;
            if(In(a,b) && In(b,c) && In(c,a))return q;
            V On(V u,V v)=>u+(v-u)*Math.Clamp(V.Dot(p-u,v-u)/(v-u).LengthSquared(),0,1);
            V best=On(a,b);
            foreach(V r in new[]{On(b,c),On(c,a)})if(V.DistanceSquared(r,p)<V.DistanceSquared(best,p))best=r;
            return best;
        }

        // p in the dent's own axes: X along and Y across, 1 at the edge of the dent. Z: metres outside the plating.
        V Local(V p){p-=Middle;return new V(V.Dot(p,Along)/Long,V.Dot(p,Across)/Wide,V.Dot(p,Out));}

        // Smooth noise from -1 to 1. salt picks another pattern.
        float Noise(float x,float y,int salt)
        {
            int i=(int)Floor(x),j=(int)Floor(y); // Square of the pattern this is in.
            float u=x-i,v=y-j;                   // Place inside it, from 0 to 1.
            u=u*u*(3-2*u);v=v*v*(3-2*v);
            // Random value at one corner. h: scrambled bits of the corner, the hit and the pattern.
            float At(int a,int b)
            {
                unchecked{int h=(a*374761393+b*668265263)^(seed+salt*1274126177);h=(h^(h>>13))*1274126177;return ((h^(h>>16))&0xffff)/32767.5f-1;}
            }
            return (At(i,j)*(1-u)+At(i+1,j)*u)*(1-v)+(At(i,j+1)*(1-u)+At(i+1,j+1)*u)*v;
        }
        // 0 at the middle of the dent, 1 at its uneven edge.
        float Edge(V q)=>Sqrt(q.X*q.X+q.Y*q.Y)*(1+.13f*Noise(q.X*2.2f+7,q.Y*2.2f,1));
        // 1 on a frame, 0 halfway between two. p: deck metres.
        float Rib(V p)=>Pow(Abs(Cos(PI*(across?p.X:p.Z)/Frame)),6);
        // How open the split is at a place, from 0 to 1.
        float Split(V q)
        {
            if(Depth<Tears)return 0;
            float run=(q.X+.12f)/.62f;                                     // -1 and 1 at the ends of the split.
            float line=.10f*Noise(q.X*3,3,2)+.045f*Noise(q.X*11,5,3);      // Its jagged path across the dent.
            float half=.085f*Max(0,1-run*run)*(1+.4f*Noise(q.X*9,9,4));    // Half its width there.
            return half<=0?0:Math.Clamp((half-Abs(q.Y-line))/.03f,0,1);
        }

        // Metres that a place moves into the boat. Negative on the rim, which bulges out.
        public float Sink(V p)
        {
            V q=Local(p);
            if(Abs(q.X)>Reach || Abs(q.Y)>Reach)return 0;
            float reach=Math.Clamp((q.Z+1.3f)/.6f,0,1); // Things deep inside the boat stay where they are.
            if(reach<=0)return 0;
            float e=Edge(q); // 0 in the middle, 1 at the edge.
            if(e>=1.3f)return 0;
            float rim=-.05f*Exp(-Pow((e-1.08f)/.1f,2)); // Plating pushed up around the dent, against its depth.
            float dish=0,sag=0,fold=0;                  // Main hollow, extra hollow between frames, and creases.
            if(e<1)
            {
                dish=Pow(1-Pow(e,1.7f),1.35f)*(1-.38f*slide*(q.X+1)/2); // Deepest where it first struck, shallower where it slid off.
                sag=.17f*(1-Rib(p))*Sqrt(1-e);
                fold=.16f*(Abs(Noise(q.X*3.1f+1,q.Y*2.6f,5))-.35f)*4*dish*(1-dish);
            }
            return reach*(Depth*(dish+sag+fold+rim)+(.13f-.09f*Rib(p))*Split(q));
        }

        // Cuts the undamaged plating of s into small enough pieces for all dents, then bends it.
        public static void Apply(IReadOnlyList<HullDent> dents,HullSkin s)
        {
            foreach(var dent in dents)dent.Refine(s);
            Press(dents,s);
        }
        static void Press(IReadOnlyList<HullDent> dents,HullSkin s)
        {
            const float d=.01f; // Metres between the two places that give a slope.
            // How the space around p is stretched along one axis. step: that axis, d long.
            V Stretch(V p,V step)=>(step*2+Move(dents,p+step)-Move(dents,p-step))/(2*d);
            V[] points=s.Points.ToArray(),normals=s.Normals.ToArray(); // A list may not be written from several threads. An array may.
            Parallel.For(0,points.Length,Cores,i=>
            {
                V p=points[i],move=Move(dents,p),n=normals[i]; // Where the corner was, how far it goes, and the way it faces.
                if(move==V.Zero)return;
                V x=Stretch(p,V.UnitX*d),y=Stretch(p,V.UnitY*d),z=Stretch(p,V.UnitZ*d);
                n=V.Cross(y,z)*n.X+V.Cross(z,x)*n.Y+V.Cross(x,y)*n.Z; // The face turns with the plating. Hard corners stay hard.
                if(n.LengthSquared()>1e-8f)normals[i]=V.Normalize(n);
                points[i]=p+move;
            });
            s.Points.Clear();s.Points.AddRange(points);s.Normals.Clear();s.Normals.AddRange(normals);
        }
        // How far all dents together move a place on the undamaged hull, deck metres. Each one adds only what is missing in its own
        // direction. So on one side the deepest dent counts, not their sum, and round a corner both do.
        static V Move(IReadOnlyList<HullDent> dents,V p)
        {
            V move=V.Zero;
            for(int k=0;k<dents.Count;k++) // Runs millions of times. foreach would make an object each time.
            {
                var dent=dents[k];
                float sink=dent.Sink(p),had=-V.Dot(move,dent.Out); // Metres this dent wants, and what the others already gave in its direction.
                if(sink>Max(had,0) || had<=0 && sink<had)move-=dent.Out*(sink-had);
            }
            return move;
        }

        // An edge is split by its own ends alone. Two triangles that share it always agree, so no gap opens between them.
        bool Coarse(V a,V b)
        {
            float length=V.Distance(a,b); // Metres.
            if(length<=fine)return false;
            V u=Around(a),v=Around(b);    // Both ends in the dent's axes.
            V way=v-u;                    // From one end to the other.
            // How far along the edge its closest point to the middle lies, from 0 to 1.
            float t=way.LengthSquared()<1e-9f?0:Math.Clamp(-V.Dot(u,way)/way.LengthSquared(),0,1);
            return length>Finest((u+way*t).Length()); // At its closest point to the middle.
        }
        // Local, with depth in the same measure. Decks and bulkheads run far into the boat, and only their ends at the plating are cut.
        V Around(V p){V q=Local(p);q.Z*=Reach/1.3f;return q;}
        // Longest edge allowed at a place, metres. near: distance from the middle, 1 at the edge of the dent.
        float Finest(float near)
        {
            // The allowed length grows without end towards Reach. With a sudden limit there, a long edge just outside it is
            // never cut, and the triangles beside it are halved for ever.
            return near<Reach?fine*(1+2*Max(0,near-1.1f)/(Reach-near)):float.MaxValue;
        }
        // True when a large triangle comes closest to the middle inside itself, so that its edges alone would not tell.
        // x, y, z: how much each corner counts at that place. They add up to 1.
        bool Covers(V a,V b,V c,out float x,out float y,out float z)
        {
            float longest=Sqrt(Max(V.DistanceSquared(a,b),Max(V.DistanceSquared(b,c),V.DistanceSquared(c,a)))); // Metres.
            V u=Around(a),v=Around(b),w=Around(c),n=V.Cross(v-u,w-u); // Corners around the dent, and the way the triangle faces there.
            float size=n.LengthSquared();
            x=y=z=0;
            if(longest<=fine || size<1e-10f)return false;
            V q=n*(V.Dot(u,n)/size);                                  // Closest point of its plane.
            x=V.Dot(V.Cross(w-v,q-v),n)/size;y=V.Dot(V.Cross(u-w,q-w),n)/size;z=1-x-y;
            return Min(x,Min(y,z))>.001f && longest>Finest(q.Length());
        }
        void Refine(HullSkin s)
        {
            var middles=new Dictionary<(int,int),int>(); // Corner made halfway between two others.
            int Middle(int a,int b)
            {
                var key=a<b?(a,b):(b,a);
                if(middles.TryGetValue(key,out int m))return m;
                m=s.Points.Count;middles.Add(key,m);
                V n=s.Normals[a]+s.Normals[b];
                s.Points.Add((s.Points[a]+s.Points[b])*.5f);
                s.Normals.Add(n.LengthSquared()<1e-8f?s.Normals[a]:V.Normalize(n));
                s.Uv.Add((s.Uv[a]+s.Uv[b])*.5f);
                if(s.Tangents.Count>0){V4 t=(s.Tangents[a]+s.Tangents[b])*.5f;t.W=s.Tangents[a].W;s.Tangents.Add(t);}
                return m;
            }
            // Corner inside a triangle. x, y, z: how much each of its corners counts there.
            int Inside(int a,int b,int c,float x,float y,float z)
            {
                V n=s.Normals[a]*x+s.Normals[b]*y+s.Normals[c]*z;
                s.Points.Add(s.Points[a]*x+s.Points[b]*y+s.Points[c]*z);
                s.Normals.Add(n.LengthSquared()<1e-8f?s.Normals[a]:V.Normalize(n));
                s.Uv.Add(s.Uv[a]*x+s.Uv[b]*y+s.Uv[c]*z);
                if(s.Tangents.Count>0){V4 t=s.Tangents[a]*x+s.Tangents[b]*y+s.Tangents[c]*z;t.W=s.Tangents[a].W;s.Tangents.Add(t);}
                return s.Points.Count-1;
            }
            var open=new Stack<(int a,int b,int c)>(); // Triangles still to check.
            int most=s.Points.Count+Pieces;            // Corners at which it stops cutting, whatever the model looks like.
            for(int k=0;k<s.Parts.Length;k++)
            {
                var source=s.Parts[k];var done=new List<int>(source.Count); // Triangles before and after.
                for(int i=0;i<source.Count;i+=3)
                {
                    open.Push((source[i],source[i+1],source[i+2]));
                    while(open.Count>0)
                    {
                        var (a,b,c)=open.Pop();
                        V p=s.Points[a],q=s.Points[b],r=s.Points[c];
                        // Squared length of each edge, 0 when it is short enough. Always cut the longest one that needs it.
                        float ab=Coarse(p,q)?V.DistanceSquared(p,q):0,bc=Coarse(q,r)?V.DistanceSquared(q,r):0,ca=Coarse(r,p)?V.DistanceSquared(r,p):0;
                        if(s.Points.Count>most){done.Add(a);done.Add(b);done.Add(c);}
                        else if(ab==0 && bc==0 && ca==0 && Covers(p,q,r,out float x,out float y,out float z))
                        {
                            int m=Inside(a,b,c,x,y,z); // No edge is touched, so the triangle next to it still fits.
                            open.Push((a,b,m));open.Push((b,c,m));open.Push((c,a,m));
                        }
                        else if(ab==0 && bc==0 && ca==0){done.Add(a);done.Add(b);done.Add(c);}
                        else if(ab>=bc && ab>=ca){int m=Middle(a,b);open.Push((a,m,c));open.Push((m,b,c));}
                        else if(bc>=ca){int m=Middle(b,c);open.Push((b,m,a));open.Push((m,c,a));}
                        else{int m=Middle(c,a);open.Push((c,m,b));open.Push((m,a,b));}
                    }
                }
                s.Parts[k]=done;
            }
        }

        // The outer plating of the dent a little in front of the bent skin, for the scraped paint. Call it after Apply.
        // Its Uv is the place in the picture that Scrape describes.
        public HullSkin Scar(IEnumerable<HullSkin> skins)
        {
            const float lift=.004f; // Metres in front of the plating, so the two do not flicker.
            var scar=new HullSkin{Parts=new[]{new List<int>()}};
            foreach(var s in skins)
            {
                var copies=new Dictionary<int,int>(); // Corner in the skin to corner in the scar.
                foreach(var part in s.Parts)for(int i=0;i<part.Count;i+=3)
                {
                    bool take=true; // All three corners are outer plating of the dent.
                    for(int j=0;j<3 && take;j++)
                    {
                        V q=Local(s.Points[part[i+j]]);
                        take=Abs(q.X)<Margin && Abs(q.Y)<Margin && q.Z>-Deepest-.35f && Abs(V.Dot(s.Normals[part[i+j]],Out))>.12f;
                    }
                    if(!take)continue;
                    for(int j=0;j<3;j++)
                    {
                        int old=part[i+j];
                        if(!copies.TryGetValue(old,out int made))
                        {
                            made=scar.Points.Count;copies.Add(old,made);
                            V q=Local(s.Points[old]);
                            V n=V.Dot(s.Normals[old],Out)<0?-s.Normals[old]:s.Normals[old]; // Outward, also where the model is inside out.
                            scar.Points.Add(s.Points[old]+n*lift);scar.Normals.Add(n);
                            scar.Uv.Add(new V2(q.X/Margin/2+.5f,q.Y/Margin/2+.5f));
                        }
                        scar.Parts[0].Add(made);
                    }
                    var ids=scar.Parts[0];int last=ids.Count-3; // The new triangle. Its front must look outward too.
                    V x=scar.Points[ids[last]],face=V.Cross(scar.Points[ids[last+1]]-x,scar.Points[ids[last+2]]-x);
                    if(V.Dot(face,Out)<0)(ids[last+1],ids[last+2])=(ids[last+2],ids[last+1]);
                }
            }
            return scar;
        }

        // The whole scar picture, wide by high dots of red, green, blue and cover. mask: metal, 255, 0 and smoothness, as HDRP reads it.
        public byte[] Picture(int wide,int high,out byte[] mask)
        {
            var colour=new byte[wide*high*4];mask=new byte[wide*high*4];
            for(int y=0;y<high;y++)for(int x=0;x<wide;x++)
            {
                V c=Scrape((x+.5f)/wide,(y+.5f)/high,out float cover,out float metal,out float smooth);
                int k=(y*wide+x)*4; // First byte of this dot.
                colour[k]=(byte)(c.X*255);colour[k+1]=(byte)(c.Y*255);colour[k+2]=(byte)(c.Z*255);colour[k+3]=(byte)(cover*255);
                mask[k]=(byte)(metal*255);mask[k+1]=255;mask[k+3]=(byte)(smooth*255);
            }
            return colour;
        }

        // One dot of the scar picture. u, v: from 0 to 1. cover: how much of the paint is gone. metal, smooth: for the material.
        // The colour is as seen, not linear.
        public V Scrape(float u,float v,out float cover,out float metal,out float smooth)
        {
            var q=new V((u-.5f)*2*Margin,(v-.5f)*2*Margin,0);
            V p=Middle+Along*(q.X*Long)+Across*(q.Y*Wide); // The same place on the plating, deck metres.
            float x=q.X*Long,y=q.Y*Wide,e=Edge(q); // Metres along and across.
            float streak=.5f*Noise(x*1.6f,y*42,6)+.3f*Noise(x*3.5f,y*95,7)+.2f*Noise(x*9,y*9,8); // Long thin scratches.
            float worn=1.15f-1.25f*e+.55f*Rib(p)*Max(0,1-e)+.75f*streak; // Over 0.5 the steel is bare. Frames hold the plate up to the ice.
            float split=Split(q); // 1 inside the split.
            float lip=Split(new V(q.X,q.Y+.022f,0))+Split(new V(q.X,q.Y-.022f,0))-2*split; // Bright torn edge.
            cover=Math.Clamp((worn-.42f)/.06f,0,1);
            float bare=Math.Clamp((worn-.66f)/.16f,0,1); // Between the two, primer shows.
            var primer=new V(.36f,.20f,.14f); // Red-brown undercoat.
            V steel=new V(.43f,.43f,.43f)*(.85f+.35f*streak+.2f*Noise(x*5,y*5,9));
            V colour=V.Lerp(primer*(1+.25f*streak),steel,bare);
            metal=.75f*bare;smooth=.25f+.2f*bare;
            if(groove && e<1)                   // Two rows of round marks where the suckers held.
            {
                float along=x/Cup-Floor(x/Cup)-.5f,far=Sqrt(along*along*Cup*Cup+(Abs(y)-Row)*(Abs(y)-Row)); // Metres from the middle of the nearest one.
                if(Abs(far-Ring)<.03f){colour=new V(.55f,.55f,.54f);cover=1;metal=.8f;smooth=.45f;}
            }
            if(lip>.1f){colour=new V(.6f,.6f,.6f);cover=1;metal=.9f;smooth=.5f;}
            if(split>.35f){colour=new V(.03f,.03f,.034f)+new V(.24f,.21f,.19f)*(Rib(p)>.45f?1:0); // Dark inside, with a frame every so often.
                cover=1;metal=0;smooth=.1f;}
            return V.Clamp(colour,V.Zero,V.One);
        }
    }
}
