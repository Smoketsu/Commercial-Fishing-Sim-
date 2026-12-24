using Unity.Netcode;
using UnityEngine;
using UnityEngine.InputSystem;

namespace Minnow
{
    // The tuning as the host sends it. Complete every time, so a lost one needs no repair.
    public struct TuneImage : INetworkSerializeByMemcpy
    {
        public int Tick,Epoch;          // Host tick when it was sent, and the trial it belongs to.
        public Tuning State;            // See Tuning in Core.
    }

    // Tuning the engine on this screen: the mouse on the valves, the two gauges, sounds and smoke. Core/Tuning.cs holds the rules.
    public sealed partial class SeaTrial
    {
        const float ValveTurn=.033f;    // How far a valve goes for one degree that the view would have turned.
        const float PuffTime=1.6f;      // Seconds that the smoke of a backfire stays.
        const int Puffs=7;              // Soft balls of smoke.
        TuneImage tuneSeen;             // Last state this screen received.
        Tuning tuneShared;              // Host only. The state at the last send.
        bool tuning;                    // This player has hands on the valves.
        readonly float[] valves=new float[2]; // Where this player has them, -1 to 1. Kept here so that they follow the mouse without delay.
        float tuneClock;                // Fishing.Hold.Clock, smooth between two updates.
        float bangAt=-9;                // Unscaled time in seconds of the last backfire.
        Texture2D tuneGauge,tuneWheel;  // See TuneDial. Baked at the first use.
        Transform puffs;                // Parent of the smoke. Built at the first backfire.
        Material soot;

        // What this player knows, or nothing when it belongs to an earlier trip.
        Tuning TuneNow=>tuneSeen.Tick!=0 && tuneSeen.Epoch==latest.Epoch?tuneSeen.State:default;
        int MyPlace {get{for(int i=0;i<6;i++)if(latest.At(i).Id==Me)return i+1;return 0;}} // Own crew place, 1 to 6.

        void DropTuneView()
        {
            if(puffs)Destroy(puffs.gameObject);
            if(soot)Destroy(soot);
            bangAt=-9;                  // Its smoke stays behind with the boat it came from.
        }
        void RemoveTuning()
        {
            DropTuneView();tuneSeen=default;tuneShared=default;tuning=false;
            if(tuneGauge)Destroy(tuneGauge);
            if(tuneWheel)Destroy(tuneWheel);
        }

        // Host, once per tick.
        void ShareTuning()
        {
            var e=sim.Valves;
            bool news=tuneSeen.Epoch!=epoch || e.First!=tuneShared.First || e.Second!=tuneShared.Second || e.Bangs!=tuneShared.Bangs;
            if(!Sailing || !news && tick%(e.First!=0?5:50)!=3)return; // Ten times a second while somebody tunes, or else once.
            tuneShared=e;
            var next=new TuneImage{Tick=tick,Epoch=epoch,State=e};
            ReadTuning(next);
            if(net.ConnectedClientsIds.Count>1)local.TuneRpc(next);
        }
        public void ReadTuning(TuneImage next)
        {
            if(next.Tick<=tuneSeen.Tick || next.Epoch<latest.Epoch)return;
            bool first=tuneSeen.Tick==0 || tuneSeen.Epoch!=next.Epoch; // Joined, or a new trip: what happened before is not news.
            var was=tuneSeen.State;tuneSeen=next;
            if(first || !presenceActive)return;
            if(next.State.Bangs!=was.Bangs){bangAt=Time.unscaledTime;Spot("Thud",Deck.Hatch,1,Bus.Machinery,"Backfire!");}
            if(next.State.Tune==Tuning.Full && was.Tune<Tuning.Full && next.State.First!=0)Spot("Latch",Deck.Hatch,.7f,Bus.Machinery,"Engine tuned, full speed");
        }

