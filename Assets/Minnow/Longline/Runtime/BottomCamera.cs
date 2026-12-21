using UnityEngine;
using UnityEngine.InputSystem;
using U=UnityEngine.Vector3;
using V=System.Numerics.Vector3;

namespace Minnow.Longline
{
    // Local test bench only. There is no network peer, real inventory or fishing ground here.
    public sealed class BottomCamera : MonoBehaviour
    {
        public Camera Observer;
        public bool Embedded; // In Needle Sound the server owns the clock and the set.
        public SkinnedMeshRenderer[] Fish;
        public Material Cord, Steel, Rope, Flesh, Brass;
        public AudioSource Motor, Water, Splash;
        public AudioClip Bite, Kick;
        readonly Transform[][] bones=new Transform[4][];
        readonly LineRenderer[] leads=new LineRenderer[6],hooks=new LineRenderer[6];
        readonly Transform[] bait=new Transform[6],stops=new Transform[6];
        readonly bool[] baitSeen=new bool[6];
        static readonly int[] specimens={0,1,5,2};
        LineRenderer ground;
        BottomWatch watch;
        bool paused;
        int selected=-1,last=-1;
        float accumulator;
        static U World(V p)=>new U(p.X,p.Y,p.Z);
        static Quaternion Turn(U axis,float radians)=>Quaternion.AngleAxis(Mathf.Rad2Deg*radians,axis);

        LineRenderer Line(string label,Material material,float width,int count)
        {
            var go=new GameObject(label);
            go.transform.SetParent(transform,false);
            var line=go.AddComponent<LineRenderer>();
            line.generateLightingData=true;line.sharedMaterial=material;line.positionCount=count;
            line.startWidth=line.endWidth=width;line.numCapVertices=3;
            return line;
        }
        Transform Ball(string label,U size,Material material)
        {
            var go=GameObject.CreatePrimitive(PrimitiveType.Sphere);
            go.name=label;go.transform.SetParent(transform,false);
            Destroy(go.GetComponent<Collider>());
            go.transform.localScale=size;go.GetComponent<Renderer>().sharedMaterial=material;
            return go.transform;
        }
        void Awake()
        {
            ground=Line("Groundline",Rope,.031f,8);
            for(int i=0;i<6;i++)
            {
                leads[i]=Line("Gangion "+(i+1),Cord,.009f,21);
                hooks[i]=Line("Circle hook",Steel,.009f,18);
                bait[i]=Ball("Cut bait",new U(.087f,.052f,.047f),Flesh);
                stops[i]=Ball("Swivel",new U(.055f,.052f,.118f),Brass);
            }
            for(int i=0;i<Fish.Length;i++)bones[i]=Fish[i].bones;
            if(!Embedded)StartSet();
        }
        void StartSet()
        {
            watch?.Gear.Finish();
            watch=new BottomWatch();
            last=selected=-1;accumulator=0;paused=false;
            for(int i=0;i<6;i++)baitSeen[i]=true;
            Splash.Stop();Motor.volume=0;
            watch.Step();Display();
        }
        void OnDestroy()=>watch?.Gear.Finish();
        void Control(Act act)
        {
            if(watch.Gear.Stage==Stage.Haul&&watch.Send(act))watch.Auto=false;
        }
        void Update()
        {
            if(Embedded)return;
            var k=Keyboard.current;
            if(k!=null)
            {
#if UNITY_EDITOR
                if(k.f7Key.wasPressedThisFrame)GameViewEvidence.Toggle(Observer,"underwater",()=>watch.Gear);
#endif
                if(k.rKey.wasPressedThisFrame)StartSet();
                if(k.spaceKey.wasPressedThisFrame)paused=!paused;
                if(k.tabKey.wasPressedThisFrame)selected=selected<0?0:selected==0?1:selected==1?5:-1;
                if(k.aKey.wasPressedThisFrame)watch.Auto=true;
                if(!paused)
                {
                    if(k.bKey.wasPressedThisFrame)Control(Act.Brake);
                    if(k.digit1Key.wasPressedThisFrame)Control(Act.Slow);
                    if(k.digit2Key.wasPressedThisFrame)Control(Act.Run);
                    if(k.digit4Key.wasPressedThisFrame)Control(Act.Ease);
                }
            }
            var s=watch.Gear;
            if(paused||s.Stage==Stage.Done)
            {
                Motor.volume=0;Splash.Pause();return;
            }
            Splash.UnPause();
            accumulator+=Mathf.Min(.18f,Time.deltaTime)*(k!=null&&k.leftShiftKey.isPressed ? .32f : 1f);
            while(accumulator>=Set.Dt&&s.Stage!=Stage.Done)
            {
                watch.Step();accumulator-=Set.Dt;
            }
            Display();
        }
        void Display()
        {
            var s=watch.Gear;
            int focus=selected>=0?selected:s.Tick<403?0:s.Tick<695?1:s.Tick<1100?5:s.Next<2?1:5;
            if(s.Hooks[focus].Place!=Place.Sea)focus=Mathf.Clamp(s.Next,0,5);
            Motor.volume=.31f*Mathf.Clamp01(Mathf.Abs(s.Feed));
            Motor.pitch=.53f+Mathf.Abs(s.Feed)*.18f;
            RenderGear(s,focus,null);
            Aim(s,focus);
        }

