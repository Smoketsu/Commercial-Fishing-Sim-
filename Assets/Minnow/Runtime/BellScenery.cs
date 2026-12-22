using System.Collections.Generic;
using UnityEngine;
using static Minnow.BellWater;
using V=System.Numerics.Vector3;

namespace Minnow
{
    // All generated props belong to one scene. Colours use the same HDRP shader as the trial.
    public sealed partial class BellPractice
    {
        readonly Dictionary<string,Material> paints=new Dictionary<string,Material>();
        Transform cart,gear;
        Transform[] flock=new Transform[4],marks=new Transform[2];
        readonly Transform[] boils=new Transform[4];
        readonly V[] birdPoints=new V[BellPassage.Gulls*BellPassage.WingVertices];
        readonly Vector3[] feedPoints=new Vector3[BellPassage.Gulls*BellPassage.WingVertices];
        readonly Vector3[] foamPoints=new Vector3[BellPassage.Bursts*BellPassage.Spray*3];
        Mesh feedMesh,breakMesh;
        MeshRenderer breakers;
        AudioSource surf,wind,water;
        int lastStrike=-1;
        AudioSource[] bells=new AudioSource[2];
        AudioSource engine,ice;
        const string Steel="55636A",Rust="9C4933",Soot="262C2D",Ochre="EDAB37",Snow="E7EBDD";
        Material Paint(string rgb)
        {
            if(paints.TryGetValue(rgb,out var m))return m;
            m=new Material(Shader.Find("HDRP/Lit"));
            ColorUtility.TryParseHtmlString("#"+rgb,out Color c);
            m.SetColor("_BaseColor",c);m.SetFloat("_Smoothness",.34f);
            return paints[rgb]=m;
        }
        Transform Prop(string name,Transform parent,Vector3 pos,Vector3 size,string color,PrimitiveType type=PrimitiveType.Cube)
        {
            var go=GameObject.CreatePrimitive(type);go.name=name;
            var col=go.GetComponent<Collider>();col.enabled=false;Destroy(col);
            var t=go.transform;t.SetParent(parent,false);t.localPosition=pos;
            t.localScale=type==PrimitiveType.Cylinder?new Vector3(size.x,size.y*.5f,size.z):size;
            go.GetComponent<Renderer>().sharedMaterial=Paint(color);return t;
        }
        Transform Root(string name,V p)
        {
            var t=new GameObject(name).transform;t.SetParent(transform,false);t.position=p.U();return t;
        }
        AudioSource Voice(Transform at,string path,float range,float level,bool loop=false)
        {
            var a=at.gameObject.AddComponent<AudioSource>();a.clip=Resources.Load<AudioClip>(path);
            a.spatialBlend=1;a.rolloffMode=AudioRolloffMode.Linear;a.minDistance=5;a.maxDistance=range;
            a.volume=level;a.dopplerLevel=0;a.loop=loop;a.playOnAwake=false;if(loop)a.Play();return a;
        }
        void Terrain()
        {
            // A double-sided wall around each polygon plus low irregular overlapping stone ledges.
            int id=0;
            foreach(var poly in Land)
            {
                var t=Root("Shore "+id,V.Zero);
                var vertices=new List<Vector3>();var triangles=new List<int>();
                V a=poly[poly.Length-1];
                float height=id>=3?.65f:2.6f;
                foreach(V b in poly)
                {
                    int j=vertices.Count;
                    vertices.Add(a.U()-Vector3.up*6);vertices.Add(b.U()-Vector3.up*6);
                    vertices.Add(b.U()+Vector3.up*height);vertices.Add(a.U()+Vector3.up*height);
                    triangles.AddRange(new[]{j,j+1,j+2,j,j+2,j+3,j+2,j+1,j,j+3,j+2,j});
                    a=b;
                }
                var mesh=new Mesh{name="Bell shore wall"};
                mesh.SetVertices(vertices);mesh.SetTriangles(triangles,0);mesh.RecalculateNormals();
                Mesh skin=mesh;
                if(id==0)
                {
                    // Remove the four visible vertical faces behind the sloping strand.
                    // Keep the original collision shell in place.
                    coastCollision=mesh;coastSkin=skin=Instantiate(mesh);skin.name="Bell cliff skin";
                    var front=new List<int>(triangles);
                    front.RemoveRange(10*12,4*12);
                    skin.SetTriangles(front,0);
                }
                t.gameObject.AddComponent<MeshFilter>().sharedMesh=skin;
                t.gameObject.AddComponent<MeshRenderer>().sharedMaterial=Paint(id>=3?Steel:"464A44");
                t.gameObject.AddComponent<MeshCollider>().sharedMesh=mesh;
                // Fill above the waterline using ear clipping, including the concave inlet.
                var ring=new List<V>(id==0?BellPort.DryCap():poly);float area=0;
                foreach(var b in poly){area+=a.X*b.Z-b.X*a.Z;a=b;}
                if(area<0)ring.Reverse();
                float Cross(V u,V v,V w)=>(v.X-u.X)*(w.Z-u.Z)-(v.Z-u.Z)*(w.X-u.X);
                vertices.Clear();triangles.Clear();
                while(ring.Count>2)
                {
                    bool ear=false;
                    for(int i=0;i<ring.Count;i++)
                    {
                        var u=ring[(i+ring.Count-1)%ring.Count];var v=ring[i];var w=ring[(i+1)%ring.Count];
                        if(Cross(u,v,w)<=0)continue;
                        if(ring.Exists(p=>p!=u&&p!=v&&p!=w&&Cross(u,v,p)>=0&&Cross(v,w,p)>=0&&Cross(w,u,p)>=0))continue;
                        int j=vertices.Count;
                        foreach(var p in new[]{u,w,v})vertices.Add(p.U()+Vector3.up*height);
                        triangles.AddRange(new[]{j,j+1,j+2});ring.RemoveAt(i);ear=true;break;
                    }
                    if(!ear)throw new System.InvalidOperationException("Invalid coastline");
                }
                if(id==0)
                {
                    // Close the two thin wedges where the inset cap meets the untouched banks.
                    var inset=BellPort.DryCap();
                    foreach(var p in new[]{poly[8],poly[9],inset[9],poly[13],poly[14],inset[13]})
                    {
                        triangles.Add(vertices.Count);
                        vertices.Add(p.U()+Vector3.up*height);
                    }
                }
                var top=new Mesh{name="Quay or ledge"};top.SetVertices(vertices);top.SetTriangles(triangles,0);top.RecalculateNormals();
                MapSurface(top,vertices.ToArray(),id>=3?"777872":"666B51",true);
                var lid=Root("Shore top",V.Zero);
                lid.gameObject.AddComponent<MeshFilter>().sharedMesh=top;
                lid.gameObject.AddComponent<MeshRenderer>().sharedMaterial=Finish(id>=3?"777872":"666B51");
                id++;
            }
            var rng=new System.Random(83);
            for(int j=0;j<3600;j++)
            {
                var p=P(rng.Next(2000),rng.Next(1500));
                var en=EN(p);
                if(V.Distance(p,Harbor.Berth)<100||(en.X<223&&en.Z>105&&en.Z<500))continue;
                for(int k=0;k<3;k++)
                {
                    float r=Mathf.Min(83,-Gap(p,Land[k]))*.83f;
                    if(r<12)continue;
                    Prop("Basalt ledge",transform,p.U(),new Vector3(2*r,r*(.7f+(float)rng.NextDouble()),2*r),
                        j%3==0?"515953":"475048",PrimitiveType.Sphere);
                }
            }
            var reef=Root("Split Teeth / chart exclusion",Reef);
            for(int j=0;j<3;j++)
            {
                var go=new GameObject(j==0?"High tooth":j==1?"Low tooth":"Outer skerries");
                go.transform.SetParent(reef,false);
                var facets=j==2?BellPassage.Columns():BellRocks.Faces(j);
                var vertices=new Vector3[facets.Length];var ids=new int[facets.Length];
                for(int k=0;k<facets.Length;k++){vertices[k]=facets[k].U();ids[k]=k;}
                var rock=new Mesh{name="Basalt facets",vertices=vertices,triangles=ids};
                string paint=j==0?"343B3E":"454A49";
                MapSurface(rock,vertices,paint,false);
                go.AddComponent<MeshFilter>().sharedMesh=rock;
                go.AddComponent<MeshRenderer>().sharedMaterial=Finish(paint);
            }
            breakMesh=MovingMesh("Windward spray",foamPoints);
            breakers=MovingView(reef,breakMesh);
            surf=Voice(reef,"FieldAudio/WaveStrike",410,.52f);
        }
        static Mesh MovingMesh(string label,Vector3[] points)
        {
            int[] triangles=new int[points.Length];
            for(int i=0;i<points.Length;i++)triangles[i]=i;
            var mesh=new Mesh{name=label};
            mesh.MarkDynamic();mesh.vertices=points;mesh.triangles=triangles;
            return mesh;
        }
        MeshRenderer MovingView(Transform parent,Mesh mesh)
        {
            var go=new GameObject(mesh.name);
            go.transform.SetParent(parent,false);
            go.AddComponent<MeshFilter>().sharedMesh=mesh;
            var r=go.AddComponent<MeshRenderer>();
            r.shadowCastingMode=UnityEngine.Rendering.ShadowCastingMode.Off;
            r.sharedMaterial=Paint(Snow);
            return r;
        }
        void Breakers(float t,V boat)
        {
            breakers.enabled=Inlet.Range(boat,Reef)<510;
            if(!breakers.enabled)return;
            // Face each spray fleck toward the practice camera. The sea owns all water pixels.
            Vector3 right=eyes.transform.right,up=eyes.transform.up;
            int k=0;
            for(int i=0;i<BellPassage.Bursts;i++)
            {
                var p=BellPassage.Break(i);
                var source=p.U()+Vector3.up*ocean.DisplayHeight(Reef+p);
                for(int j=0;j<BellPassage.Spray;j++)
                {
                    var point=BellPassage.Drop(i,j,t,out float size);
                    if(size==0)continue;
                    var c=source+point.U();
                    foamPoints[k++]=c+up*size;
                    foamPoints[k++]=c+(right-up)*size*.59f;
                    foamPoints[k++]=c-(right+up)*size*.59f;
                }
            }
            System.Array.Clear(foamPoints,k,foamPoints.Length-k);
            breakMesh.vertices=foamPoints;breakMesh.RecalculateNormals();breakMesh.RecalculateBounds();
            int strike=(int)(t/4.35f);
            if(strike!=lastStrike)
            {
                lastStrike=strike;
                if(Inlet.Range(boat,Reef)<410)surf.Play();
            }
        }
        void Quay()
        {
            var pier=Root("Bell Quay / herring works",P(0,0));
            foreach(var batch in new BellPort().Faces)
            {
                var go=new GameObject("Waterfront "+batch.Key);
                go.transform.SetParent(pier,false);
                var vertices=new Vector3[batch.Value.Count];
                var ids=new int[vertices.Length];
                for(int i=0;i<vertices.Length;i++){vertices[i]=batch.Value[i].U();ids[i]=i;}
                var mesh=new Mesh{name="Bell waterfront",vertices=vertices,triangles=ids};
                MapSurface(mesh,vertices,batch.Key,false);mesh.UploadMeshData(true);
                go.AddComponent<MeshFilter>().sharedMesh=mesh;
                go.AddComponent<MeshRenderer>().sharedMaterial=Finish(batch.Key);
            }
            foreach(float n in new[]{285,315})
            {
                var lamp=Root("Apron work light",P(204,n)+V.UnitY*6.27f).gameObject.AddComponent<Light>();
                lamp.type=LightType.Point;lamp.color=new Color(1,.68f,.34f);
                lamp.intensity=780;lamp.range=10;lamp.shadows=LightShadows.None;
            }
            foreach(float n in new[]{285,297,300,314})
            {
                var l=Root("Shed lamp",P(n<299?191.1f:187.1f,n)+V.UnitY*6.25f).gameObject.AddComponent<Light>();
                l.type=LightType.Point;l.color=new Color(1,.44f,.13f);
                l.intensity=520;l.range=7;l.shadows=LightShadows.None;
            }
            StartShift(pier);
        }
        void Scenery()
        {
            Coast();
            for(int i=0;i<4;i++)
            {
                var t=flock[i]=Root("Surface activity",V.Zero);
                if(!feedMesh)feedMesh=MovingMesh("Diving gulls",feedPoints);
                MovingView(t,feedMesh);
                var boil=boils[i]=new GameObject("Surface boil").transform;
                boil.SetParent(t,false);
                for(int j=0;j<12;j++)
                {
                    var a=Soundings.Unit(j*137).U()*(j*.65f);
                    Prop("Silver boil",boil,a,new Vector3(1.9f,.26f,.7f),Snow,PrimitiveType.Sphere);
                }
            }
            gear=Prop("Test pocket float",transform,Vector3.zero,Vector3.one*1.3f,Ochre,PrimitiveType.Sphere);
            engine=Voice(view.hull,"DeckAudio/Exhaust",50,.2f,true);
            wind=Voice(transform,"DeckAudio/Air",50,0,true);
            water=Voice(transform,"DeckAudio/Water",50,0,true);
            wind.spatialBlend=water.spatialBlend=0;
        }
        // Shore, quay, reef and bell buoys.
        void Coast()
        {
            Terrain();Quay();
            for(int i=0;i<2;i++)
            {
                var t=marks[i]=Root(i==0?"01 / Low":"02 / Pair",i==0?Low:Pair);
                Prop("Float",t,Vector3.zero,new Vector3(3,1.7f,3),Ochre,PrimitiveType.Cylinder);
                Prop("Spar",t,Vector3.up*2,new Vector3(.33f,4+i*2,.33f),Soot);
                if(i==0)Prop("Single drum",t,Vector3.up*3,new Vector3(1.55f,1.5f,1.55f),Ochre,PrimitiveType.Cylinder);
                else for(int k=0;k<2;k++)Prop("Twin diamond",t,Vector3.up*(2.8f+1.9f*k),Vector3.one*1.28f,Ochre).localRotation=Quaternion.Euler(0,0,45);
                bells[i]=Voice(t,i==0?"BellBank/Low":"BellBank/Pair",355,.82f);
            }
        }
        int lastBell=-1;
        // t: seconds on the shared clock. boat: where the observer is.
        void MoveCoast(float t,V boat)
        {
            UpdateShift(boat);
            for(int i=0;i<2;i++)
            {
                var q=i==0?Low:Pair;
                marks[i].position=q.U()+Vector3.up*ocean.DisplayHeight(q);
                marks[i].rotation=Quaternion.Euler(0,0,6*Mathf.Sin(2*t+i));
            }
            if((int)(t/4)!=lastBell)
            {
                lastBell=(int)(t/4);int i=lastBell%2;
                if(Inlet.Range(i==0?Low:Pair,boat)<355)bells[i].Play();
            }
            Breakers(t,boat);
        }
        void AnimatePort(Frame f)
        {
            float t=trip.Sea.Tick*.02f;
            engine.pitch=.8f+Mathf.Abs(trip.Boat.Throttle)*.8f;
            MoveCoast(t,f.Origin);
            float exposure=BellPassage.Exposure(f.Origin);
            wind.volume=.025f+.10f*exposure;
            water.volume=.04f+.06f*exposure+.12f*Mathf.Clamp01(Harbor.Speed(f)/9);
            bool active=false;
            for(int i=0;i<4;i++)
            {
                var s=trip.Sea.Groups[i+1];
                float reach=fogRun?Mathf.Min(210,BellFog.Range(mist)*1.8f):Mathf.Lerp(210,106,mist);
                bool show=s.Feeding>0&&Inlet.Range(f.Origin,s.Center)<reach&&Map.Leg(f.Origin,s.Center,0);
                flock[i].gameObject.SetActive(show);
                if(!show)continue;
                flock[i].position=s.Center.U()+Vector3.up*(ocean.DisplayHeight(s.Center)+.16f*Mathf.Sin(t*4));
                boils[i].localRotation=Quaternion.Euler(0,t*31,0);
                active=true;
            }
            if(active)
            {
                for(int j=0;j<BellPassage.Gulls;j++)
                    BellPassage.Gull(j,t,birdPoints,j*BellPassage.WingVertices);
                for(int j=0;j<birdPoints.Length;j++)feedPoints[j]=birdPoints[j].U();
                feedMesh.vertices=feedPoints;feedMesh.RecalculateNormals();feedMesh.RecalculateBounds();
            }
            gear.gameObject.SetActive(trip.Setting||trip.Pending>0);
            if(gear.gameObject.activeSelf)gear.position=trip.SetPoint.U()+Vector3.up*ocean.DisplayHeight(trip.SetPoint);
        }
    }
}
