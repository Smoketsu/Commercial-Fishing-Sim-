using UnityEngine;
using UnityEngine.InputSystem;
using U=UnityEngine.Vector3;
using Q=UnityEngine.Quaternion;
using V=System.Numerics.Vector3;

namespace Minnow.Longline
{
    public sealed partial class LineStation
    {
        readonly Transform[] wraps=new Transform[11];
        Transform dial,selector,requestTab,bridgeTab;
        AudioSource friction;
        Gamepad responding;
        bool rumble;
        float dialPos,cross,blow,pressure,snapshotAt,stopUntil;
        static readonly U Roller=new U(-3.53f,1.339f,5.22f);
        static readonly U Drum=new U(-2.69f,1.22f,5.22f);
        void MountHauler()
        {
            var mount=Group(DeckRoot,"S1 / Line load");
            mount.localPosition=new U(-1.86f,1.265f,5.67f);
            // Face the operator on the inboard side of the rack.
            mount.localRotation=Q.LookRotation(new U(-.86f,-.42f,.61f),U.up);
            Shape(DeckRoot,new U(-1.914f,1.074f,5.708f),new U(.045f,.34f,.045f),Metal);
            Transform Disc(float radius,float z,Material paint)
            {
                var d=Shape(mount,U.forward*z,new U(2*radius,.015f,2*radius),paint,PrimitiveType.Cylinder);
                d.localRotation=Q.Euler(90,0,0);return d;
            }
            Disc(.153f,0,Ink);Disc(.144f,-.012f,Metal);Disc(.128f,-.024f,Light);
            for(int j=0;j<=26;j++)
            {
                var a=Q.Euler(0,0,121.5f-243f*j/26);
                Shape(mount,a*new U(0,.105f,-.035f),new U(.005f,j%2==0?.029f:.015f,.005f),j>20?Orange:Ink).localRotation=a;
            }
            dial=Group(mount,"Guide force");
            Shape(dial,new U(0,.051f,-.043f),new U(.012f,.112f,.008f),Orange);
            Disc(.016f,-.049f,Ink);
            var point=U3(Set.Selector);
            Shape(DeckRoot,point,new U(.14f,.18f,.18f),Ink);
            selector=Group(DeckRoot,"Hydraulic priority");
            selector.localPosition=point+U.right*.085f;
            Shape(selector,U.up*.045f,new U(.025f,.13f,.031f),Yellow);
            requestTab=Shape(DeckRoot,new U(-1.625f,1.31f,4.88f),new U(.045f,.17f,.075f),Orange);
            bridgeTab=Shape(DeckRoot,new U(-.85f,1.986f,14.95f),new U(.16f,.052f,.038f),Orange);
            for(int i=0;i<wraps.Length;i++)wraps[i]=Shape(DeckRoot,U.zero,U.one,i%2==0?Ink:Light);
            friction=Audio("Rigging",true,0,wheel);
        }
        void Silence()
        {
            if(responding!=null&&responding.added)responding.SetMotorSpeeds(0,0);
            responding=null;stopUntil=0;
            if(motor)motor.volume=0;
            if(friction)friction.volume=0;
        }
        void OnDisable()=>Silence();
        void OnApplicationFocus(bool focus){if(!focus)Silence();}
        void DriveInstruments(Set s,float blend)
        {
            bool fresh=Application.isFocused&&Time.unscaledTime-snapshotAt<.36f;
            bool haul=s.Recovering||s.Stage==Stage.Haul||s.PhysicalDeployment&&s.Stage==Stage.Setting;
            var m=s.Meter;
            float target=haul?m.Dial:Mathf.Clamp01(s.Load/8000);
            dialPos=Mathf.Lerp(dialPos,target,blend);
            cross=Mathf.Lerp(cross,haul?m.Deflection:0,blend);
            blow=Mathf.Lerp(blow,haul&&fresh?m.Knock:0,blend);
            pressure=Mathf.Lerp(pressure,haul?m.Pressure:0,blend);
            dial.localRotation=Q.Euler(0,0,121.5f-243f*dialPos);
            loadNeedle.localRotation=Q.Euler(0,0,111-222*dialPos);
            selector.localRotation=Q.Euler(s.Priority?43:-43,0,0);
            requestTab.gameObject.SetActive(fresh&&s.Requesting);bridgeTab.gameObject.SetActive(fresh&&s.Requesting);
            bool brake=s.Drive==Drive.Brake;
            lever.localRotation=Q.Euler(brake?0:s.Drive==Drive.Ease?-41:35-pressure*6+blow*4,0,0);
            lever.localPosition=new U(-1.58f,1.22f,4.69f+.014f*cross);
            motor.volume=Mathf.MoveTowards(motor.volume,brake?0:m.Motor(s.Feed),Time.deltaTime*4);
            motor.pitch=Mathf.Lerp(motor.pitch,m.Pitch(s.Feed),blend);
            friction.volume=Mathf.Lerp(friction.volume,m.Rope(s.Feed),blend);
            friction.pitch=.72f+.22f*pressure;
            var pad=Gamepad.current;
            bool hit=s.Snagged&&brake&&Time.unscaledTime<stopUntil;
            bool operating=rumble&&fresh&&pad!=null&&haul&&nearRail&&
                (hit||!brake&&s.Driver==Me&&Mathf.Abs(s.Feed)>.001f);
            if(responding!=null&&(!operating||responding!=pad))
            {
                if(responding.added)responding.SetMotorSpeeds(0,0);
                responding=null;
            }
            if(operating)
            {
                responding=pad;
                if(hit)pad.SetMotorSpeeds(.43f,.58f);
                else pad.SetMotorSpeeds(.34f*pressure,.48f*blow+.11f*Mathf.Abs(cross));
            }
            if(!fresh)Silence();
        }
        U RopePoint(float f,float sag)
        {
            if(f<=1)return U.Lerp(Roller+U.forward*(.117f*cross),Drum+U.up*.224f,f)
                +new U(0,-4*sag*f*(1-f),.038f*Mathf.Sin(f*Mathf.PI)*cross);
            if(f<1.34f)
            {
                float a=(f-1)*Mathf.PI/.68f;
                return Drum+.221f*new U(Mathf.Sin(a),Mathf.Cos(a),0);
            }
            float t=(f-1.34f)/.66f;
            return U.Lerp(Drum+U.right*.221f,new U(-2.21f,1.02f,4.716f),t)-U.up*(.052f*Mathf.Sin(t*Mathf.PI));
        }
        void RunningLine(bool rigged)
        {
            foreach(var tr in wraps)tr.gameObject.SetActive(rigged);
            if(!rigged)return;
            float sag=S.Stage==Stage.Haul?S.Meter.Sag(S.Slack):.047f;
            for(int half=0;half<2;half++)
            {
                var l=cables[lines++];l.enabled=true;l.widthMultiplier=.043f;
                for(int j=0;j<=8;j++)l.SetPosition(j,D(RopePoint(half+j/8f,sag)));
            }
            for(int j=0;j<wraps.Length;j++)
            {
                float u=Mathf.Repeat(travel/.84f+j*2f/wraps.Length,2);
                Bar(wraps[j],D(RopePoint(u,sag)),D(RopePoint(Mathf.Min(u+.038f,2),sag)),.046f);
            }
        }
        void HaulerPanel()
        {
            var s=S;
            if(s.Stage!=Stage.Haul||s.Overboard!=0)return;
            bool selectorHere=Set.InReach(Self.Pos,Set.Selector);
            if(!nearRail&&!selectorHere&&s.Pilot!=Me&&!s.Requesting)return;
            string drive=s.Boost?"Priority  3/3":s.Priority&&s.Drive==Drive.Run?"Limited  2/3":
                s.Priority?"Priority ready":s.Drive>=Drive.Slow?"Steady  2/3":"Steady";
            string control=selectorHere?"H pump   /   ":"";
            var box=new Rect(18,view.Guarded?250:178,390,78);
            if(Time.unscaledTime-snapshotAt>=.36f)
            {GUI.Box(box,"Waiting for a fresh hauler reading");return;}
            GUI.Box(box,$"{s.ReadLine()}    /    {s.Meter.LoadN*.001f:F2} kN\n"+
                $"{s.Feed:+0.00;-0.00;0.00} m/s     {drive}     Side {s.Side:P0}\n"+
                $"{control}MMB call hold    /    F8 rumble {(rumble?"on":"off")}");
        }
    }
}
