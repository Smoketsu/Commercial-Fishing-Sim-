using System;
using System.Collections.Generic;
using System.IO;
using UnityEngine;
using UnityEngine.InputSystem;
using UnityEngine.Rendering;
using UnityEngine.Rendering.HighDefinition;

namespace Minnow.Pots
{
    // Reads only the trial's preconverted R6 geometry. The source GLB is never modified.
    public sealed class NorthboundDeck : MonoBehaviour
    {
        readonly List<UnityEngine.Object> owned = new List<UnityEngine.Object>();
        readonly Dictionary<int,Texture2D> maps = new Dictionary<int,Texture2D>();
        Transform hull, cameraRig, brakeCrew, guideCrew, trolley, cable, lever;
        NorthboundPotTrial rig;
        NorthboundSetter setter;
        HDAdditionalCameraData hd;
        Color sky;
        Camera cam;
        Mesh surface;
        Vector3[] points;
        Color32[] foam;
        Texture2D seaMap;
        Material source;
        int angle;
        Transform handle;
        readonly LineRenderer[] runoff=new LineRenderer[64];
        readonly Vector3[] sources=new Vector3[64], speeds=new Vector3[64];
        readonly float[] drops=new float[64];
        bool wet;
        float release;
        int runId=-1;
        const int N=129;
        static Vector3 V(double x,double y,double z=20) => new Vector3((float)x,(float)y,(float)z);
        T Keep<T>(T resource) where T:UnityEngine.Object { owned.Add(resource); return resource; }
        void OnDestroy() { foreach (var x in owned) if (x) Destroy(x); }
        Transform Child(string label,Transform parent)
        {
            var t=new GameObject(label).transform;
            t.SetParent(parent,false);
            return t;
        }
        Material Paint(Color c,Texture tex=null)
        {
            var m=Keep(new Material(source));
            m.SetColor("_UnlitColor",c);
            if (tex!=null) m.SetTexture("_UnlitColorMap",tex);
            return m;
        }
        Transform Box(Vector3 position,Vector3 size,Material mat)
        {
            var go=GameObject.CreatePrimitive(PrimitiveType.Cube);
            go.transform.SetParent(hull,false);
            go.transform.localPosition=position;
            go.transform.localScale=size;
            go.GetComponent<Renderer>().sharedMaterial=mat;
            Destroy(go.GetComponent<Collider>());
            return go.transform;
        }
        void Part(Transform parent,Mesh mesh,Material mat,string label)
        {
            var piece=Child(label,parent);
            piece.gameObject.AddComponent<MeshFilter>().sharedMesh=mesh;
            var renderer=piece.gameObject.AddComponent<MeshRenderer>();
            renderer.sharedMaterial=mat;
            renderer.shadowCastingMode=ShadowCastingMode.Off;
        }
        public void Load(TextAsset bytes, Material paint)
        {
            source=paint;
            hull=Child("Northbound / A2 R6",transform);
            brakeCrew=Child("Brake station",hull);
            guideCrew=Child("Guide station",hull);
            var parents=new[]{hull,brakeCrew,guideCrew};
            using (var file=new BinaryReader(new MemoryStream(bytes.bytes)))
            {
                if(file.ReadUInt32()!=0x3730424e) throw new InvalidDataException("Expected NB07. Run StageR6.py again for the moving table.");
                int images=file.ReadInt32();
                for(int i=0;i<images;i++)
                {
                    int index=file.ReadInt32();
                    var tex=Keep(new Texture2D(2,2,TextureFormat.RGBA32,true));
                    if (!tex.LoadImage(file.ReadBytes(file.ReadInt32()),true)) throw new InvalidDataException("R6 texture");
                    maps.Add(index,tex);
                }
                int count=file.ReadInt32();
                for(int i=0;i<count;i++)
                {
                    int group=file.ReadInt32(), id=file.ReadInt32();
                    var tint=new Color(file.ReadInt32()/12f,file.ReadInt32()/12f,file.ReadInt32()/12f).linear;
                    int n=file.ReadInt32();
                    if(n<3 || n>600000 || n%3!=0) throw new InvalidDataException("R6 mesh size");
                    var positions=new Vector3[n]; var uv=new Vector2[n]; var ix=new int[n];
                    for(int j=0;j<n;j++)
                    {
                        positions[j]=V(file.ReadSingle(),file.ReadSingle(),file.ReadSingle());
                        uv[j]=new Vector2(file.ReadSingle(),file.ReadSingle());
                        ix[j]=j;
                    }
                    var m=Keep(new Mesh {indexFormat=IndexFormat.UInt32,vertices=positions,uv=uv,triangles=ix});
                    m.RecalculateBounds();
                    Part(parents[group],m,Paint(tint,id<0?null:maps[id]),"R6");
                }
                if(file.BaseStream.Position!=file.BaseStream.Length) throw new InvalidDataException("R6 trailing data");
            }
            // Hook figure is moved to the guide console in this two-seat drill.
            guideCrew.localPosition=V(-3.15,0,.42);
            var yellow=Paint(new Color(1,.47f,.035f));
            var iron=Paint(new Color(.08f,.11f,.14f));
            Box(V(-.85,2.95,20),V(.27,5.9,.28),iron);
            Box(V(3,5.85,20),V(8,.26,.28),yellow);
            Box(V(1,.59,18.91),V(.31,1.18,.34),iron);
            Box(V(1,1.22,18.91),V(.44,.14,.44),yellow);
            handle=Box(V(.98,1.38,18.88),V(.08,.34,.09),iron);
            var spray=Paint(new Color(.46f,.7f,.79f));
            for(int i=0;i<runoff.Length;i++)
            {
                var line=Child("Drain",hull).gameObject.AddComponent<LineRenderer>();
                line.useWorldSpace=false; line.positionCount=2; line.enabled=false;
                line.sharedMaterial=spray;
                line.startWidth=.014f; line.endWidth=.004f;
                runoff[i]=line;
            }
            lever=Box(V(1.54,1.33,18.31),V(.07,.32,.07),yellow);
            trolley=Box(V(3,5.64,20),V(.64,.33,.46),iron);
            cable=Box(V(3,5.25,20),Vector3.one,iron);
            var root=Child("003 / external poses",transform).gameObject;
            root.SetActive(false);
            rig=root.AddComponent<NorthboundPotTrial>();
            rig.external=true;rig.hull=hull;
            root.SetActive(true);
            cameraRig=Child("Station camera",transform);
            cam=cameraRig.gameObject.AddComponent<Camera>();
            cameraRig.gameObject.AddComponent<AudioListener>();
            cam.fieldOfView=64; cam.nearClipPlane=.05f;
            cam.clearFlags=CameraClearFlags.SolidColor;
            cam.backgroundColor=new Color(.23f,.31f,.36f);
            hd=cameraRig.GetComponent<HDAdditionalCameraData>() ?? cameraRig.gameObject.AddComponent<HDAdditionalCameraData>();
            hd.clearColorMode=HDAdditionalCameraData.ClearColorMode.Color;
            sky=hd.backgroundColorHDR=cam.backgroundColor;
            setter=new NorthboundSetter(hull,color=>Paint(color));
            Water();
        }
        void Water()
        {
            surface=Keep(new Mesh());
            surface.MarkDynamic();
            points=new Vector3[N*N]; foam=new Color32[N*N];
            var uv=new Vector2[N*N]; var ix=new List<int>();
            for(int j=0;j<N;j++) for(int i=0;i<N;i++)
            {
                int k=j*N+i;
                float a=(i-64)*.37f,b=(j-64)*.37f;
                points[k]=V(4+a*(1+.012*a*a),0,20+b*(1+.012*b*b));
                uv[k]=new Vector2((i+.5f)/N,(j+.5f)/N);
                if (j==0 || i==0) continue;
                var p=(points[k]+points[k-N-1])*.5f;
                if(Mathf.Abs(p.x)<4.4 && p.z>0 && p.z<32)continue;
                ix.Add(k-N-1);ix.Add(k-1);ix.Add(k);ix.Add(k-N-1);ix.Add(k);ix.Add(k-N);
            }
            surface.vertices=points;surface.uv=uv;surface.triangles=ix.ToArray();
            seaMap=Keep(new Texture2D(N,N,TextureFormat.RGBA32,false));
            seaMap.wrapMode=TextureWrapMode.Clamp;
            Part(transform,surface,Paint(Color.white,seaMap),"Trial sea / scripted swell");
        }
        void Waves(float t,CrabHaulHost.Pose pose)
        {
            float u=t+1.66f;
            for(int i=0;i<points.Length;i++)
            {
                float x=points[i].x,y=points[i].z-20;
                float a=.235f*x+.228f*y-1.29f*u+1.8f,b=.49f*(x-3.1f)-.33f*y-2.07f*u+.2f;
                float ripple=1.9f*(x-3.1f)+1.53f*y-3.05f*u;
                float h=.99f*Mathf.Sin(a)+.44f*Mathf.Sin(b)+.095f*Mathf.Sin(ripple);
                if(pose.Phase!=SetPhase.HaulOnly)
                {
                    float mix=pose.TransferAt<0 ? 0f : Mathf.SmoothStep(0,1,(pose.Tick-pose.TransferAt)/100f);
                    if(mix<1f)
                    {
                        float localHeight=(float)Pickup.Wave(x-4.5,y,pose.WaveTime)+1.06f;
                        h=Mathf.Lerp(localHeight,h,mix);
                    }
                }
                points[i].y=h-1.06f;
                float slope=.2f*Mathf.Cos(a)+.19f*Mathf.Cos(b)+.17f*Mathf.Cos(ripple);
                float f=Mathf.Clamp01((h-1.02f)*2.2f+Mathf.Max(0,slope)*.7f);
                var c=Color.Lerp(new Color(.035f,.12f,.18f),new Color(.16f,.39f,.46f),.42f+slope+h*.21f);
                foam[i]=Color.Lerp(c,new Color(.63f,.75f,.76f),f);
            }
            surface.vertices=points;
            seaMap.SetPixels32(foam);seaMap.Apply(false);
        }
        void Drain(CrabHaulHost.Pose p)
        {
            if(p.Generation!=runId)
            {
                runId=p.Generation; wet=true;
                for(int i=0;i<drops.Length;i++) { drops[i]=-1;runoff[i].enabled=false; }
            }
            float clock=p.Tick*.02f;
            if(p.Phase!=SetPhase.HaulOnly && p.TransferAt<0) return;
            if(wet && p.Immersion<.86) { wet=false; release=clock; }
            if(wet) return;
            var rotation=Quaternion.Euler(0,0,(float)p.Angle*Mathf.Rad2Deg);
            for(int i=0;i<drops.Length;i++)
            {
                float age=clock-drops[i];
                if(age>.44f+.03f*(i%7))
                {
                    runoff[i].enabled=false;
                    if(clock-release>1.1f+.24f*(i%9) || clock-release<.007f*i) continue;
                    var r=rotation*V(.99*Math.Sin(i*5.78),-.42,.99*Math.Cos(i*2.91));
                    sources[i]=V(p.S,p.U,20)+r;
                    speeds[i]=V(.47*r.x-.16,-.36-.25*(i%5),.46*r.z);
                    drops[i]=clock;age=0;
                }
                float tail=Mathf.Max(0,age-.055f);
                var tip=sources[i]+age*speeds[i]-Vector3.up*(4.905f*age*age);
                runoff[i].enabled=tip.y>-.95f;
                runoff[i].SetPosition(0,sources[i]+tail*speeds[i]-Vector3.up*(4.905f*tail*tail));
                runoff[i].SetPosition(1,tip);
            }
        }
        int rendered=-1;
        public void Show(CrabHaulHost.Pose p, PotStation seat)
        {
            if(Keyboard.current!=null && Keyboard.current.cKey.wasPressedThisFrame) angle=(angle+1)%3;
            hull.localPosition=V(0,p.Heave,0);
            hull.localRotation=Quaternion.Euler(0,0,(float)p.Roll*Mathf.Rad2Deg);
            setter.Show(p);
            rig.Present(p);
            trolley.localPosition=V(p.HookS,5.64,20);
            cable.localPosition=V(p.HookS,(5.64+p.HookU)/2,20);
            cable.localScale=V(.05,5.64-p.HookU,.05);
            lever.localRotation=Quaternion.Euler(p.Braking || p.Power?-38:28,0,0);
            handle.localRotation=Quaternion.Euler(0,0,p.GuideLoad>0 || p.Pulling?44:-8);
            bool cycle=p.Phase!=SetPhase.HaulOnly;
            bool setting=cycle && p.TransferAt<0;
            float shiftToConsole=setting ? Mathf.SmoothStep(0,1,(float)p.Feed) : 1f;
            guideCrew.localPosition=Vector3.Lerp(V(.20,0,-.08),V(-3.15+(p.GuideLoad>0?-.085:0),0,.42),shiftToConsole);
            brakeCrew.localPosition=V(p.Power?.09:0,0,0);
            if(rendered!=p.Tick || p.Generation!=runId) { Drain(p); Waves(cycle ? (p.TransferAt<0 ? p.Tick*.02f : (p.Tick-p.TransferAt)*.02f) : p.Tick*.02f-3,p); rendered=p.Tick; }
            var head=seat==PotStation.Brake ? V(1.55,1.68,18.03) : V(.65,1.66,18.65);
            bool follow=angle==2 || (angle==0 && p.Tick<283);
            bool outside=angle==1 || (angle==0 && p.Tick<307);
            brakeCrew.gameObject.SetActive(outside || follow || seat!=PotStation.Brake);
            guideCrew.gameObject.SetActive(outside || follow || seat!=PotStation.Guide);
            var eye=follow ? V(p.S+3.2,p.U+1.25,15.8) : outside ? V(6.42,4.3,13.5) : head;
            var look=outside && !follow ? V((p.S+3.1)*.5,Math.Max(.42,p.U*.72),20) : V(p.S,p.U,20);
            if (angle==0 && p.Tick>=225 && p.Tick<283)
            {
                float shift=Mathf.SmoothStep(0,1,(p.Tick-225)/58f);
                eye=Vector3.Lerp(V(p.S+3.2,p.U+1.25,15.8),V(6.42,4.3,13.5),shift);
            }
            if(cycle)
            {
                bool op=seat==PotStation.Brake;
                bool recovery=setting && p.SetAt>=0 && p.HaulAt<0;
                bool sub=setting && p.Immersion>.86 && (!recovery || p.Tick-p.SetAt<46);
                double haulTime=(p.Tick-p.TransferAt)*.02;
                if(angle==0)
                {
                    follow=op && (sub || (!setting && haulTime<2.5));
                    outside=op && !follow;
                }
                if(follow)
                {
                    eye=V(p.S+3.05,p.U+1.35,16.34);
                    look=V(p.S,p.U+.19);
                }
                else if(outside)
                {
                    eye=V(8.5,4.62,24.92);
                    look=recovery ? V(p.BuoyS,.25,20+p.BuoyF) :
                        V((p.S+3.1)*.5,Math.Max(.31,p.U*.74));
                }
                else
                {
                    eye=op ? V(1.55,1.68,18.03) :
                        Vector3.Lerp(V(3.94,1.7,18.38),V(.65,1.66,18.65),shiftToConsole);
                    look=setting && p.ReleasedAt>=0 ? Vector3.Lerp(V(p.BuoyS,p.BuoyU,20+p.BuoyF),
                        V(p.HookS,p.HookU),(float)p.Feed) : V(p.S,Math.Max(.27,p.U));
                    if(setting && p.ReleasedAt<0 && !op) look=V(p.S,1.33);
                }
                brakeCrew.gameObject.SetActive(outside || follow || !op);
                guideCrew.gameObject.SetActive(outside || follow || op);
            }
            bool below=eye.y< -1.06f;
            hd.backgroundColorHDR=below ? new Color(.014f,.108f,.148f) : sky;
            cam.fieldOfView=cycle && !outside && !follow ? 79 : 64;
            cameraRig.position=hull.TransformPoint(eye);
            cameraRig.LookAt(hull.TransformPoint(look),Vector3.up);
        }
    }
}
