using System.Collections.Generic;
using UnityEngine;
using UnityEngine.Rendering;
using UnityEngine.Rendering.HighDefinition;
using V=System.Numerics.Vector3;

namespace Minnow
{
    // The storm wave and the rescue scenes draw their own white water. This view has no colliders,
    // RPCs or references to Watch, Vessel or their authoritative sample stream.
    public sealed class HullContact : MonoBehaviour,ISea
    {
        public Shader overlay,deformer;
        public WindshieldView windshield;
        public bool wake=true,spray=true,displace=true;
        public int Stations=>field.Stations;
        public int Drops=>field.Drops+field.Flecks;
        public float Overwash=>field.Overwash;
        public int ActiveDecals {get;private set;}
        readonly SailingWater field=new SailingWater();
        readonly SeaSpray spindrift=new SeaSpray(); // Spray the wind tears off the crests, all around the camera.
        public float Gale;              // How hard the wind blows spray off the sea here, 0 to 1. Whoever calls Show sets it. 0 in the practices.
        public V GaleWay=V.UnitX;       // Way that spray flies, one metre long and level.
        public const int Lifts=15;      // Most water decals the boat's own waves use at once.
        readonly WaterDecal[] crests=new WaterDecal[Lifts];
        readonly List<Vector3> points=new List<Vector3>(6000);
        readonly List<Vector4> uv=new List<Vector4>(6000);
        readonly List<int> indices=new List<int>(18000);
        Ocean ocean;
        Mesh mesh;
        Material foam,ridge,shelter;
        public Material Foam=>foam;     // Lit with the sea every frame, so other white water can share it. Null before Start.
        public Material Ridge=>ridge;   // Lifts the drawn water. Null before Start, or when the PC cannot do it.
        AudioSource wash,hiss,lap,impact;
        bool showing;
        public float ListenerLevel=1,Cutoff=20000;
        public float StrikeLevel=1,StrikeCutoff=18000;
        readonly AudioClip[] bowHits=new AudioClip[2];
        int hitIndex;
        public float LastImpact {get;private set;}
        readonly AudioLowPassFilter[] filters=new AudioLowPassFilter[4];
        public readonly List<Vector4> Boils=new List<Vector4>(); // Where feeding fish whip up the sea in this frame. X and Z: world metres. Y: strength, 0 to 1. W: metres from its middle to its edge.
        float ISea.Height(V p)
        {
            int misses=ocean.DisplayMisses;
            float y=ocean.DisplayHeight(p);
            return misses==ocean.DisplayMisses?y:float.NaN;
        }
        void Start()
        {
            ocean=GetComponent<Ocean>();
            mesh=new Mesh{name="Minnow surface contact"};
            mesh.MarkDynamic();
            gameObject.AddComponent<MeshFilter>().sharedMesh=mesh;
            var draw=gameObject.AddComponent<MeshRenderer>();
            draw.shadowCastingMode=ShadowCastingMode.Off;
            draw.receiveShadows=false;draw.motionVectorGenerationMode=MotionVectorGenerationMode.ForceNoMotion;
            foam=new Material(overlay);
            var froth=Resources.Load<Texture2D>("MinnowFoam001");
            var lace=Resources.Load<Texture2D>("MinnowFoam003");
            if(froth && lace)
            {
                foam.SetTexture("_Froth",froth);
                foam.SetTexture("_Lace",lace);
                foam.SetFloat("_HasFoamMaps",1);
            }
            var spume=Resources.Load<Texture2D>("MinnowSpume");
            if(spume)
            {
                foam.SetTexture("_Spume",spume);
                foam.SetFloat("_HasSpume",1);
            }
            draw.sharedMaterial=foam;
            if(deformer && deformer.isSupported)
            {
                ridge=new Material(deformer);
                shelter=new Material(deformer);
                shelter.SetFloat("_Shelter",1);
                for(int i=0;i<crests.Length;i++)
                {
                    var go=new GameObject("Pressure "+i);
                    go.SetActive(false);
                    go.transform.SetParent(transform,false);
                    var decal=crests[i]=go.AddComponent<WaterDecal>();
                    decal.material=ridge;
                    decal.resolution=new Vector2Int(64,64);
                    decal.surfaceFoamDimmer=decal.deepFoamDimmer=0;
                }
            }
            wash=Source(0);hiss=Source(1);lap=Source(2);impact=Source(3);
        }
        void OnDestroy()
        {
            if(mesh)Destroy(mesh);
            if(foam)Destroy(foam);
            if(ridge)Destroy(ridge);
            if(shelter)Destroy(shelter);
        }
        void OnDisable()=>Clear();
        public void Clear()
        {
            Boils.Clear();
            if(!showing)return;
            showing=false;
            field.Clear();spindrift.Clear();mesh.Clear();hitIndex=0;LastImpact=0;
            if(windshield)windshield.Show(field.Glass);
            Trim(0);
            wash.Stop();lap.Stop();hiss.Stop();impact.Stop();
        }
        void Trim(int used)
        {
            for(int k=used;k<ActiveDecals;k++)crests[k].gameObject.SetActive(false);
            ActiveDecals=used;
        }
        static readonly int foamLight=Shader.PropertyToID("_FoamLight");
        // The light on smoke, and in w the fog, as on white water by day. At night the skylight stays as bright as by day,
        // or thin smoke could not be seen. That is too bright in the dark, so whoever draws the smoke takes some away. LightFoam sets it, and it is zero before.
        public Vector4 SmokeLight {get;private set;}
        // Match the foam to the sun, sky and fog now. Show does it at sea. Anything drawing Foam without Show must call it.
        public void LightFoam()
        {
            var sun=ocean.sun;
            bool lit=sun && sun.isActiveAndEnabled;
            Color c=lit?sun.color.linear:Color.black;
            float ev=10,extinction=0;
            if(ocean.sky && ocean.sky.isActiveAndEnabled)
            {
                var profile=ocean.sky.profile;
                if(profile.TryGet<GradientSky>(out var sky))ev=sky.exposure.value;
                if(profile.TryGet<Fog>(out var fog) && fog.active && fog.enabled.value)
                    extinction=1/Mathf.Max(1,fog.meanFreePath.value);
            }
            // night: share of the day's skylight that is left.
            Vector4 Light(float night)
            {
                V rgb=SailingWater.FoamRadiance(lit?sun.intensity:0,lit?-sun.transform.forward.y:0,
                    new V(c.r,c.g,c.b),ev,night);
                return new Vector4(rgb.X,rgb.Y,rgb.Z,extinction);
            }
            foam.SetVector(foamLight,Light(ocean.Skylight));
            SmokeLight=Light(1);
        }

