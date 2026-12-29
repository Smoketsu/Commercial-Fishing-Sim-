using UnityEngine;
using System.Collections.Generic;

namespace Minnow
{
    public sealed partial class SeaTrial
    {
        // Two dynamic draws for the entire watch. Pool capacity covers six simultaneous entries.
        sealed class Batch
        {
            readonly Mesh mesh;
            readonly MeshRenderer renderer;
            readonly List<Vector3> vertices;
            readonly List<int> faces;
            int count;
            public Batch(Transform parent,Material material,string name,bool rounded=false)
            {
                vertices=new List<Vector3>(rounded ? SurfaceContact.SprayCapacity:6144);
                faces=new List<int>(rounded ? SurfaceContact.SprayCapacity*5:24576);
                var go=new GameObject(name);
                go.transform.SetParent(parent,false);
                mesh=new Mesh{name=name,indexFormat=UnityEngine.Rendering.IndexFormat.UInt32}; // Six people falling in beside a skier and the pole jets pass 65,535 corners.
                mesh.MarkDynamic();
                go.AddComponent<MeshFilter>().sharedMesh=mesh;
                renderer=go.AddComponent<MeshRenderer>();
                renderer.sharedMaterial=material;
                renderer.shadowCastingMode=UnityEngine.Rendering.ShadowCastingMode.Off;
                renderer.enabled=false;
            }
            public void Drop(Vector3 p,Vector3 x,Vector3 y,Vector3 z)
            {
                int n=vertices.Count;
                foreach(var v in SurfaceContact.Shell)
                    vertices.Add(p+x*v.X+y*v.Y+z*v.Z);
                foreach(var index in SurfaceContact.Faces) faces.Add(n+index);
                count++;
            }
            public void Crest(Vector3 origin,SurfaceContact.Strip strip,Vector3 viewer)
            {
                // Distinct front and back winding would cancel shared normals.
                // Face each narrow panel toward the eye instead.
                int n=vertices.Count;
                for(int row=0;row<SurfaceContact.Rows;row++)
                {
                    vertices.Add(origin+strip.Point(row,-1).U());
                    vertices.Add(origin+strip.Point(row,1).U());
                }
                for(int k=n;k<vertices.Count-2;k+=2)
                {
                    int a=k,b=k+1,c=k+2,d=k+3;
                    Vector3 normal=Vector3.Cross(vertices[b]-vertices[a],vertices[c]-vertices[a]);
                    if(Vector3.Dot(normal,viewer-vertices[a])<0) { a++;b--;c++;d--; }
                    faces.Add(a);faces.Add(b);faces.Add(c);
                    faces.Add(c);faces.Add(b);faces.Add(d);
                }
                count++;
            }
            public void Blob(Vector3 p,Vector3 x,Vector3 y,Vector3 z)
            {
                int n=vertices.Count;
                count++;
                vertices.Add(p+x);vertices.Add(p+z);vertices.Add(p-x);vertices.Add(p-z);
                vertices.Add(p+y);vertices.Add(p-y);
                for(int j=0;j<4;j++)
                {
                    int a=n+j,b=n+(j+1)%4;
                    faces.Add(n+4);faces.Add(b);faces.Add(a);
                    faces.Add(n+5);faces.Add(a);faces.Add(b);
                }
            }
            // A round, closed stream through points. girth: half its thickness at each, in the same units.
            public void Tube(Vector3[] points,float[] girth)
            {
                const int Sides=7;                      // Corners of each ring.
                int n=vertices.Count,last=points.Length-1; // First new vertex, last point.
                for(int i=0;i<=last;i++)
                {
                    var along=(points[Mathf.Min(i+1,last)]-points[Mathf.Max(i-1,0)]).normalized;
                    var x=Vector3.Cross(along,Vector3.forward).normalized*girth[i]; // x and y span the ring.
                    var y=Vector3.Cross(along,x);
                    for(int j=0;j<Sides;j++)
                    {
                        float a=j*2*Mathf.PI/Sides;     // Angle round the stream, radians.
                        vertices.Add(points[i]+x*Mathf.Cos(a)+y*Mathf.Sin(a));
                        if(i==0)continue;
                        int here=n+i*Sides+j,next=n+i*Sides+(j+1)%Sides; // Neighbors on this ring. The ring before is Sides lower.
                        faces.Add(here-Sides);faces.Add(next-Sides);faces.Add(here);
                        faces.Add(next-Sides);faces.Add(next);faces.Add(here);
                    }
                }
                count++;
            }
            public int Flush()
            {
                if(!renderer) return 0;
                int total=count;
                count=0;
                renderer.enabled=total>0;
                if(total==0) return 0;
                mesh.Clear();
                mesh.SetVertices(vertices);
                mesh.SetTriangles(faces,0);
                mesh.RecalculateNormals();
                vertices.Clear();faces.Clear();
                return total;
            }
            public void Dispose() {Destroy(mesh);if(renderer) Destroy(renderer.gameObject);}
        }
        struct Foam
        {
            public Vector3 centre;
            public System.Numerics.Vector3 drift;
            public float start,scale;
            public bool active,fine; // fine: only small drops, because it is a skier's.
        }
        struct Mark
        {
            public Vector3 foot;
            public Quaternion yaw;
            public float until;
        }
        readonly Foam[] foam=new Foam[12];
        readonly Mark[] prints=new Mark[72];
        readonly int[] cursor=new int[6];
        Batch spray,soles;
        Material wetPaint;
        Texture2D bead;
        readonly Texture2D[] film=new Texture2D[SurfaceContact.Frames];
        int effectCount;