        // Embedded mode reads the live server hooks. Never create another BottomWatch.
        internal void RenderGear(Set s,int focus,Transform sling)
        {
            int n=0;
            ground.positionCount=8;
            ground.SetPosition(n++,s.Stage==Stage.Soak?World(s.Hooks[0].P)-U.forward*6:World(s.Hull.World(Set.Guide)));
            for(int i=0;i<6;i++)
            {
                var h=s.Hooks[i];bool wet=h.Place==Place.Sea;
                leads[i].enabled=hooks[i].enabled=wet;
                bait[i].gameObject.SetActive(wet&&h.Bait);stops[i].gameObject.SetActive(wet);
                if(!wet)continue;
                if(!Embedded&&baitSeen[i]&&!h.Bait&&focus==i)Splash.PlayOneShot(Bite,.44f);
                baitSeen[i]=h.Bait;
                var knot=stops[i].position=World(h.P);
                ground.SetPosition(n++,knot);
                var mouth=World(h.Branch.Eye);
                if(Embedded&&h==s.Current)
                    mouth=U.Lerp(World(HaulView.Jaw(s,h)),Landing(sling,h),Transfer(s,h));
                var eye=mouth+new U(-.052f,.033f,.014f);
                var d=eye-knot;
                var bow=U.Cross(d,U.down).normalized*.414f-U.up*.155f;
                float slack=Mathf.Sqrt(Mathf.Max(0,Gangion.Length*Gangion.Length-d.sqrMagnitude));
                for(int j=0;j<=20;j++)
                {
                    float f=j*.05f;
                    U p=knot+f*d+bow*(Mathf.Sin(f*Mathf.PI)*slack);
                    p.y=Mathf.Max(.012f-BottomWatch.Depth,p.y);
                    leads[i].SetPosition(j,p);
                }
                hooks[i].SetPosition(0,eye);
                for(int j=0;j<=16;j++)
                {
                    float u=Mathf.PI+j*.245f;
                    hooks[i].SetPosition(j+1,mouth+new U(-.018f+.034f*Mathf.Cos(u),-.019f+.032f*Mathf.Sin(u),.014f));
                }
                bait[i].position=mouth+new U(-.009f,-.019f,.017f);
            }
            ground.positionCount=n;ground.enabled=!Embedded&&n>1;
            for(int i=0;i<Fish.Length;i++)
            {
                var h=s.Hooks[specimens[i]];var pose=BottomWatch.See(h);
                if(h.Id==3&&h.Reserved)
                {
                    var branch=h.Branch;
                    pose.Visible=true;pose.Mouth=branch.Eye;pose.Yaw=branch.Yaw;
                    pose.Pitch=branch.Pitch;pose.Bank=branch.Bank;pose.Jaw=branch.Open;
                    pose.Beat=branch.Effort;pose.Phase=branch.Phase;
                }
                bool landed=Embedded&&(h.Cargo==Cargo.Cradle||h.Cargo==Cargo.Tray||
                    h==s.Current&&s.Stage==Stage.Rail&&h.Reserved);
                if(landed)
                {
                    pose.Visible=true;
                    pose.Beat=.34f;pose.Phase=s.Tick*.21f;
                }
                Fish[i].enabled=pose.Visible;
                if(!pose.Visible)continue;
                var root=Fish[i].transform;
                var at=World(pose.Mouth);
                var rotation=Turn(U.up,pose.Yaw)*Turn(U.forward,pose.Pitch)*Turn(U.right,pose.Bank);
                if(Embedded)
                {
                    float blend=landed?1:Transfer(s,h);
                    if(h.Reserved&&h==s.Current)
                    {
                        at=World(HaulView.Jaw(s,h));
                        rotation=Quaternion.Slerp(rotation,sling.rotation*Quaternion.Euler(0,90,0)*
                            Turn(U.forward,pose.Pitch)*Turn(U.right,pose.Bank),HaulView.Alongside(s,h));
                    }
                    at=U.Lerp(at,Landing(sling,h),blend);
                    rotation=Quaternion.Slerp(rotation,sling.rotation*Quaternion.Euler(0,90,0),blend);
                }
                root.SetPositionAndRotation(at,rotation);
                root.localScale=U.one*pose.Length;
                Animate(bones[i],pose);
                if(!Embedded&&focus==specimens[i]&&h.Reserved&&h.Branch.Strain>.65f&&!Splash.isPlaying)
                    Splash.PlayOneShot(Kick,.15f);
            }
        }
        internal static void Animate(Transform[] joints,BottomWatch.Pose pose)
        {
            for(int j=0;j<14;j++)
            {
                bool z=((j<8||j==11||j==12)&&pose.Flat)||(j==8&&!pose.Flat)||j==13;
                joints[j].localRotation=Quaternion.AngleAxis(pose.Joint(j),z?U.forward:U.up);
            }
        }
        // Blend hook and jaw together as the last metre comes over the roller.
        static float Transfer(Set s,Hook h)
        {
            if(h!=s.Current)return 0;
            if(s.Stage==Stage.Rail||s.Stage==Stage.Supported)return 1;
            return s.Stage==Stage.Haul?Mathf.SmoothStep(0,1,Mathf.Clamp01(1-s.Left)):0;
        }
        static U Landing(Transform sling,Hook h)
            =>sling.position+U.up*.17f+sling.forward*(h.Id==6?.55f:.35f);