        public void Show(Frame frame,int epoch,float clock,float lever,Camera eyes,bool duck)
        {
            if(!isActiveAndEnabled || !mesh || ocean.Stock || !ocean.settings){Clear();return;}
            showing=true;
            LightFoam();
            var s=ocean.settings;
            field.DrawContact=wake;
            field.Displacement=displace?s.displacement:0;
            field.Lifetime=s.wakeSeconds;
            field.Beam=s.halfBeam;field.Transom=s.transom;field.Stem=s.stem;
            field.Lip=s.lipForward;field.LipHeight=s.lipHeight;
            field.PropDepth=s.propDepth;field.SprayScale=spray?s.spray*(1+.8f*Gale):0; // The bow throws more where the wind is up.
            float angle=s.crossWind*Mathf.Deg2Rad;
            field.Wind=new V(Mathf.Cos(angle),0,Mathf.Sin(angle));
            field.Step(frame,this,clock,epoch,lever,ocean.Severity*.5f);
            if(windshield)windshield.Show(field.Glass);
            BuildSurface(frame,eyes,false);
            if(spray)Spindrift(frame,eyes.transform);else spindrift.Clear();
            Boils.Clear(); // Whoever wants them fills them again for the next frame.
            FinishSurface(frame,duck);
        }

        #if UNITY_EDITOR
        // Keep the HDRP types out of the PlayTests assembly.
        public float CaptureWaterRate
        {
            get=>ocean.water.timeMultiplier;
            set=>ocean.water.timeMultiplier=value;
        }
        public float CaptureWaterTime=>ocean.water.simulationTime;
        public float CaptureWash=>field.Wash;
        public float CaptureBrakeFoam=>field.BrakeFoam;

