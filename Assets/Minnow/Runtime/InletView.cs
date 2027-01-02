using UnityEngine;
using V=System.Numerics.Vector3;

namespace Minnow
{
    public sealed class InletView : MonoBehaviour
    {
        [System.Serializable]
        public class Piece
        {
            public Transform pivot;
            public Vector3 origin;
            public MeshFilter filter;
            public Mesh full,far;
            public InletMotion kind;
            public int parent,id;
            public float range;
            public bool fine;
            public GameObject near;          // Detailed models that stand here, or null.
            public MeshRenderer plain;       // Simple shapes that show only from farther than Near, or null when they always show.
            [System.NonSerialized] public bool shown;
        }
        public Piece[] parts;
        public Light[] rooms=System.Array.Empty<Light>(); // The lights in Lantern Row's two rooms. Empty in an older scene.
        Piece row;                           // Lantern Row's houses and what stands in them. Null until Low graphics first needs it.
        float[] full;                        // Their strength in clear weather, candela.
        float share=1;                       // How much of it they give now, see Ocean.RoomLight.
        public const float Near=70;          // Within this many metres of the quay its detailed models are drawn.
        public bool solarSky=true;
        public bool atmosphere=true;
        public InletAir Air {get;private set;}
        public bool Night {get;private set;}    // The sea is lit by the moon.
        public Vector3 SunDirection {get;private set;}
        public Camera Viewer {get;private set;}
        readonly InletDaylight daylight=new InletDaylight();
        float skySeconds; // Time of day the sun and air show. Held during a recovery scene, which has no clock of its own.
        void OnDisable()
        {
            wasOn=false;                                         // The first frame back draws everything afresh.
            daylight.Restore();
            if(!gameObject.activeInHierarchy)return;             // The workers go away with it.
            Hand(0,0,false);Hand(1,0,false);Keepers(default,false);Charm(default,false); // Update brings them back.
        }
        // Keeps the two rooms as bright as in clear weather while the camera opens up at night or in a storm, or their walls turn white. now: Ocean.RoomLight.
        void DimRooms(float now)
        {
            if(Mathf.Abs(now-share)<.002f)return;                // Too little to see.
            share=now;
            full??=System.Array.ConvertAll(rooms,l=>l.intensity);
            for(int i=0;i<rooms.Length;i++)rooms[i].intensity=full[i]*share;
        }
        /// <summary>True for a scene generated before Mac's round rope, or before the workers' boots were a part of their own.</summary>
        public bool Outdated=>!rope || !System.Array.Exists(parts,p=>p.kind==InletMotion.Joint && p.id==InletMotionSet.Slot(1,InletMotionSet.Joint.Boots));
        public bool scenery=true,lowDetail;
#if UNITY_EDITOR || DEVELOPMENT_BUILD
        [Header("Local review only • no simulation input")]
        public bool scrub;
        [Range(0,1259)] public float seconds;
        public int previewSeed=8;
        public Crossing force;
        public bool sealDive;
        [Tooltip("Display a camera station only in the disconnected title scene. No authority over a sailing camera.")]
        public bool previewStation;
        public enum Station { Quay, Departure, Kettle, Crossing, Whale, Home }
        public Station station;
        [Range(0,1)]public float route;
        public void IdleCamera(Camera eye)
        {
            if(!scrub || !previewStation)return;
            Vector3 point,target;
            switch(station)
            {
                case Station.Quay:point=new Vector3(-5,2.36f,-98);target=new Vector3(-15,2,-96);break;
                case Station.Departure:point=new Vector3(0,2.43f,-93.43f+96*route);target=point+Vector3.forward;break;
                case Station.Kettle:point=new Vector3(40,1.45f,-20);target=new Vector3(48,0,-16);break;
                case Station.Crossing:point=new Vector3(0,2,67);target=new Vector3(0,0,82);break;
                case Station.Whale:point=new Vector3(0,2,146);target=new Vector3(-15,1,184);break;
                default:point=new Vector3(13*(1-route),2.43f,39.43f-133*route);target=new Vector3(-6,2,-101);break;
            }
            eye.transform.position=point;eye.transform.LookAt(target);
        }
        [Range(0,36)]public float encounterSeconds;
#endif
        public int ActivePieces {get;private set;}
        public int Queries {get;private set;}
        public int FailedQueries {get;private set;}
        [System.NonSerialized] public CrewCloset closet;     // Crew models for Sol and Mac, set by SeaTrial. Null keeps their simple shapes.
        readonly DockHand[] hands=new DockHand[2];           // Sol and Mac, made the first time the camera is near.
        readonly bool[] modelled=new bool[2];                // Whose crew model is on show.
        // Folds or beats the wings of a detailed bird. bird: its number, 0 to 7. model: it, with children LeftWing, RightWing and Sitting.
        void Beat(int bird,Transform model,in InletFrame f)
        {
            bool sits=InletMotionSet.Flying(bird,f)<.12f;     // Then the model that rests on its belly with folded wings shows instead of the flying body.
            model.GetComponent<Renderer>().enabled=!sits;
            model.Find("Sitting").gameObject.SetActive(sits);
            for(int side=0;side<2;side++)
            {
                var wing=model.Find(side==0?"LeftWing":"RightWing");
                wing.gameObject.SetActive(!sits);
                if(sits)continue;
                var p=motion.Pose(InletMotion.Wing,2*bird+side,default,f);
                wing.localRotation=p.Rotation.U();wing.localScale=p.Scale.U();
            }
        }
        public Material rope;                                // LaidRope's, set by InletBuilder.
        RopeTube line;                                       // Mac's rope, made with his crew model.
        readonly V[] lay=new V[InletMotionSet.RopePoints];   // Where it runs, in his own frame.
        readonly Vector3[] laid=new Vector3[InletMotionSet.RopePoints]; // The same for Unity.
        readonly float[] along=new float[InletMotionSet.RopePoints]; // Metres of rope up to each point.
        void OnDestroy()=>line?.Dispose();
        // Draws Mac's rope. at: his pivot. t: the shift's clock, seconds.
        void PoseRope(Transform at,float t)
        {
            line??=new RopeTube(at,rope,laid.Length);
            float paid=motion.Rope(t,lay,along);
            for(int i=0;i<laid.Length;i++)laid[i]=lay[i].U();
            line.Draw(laid,paid,along);
        }
        // Draws worker id as a crew model when the camera is d metres away and they are visible.
        void Hand(int id,float d,bool visible)
        {
            bool near=modelled[id]=closet && visible && DockHand.Close(d,lowDetail,modelled[id]);
            if(near)hands[id]??=DockHand.Hire(transform,closet,id==0?DockHand.Sol:DockHand.Mac);
            if(hands[id]==null)near=modelled[id]=false;
            hands[id]?.Show(near);
            if(id==1)line?.Show(near);
        }
        readonly DockHand[] keepers=new DockHand[LanternRow.Staff.Length]; // The staff of Lantern Row, made the first time the camera is near.
        readonly DockHand[] ladies=new DockHand[LanternRow.Ladies.Length]; // The women outside Madam Pearl's, made the same way.
        readonly bool[] charming=new bool[LanternRow.Ladies.Length];       // Which of them are on show.
        readonly float[] turned=new float[LanternRow.Ladies.Length];       // How far each has turned to the camera from where she faces, degrees to the right.
        readonly bool[] serving=new bool[LanternRow.Staff.Length];         // Whose crew model is on show.
        // Draws them where LanternRow puts them. eye: the camera. visible: this harbor is on screen.
        void Keepers(Vector3 eye,bool visible)
        {
            for(int i=0;i<keepers.Length;i++)
            {
                var (who,x,y,z,way)=LanternRow.Staff[i];
                var feet=(Harbor.Berth+new V(x,y,z)).U();
                bool near=serving[i]=closet && visible && DockHand.Close(Vector3.Distance(eye,feet),lowDetail,serving[i]);
                if(near)keepers[i]??=DockHand.Hire(transform,closet,who=="Barkeep"?DockHand.Barkeep:who=="Croupier"?DockHand.Croupier:DockHand.Pearl);
                keepers[i]?.Show(near);
                if(near)keepers[i]?.Wait(feet,Quaternion.Euler(0,90*way,0));
            }
        }
        // Draws the women outside Madam Pearl's, every frame: a hand only stays where Charm puts it for one. eye, visible: as above.
        void Charm(Vector3 eye,bool visible)
        {
            for(int i=0;i<ladies.Length;i++)
            {
                var (x,y,z,way)=LanternRow.Ladies[i];
                var feet=(Harbor.Berth+new V(x,y,z)).U();
                var to=eye-feet;                                 // From her to the camera.
                bool near=charming[i]=closet && visible && DockHand.Close(to.magnitude,lowDetail,charming[i]);
                if(near)ladies[i]??=DockHand.Lady(transform,closet.ladies,i);
                ladies[i]?.Show(near);
                if(!near)continue;
                // They turn to whoever comes within 9 m, up to 65 degrees.
                float asked=to.magnitude<9 ? Mathf.Clamp(Mathf.DeltaAngle(90*way,Mathf.Atan2(to.x,to.z)*Mathf.Rad2Deg),-65,65):0;
                turned[i]=Mathf.MoveTowards(turned[i],asked,Time.deltaTime*80);
                ladies[i]?.Charm(feet,Quaternion.Euler(0,90*way+turned[i],0),i,Time.time+2.1f*i);
            }
        }
        // Moves that model to where the simple shapes would be. at: the worker's own pivot.
        void PoseHand(int id,Transform at)
        {
            InletPose Get(InletMotionSet.Joint j,int offset=0)=>motion.Pose(InletMotion.Joint,InletMotionSet.Slot(id,j,offset),default,default);
            Vector3 Spot(V v)=>at.TransformPoint(v.U());
            var body=Get(InletMotionSet.Joint.Chest);var head=Get(InletMotionSet.Joint.Head);
            float Dip(System.Numerics.Quaternion q){var way=V.Transform(V.UnitZ,q);return -Mathf.Asin(Mathf.Clamp(way.Y,-1,1))*Mathf.Rad2Deg;} // Degrees below level.
            hands[id].Take(new DockHand.Pose{Hip=Spot(body.Position),Body=at.rotation*body.Rotation.U(),StandingHip=InletMotionSet.Hip,Feet=at.rotation,
                LeftFoot=Spot(InletMotionSet.Boot(-1)),RightFoot=Spot(InletMotionSet.Boot(1)),
                LeftHand=Spot(Get(InletMotionSet.Joint.Glove).Position),RightHand=Spot(Get(InletMotionSet.Joint.Glove,5).Position),
                LeftHolds=true,RightHolds=true,Line=id==1?at.TransformDirection(-.35f,0,.94f):default,Look=Dip(head.Rotation)-Dip(body.Rotation)});
        }
        readonly InletMotionSet motion=new InletMotionSet();
        readonly V[] rescue=new V[7];
        readonly float[] height=new float[7],next=new float[7];
        readonly bool[] valid=new bool[7];
        bool wasOn;
        float updateAt,lastTime;
        int epoch;
        [SerializeField] AudioSource[] sounds;
        AudioClip[] clips;
        readonly bool[] sounding=new bool[4];
        public enum Cue { Shutter, Breath, Blow, Halyard }
        public float ListenerGain=1;
        public InletGulls gulls;
        public event System.Action<Cue,Vector3> OnCue;