        void PrepareSpray()
        {
            var paint=view.crest[0].GetComponent<Renderer>().sharedMaterial;
            PrepareArms(paint);
            wetPaint=new Material(paint);
            wetPaint.SetColor("_BaseColor",new Color(.081f,.168f,.19f));
            wetPaint.SetFloat("_Smoothness",.9f);
            spray=new Batch(view.transform,paint,"Swimmer spray",true);
            soles=new Batch(view.hull,wetPaint,"Wet treads");
            const int width=320,height=160;
            var pixels=new Color32[width*height];
            for(int i=0;i<film.Length;i++)
            {
                var texture=film[i]=new Texture2D(width,height,TextureFormat.RGBA32,false);
                for(int y=0;y<height;y++)
                for(int x=0;x<width;x++)
                {
                    var wash=SurfaceContact.Wash(x/(width-1f),y/(height-1f),i/(film.Length-1f));
                    Color c=Color.Lerp(new Color(.04f,.23f,.27f),new Color(.39f,.76f,.78f),wash.light);
                    c=Color.Lerp(c,Color.white,wash.foam);
                    c.a=wash.alpha;
                    pixels[y*width+x]=c;
                }
                texture.wrapMode=TextureWrapMode.Clamp;
                texture.SetPixels32(pixels);
                texture.Apply(false,true);
            }
            bead=new Texture2D(32,32,TextureFormat.RGBA32,false);
            for(int y=0;y<32;y++)
                for(int x=0;x<32;x++)
                {
                    var uv=new Vector2(x-15.5f,y-15.5f)/15;
                    float r=uv.magnitude;
                    float shine=Mathf.Clamp01(1-3*(uv-new Vector2(-.36f,.55f)).magnitude);
                    var c=Color.Lerp(new Color(.22f,.46f,.56f),Color.white,shine+Mathf.Clamp01(-uv.y)*.65f);
                    c.a=Mathf.Clamp01(10*(1-r))*(.14f+.4f*r*r+shine);
                    bead.SetPixel(x,y,c);
                }
            bead.Apply();
        }
        void DisposeSpray()
        {
            DisposeArms();
            strikeWave?.Dispose();strikeWave=null;
            returnFoam?.Dispose();returnFoam=null;surfView?.Dispose();surfView=null;
            spray?.Dispose();soles?.Dispose();leakSpray?.Dispose();leakSpray=null;if(holdWater)Destroy(holdWater);
            if(wetPaint) Destroy(wetPaint);
            if(bead) Destroy(bead);
            foreach(var frame in film) if(frame) Destroy(frame);
        }
        void ClearSpray(int i)
        {
            CrewSleeves(i,false);
            foam[2*i]=foam[2*i+1]=default;
            System.Array.Clear(prints,12*i,12);
            cursor[i]=0;
        }
        void HideSpray()
        {
            if(armRenderer){armRenderer.enabled=false;ShowOwnGloves();}
            for(int i=0;i<6;i++) CrewSleeves(i,false);
            spray.Flush();soles.Flush();effectCount=0;
        }
        void Burst(int i,Vector3 p,float intensity,bool entry,Sailor swimmer)
        {
            float elapsed=entry ? SurfaceContact.EntryAge(p.y-swimmer.Pos.Y,intensity):0;
            foam[2*i+(entry ? 0:1)]=new Foam{centre=p,drift=SurfaceContact.Drift(swimmer,entry,tracks[i].SwimPhase),
                start=Time.time-elapsed,scale=intensity,active=true,fine=swimmer.Mode==Mode.Ski};
        }
        void Print(int i,Sailor s,int side)
        {
            var q=Quaternion.Euler(0,s.Yaw,0);
            Vector3 p=s.Pos.U()+q*new Vector3(.116f*side,0,.045f);
            if(Mathf.Abs(p.x)<.64f && Mathf.Abs(p.z-Deck.Hatch.Z)<.68f) return;
            prints[12*i+cursor[i]]=new Mark{foot=p,yaw=q,until=Time.time+4.2f};
            cursor[i]=(cursor[i]+1)%12;
        }
        void ShowPresence()
        {
            if(!presenceActive) return;
            float now=Time.time;
            for(int i=0;i<foam.Length;i++)
            {
                ref var f=ref foam[i];
                if(!f.active) continue;
                float age=now-f.start;
                bool big=i%2==0;
                if(age>=SurfaceContact.Lifetime(big)) {f.active=false;continue;}
                float surface=ocean.DisplayHeight(f.centre.N());
                if(big && !f.fine)                      // A skier's burst has no sheets of water: seen from outside they are solid white leaves.
                {
                    var origin=f.centre;
                    origin.y=surface;
                    var viewer=eyes.transform.position;
                    for(int j=0;j<SurfaceContact.Strips;j++)
                    {
                        if(!SurfaceContact.EntryStrip(j,age,f.scale,f.drift,out var strip)) continue;
                        // Fade the sheets locally as they approach the swimmer's
                        // near plane. The finer spray and lens drops remain visible.
                        var mid=origin+strip.Point(2,0).U();
                        float distance=Vector3.Distance(mid,viewer);
                        strip.width*=Mathf.SmoothStep(0,1,Mathf.InverseLerp(.49f,.99f,distance));
                        if(strip.width>.001f) spray.Crest(origin,strip,viewer);
                    }
                }
                int count=SurfaceContact.Limit(big);
                int extra=big && age<.81f ? SurfaceContact.FrothCount:0;
                for(int j=0;j<count+extra;j++)
                {
                    var bead=j<count ? SurfaceContact.Sample(j,age,f.scale,big,f.drift):
                        SurfaceContact.Froth(j-count,age,f.scale,f.drift);
                    if(bead.Radius<=0) continue;
                    Vector3 p=f.centre+bead.Centre.U();
                    bool airborne=j>=count || SurfaceContact.Airborne(j,big);
                    if(!airborne) p.y=surface+bead.Centre.Y;
                    if(p.y<surface-.045f) continue;
                    // Bound angular size near the lens. Never cut a full-size card
                    // through the eye as a swimmer carries forward momentum.
                    float distance=(p-eyes.transform.position).magnitude;
                    float fade=Mathf.Clamp01((distance-.115f)*4.4f);
                    float r=Mathf.Min(distance*(f.fine?.0035f:.013f),bead.Radius)*fade;
                    if(r<.0002f) continue;
                    var axis=bead.Long.U().normalized;
                    var x=Vector3.Cross(Vector3.up,axis).normalized;
                    var y=Vector3.Cross(axis,x);
                    spray.Drop(p,x*r,y*(airborne ? r:r*.31f),axis*(bead.Long.Length()/bead.Radius*r));
                }
            }
            for(int i=0;i<6;i++)
            {
                var s=display.At(i);
                if(s.Id==0 || s.Id!=tracks[i].Id || s.Mode==Mode.Ghost) continue;
                var b=bodies[i];
                PoseLimbs(i,s,b);
                bool climbing=s.Mode==Mode.Climbing;
                float wet=climbing ? 1:Mathf.Clamp01((b.wetUntil-now)/5);
                if(wet<=0 || !s.Local) continue;
                for(int j=0;j<6;j++)
                {
                    float t=Mathf.Repeat(now*1.95f+j*.617f,1);
                    var p=s.Pos.U()+Quaternion.Euler(0,s.Yaw,0)*
                        new Vector3((j%2==0 ? -1:1)*(.21f+.046f*(j%3)),1.24f-1.24f*t*t,.12f*Mathf.Sin(j*4));
                    float r=.005f*wet;
                    spray.Blob(display.Hull.World(p.N()).U(),Vector3.right*r,Vector3.up*r*2.3f,Vector3.forward*r);
                }
            }
            foreach(var mark in prints)
            {
                if(now>=mark.until) continue;
                float fade=SeaMotion.Ease((mark.until-now)/3.7f);
                var z=mark.yaw*Vector3.forward;
                var x=mark.yaw*Vector3.right;
                // A heel block, arch gap and alternating tread lugs. Each lug
                // recedes separately, leaving flecks as the transfer dries.
                for(int j=0;j<9;j++)
                {
                    if(j==3 || j==4) continue;
                    float width=j==8 ? .044f:j==0 ? .052f:.065f;
                    var c=mark.foot+Vector3.up*.008f+z*((j-4)*.032f);
                    for(int side=-1;side<=1;side+=2)
                    {
                        float f=Mathf.Clamp01(1.5f*fade-.06f*((j*7+side+1)%6));
                        if(f<=0) continue;
                        var lug=c+x*(side*width*.5f);
                        soles.Blob(lug,(x-z*(side*.31f))*width*.56f*f,Vector3.up*.0015f,z*.015f*f);
                    }
                }
            }
            SkiSpray();JunkBoil();KrakenBoil();PoleWater();DredgeWater();
            effectCount=spray.Flush()+soles.Flush();
        }