        // Replay this frame's patches without advancing stations, spray, sound
        // or physics. The comparison mesh is owned by the Play Mode fixture.
        public void CopyTangentSurface(Frame frame,Camera eyes,Mesh destination)
        {
            BuildSurface(frame,eyes,true);
            destination.Clear();
            destination.SetVertices(points);
            destination.SetUVs(0,uv);
            destination.SetTriangles(indices,0);
        }
        #endif

        int TrailRow(Vector3 center,Vector3 half,float age,float foamAmount,int lane,
            int last,bool detailed,float fit)
        {
            int row=points.Count;
            float left=SailingWater.ShoulderOffset(this,center.N(),-half.N(),fit);
            float right=SailingWater.ShoulderOffset(this,center.N(),half.N(),fit);
            int edge=detailed?2:1;
            for(int col=-edge;col<=edge;col++)
            {
                float u=col==0?0:Mathf.Sign(col)*(Mathf.Abs(col)==edge?1:.6f);
                Vector3 p=center+u*half;
                p.y+=(u<0?left:right)*(Mathf.Abs(u)/.6f);
                points.Add(p);
                uv.Add(new Vector4(u,age,foamAmount,lane==2?1:2));
                if(last>=0 && col<edge)Quad(last+col+edge,row-last);
            }
            return row;
        }