        public void PrepareSound()
        {
            sounds=new AudioSource[4];
            for(int i=0;i<4;i++)
            {
                var go=new GameObject(((Cue)i).ToString());
                go.transform.SetParent(transform,false);
                var a=sounds[i]=go.AddComponent<AudioSource>();
                a.playOnAwake=false;a.spatialBlend=1;a.dopplerLevel=0;
                a.minDistance=i==2?24:4;a.maxDistance=i==2?210:i==1?56:36;
                a.rolloffMode=AudioRolloffMode.Linear;
                a.volume=i==3?.045f:.085f;
            }
        }
        void Awake()
        {
            clips=new AudioClip[4];
            for(int i=0;i<clips.Length;i++)clips[i]=FieldAudio.Load("Inlet"+(Cue)i);
        }
        void Sound(int i,bool play,V position,bool quiet)
        {
            var source=sounds[i];
            source.volume=ListenerGain*(i==3?.045f:.085f);
            if(!quiet && play && !sounding[i])
            {
                source.transform.position=position.U();
                source.PlayOneShot(clips[i]);
                OnCue?.Invoke((Cue)i,source.transform.position);
            }
            sounding[i]=play;
            if(quiet && source.isPlaying)source.Stop();
        }
        public void Show(in Snapshot snap,Company book,bool connected,PortView state,Ocean ocean,Camera camera,float age,bool radio)
        {
            Queries=0;
            Viewer=camera;
            // Another region has its own coast, and SeaTrial hides this one there. Only the sun and sky here still follow the time of day.
            bool away=Region.Now.Id!=RegionId.GullInlet;
            if(!scenery || !solarSky)daylight.Restore();
            if(!scenery)
            {
                if(gulls)gulls.Silence();
                if(wasOn || parts[0].pivot.gameObject.activeSelf)
                {
                    foreach(var part in parts)if(part.parent<0)part.pivot.gameObject.SetActive(false);
                    Hand(0,0,false);Hand(1,0,false);Keepers(default,false);Charm(default,false);
                    foreach(var source in sounds)source.Stop();
                }
                ActivePieces=0;wasOn=false;return;
            }
            float now=Time.unscaledTime;
            bool cut=!wasOn || epoch!=snap.Epoch;
            if(!away)Charm(camera.transform.position,true);      // Before the next line, which skips frames on Low.
            if(!cut && now<updateAt && !away)return;
            wasOn=true;epoch=snap.Epoch;
            bool company=book!=null && state!=PortView.Waiting && connected;
            bool underway=connected && state==PortView.Sailing;
            float extra=Mathf.Clamp(age,0,.04f);
            var f=new InletFrame{
                AtSea=underway,Buyer=company && state!=PortView.Return,OnShow=company && Quayside.OnShow(book),Return=state==PortView.Return,
                Storm=snap.Weather==2 || snap.Sea==2 || snap.Risk.Storm,
                Seed=company?book.Last?.Seed??0:8,Shift=connected?snap.Tick*Motor.Dt+extra:now,
                Wind=snap.Risk.FromEast==1?-1:1,Hull=snap.Hull.Origin,Velocity=snap.Hull.Velocity,Throttle=snap.Throttle,
                Time=underway?(snap.DayClock>0?(Harbor.DayTicks-snap.DayClock)*Motor.Dt:snap.Fishing.Hold.Clock*Motor.Dt%1260)+extra:
                    company && book.Stage==TripStage.Settlement?(book.Last?.Ticks??0)*Motor.Dt:0,
                Fish=snap.Fishing,Rescue=rescue};
            for(int i=0;i<6;i++)
            {
                var s=snap.At(i);
                if(s.Id!=0 && (s.Mode==Mode.Swim || s.Mode==Mode.Towed || s.Mode==Mode.Climbing))
                    rescue[f.Rescues++]=s.World(snap.Hull);
            }
            if(snap.Line.State>=RingMode.Flying)rescue[f.Rescues++]=snap.Line.Point;
            bool reviewing=false;
            float secondsForSky=f.Time;
#if UNITY_EDITOR || DEVELOPMENT_BUILD
            if(scrub && !f.Return)
            {
                reviewing=true;f.Seed=previewSeed;f.AtSea=true;
                if(!connected && previewStation) f.Buyer=true;
                secondsForSky=f.Shift=f.Time=seconds;
                if(force!=Crossing.None){f.Preview=force;f.Time=encounterSeconds;}
                if(sealDive){f.Seed=8;f.Time=34+encounterSeconds;}
            }
#endif
            // Hold the time of day across recovery and unmatched report/snapshot pairs. The sky and its
            // reflections still follow the weather, or they catch up with it in one frame later on.
            if(reviewing || !connected || (state!=PortView.Waiting && !f.Return))skySeconds=secondsForSky;
            if(solarSky)daylight.Show(ocean,skySeconds);
            if(away){wasOn=false;return;}
            // Ocean.Front already blends light from clear to full rain. Read
            // its local influence so distant storms leave this coast alone.
            var light=ocean?ocean.sun:null;
            SunDirection=light?-light.transform.forward:Vector3.up;
            float front=light && snap.Risk.Enabled!=0?
                Mathf.InverseLerp(72000,11500,ocean.DayLux):0;
            Night=ocean && ocean.Night;
            Air=new InletAir(f.Shift,Night?InletSun.Span/2:skySeconds,f.Wind,snap.Sea,snap.Weather,front);
            var eye=camera.transform.position;
            bool remote=Vector3.Distance(eye,Harbor.Berth.U())>175;
            updateAt=now+(lowDetail?.05f:remote?.033f:0);
            if(cut || Mathf.Abs(f.Time-lastTime)>.24f || f.Time<lastTime-.1f)
            {
                for(int k=0;k<next.Length;k++){next[k]=0;valid[k]=false;}
                cut=true;
            }
            lastTime=f.Time;
            motion.Sample(f);
            Keepers(eye,true);
            if(ocean)DimRooms(ocean.RoomLight);
            bool pier=lowDetail && LanternRow.On(eye.N()-Harbor.Berth); // On Low, yet on Lantern Row, where the simple shapes have no wheel, no reels and no bar roof.
            if(pier)row??=System.Array.Find(parts,x=>x.pivot.name=="Lantern Row");
            int sampled=0;ActivePieces=0;
            foreach(var part in parts)
            {
                if(part.parent>=0 && !parts[part.parent].shown){part.shown=false;if(part.kind==InletMotion.Worker)Hand(part.id,0,false);continue;}
                var p=motion.Pose(part.kind,part.id,part.origin.N(),f);
                var position=p.Position.U();
                float d=part.parent<0?Vector3.Distance(eye,position):Vector3.Distance(eye,part.pivot.position);
                bool visible=p.Visible && d<part.range && !(lowDetail && part.fine);
                if(part.kind==InletMotion.Worker)Hand(part.id,d,visible);
                else if(part.kind==InletMotion.Joint && modelled[part.id/(int)InletMotionSet.Joint.Count] &&
                    (InletMotionSet.Flesh(part.id) || InletMotionSet.Line(part.id)))visible=false;
                if(visible && p.Water>=0)
                {
                    int k=p.Water;
                    if((sampled&(1<<k))==0 && now>=next[k])
                    {
                        sampled|=1<<k;
                        int misses=ocean.DisplayMisses;
                        float y=ocean.DisplayHeight(p.Position);Queries++;
                        if(ocean.DisplayMisses!=misses){FailedQueries++;valid[k]=false;}
                        else{height[k]=y;valid[k]=true;}
                        next[k]=now+(d>110?.14f:d>52 || lowDetail?.05f:0);
                    }
                    if(valid[k])
                    {
                        float gain=k==3?1-Inlet.Ease(.08f,.54f,p.Position.Y):1;
                        position.y+=k==5?Mathf.Clamp(height[k]*.48f,-.31f,.31f):height[k]*gain;
                    }
                    else if(k!=5)visible=false;
                }
                var t=part.pivot;
                if(t.gameObject.activeSelf!=visible)t.gameObject.SetActive(visible);
                part.shown=visible;
                if(!visible)continue;
                ActivePieces++;
                if(part.far)
                {
                    Mesh mesh=lowDetail || d>165?part.far:part.full;
                    if(part.filter.sharedMesh!=mesh)part.filter.sharedMesh=mesh;
                }
                if(part.near || part.plain)
                {
                    bool close=!part.plain || d<Near && (!lowDetail || pier && part==row); // Models without simple shapes always show.
                    if(part.near && part.near.activeSelf!=close)part.near.SetActive(close);
                    if(part.plain)part.plain.enabled=!close;
                }
                if(part.kind==InletMotion.Fixed)continue;
                t.SetLocalPositionAndRotation(position,p.Rotation.U());
                t.localScale=p.Scale.U();
                if(part.kind==InletMotion.Bird && part.near && part.near.activeSelf)Beat(part.id,part.near.transform.GetChild(0),f);
                if(part.kind==InletMotion.Worker && modelled[part.id])
                {
                    PoseHand(part.id,t);
                    if(part.id==1)PoseRope(t,f.Shift);
                }
            }
            bool quiet=cut || reviewing || !connected || f.Return || radio || snap.Risk.Alert || snap.Risk.Water.Alarm || f.Storm;
            if(gulls)gulls.Present(now,eye,ListenerGain,quiet || Night || !underway || age>.32f || snap.RecoveryClock.Active);
            var a=motion.Surface;
            Sound(0,f.Buyer && Mathf.Cos(f.Shift*.108f)<-.85f,new V(-16.7f,2,-96),quiet);
            Sound(1,a[0].Breath>.55f || a[1].Breath>.55f,a[0].Breath>a[1].Breath?a[0].Point:a[1].Point,quiet);
            Sound(2,a[2].Breath>.4f,a[2].Point,quiet);
            Sound(3,f.Shift%34<.36f,Inlet.Slip+V.UnitY*5,quiet);
        }
    }
}