        void WaterOverlay(float w,float h)
        {
            if(ownSlot<0 || exterior || screenWater<=0 || Event.current.type!=EventType.Repaint) return;
            var b=bodies[ownSlot];
            float age=Time.time-b.entry;
            float wash=SeaMotion.Dip(age,b.strength);
            float lensAge=b.wetUntil>Time.time ? Time.time-b.wetUntil+7:age;
            var old=GUI.color;
            if(wash>0 || muffled)
            {
                GUI.color=new Color(.06f,.32f,.41f,screenWater*(wash*.21f+(muffled ? .055f:0)));
                GUI.DrawTexture(new Rect(0,0,w,h),Texture2D.whiteTexture);
                if(motion>0 && wash>0)
                {
                    GUI.color=new Color(1,1,1,screenWater*wash);
                    int frame=Mathf.RoundToInt(Mathf.Clamp01(age/.7f)*(film.Length-1));
                    GUI.DrawTexture(new Rect(0,h*(.41f-1.31f*wash*motion),w,h*1.4f),film[frame]);
                }
            }
            if(lensAge<5.6f)
            {
                GUI.color=new Color(1,1,1,screenWater);
                for(int j=0;j<48;j++)
                {
                    var drop=SurfaceContact.Lens(j,lensAge,motion);
                    float d=drop.size*h;
                    if(d<1) continue;
                    GUI.DrawTexture(new Rect(drop.x*w-d/2,drop.y*h,d,d*(1.08f+drop.trail)),bead);
                }
            }
            GUI.color=old;
        }
    }
}
