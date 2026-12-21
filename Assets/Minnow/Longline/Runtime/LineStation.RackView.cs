using UnityEngine;
using U=UnityEngine.Vector3;
using Q=UnityEngine.Quaternion;

namespace Minnow.Longline
{
    public sealed partial class LineStation
    {
        readonly Transform[] restingArms=new Transform[7], sleeves=new Transform[14], forearms=new Transform[14],
            palms=new Transform[14], selection=new Transform[16];
        readonly Transform[,] digits=new Transform[14,5];
        readonly int[] lastRackSound=new int[7];
        AudioClip cutSound,metalSound;
        AudioSource rackSound;

        void BuildRackHands()
        {
            rackSound=Audio("Latch",false,.5f,DeckRoot);
            cutSound=Resources.Load<AudioClip>("DeckAudio/Slap0");
            metalSound=Resources.Load<AudioClip>("DeckAudio/Latch");
            for(int i=0;i<16;i++)
            {
                selection[i]=Shape(DeckRoot,U.zero,new U(.035f,.012f,.065f),Yellow);
                selection[i].gameObject.SetActive(false);
                // A strip of dark skin and a paler cut face on every individual chunk.
                Shape(pieces[i],new U(0,-.31f,0),new U(.75f,.2f,.65f),Green);
                Shape(pieces[i],new U(.32f,.04f,0),new U(.22f,.51f,.69f),Light);
            }
            for(int n=2;n<14;n++)
            {
                var palm=palms[n]=Group(DeckRoot,"Crew glove");
                Ball(palm,U.zero,new U(.097f,.065f,.101f),Yellow);
                for(int k=0;k<5;k++)
                    digits[n,k]=Ball(palm,new U((k-1.7f)*.02f,0,k==4?.014f:.055f),new U(.019f,.026f,.068f),Ink);
                sleeves[n]=Ball(DeckRoot,U.zero,U.one,Orange);
                forearms[n]=Ball(DeckRoot,U.zero,U.one,Orange);
            }
        }

        float GestureAge(Hand c)=>Mathf.Max(0,(S.Tick-c.GestureTick)*Set.Dt+
            Mathf.Min(.08f,Time.unscaledTime-snapshotAt));

        void Grip(int id,int j,U grip,float curl,float strength)
        {
            bool self=id==Me;
            int n=id*2+j,side=j==0?-1:1;
            var hand=self?hands[j]:palms[n];
            var wrist=grip+new U(.067f,.021f,side*.069f);
            var aim=Q.LookRotation(grip-wrist,U.up)*Q.Euler(0,0,-side*35);
            if(self)
            {
                hand.position=U.Lerp(hand.position,D(wrist),strength);
                hand.rotation=Q.Slerp(hand.rotation,DeckRoot.rotation*aim,strength);
                Bar(wrists[j],Eyes.transform.TransformPoint(new U(side*.25f,-.35f,.04f)),hand.position,.104f);
            }
            else
            {
                var shoulder=bodies[id].localPosition+new U(0,1.34f,side*.175f);
                var elbow=U.Lerp(shoulder,wrist,.46f)+new U(0,-.13f,side*.05f);
                hand.localPosition=wrist;hand.localRotation=aim;
                Bar(sleeves[n],D(shoulder),D(elbow),.123f);
                Bar(forearms[n],D(elbow),D(wrist),.103f);
            }
            for(int k=0;k<5;k++)
            {
                var digit=self?fingers[j,k]:digits[n,k];
                // Thumb opposes the index finger. The other fingers close in succession.
                float f=Mathf.SmoothStep(0,1,Mathf.Clamp01(curl*1.35f-.1f*k));
                digit.localRotation=k==4?Q.Euler(28+f*24,-side*(36+23*f),side*30):
                    Q.Euler(9+f*(k==0?30:51),4*(k-2),0);
                if(k==4)digit.localPosition=new U(-side*.047f,-.016f,.036f);
            }
        }

