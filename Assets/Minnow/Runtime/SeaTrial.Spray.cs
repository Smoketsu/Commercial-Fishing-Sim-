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
            readonly List<Vector3> vertices=new List<Vector3>(12288);
            readonly List<int> faces=new List<int>(49152);
            public Batch(Transform parent,Material material,string name)
            {
                var go=new GameObject(name);
                go.transform.SetParent(parent,false);
                mesh=new Mesh{name=name};
                mesh.MarkDynamic();
                go.AddComponent<MeshFilter>().sharedMesh=mesh;
                renderer=go.AddComponent<MeshRenderer>();
                renderer.sharedMaterial=material;
                renderer.shadowCastingMode=UnityEngine.Rendering.ShadowCastingMode.Off;
                renderer.enabled=false;
            }
            public void Blob(Vector3 p,Vector3 x,Vector3 y,Vector3 z)
            {
                int n=vertices.Count;
                vertices.Add(p+x);vertices.Add(p+z);vertices.Add(p-x);vertices.Add(p-z);
                vertices.Add(p+y);vertices.Add(p-y);
                for(int j=0;j<4;j++)
                {
                    int a=n+j,b=n+(j+1)%4;
                    faces.Add(n+4);faces.Add(b);faces.Add(a);
                    faces.Add(n+5);faces.Add(a);faces.Add(b);
                }
            }
            public int Flush()
            {
                if(!renderer) return 0;
                int count=vertices.Count/6;
                renderer.enabled=count>0;
                if(count==0) return 0;
                mesh.Clear();
                mesh.SetVertices(vertices);
                mesh.SetTriangles(faces,0);
                mesh.RecalculateNormals();
                vertices.Clear();faces.Clear();
                return count;
            }
            public void Dispose() {Destroy(mesh);if(renderer) Destroy(renderer.gameObject);}
        }
        struct Foam
        {
            public Vector3 centre;
            public float start,scale;
            public bool active;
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
        Texture2D bead,film;
        int effectCount;

        void PrepareSpray()
        {
            var paint=view.crest[0].GetComponent<Renderer>().sharedMaterial;
            PrepareArms(paint);
            wetPaint=new Material(paint);
            wetPaint.SetColor("_BaseColor",new Color(.081f,.168f,.19f));
            wetPaint.SetFloat("_Smoothness",.9f);
            spray=new Batch(view.transform,paint,"Swimmer spray");
            soles=new Batch(view.hull,wetPaint,"Wet treads");
            film=new Texture2D(256,128,TextureFormat.RGBA32,false);
            for(int x=0;x<256;x++)
            {
                float edge=.56f+.07f*Mathf.Sin(x*.056f)+.026f*Mathf.Sin(x*.182f)+.009f*Mathf.Cos(x*.73f);
                for(int y=0;y<128;y++)
                {
                    float h=edge-y/127f;
                    Color c=Color.Lerp(new Color(.09f,.31f,.37f),new Color(.29f,.64f,.67f),Mathf.Clamp01(1-h*3));
                    float crest=Mathf.Exp(-Mathf.Abs(h)*95);
                    c=Color.Lerp(c,Color.white,crest*.82f);
                    c.a=Mathf.Clamp01(h*32)*.51f+.3f*crest;
                    film.SetPixel(x,y,c);
                }
            }
            film.wrapMode=TextureWrapMode.Clamp;
            film.Apply();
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
            spray?.Dispose();soles?.Dispose();
            if(wetPaint) Destroy(wetPaint);
            if(bead) Destroy(bead);
            if(film) Destroy(film);
        }
        void ClearSpray(int i)
        {
            foam[2*i]=foam[2*i+1]=default;
            System.Array.Clear(prints,12*i,12);
            cursor[i]=0;
        }
        void HideSpray()
        {
            if(armRenderer) armRenderer.enabled=false;
            spray.Flush();soles.Flush();effectCount=0;
        }
        void Burst(int i,Vector3 p,float intensity,bool entry)
        {
            foam[2*i+(entry ? 0:1)]=new Foam{centre=p,start=Time.time,scale=intensity,active=true};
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
                for(int j=0;j<SurfaceContact.Limit(big);j++)
                {
                    var bead=SurfaceContact.Sample(j,age,f.scale,big);
                    if(bead.Radius<=0) continue;
                    Vector3 p=f.centre+bead.Centre.U();
                    bool airborne=j<SurfaceContact.Limit(big)*.52f;
                    if(!airborne) p.y=surface+bead.Centre.Y;
                    if(p.y<surface-.045f) continue;
                    // Bound angular size near the lens. Never cut a full-size card
                    // through the eye as a swimmer carries forward momentum.
                    float distance=(p-eyes.transform.position).magnitude;
                    float fade=Mathf.Clamp01((distance-.115f)*4.4f);
                    float r=Mathf.Min(distance*.015f,bead.Radius)*fade;
                    if(r<.0002f) continue;
                    var axis=bead.Long.U().normalized;
                    var x=Vector3.Cross(Vector3.up,axis).normalized;
                    var y=Vector3.Cross(axis,x);
                    spray.Blob(p,x*r,y*(airborne ? r:r*.31f),axis*(bead.Long.Length()/bead.Radius*r));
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
                    GUI.DrawTexture(new Rect(0,h*(.54f-1.10f*wash*motion),w,h*1.4f),film);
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