        void Aim(Set s,int focus)
        {
            var item=s.Hooks[focus];var fpose=BottomWatch.See(item);
            var center=World(item.Branch.Eye);
            var target=U.Lerp(center,World(item.P),.18f)+new U(.4f,.055f,0);
            if(fpose.Visible&&!item.Reserved)target+=(World(fpose.Mouth)-center)*.33f;
            if(item.Reserved)target.y-=item.Branch.Lift*fpose.Length*.26f;
            var offset=focus==5?new U(-.26f,1.5f-item.Branch.Lift*.64f,2.06f):new U(.12f,.46f,1.77f);
            var cam=Observer.transform;
            cam.position=last==focus?U.Lerp(cam.position,target+offset,1-Mathf.Exp(-Time.deltaTime*11)):target+offset;
            cam.LookAt(target);last=focus;
        }
        void OnGUI()
        {
            if(watch==null||last<0)return;
            var s=watch.Gear;
            GUI.Box(new Rect(12,12,660,64),
                $"NEEDLE SOUND    /    PRIVATE BOTTOM TEST     {s.Tick*Set.Dt:F1}s    Hook {last+1:00}    {(paused?"PAUSED":s.Stage.ToString())}\n"+
                $"{(watch.Auto?"Automatic":"Manual")}    {s.Drive}     Leader {s.Hooks[last].Branch.Strain:P0}     Guide {s.Load:F0} N     Iced {s.Count(Cargo.Iced)}\n"+
                "Tab camera    Shift slow motion    Space pause    R replay    B brake    1 slow    2 run    4 ease    A auto");
        }
    }
}