        void BuildSurface(Frame frame,Camera eyes,bool tangent)
        {
            var s=ocean.settings;
            bool detailed=!tangent && ocean.Severity>.45f;
            points.Clear();uv.Clear();indices.Clear();
            int used=0;
            var hd=GraphicsSettings.currentRenderPipeline as HDRenderPipelineAsset;
            bool native=displace && ridge && hd && hd.currentPlatformRenderPipelineSettings.supportWaterDecals;
            int limit=native?Mathf.Min(crests.Length,hd.currentPlatformRenderPipelineSettings.maximumWaterDecalCount):0;
            if(wake && limit>0 && field.Shelter>.005f && s.displacement>0)
            {
                var d=crests[used++];
                d.material=shelter;
                Vector3 center=frame.World(new V(0,0,SailingWater.CabinZ)).U();
                d.transform.SetPositionAndRotation(center,Quaternion.Euler(0,frame.Heading,0));
                d.regionSize=new Vector2(SailingWater.CabinWidth,SailingWater.CabinLength);
                d.amplitude=field.Shelter;
                d.surfaceFoamDimmer=d.deepFoamDimmer=0;
                if(!d.gameObject.activeSelf)d.gameObject.SetActive(true);
            }
            int budget=Mathf.Min(limit,used+14);
            int previous=-1,port=-1,starboard=-1;
            if(wake)for(int k=0;k<field.Count;k++)
            {
                var a=field.Patches[k];
                Vector3 center=a.Position.U(),forward=a.Forward.U();
                int missed=ocean.DisplayMisses;
                float height=ocean.DisplayPlane(a.Position,out var normal);
                if(a.Lane!=0)
                {
                    ref int last=ref (a.Lane==2 ? ref previous : ref (a.Lane<0 ? ref port : ref starboard));
                    if(missed!=ocean.DisplayMisses){last=-1;continue;}
                    center.y=height+.042f;
                    Vector3 half=Vector3.Cross(Vector3.up,forward)*(.5f*a.Width);
                    half.y=-Vector3.Dot(normal,half)/normal.y;
                    if(!a.Join)last=-1;
                    float fit=detailed?SailingWater.TrailFit(ocean.Severity,a.Age):0;
                    // The old trail decimates to four or six station spans.
                    // Subdivide long spans without ever connecting across a cut.
                    if(last>=0 && fit>0)
                    {
                        Vector3 prior=points[last+2];
                        Vector3 span=center-prior;
                        if(span.x*span.x+span.z*span.z>9)
                        {
                            Vector3 mid=(center+prior)*.5f;
                            float y=((ISea)this).Height(mid.N());
                            if(!float.IsNaN(y))
                            {
                                mid.y=Mathf.Lerp(mid.y,y+.042f,fit);
                                Vector3 width=(half+(points[last+4]-points[last])*.5f)*.5f;
                                var v=uv[last+2];
                                last=TrailRow(mid,width,(v.y+a.Age)*.5f,(v.z+a.Foam)*.5f,
                                    a.Lane,last,true,fit);
                            }
                        }
                    }
                    last=TrailRow(center,half,a.Age,a.Foam,a.Lane,last,detailed,fit);
                    continue;
                }
                if(missed!=ocean.DisplayMisses)continue;
                center.y=height;
                float lift=a.Lift*field.Displacement;
                if(lift>.015f && used<budget)
                {
                    WaterDecal d=crests[used++];
                    d.material=ridge;
                    d.transform.SetPositionAndRotation(center,Quaternion.LookRotation(forward));
                    d.regionSize=new Vector2(a.Width,a.Length);
                    d.amplitude=lift;
                    d.surfaceFoamDimmer=.44f*a.Foam;
                    d.deepFoamDimmer=(a.Jet?.96f:.36f)*a.Foam;
                    if(!d.gameObject.activeSelf)d.gameObject.SetActive(true);
                }
                // Continuous geometry below covers the hull. Only the
                // prop boils still use individual surface footprints.
                if(!a.Jet)continue;
                Froth(center,normal,forward,a.Length*.5f,a.Width*.5f,lift,a.Foam,a.Seed);
            }
            for(int k=0;k<Boils.Count;k++)
            {
                var b=Boils[k];
                int missed=ocean.DisplayMisses;
                float height=ocean.DisplayPlane(new V(b.x,0,b.z),out var normal); // The sea there, and the way it slopes.
                if(missed==ocean.DisplayMisses)Froth(new Vector3(b.x,height,b.z),normal,Vector3.forward,b.w,b.w,0,b.y,k%4);
            }
            Trim(used);
            if(wake)
            {
                const int stride=SailingWater.Across;
                for(int rib=0;rib<field.ValidRib.Length;rib++)
                {
                    if(!field.ValidRib[rib])continue;
                    int start=points.Count;
                    bool link=rib%SailingWater.Ribs!=0 && field.ValidRib[rib-1];
                    for(int k=0;k<stride;k++)
                    {
                        var p=field.Contact[rib*stride+k];
                        points.Add(p.Position.U());
                        uv.Add(new Vector4(p.Across,p.Along-field.Flow,p.Foam,4));
                        if(link && k<stride-1)Quad(start-stride+k,stride);
                    }
                }
            }
            if(spray)
            {
                if(wake)
                {
                    const int cols=SailingWater.PeelWidth;
                    for(int side=0;side<2;side++)
                    for(int j=0;j<SailingWater.PeelRows;j++)
                    {
                        int rib=side*SailingWater.Ribs+j;
                        if(!field.ValidRib[rib] || field.SprayScale<=0)continue;
                        int first=points.Count;
                        int row=side*SailingWater.PeelRows+j;
                        for(int k=0;k<cols;k++)
                        {
                            var p=field.Peel[row*cols+k];
                            points.Add(p.Position.U());
                            uv.Add(new Vector4(p.Across,p.Along-field.Flow,p.Foam,9));
                            if(j>0 && field.ValidRib[rib-1] && k<cols-1)Quad(first-cols+k,cols);
                        }
                    }
                }
                var right=eyes.transform.right;
                var up=eyes.transform.up;
                if(field.Overwash>0)
                {
                    int offset=points.Count;
                    const int width=SailingWater.Columns;
                    for(int row=0;row<SailingWater.Rows;row++)
                    for(int col=0;col<width;col++)
                    {
                        int index=row*width+col;
                        var a=field.Sheet[index];
                        points.Add(a.Position.U());
                        uv.Add(new Vector4(col/(width-1f),row/(SailingWater.Rows-1f),a.Opacity,-2));
                        if(col<width-1 && row<SailingWater.Rows-1)Quad(offset+index,width);
                    }
                }
                var view=eyes.transform.forward;
                for(int i=0;i<field.Drops;i++)
                {
                    var d=field.Spray[i];
                    int count=d.Fan?SailingWater.PacketSize:1;
                    for(int k=0;k<count;k++)
                    {
                        var speck=SailingWater.Fragment(d,k);
                        // Project a short exposure of the trajectory into the
                        // lens plane. Returning drops follow gravity.
                        Vector3 travel=(speck.Velocity-frame.Velocity).U();
                        Vector3 drift=Vector3.ProjectOnPlane(travel,view);
                        Vector3 dir=drift.sqrMagnitude>.001f?drift.normalized:up;
                        Vector3 across=Vector3.Cross(dir,view)*speck.Radius;
                        Vector3 along=dir*speck.Radius+drift*.004f;
                        Billboard(speck.Point.U(),across,along,speck.Opacity);
                    }
                }
                for(int i=0;i<field.Flecks;i++)
                {
                    var d=field.Spindrift[i];
                    Billboard(d.Position.U(),right*(d.Size*.62f),up*d.Size,1-d.Age/d.Life);
                }
            }
        }
        // Blows the spindrift on by one frame and adds it to the mesh. frame: the hull. eye: the camera.
        void Spindrift(Frame frame,Transform eye)
        {
            var s=ocean.settings;
            spindrift.Step(Time.deltaTime,eye.position.N(),GaleWay,Gale*s.spray,this);
            bool indoors=Danger.InCabin(frame.Local(eye.position.N())-V.UnitY*1.6f); // The camera is in a cabin or the hold.
            for(int i=0;i<spindrift.Count;i++)
            {
                var p=spindrift.Puffs[i];
                float far=Vector3.Distance(p.At.U(),eye.position);      // Metres from the eye.
                float show=p.Show*Mathf.InverseLerp(2,11,far);        // Thin close by, where a card would look like a gray blob.
                if(show<.01f)continue;
                V q=frame.Local(p.At);                                  // On the boat, deck metres.
                float room=indoors?p.Size+.5f:0;                        // From indoors a whole card must stay outside, or its edge shows in the room.
                bool over=Mathf.Abs(q.X)<s.halfBeam+room && q.Z>-s.transom-room && q.Z<s.stem+room && q.Y<Lookout.Top+room; // Over the boat, below the roof.
                if(over && (indoors || q.Y<.3f || Danger.InCabin(q-V.UnitY)))continue;
                var view=p.At.U()-eye.position;                         // From the eye to the puff.
                var along=Vector3.ProjectOnPlane(p.Velocity.U(),view);  // The way it flies, as the eye sees it.
                along=along.sqrMagnitude>.01f?along.normalized:eye.up;
                var across=Vector3.Cross(along,view).normalized;
                float stretch=1+.9f*Mathf.Clamp01(Vector3.ProjectOnPlane(p.Velocity.U(),view).magnitude/12); // Long when it crosses the view, round when it comes straight at it.
                Card(p.At.U(),across*(p.Size*.5f),along*(p.Size*stretch),show*.34f,-3-p.Seed%64);
                for(int k=0;k<SeaSpray.Drops;k++)
                {
                    var (at,size)=p.Drop(k);                            // Place of one drop, and half its thickness, metres.
                    size=Mathf.Max(size,far*.0011f);                    // Never thinner than about a pixel, or it flickers.
                    Billboard(at.U(),across*size,along*(size+.03f*p.Velocity.Length()*.5f),show*.8f);
                }
            }
        }
        // A patch of churning white water. center: on the drawn sea. normal: way the sea faces there. forward: level, length and width are half its
        // sizes along and across it, metres. lift: height of its middle over the sea, metres. seed: 0 to 3.4, so that two patches differ.
        void Froth(Vector3 center,Vector3 normal,Vector3 forward,float length,float width,float lift,float strength,float seed)
        {
            // HDRP returns the surface tangent plane with the projection.
            Vector3 along=forward*length,across=Vector3.Cross(Vector3.up,forward)*width;
            along.y=-Vector3.Dot(normal,along)/normal.y;
            across.y=-Vector3.Dot(normal,across)/normal.y;
            int start=points.Count;
            for(int row=-1;row<=1;row++)
            for(int col=-1;col<=1;col++)
            {
                points.Add(center+along*row+across*col+Vector3.up*(.035f+(row==0 && col==0?lift:0)));
                uv.Add(new Vector4(col,row,strength,seed+5));
            }
            Quad(start,3);Quad(start+1,3);Quad(start+3,3);Quad(start+4,3);
        }
        void FinishSurface(Frame frame,bool duck)
        {
            var s=ocean.settings;
            mesh.Clear();
            if(points.Count>0)
            {
                mesh.SetVertices(points);mesh.SetUVs(0,uv);mesh.SetTriangles(indices,0);
            }
            float gain=s.sound*ListenerLevel*(duck?.52f:1);
            var bowAxis=frame.Direction(V.UnitZ).U();
            Vector3 origin=frame.Origin.U();
            wash.transform.position=origin-s.transom*bowAxis;
            hiss.transform.position=origin+s.stem*bowAxis;
            lap.transform.position=origin;
            for(int k=0;k<filters.Length;k++)filters[k].cutoffFrequency=k==3?StrikeCutoff:Cutoff;
            impact.volume=StrikeLevel*(duck?.52f:1);
            Mix(wash,Mathf.Abs(field.Wash)*gain,.8f+.35f*Mathf.Abs(field.Wash));
            Mix(hiss,(field.Hiss+.58f*field.Overwash)*gain,1);
            Mix(lap,field.Lap*gain,.87f);
            if(field.Slap>.03f)
            {
                LastImpact=Time.unscaledTime;
                impact.transform.position=origin+bowAxis*(s.stem*.62f)+frame.Direction(V.UnitX).U()*(field.ImpactSide*s.halfBeam);
                // One sound per existing bow event, at the sampled side.
                impact.PlayOneShot(bowHits[hitIndex],Mathf.Clamp01(s.sound*1.28f*field.Slap));
                hitIndex=1-hitIndex;
            }
        }
        void Billboard(Vector3 p,Vector3 across,Vector3 along,float opacity)=>Card(p,across,along,opacity,-1);
        // look: what the shader paints on it. -1 a round drop, -3 and below a torn puff of spray, each number a different one.
        void Card(Vector3 p,Vector3 across,Vector3 along,float opacity,float look)
        {
            int start=points.Count;
            for(int y=-1;y<=1;y+=2)
            for(int x=-1;x<=1;x+=2)
            {
                points.Add(p+across*x+along*y);
                uv.Add(new Vector4(x,y,opacity,look));
            }
            Quad(start,2);
        }
        void Quad(int n,int stride)
        {
            indices.Add(n);indices.Add(n+1);indices.Add(n+stride);
            indices.Add(n+stride);indices.Add(n+1);indices.Add(n+stride+1);
        }
        void Mix(AudioSource a,float volume,float pitch)
        {
            a.pitch=pitch;
            a.volume=Mathf.MoveTowards(a.volume,Mathf.Clamp01(volume),Time.deltaTime*2);
            if(a.volume>.001f){if(!a.isPlaying)a.Play();}
            else if(a.isPlaying)a.Stop();
        }
        AudioSource Source(int kind)
        {
            var child=new GameObject("Water contact "+kind);
            child.transform.SetParent(transform,false);
            var a=child.AddComponent<AudioSource>();
            a.spatialBlend=kind==2?.38f:.84f;a.dopplerLevel=0;a.minDistance=3;
            a.rolloffMode=AudioRolloffMode.Linear;a.maxDistance=34;
            filters[kind]=child.AddComponent<AudioLowPassFilter>();
            a.playOnAwake=false;a.loop=kind!=3;a.volume=kind==3?1:0;
            if(kind!=3)
            {
                a.clip=Resources.Load<AudioClip>("DeckAudio/"+(kind==1?"Spray":"Water"));
                return a;
            }
            bowHits[0]=Resources.Load<AudioClip>("DeckAudio/Bow0");
            bowHits[1]=Resources.Load<AudioClip>("DeckAudio/Bow1");
            return a;
        }
    }
}
