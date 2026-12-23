using System.Collections.Generic;
using System.Linq;
using V=System.Numerics.Vector3;
using V2=System.Numerics.Vector2;

namespace Minnow
{
    // Dents in hull plating, checked on two flat plates that meet amidships.
    public static partial class Scenarios
    {
        static void HullDents()
        {
            const float side=4.5f;                       // Starboard side of the test hull, deck metres.
            const float tons=1000;                       // Kilograms in a ton.
            var amid=new V(side,0,0);                    // Where every blow lands, on the seam between the plates.
            // One plate from aft to fore, 6 m high, in two triangles. Its forward plate has a cut edge at the seam, as the model's do.
            HullSkin Plate(float aft,float fore)
            {
                var s=new HullSkin{Parts=new[]{new List<int>{0,1,2,1,3,2}}};
                foreach(var p in new[]{new V(side,-3,aft),new V(side,3,aft),new V(side,-3,fore),new V(side,3,fore)})
                {
                    s.Points.Add(p);s.Normals.Add(V.UnitX);s.Uv.Add(new V2(p.Z,p.Y));
                }
                return s;
            }
            // Dents both plates. knots: how fast ice comes at the plating, way: the direction it moves, mass: kilograms behind it.
            HullDent Strike(float knots,V way,float mass,out HullSkin[] skins)
            {
                skins=new[]{Plate(-8,0),Plate(0,8)};
                var dent=new HullDent(HullHit.From(amid+V.UnitX*.7f,V.Normalize(way)*knots*.5144f,V.UnitX,mass),skins);
                foreach(var s in skins)HullDent.Apply(new[]{dent},s);
                return dent;
            }
            static float Deepest(HullSkin[] skins)=>skins.Max(s=>s.Points.Max(p=>side-p.X)); // Metres pushed in at the worst place.

            float last=0; // Depth at the speed before.
            foreach(float knots in new[]{3f,6f,10f})
            {
                var dent=Strike(knots,new V(-1,0,-1),380*tons,out var skins);
                Check(V.Distance(dent.Middle,amid)<.01f && dent.Out.X>.999f,"Dent is off the nearest plate");
                float deep=Deepest(skins);
                Check(deep>last+.03f && deep<.8f,"Faster must dent deeper, and never reach the cabins");
                last=deep;
                // Both plates must follow the same line along the seam, or the sea shows through it.
                var seam=skins.Select(s=>new HashSet<V>(s.Points.Where(p=>System.Math.Abs(p.Z)<.0001f))).ToArray();
                Check(seam[0].Count>10 && seam[0].SetEquals(seam[1]),"Gap opened between two plates");
                foreach(var s in skins)
                {
                    Check(s.Points.Count==s.Normals.Count && s.Points.Count==s.Uv.Count && s.Parts[0].All(i=>i<s.Points.Count),"Mesh lists differ");
                    Check(s.Normals.All(n=>System.Math.Abs(n.Length()-1)<.001f),"Broken shading");
                    Check(s.Points.Where(p=>System.Math.Abs(p.Z)>7.9f).All(p=>p.X==side),"Plating far away moved");
                }
                var scar=dent.Scar(skins);
                Check(scar.Parts[0].Count>0 && scar.Uv.All(u=>u.X>=0 && u.X<=1 && u.Y>=0 && u.Y<=1),"Scar leaves its picture");
            }
            Strike(6,-V.UnitX,380*tons,out var square);Strike(6,new V(-.3f,0,-1),380*tons,out var glancing);
            Check(Deepest(square)>Deepest(glancing)+.05f,"A square blow must dent deeper than a glancing one");
            Strike(40,-V.UnitX,3800*tons,out var worst);
            Check(Deepest(worst)<.8f,"The worst blow must stop short of the cabins");
            Strike(6,-V.UnitX,20*tons,out var log);
            Check(Deepest(log)<Deepest(square)*.6f,"A light thing must dent less");
            Strike(6,-V.UnitX,380*tons,out var again);
            Check(square[0].Points.SequenceEqual(again[0].Points),"Two computers would draw different dents");
        }
        // The list of hits that the host keeps and sends, and a grounding that adds to it.
        static void HullStrikes()
        {
            var push=-V.UnitX;                           // Every blow here comes straight at the starboard side.
            HullHit At(float z,float energy)=>new HullHit(new V(4.5f,-.5f,z),push,energy);
            var blows=new HullBlows();
            Check(!blows.Add(At(0,20000)) && blows.Hits.Count==0,"A soft bump at the pier must not dent");
            // Her stern swings against the pier when she turns hard beside it.
            HullHit Swing(float speed)=>HullHit.From(new V(3,-.5f,-17),V.UnitZ*speed,-V.UnitZ,NorthboundHull.DryKg);
            Check(!blows.Add(Swing(.5f)) && blows.Add(Swing(1.2f)),"The pier must dent her stern at 1.2 m/s and not at half a metre a second");
            blows.Clear();
            Check(!blows.Add(new HullHit(V.Zero,push,float.NaN)) && !blows.Add(new HullHit(V.Zero,V.Zero,1e6f)),"Broken hit accepted");
            Check(blows.Add(At(0,1e6f)) && blows.Add(At(1,5e5f)) && blows.Hits.Count==1 && blows.Hits[0].Energy==1.5e6f,"Hits on one spot must add up");
            for(int i=0;i<40;i++)Check(blows.Add(At(-16+i*2,1e6f)),"Hit was lost");
            Check(blows.Hits.Count==HullBlows.Most,"Too many dents");
            byte[] data=blows.Write(7);
            var copy=HullBlows.Read(data,out int epoch);
            Check(epoch==7 && copy.Revision==blows.Revision && copy.Last==blows.Last && copy.Write(7).SequenceEqual(data),"Packet changed the dents");
            Check(HullBlows.Read(data.Take(data.Length-1).ToArray(),out _)==null && HullBlows.Read(null,out _)==null,"Damaged packet accepted");
            int before=blows.Revision;blows.Clear();
            Check(blows.Hits.Count==0 && blows.Revision>before,"Guests must hear that the dents are gone");

            // Every way a hull can be struck: box-shaped ship, blows from port, starboard, astern and below.
            HullSkin Box()
            {
                var s=new HullSkin{Parts=new[]{new List<int>()}};
                void Face(V middle,V u,V v)              // u, v: from the middle to two sides.
                {
                    int k=s.Points.Count;
                    foreach(var p in new[]{middle-u-v,middle+u-v,middle-u+v,middle+u+v}){s.Points.Add(p);s.Normals.Add(V.Normalize(V.Cross(u,v)));s.Uv.Add(V2.Zero);}
                    s.Parts[0].AddRange(new[]{k,k+1,k+2,k+1,k+3,k+2});
                }
                V x=V.UnitX*4.5f,y=V.UnitY*1.9f,z=V.UnitZ*17,c=-V.UnitY*1.9f; // Half sizes and the middle.
                Face(c+x,y,z);Face(c-x,z,y);Face(c+z,x,y);Face(c-z,y,x);Face(c-y,x,z);Face(c+y,z,x);
                Face(new V(0,-.08f,-16.35f),V.UnitZ*.65f,V.UnitX*3.9f); // A deck plate of the Northbound that once took all the memory.
                return s;
            }
            foreach(var outward in new[]{V.UnitX,-V.UnitX,V.UnitZ,-V.UnitZ,-V.UnitY})
            {
                var ship=Box();
                var at=new V(outward.X*5,outward.Y==0?-.5f:-5,outward.Z*17.6f);
                var dent=new HullDent(new HullHit(at,-outward,1.5e6f),new[]{ship});
                HullDent.Apply(new[]{dent},ship);
                Check(ship.Points.Count<60000,"Hit at "+outward+" made "+ship.Points.Count+" corners");
                Check(V.Dot(dent.Out,outward)>.99f,"Dent went to another side than "+outward);
                Check(ship.Points.Any(p=>V.Dot(p-dent.Middle,outward)<-.25f && V.Distance(p,dent.Middle)<1),"No dent at "+outward);
            }

            // Weak hits, 19 cm deep. The second lies beside an old dent, the third in the middle of a plate far larger than itself.
            foreach(var hits in new[]{
                new[]{new HullHit(new V(4.5f,-.5f,0),new V(-.8f,0,.6f),3040000),new HullHit(new V(4.5f,-.5f,1.65f),push,273600)},
                new[]{new HullHit(new V(4.5f,-1.06f,6),push,273600)}})
            {
                var ship=Box();
                var last=HullDent.Bend(hits,new[]{ship}).Last(); // The weak one.
                var at=hits.Last().Point;
                Check(V.Distance(last.Middle,at)<.05f,"Dent is "+V.Distance(last.Middle,at)+" m from the hit");
                Check(ship.Points.Any(p=>p.X<4.5f-.8f*last.Depth && p.X>3 && System.Math.Abs(p.Y-at.Y)<.3f && System.Math.Abs(p.Z-at.Z)<.3f),"No dent at "+at);
                var old=Box();                           // The same ship before the weak hit.
                HullDent.Bend(hits.Take(hits.Length-1),new[]{old});
                float In(HullSkin k)=>k.Points.Where(p=>p.X>3 && V.Distance(new V(4.5f,p.Y,p.Z),at)<.1f).Select(p=>4.5f-p.X).DefaultIfEmpty(0).Average(); // Metres that it went in at the hit.
                Check(In(ship)>In(old)+.03f,"The weak hit beside the old dent went from "+In(old)+" to "+In(ship)+" m");
            }

            // Two hard hits side by side. Their dents overlap, and must not add up until they reach the rooms 0.7 m inside.
            float Deepest(params HullHit[] hits)     // Metres that the side goes in.
            {
                var ship=Box();
                HullDent.Bend(hits,new[]{ship});
                return 4.5f-ship.Points.Where(p=>p.X>3 && p.Y<-.01f && p.Y>-3.7f && p.Z>-10 && p.Z<10).Min(p=>p.X); // The side alone, without the deck and bottom.
            }
            HullHit left=new HullHit(new V(4.5f,-.5f,-.5f),new V(-.8f,0,.6f),3040000),right=new HullHit(new V(4.5f,-.5f,1.1f),left.Push,left.Energy);
            float both=Deepest(left,right);
            Check(both<.7f && both<=System.Math.Max(Deepest(left),Deepest(right))+.05f,"Two dents together go "+both+" m deep, and alone "+Deepest(left)+" and "+Deepest(right));

            // Two hard hits round the corner of the stern. Corners of the plating that lie next to each other must stay near each other.
            var round=Box();
            HullDent.Bend(new[]{new HullHit(new V(4.5f,-.5f,-15.8f),left.Push,left.Energy),new HullHit(new V(3.3f,-.5f,-17),new V(-.6f,0,.8f),left.Energy)},new[]{round});
            float widest=0;                          // Longest side of a small triangle at the corner, metres.
            var ids=round.Parts[0];
            for(int i=0;i<ids.Count;i++)
            {
                V a=round.Points[ids[i]],b=round.Points[ids[i%3==2?i-2:i+1]]; // Both ends of one side.
                if(V.Distance(a,new V(4.5f,-.5f,-17))<1.2f)widest=System.Math.Max(widest,V.Distance(a,b));
            }
            Check(widest<.3f,"Plating torn "+widest+" m wide round the corner");
            Check(round.Points.Any(p=>p.X>3 && p.X<4.1f && p.Z>-16.5f && p.Z<-15 && p.Y<-.2f && p.Y>-.8f) &&
                round.Points.Any(p=>p.Z>-16.6f && p.Z<-16 && p.X>2.8f && p.X<3.8f && p.Y<-.2f && p.Y>-.8f),"Only one side of the corner is dented");

            // Running aground at speed dents the bottom of the Northbound, and of no other boat yet.
            foreach(var boat in new[]{Boat.Northbound,Boat.TinMinnow})
            {
                Deck.Use(boat);
                try
                {
                    var w=new Watch();w.Join(1);
                    w.Bed=p=>.5f;                        // Half a metre of water everywhere.
                    var f=new Frame(V.UnitY*.8f,System.Numerics.Quaternion.Identity,V.UnitZ*5,V.Zero,V.Zero);
                    w.Tick(new Command[6],f,f,sea);
                    Check(w.Aground,"Not aground");
                    Check(w.Blows.Hits.Count==(boat==Boat.Northbound?1:0),"Wrong dents after a grounding");
                    if(boat==Boat.Northbound)Check(w.Blows.Hits[0].Point.Y==Hydro.Keel && w.Blows.Hits[0].Push.Z<-.99f,"Grounding struck the wrong place");
                    w.Reset();
                    Check(w.Blows.Hits.Count==0,"Dents outlived the trip");
                }
                finally{Deck.Use(Boat.TinMinnow);}
            }
        }
    }
}