        // Whether this player could tune the engine now.
        bool CanTune(Sailor s)
        {
            var p=latest.Panel;var water=latest.Risk.Water;
            if(latest.Hatch==0 || p.Blocked!=0 || water.Total!=0 || water.Holes!=0 || !Danger.AtLocker(s.Pos) || !RepairFree(s))return false;
            return TuneNow.Second==0 || TuneNow.Has(MyPlace);
        }
        // Every frame. True while the valves have the mouse, so the view stays on the engine.
        bool TuneInput(Sailor self,Keyboard k,Mouse mouse)
        {
            if(mouse==null || clearing){tuning=false;return false;}
            if(!tuning)
            {
                if(!k.bKey.wasPressedThisFrame || !CanTune(self))return false;
                tuning=true;valves[0]=TuneNow.Valve(0);valves[1]=TuneNow.Valve(1);
                return true;
            }
            bool leave=k.bKey.wasPressedThisFrame || k.eKey.wasPressedThisFrame || k.gKey.wasPressedThisFrame || k.spaceKey.wasPressedThisFrame ||
                k.wKey.isPressed || k.aKey.isPressed || k.sKey.isPressed || k.dKey.isPressed;
            if(leave || !CanTune(self)){tuning=false;return leave;}
            var turn=mouse.delta.ReadValue()*(sensitivity*ValveTurn);
            var e=TuneNow;
            if(!e.Has(MyPlace) || e.Second==0){valves[0]=Mathf.Clamp(valves[0]+turn.x,-1,1);valves[1]=Mathf.Clamp(valves[1]+turn.y,-1,1);}
            else {int mine=e.Turns(MyPlace,0)?0:1;valves[mine]=Mathf.Clamp(valves[mine]+turn.x,-1,1);valves[1-mine]=e.Valve(1-mine);}
            FaceService();
            return true;
        }
        // Eases the view onto the open engine.
        void FaceService()
        {
            var to=Quaternion.Inverse(view.hull.rotation)*(service.Root.TransformPoint(0,.026f,0)-eyes.transform.position);
            float flat=new Vector2(to.x,to.z).magnitude,ease=1-Mathf.Exp(-9*Time.deltaTime); // Metres away on the level, and share of the way this frame.
            if(flat>.15f)yaw=Mathf.Repeat(Mathf.LerpAngle(yaw,Mathf.Atan2(to.x,to.z)*Mathf.Rad2Deg,ease),360);
            pitch=Mathf.Lerp(pitch,Mathf.Clamp(Mathf.Atan2(-to.y,flat)*Mathf.Rad2Deg,-83,83),ease);
        }
        // hint: the prompt so far.
        string TuneHint(Sailor self,string hint)
        {
            if(tuning)return (TuneNow.Second!=0 && TuneNow.Has(MyPlace)?"Keep your needle green with the mouse":"Keep both needles green with the mouse")+"     B  Leave";
            if(!CanTune(self) || latest.Fishing.Busy(Me))return hint;
            if(Deck.Big && PromptLine.HasKeys(PromptLine.Read(hint)))return hint+"     B  Tune the engine"; // The Northbound's breaker is there too.
            return "B  Tune the engine"+(Deck.Big?"":"     E  Close hatch");
        }
        // The two gauges and valves. w, h: screen size in readout units.
        void TuneHud(float w,float h)
        {
            if(!tuning)return;
            if(!tuneGauge){tuneGauge=BakeDial(TuneDial.Size,TuneDial.Size,TuneDial.Gauge);tuneWheel=BakeDial(TuneDial.Wheel,TuneDial.Wheel,TuneDial.Valve);}
            var e=TuneNow;bool pair=e.Second!=0 && e.Has(MyPlace);
            float clock=latest.Fishing.Hold.Clock;
            tuneClock=Mathf.Clamp(tuneClock+Time.unscaledDeltaTime/Motor.Dt,clock,clock+2);
            for(int n=0;n<2;n++)
            {
                bool mine=!pair || e.Turns(MyPlace,n);
                float x=w/2+(n==0?-105:105),y=h/2-95;         // Middle of this gauge.
                float needle=Tuning.Needle(n,valves[n],tuneClock);
                if(Mathf.Abs(needle)>Tuning.Red)x+=2*Mathf.Sin(Time.unscaledTime*70); // It rattles in the red.
                GUI.color=mine?Color.white:new Color(1,1,1,.55f);
                GUI.DrawTexture(new Rect(x-TuneDial.Size/2f,y-TuneDial.Size/2f,TuneDial.Size,TuneDial.Size),tuneGauge);
                Spun(x,y,needle*TuneDial.Turn-90,new Rect(-8,-FightDial.NeedleHeight/2f,FightDial.NeedleWidth,FightDial.NeedleHeight),dialNeedle); // Its art points right.
                float low=y+138;                               // Middle of its valve.
                Spun(x,low,valves[n]*270,new Rect(-TuneDial.Wheel/2f,-TuneDial.Wheel/2f,TuneDial.Wheel,TuneDial.Wheel),tuneWheel);
                if(mine)                                       // Two arrows show which way the mouse turns it.
                    for(int side=0;side<2;side++)
                        Spun(x,low,(n==1 && !pair?-90:0)+180*side,new Rect(52,-FightDial.ArrowHeight*.25f,FightDial.ArrowWidth*.5f,FightDial.ArrowHeight*.5f),brightArrow);
                else Centred(NameOf(latest.At((n==0?e.First:e.Second)-1).Id),x,low+64,16);
                GUI.color=Color.white;
            }
            Tile(w/2-110,h/2+128,220,40,$"Speed +{Mathf.RoundToInt(SpeedGain(e.Boost)*100)}%",e.Tune==Tuning.Full?seaGlass:honey,DeckIcon.None,19,e.Share);
        }
        // Water pushes back with the square of the speed, so push turns into about half as much speed. boost: what the push is multiplied by.
        static float SpeedGain(float boost)=>Mathf.Sqrt(boost)-1;
        // Draws art turned by angle, degrees clockwise, about the point x, y. at: its place from that point, before the turn.
        static void Spun(float x,float y,float angle,Rect at,Texture art)
        {
            var old=GUI.matrix;
            GUI.matrix=old*Matrix4x4.TRS(new Vector3(x,y,0),Quaternion.Euler(0,0,angle),Vector3.one);
            GUI.DrawTexture(at,art);
            GUI.matrix=old;
        }

