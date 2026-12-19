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
            readonly List<Vector3> vertices=new List<Vector3>(2048);
            readonly List<int> faces=new List<int>(8192);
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
        Texture2D bead;
        int effectCount;

        void PrepareSpray()
        {
            var paint=view.crest[0].GetComponent<Renderer>().sharedMaterial;
            wetPaint=new Material(paint);
            wetPaint.SetColor("_BaseColor",new Color(.081f,.168f,.19f));
            wetPaint.SetFloat("_Smoothness",.9f);
            spray=new Batch(view.transform,paint,"Swimmer spray");
            soles=new Batch(view.hull,wetPaint,"Wet treads");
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
            spray?.Dispose();soles?.Dispose();
            if(wetPaint) Destroy(wetPaint);
            if(bead) Destroy(bead);
        }
        void ClearSpray(int i)
        {
            foam[2*i]=foam[2*i+1]=default;
            System.Array.Clear(prints,12*i,12);
            cursor[i]=0;
        }
        void HideSpray()
        {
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
                float fade=1-age/(big ? .95f:.42f);
                if(fade<=0) {f.active=false;continue;}
                float size=f.scale;
                float surface=ocean.DisplayHeight(f.centre.N());
                for(int j=0;j<(big ? 22:9);j++)
                {
                    float angle=j*2.4f;
                    var dir=new Vector3(Mathf.Cos(angle),0,Mathf.Sin(angle));
                    var across=Vector3.Cross(Vector3.up,dir);
                    Vector3 p=f.centre+dir*(.24f+age*(.8f+size));
                    p.y=surface+.024f+.018f*Mathf.Sin(7*age+j);
                    float r=(.032f+.048f*size)*fade;
                    spray.Blob(p,dir*r,Vector3.up*r*.45f,across*(2*r));
                    float lift=age*((1.6f+3*size)*(.66f+.11f*(j%5))-4.905f*age);
                    if(lift>0)
                    {
                        p=f.centre+dir*(.36f+age*(1.65f+.31f*(j%6)));
                        p.y+=lift;
                        // Avoid oversized near-plane spray as the swimmer moves through the crown.
                        if((p-eyes.transform.position).sqrMagnitude<.32f*.32f) continue;
                        spray.Blob(p,dir*r*.64f,Vector3.up*r*(1+j%3),across*r*.64f);
                    }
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
                    float r=.012f*wet;
                    spray.Blob(display.Hull.World(p.N()).U(),Vector3.right*r,Vector3.up*r*2.3f,Vector3.forward*r);
                }
            }
            foreach(var mark in prints)
            {
                if(now>=mark.until) continue;
                float fade=Mathf.Clamp01((mark.until-now)/3);
                var z=mark.yaw*Vector3.forward;
                var x=mark.yaw*Vector3.right;
                for(int j=0;j<5;j++)
                {
                    if(j==1) continue;
                    Vector3 c=mark.foot+Vector3.up*.009f+z*((j-2)*.055f);
                    soles.Blob(c,x*((j==4 ? .056f:.076f)*fade),Vector3.up*.002f,z*.037f);
                }
            }
            effectCount=spray.Flush()+soles.Flush();
        }

        void WaterOverlay(float w,float h)
        {
            if(ownSlot<0 || exterior || screenWater<=0 || Event.current.type!=EventType.Repaint) return;
            var b=bodies[ownSlot];
            float age=Time.time-b.entry;
            float wash=Mathf.Clamp01(1-age/(.36f+.38f*b.strength));
            float drops=Mathf.Max(Mathf.Clamp01((b.wetUntil-Time.time-3)/3),Mathf.Clamp01(1-age/2));
            var old=GUI.color;
            if(wash>0 || muffled)
            {
                GUI.color=new Color(.06f,.39f,.48f,screenWater*(wash*.33f+(muffled ? .12f:0)));
                GUI.DrawTexture(new Rect(0,0,w,h),Texture2D.whiteTexture);
            }
            if(drops>0)
            {
                GUI.color=new Color(1,1,1,drops*screenWater);
                for(int i=0;i<14;i++)
                {
                    float x=.018f+.022f*(i%5),y=.07f+Mathf.Repeat(i*.381f,.72f);
                    float r=10+i%4*5;
                    float slide=motion*(1-drops)*(.14f+.028f*(i%3));
                    GUI.DrawTexture(new Rect((i%2==0 ? x:1-x)*w-r/2,(y+slide)*h,r,r*(1.06f+slide*3)),bead);
                }
            }
            GUI.color=old;
        }
    }
}