        void RackView()
        {
            var s=S;
            for(int i=0;i<16;i++)
            {
                bool show=i<s.Hooks.Length&&s.CanWork(i)&&nearRail&&!under&&!tracking&&
                    (s.Stage==Stage.Rack||s.Stage==Stage.Done||Working);
                selection[i].gameObject.SetActive(show&&(slot==i||s.Hooks[i].Claim!=0||s.Hooks[i].Step==Set.Shallow));
                if(!selection[i].gameObject.activeSelf)continue;
                var h=s.Hooks[i];
                selection[i].localPosition=U3(s.Slot(i))+new U(.049f,.015f,0);
                selection[i].GetComponent<Renderer>().sharedMaterial=h.Step==Set.Shallow||h.Step==Set.Wrapped?Orange:h.Claim!=0?Green:Yellow;
            }
            for(int id=1;id<=6;id++)
            {
                var c=s.Crew[id];
                float age=GestureAge(c);
                int i=c.Target>0?c.Target-1:c.GestureSlot;
                bool parking=c.Target==0&&c.Gesture==Act.Park&&age<.42f;
                bool active=c.Online&&!c.Swim&&(c.Target>0||parking)&&s.CanWork(i)&&
                    (c.Target>0||s.Hooks[i].Claim==0);
                bool marker=c.Online&&s.Handler==id&&id!=Me;
                bool other=(active||marker)&&id!=Me;
                restingArms[id].gameObject.SetActive(!other);
                for(int n=id*2;n<id*2+2;n++)
                {
                    palms[n].gameObject.SetActive(other);
                    sleeves[n].gameObject.SetActive(other);forearms[n].gameObject.SetActive(other);
                }
                if(marker)
                {
                    var grip=U3(s.GripPoint(id))+U.up*.06f;
                    Grip(id,0,grip-U.forward*.12f,1,1);
                    Grip(id,1,grip+U.forward*.12f,1,1);
                    continue;
                }
                if(!active)continue;
                if(c.GestureTick!=lastRackSound[id]&&age<.25f&&Set.RackAction(c.Gesture))
                {
                    lastRackSound[id]=c.GestureTick;
                    var clip=c.Gesture==Act.Take||c.Gesture==Act.Pierce?cutSound:metalSound;
                    if(clip)rackSound.PlayOneShot(clip,c.Gesture==Act.Park?.72f:.34f);
                }
                var h=s.Hooks[i];
                float f=Mathf.SmoothStep(0,1,Mathf.Clamp01(age/.31f));
                var home=U3(s.Slot(i));
                if(h.Place==Place.Returned)home+=new U(-.15f,.06f,0);
                var lifted=U3(s.Slot(i))+new U(.24f,.192f,0);
                lifted.z=Mathf.Lerp(lifted.z,c.Pos.Z,.48f);
                float raise=parking?1-f:h.Step==Set.PickedBait?0:c.Gesture==Act.Lift||c.Gesture==Act.Reseat?f:1;
                var basePoint=U.Lerp(home,lifted,raise);
                float twist=h.Step==Set.Wrapped?f:c.Gesture==Act.Untwist?1-f:0;
                bool manual=id==Me&&!glide&&script==null;
                if(manual&&h.Step==Set.Seated)basePoint.z+=Mathf.Clamp(drift/85,-1,1)*.07f;
                basePoint.z+=.105f*twist;
                var tip=basePoint+new U(0,.052f,.044f);
                var seated=basePoint+new U(0,.023f,.031f);
                var approach=lifted+new U(.016f,.083f,-.031f);
                var tray=new U(-1.94f,.965f,5.145f+.062f*(i%4));
                var bait=seated;
                switch(h.Step)
                {
                    case Set.PickedBait:bait=U.Lerp(tray,approach,f)+U.up*(.096f*Mathf.Sin(f*Mathf.PI));break;
                    case Set.Raised:bait=manual?U.Lerp(approach,tip,across/55):approach;break;
                    case Set.Pierced:
                        bait=manual?U.Lerp(tip,seated,down/45):c.Gesture==Act.Reseat?tip:U.Lerp(approach,tip,f);
                        break;
                    case Set.Seated:if(c.Gesture==Act.Seat&&!manual)bait=U.Lerp(tip,seated,f);break;
                    case Set.Shallow:bait=tip;break;
                }
                hooks[i].position=D(basePoint);pieces[i].position=D(bait);
                pieces[i].gameObject.SetActive(true);
                if(id==Me&&(under||tracking))continue;
                float strength=parking?1-Mathf.SmoothStep(0,1,Mathf.Clamp01((age-.28f)/.14f)):c.Gesture==Act.Take?f:1;
                Grip(id,0,basePoint+U.up*.087f,h.Step==Set.PickedBait?.13f:1,strength);
                Grip(id,1,bait+U.forward*.012f,h.Step==Set.Seated||parking?.23f:.95f,strength);
            }
            for(int i=0;i<s.Hooks.Length;i++)
            {
                if(!s.CanWork(i))continue;
                var h=s.Hooks[i];
                var eye=hooks[i].position+DeckRoot.up*.113f;
                var tail=D(U3(s.Slot(i))+new U(-.15f,.005f,0));
                if(h.Step==Set.Wrapped)
                {
                    var bend=U.Lerp(eye,tail,.45f)+DeckRoot.forward*(i==s.Hooks.Length-1?-.17f:.17f);
                    Span(eye,bend,.026f,.006f);Span(bend,tail,.022f,.006f);
                }
                else Span(eye,tail,h.Claim==0?.041f:.018f,.005f);
            }
        }
    }
}