        // Every frame at sea, after the crew are posed: hands on the engine, and black smoke after a backfire.
        void ShowTuning()
        {
            var e=TuneNow;
            for(int i=0;i<6;i++)
                if(e.Has(i+1) && display.At(i).Mode==Mode.Deck && (display.At(i).Id!=Me || exterior))
                    for(int side=0;side<2;side++)view.Reach(i,side,view.sailors[i].TransformPoint(side*.3f-.15f,.8f+.05f*Mathf.Sin(Time.time*6+side*3),.45f));
            float age=(Time.unscaledTime-bangAt)/PuffTime;     // 0 to 1 through the smoke.
            if(age>=1){if(puffs)puffs.gameObject.SetActive(false);return;}
            if(!puffs)
            {
                soot=new Material(Resources.Load<Shader>("Vices/BackfireSmoke")){name="Soot"};
                puffs=NetRigView.Group(view.hull,"Backfire",Vector3.zero);
                var place=new MaterialPropertyBlock();         // Gives every ball its own curls.
                for(int i=0;i<Puffs;i++)
                {
                    place.SetFloat("_Place",i);
                    NetRigView.Part(puffs,PrimitiveType.Quad,soot,Vector3.zero,Vector3.one).GetComponent<Renderer>().SetPropertyBlock(place);
                }
            }
            var foam=ocean.contact?ocean.contact.Foam:null;    // The boat's white water, which already has the daylight worked out.
            if(foam)
            {
                var day=foam.GetVector("_FoamLight");         // Colour, and in w the fog.
                float share=Deck.Big?.3f:1;                    // The bigger boats' engine rooms get little of it.
                soot.SetVector("_FoamLight",new Vector4(day.x*share,day.y*share,day.z*share,day.w));
            }
            soot.SetFloat("_Age",age);
            var from=Deck.Hatch.U()+Deck.Pick(new Vector3(0,.1f,0),new Vector3(0,1,-.2f),new Vector3(.75f,1.2f,0)); // At the engine's panel: in the deck, or upright in front of the eyes.
            float climb=Deck.Pick(1.1f,.6f,.5f);              // Metres it rises. The bigger boats have a deck above it.
            puffs.gameObject.SetActive(true);
            for(int i=0;i<Puffs;i++)
            {
                float a=i*2.4f,out_=.1f+.5f*age;               // Way it drifts, and metres from the middle.
                var ball=puffs.GetChild(i);
                ball.localPosition=from+new Vector3(Mathf.Sin(a)*out_,climb*(1+.1f*i)*Mathf.Sqrt(age),Mathf.Cos(a)*out_*(Deck.Big?.4f:1)); // It bursts out and then slows.
                ball.rotation=eyes.transform.rotation;
                ball.localScale=Vector3.one*((.3f+.65f*Mathf.Sqrt(age))*(.8f+.06f*i));
            }
        }
        void HideTuning(){if(puffs)puffs.gameObject.SetActive(false);}
    }
}
