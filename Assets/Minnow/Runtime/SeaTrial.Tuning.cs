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

    // Tuning the engine on this screen: the notes that come down the road, the buttons, the revs and the smoke. Core/Tuning.cs holds
    // the rules and Core/EngineBeat.cs the notes.
    public sealed partial class SeaTrial
    {
        const float Ahead=80;           // Ticks before its time that a note appears at the far end of the road.
        const int GiveUp=8;             // Bad notes in a row after which the player lets go.
        const float Settle=1;           // Seconds without a tap, after the game ends by itself, until A, S and D walk again and F takes a tote: they may still be hitting notes.
        const float Finish=1.2f;        // Seconds that she revs when the tune is perfect and the game ends.
        const float PuffTime=1.6f;      // Seconds that the smoke of a backfire stays.
        const int Puffs=7;              // Soft balls of smoke.
        TuneImage tuneSeen;             // Last state this screen received.
        Tuning tuneShared;              // Host only. The state at the last send.
        bool tuning;                    // This player is at it.
        float settled=-9;               // Unscaled time in seconds when those keys walk again.
        TuneHands hands;                // What this player has hit and missed.
        float tuneClock;                // Place in the notes: Fishing.Hold.Clock in ticks, but smooth.
        int heard;                      // Last beat that was heard here.
        AudioSource revs;               // The engine revving, a loop that is silent until a good note.
        float revving,revUntil=-9;      // How far she is revved up, 0 to 1, and until when she climbs, unscaled time in seconds.
        readonly float[] tappedAt={-9,-9,-9,-9},struckAt={-9,-9,-9,-9}; // Unscaled time in seconds of the last press and hit in each lane.
        float slipAt=-9;                // The same of the last bad note.
        float bangAt=-9;                // Unscaled time in seconds of the last backfire.
        Vector3 bangFrom,bangWay;       // Where its smoke starts, in the boat's own metres, and the way it spreads.
        Texture2D tuneGauge,tuneRoad,tuneRing; // See TuneDial. Baked at the first use.
        readonly Texture2D[] tuneWheels=new Texture2D[EngineBeat.Lanes]; // The notes of each lane.
        float bangPale;                 // Its brightness on the screen, 0 to 1. 0 is black soot, as light as the day makes it.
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
            foreach(var art in tuneWheels)if(art)Destroy(art);
            if(tuneGauge){Destroy(tuneGauge);Destroy(tuneRoad);Destroy(tuneRing);}
            if(revs)Destroy(revs.gameObject);
            revving=0;tuneGauge=null;
        }

        // Host, once per tick.
        void ShareTuning()
        {
            var e=sim.Valves;
            bool news=tuneSeen.Epoch!=epoch || e.First!=tuneShared.First || e.Second!=tuneShared.Second || e.Bangs!=tuneShared.Bangs || e.Done!=tuneShared.Done;
            if(!Sailing || !news && tick%(e.First!=0?10:50)!=3)return; // Five times a second while somebody tunes, or else once.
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
            if(next.State.Bangs!=was.Bangs){bangAt=Time.unscaledTime;PlaceSmoke();Spot("Thud",Deck.Hatch,1,Bus.Machinery,"Backfire!");}
            if(!tuning && next.State.Tune>was.Tune)Rev();            // Somebody else hit a note.
            if(next.State.Done && !was.Done){revUntil=Time.unscaledTime+Finish;Caption("Engine tuned, full speed",3);}
        }

        // In the face of whoever plays on a bigger boat, across their view, so it shows on both sides of the notes. Else at the engine.
        void PlaceSmoke()
        {
            bool face=(tuning || Time.unscaledTime<settled) && Deck.Big;var eye=eyes.transform;
            bangFrom=face?view.hull.InverseTransformPoint(eye.position+eye.forward*.8f):
                EngineFace+Deck.Pick(Vector3.zero,Vector3.zero,new Vector3(.25f,-.05f,.85f)); // The Northbound's starts in front of the engine, whose middle they look at.
            bangWay=face?view.hull.InverseTransformDirection(eye.right):Vector3.right;
            bangPale=face || Deck.Pick(false,false,true)?.55f:0; // Pale where it is seen against a dark engine room, black against white water or the Blue Heron's pale walls.
        }

        // Whether this player has the open engine in front of them, with nothing that comes before its tune.
        bool AtValves(Sailor s)
        {
            var p=latest.Panel;var water=latest.Risk.Water;
            return latest.Hatch!=0 && p.Blocked==0 && water.Total==0 && water.Holes==0 && Danger.AtLocker(s.Pos) && RepairFree(s) && !HarpoonMine;
        }
        // Whether this player could tune the engine now. Not when both places are taken, nor while a perfect tune holds.
        bool CanTune(Sailor s)=>AtValves(s) && !TuneNow.Done && (TuneNow.Second==0 || TuneNow.Has(MyPlace));
        // Every frame. True while this player is at it, so the view stays on the engine.
        bool TuneInput(Sailor self,Keyboard k,Mouse mouse)
        {
            if(clearing){tuning=false;return false;}
            if(!tuning)
            {
                if(Time.unscaledTime<settled && (k.aKey.wasPressedThisFrame || k.sKey.wasPressedThisFrame || k.dKey.wasPressedThisFrame || k.fKey.wasPressedThisFrame))settled=Time.unscaledTime+Settle;
                if(!k.bKey.wasPressedThisFrame || !CanTune(self))return false;
                tuning=true;tuneClock=latest.Fishing.Hold.Clock;hands.Begin(tuneClock);heard=BeatNow;
                return true;
            }
            bool leave=k.bKey.wasPressedThisFrame || k.eKey.wasPressedThisFrame || k.gKey.wasPressedThisFrame || k.spaceKey.wasPressedThisFrame || k.wKey.wasPressedThisFrame;
            if(leave){tuning=false;return true;}
            if(hands.Row>=GiveUp || !CanTune(self)){tuning=false;settled=Time.unscaledTime+Settle;return false;}
            bool slip=hands.Pass(tuneClock)>0;
            for(int lane=0;lane<EngineBeat.Lanes;lane++)
            {
                if(!(lane==0?k.aKey:lane==1?k.sKey:lane==2?k.dKey:k.fKey).wasPressedThisFrame)continue;
                tappedAt[lane]=Time.unscaledTime;
                int step=hands.Press(lane,tuneClock);
                if(step<0)slip=true;
                else{struckAt[lane]=Time.unscaledTime;Rev();}
            }
            if(slip){slipAt=Time.unscaledTime;Spot("Clunk",Deck.Hatch,.4f);}
            FaceService(view.hull.TransformPoint(EngineFace));
            return true;
        }
        int BeatNow=>Mathf.FloorToInt(tuneClock/(EngineBeat.Step*EngineBeat.Beat)); // Beats since the start.
        // She is revved for a moment. The next good note keeps her up there.
        void Rev()=>revUntil=Time.unscaledTime+.16f;
        // Every frame. Moves the notes on, with a soft thump at each beat for whoever plays, and fades the revs in and out.
        void PlayBeat()
        {
            float dt=Time.unscaledDeltaTime,clock=latest.Fishing.Hold.Clock; // Seconds since the last frame, and the host's clock in ticks.
            // The notes run on this screen's own time and are only pulled gently towards the host's, so they never stutter.
            tuneClock+=dt/Motor.Dt;
            float off=clock-tuneClock;                         // Ticks that they are behind.
            tuneClock+=Mathf.Abs(off)>25?off:off*Mathf.Min(1,dt);
            if(heard!=BeatNow){heard=BeatNow;if(tuning)Spot("Thud",Deck.Hatch,.3f);}
            bool up=Time.unscaledTime<revUntil;
            revving=Mathf.MoveTowards(revving,up?1:0,dt/(up?.07f:.4f)); // Up in 0.07 seconds, and down in 0.4.
            if(revving<=0){if(revs && revs.isPlaying)revs.Stop();return;}
            if(!revs){revs=Emitter("Revs",view.hull,Deck.Hatch,18);revs.clip=library["Rev"];revs.loop=true;}
            revs.transform.localPosition=Deck.Hatch.U();
            revs.volume=.8f*revving*Level(Bus.Machinery);
            revs.pitch=(Deck.Big?BigEngine:1)*(.75f+.35f*revving);
            if(!revs.isPlaying)revs.Play();
        }
        // Where the player looks, in the boat's own metres: into the open hatch, or at the front of the engine. The Northbound's stands aft and to port of them.
        static Vector3 EngineFace=>Deck.Hatch.U()+Deck.Pick(new Vector3(0,.1f,0),new Vector3(0,1,-.2f),new Vector3(-1.05f,1.25f,-1.3f));
        // Eases the view onto a point of the open engine. world: that point in the scene.
        void FaceService(Vector3 world)
        {
            var to=Quaternion.Inverse(view.hull.rotation)*(world-eyes.transform.position);
            float flat=new Vector2(to.x,to.z).magnitude,ease=1-Mathf.Exp(-9*Time.deltaTime); // Metres away on the level, and share of the way this frame.
            if(flat>.15f)yaw=Mathf.Repeat(Mathf.LerpAngle(yaw,Mathf.Atan2(to.x,to.z)*Mathf.Rad2Deg,ease),360);
            pitch=Mathf.Lerp(pitch,Mathf.Clamp(Mathf.Atan2(-to.y,flat)*Mathf.Rad2Deg,-83,83),ease);
        }
        // hint: the prompt so far.
        string TuneHint(Sailor self,string hint)
        {
            if(tuning)return "Hit the wheels in time     B  Leave";
            bool done=TuneNow.Done;     // Nothing to do here for now, and the prompt says so.
            if(!(done?AtValves(self):CanTune(self)) || latest.Fishing.Busy(Me))return hint;
            string words=done?"Engine tuned":"B  Tune for more speed";
            if(Deck.Big && PromptLine.HasKeys(PromptLine.Read(hint)))return hint+"     "+words; // The Northbound's breaker is there too.
            return words+(Deck.Big?"":"     E  Close hatch");
        }
        // The road with its notes, the buttons and the gauge. w, h: screen size in readout units.
        void TuneHud(float w,float h)
        {
            if(!tuning)return;
            if(!tuneGauge)
            {
                tuneGauge=BakeDial(TuneDial.Size,TuneDial.Size,TuneDial.Gauge);
                tuneRoad=BakeDial(TuneDial.RoadWide,TuneDial.RoadTall,TuneDial.Road);
                tuneRing=BakeDial(TuneDial.Wheel,TuneDial.Wheel,TuneDial.Ring);
                for(int i=0;i<EngineBeat.Lanes;i++){uint paint=TuneDial.Paint(i);tuneWheels[i]=BakeDial(TuneDial.Wheel,TuneDial.Wheel,(a,b)=>TuneDial.Valve(a,b,paint));}
            }
            float now=Time.unscaledTime,shake=now-slipAt<.25f?4*Mathf.Sin(now*70):0; // Everything shakes after a bad note.
            float x=w/2+shake,y=h/2+165;                       // Middle of the hit line.
            GUI.DrawTexture(new Rect(x-TuneDial.RoadWide/2f,y-TuneDial.Line,TuneDial.RoadWide,TuneDial.RoadTall),tuneRoad);
            for(int lane=0;lane<EngineBeat.Lanes;lane++)
            {
                float hit=now-struckAt[lane],at=x+(lane-1.5f)*TuneDial.Lane; // Seconds since the last hit here, and the middle of the lane.
                uint tint=TuneDial.Paint(lane);                // The ring has its lane's colour, and is white when tapped.
                GUI.color=now-tappedAt[lane]<.12f?Color.white:(Color)new Color32((byte)(tint>>24),(byte)(tint>>16),(byte)(tint>>8),255);
                Lying(at,y,1,0,tuneRing);
                if(hit<.3f){GUI.color=new Color(1,1,1,1-hit/.3f);Lying(at,y,1+hit*2.5f,hit*400,tuneWheels[lane]);} // It flies off.
                GUI.color=Color.white;
                string key="ASDF".Substring(lane,1);
                DrawKey(key,at-DrawKey(key,0,0,24,false)/2,y+44,24,true);
            }
            const int bar=EngineBeat.Step*EngineBeat.Beat;     // Ticks between two beats. Each is a line across the road.
            for(int beat=BeatNow+1;beat*bar<tuneClock+Ahead;beat++)
            {
                float depth=(beat*bar-tuneClock)/Ahead,size=TuneDial.Scale(depth),half=EngineBeat.Lanes*TuneDial.Lane*size/2;
                Solid(x-half,y-TuneDial.Rise(depth)-1.5f*size,half*2,3*size,new Color(1,1,1,.28f));
            }
            int first=hands.Next,last=Mathf.FloorToInt((tuneClock+Ahead)/EngineBeat.Step); // Steps on the road, near and far.
            for(int step=last;step>=first;step--)              // The nearest one on top.
            {
                if(!EngineBeat.Hit(step))continue;
                float depth=(step*EngineBeat.Step-tuneClock)/Ahead,size=TuneDial.Scale(depth); // 0 at the hit line, 1 at the far end.
                int lane=EngineBeat.Lane(step);
                GUI.color=new Color(1,1,1,Mathf.Clamp01((1-depth)*6));
                Lying(x+(lane-1.5f)*TuneDial.Lane*size,y-TuneDial.Rise(depth),size*.92f,depth*300,tuneWheels[lane]);
            }
            GUI.color=Color.white;
            var e=TuneNow;
            float gx=x+290,gy=y-120;                           // Middle of the gauge, beside the road.
            GUI.DrawTexture(new Rect(gx-TuneDial.Size/2f,gy-TuneDial.Size/2f,TuneDial.Size,TuneDial.Size),tuneGauge);
            Spun(gx,gy,(e.Share*2-1)*TuneDial.Turn-90,new Rect(-8,-FightDial.NeedleHeight/2f,FightDial.NeedleWidth,FightDial.NeedleHeight),dialNeedle); // Its art points right.
            Centred($"+{Mathf.RoundToInt(SpeedGain(e.Boost)*100)}%",gx,gy+40,26);
            Centred("Boat speed",gx,gy+104,20);
        }
        // Draws a wheel that lies on the road. x, y: its middle. size: share of its baked size. turn: degrees that it is turned.
        static void Lying(float x,float y,float size,float turn,Texture art)
        {
            var old=GUI.matrix;
            GUI.matrix=old*Matrix4x4.TRS(new Vector3(x,y,0),Quaternion.identity,new Vector3(size,size*TuneDial.Flat,1))*Matrix4x4.Rotate(Quaternion.Euler(0,0,turn));
            GUI.DrawTexture(new Rect(-TuneDial.Wheel/2f,-TuneDial.Wheel/2f,TuneDial.Wheel,TuneDial.Wheel),art);
            GUI.matrix=old;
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

        // Every frame at sea, after the crew are posed: hands on the engine, and smoke after a backfire.
        void ShowTuning()
        {
            var e=TuneNow;
            PlayBeat();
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
            var day=ocean.contact?ocean.contact.SmokeLight:Vector4.zero; // Colour, and in w the fog.
            if(day!=Vector4.zero)
            {
                float share=Deck.Pick(1,.3f,1);                // Extra dark against the Blue Heron's pale walls.
                soot.SetVector("_FoamLight",new Vector4(day.x*share,day.y*share,day.z*share,day.w));
            }
            soot.SetFloat("_Age",age);soot.SetFloat("_Pale",bangPale);
            float climb=Deck.Pick(1.1f,.6f,.4f);              // Metres it rises. The bigger boats have a deck above it.
            float wide=Deck.Big?1.3f*Mathf.Sqrt(age):.1f+.5f*age; // Metres it spreads to either side.
            puffs.gameObject.SetActive(true);
            for(int i=0;i<Puffs;i++)
            {
                float a=i*2.4f,out_=.1f+.5f*age;               // Way it drifts, and metres forward and aft.
                var ball=puffs.GetChild(i);
                ball.localPosition=bangFrom+bangWay*(Mathf.Sin(a)*wide)+new Vector3(0,climb*(1+.1f*i)*Mathf.Sqrt(age),Mathf.Cos(a)*out_*(Deck.Big?.4f:1)); // It bursts out and then slows.
                ball.rotation=eyes.transform.rotation;
                ball.localScale=Vector3.one*((.3f+.65f*Mathf.Sqrt(age))*(.8f+.06f*i)*(Deck.Big?1.3f:1));
            }
        }
        void HideTuning(){if(puffs)puffs.gameObject.SetActive(false);if(revs)revs.Stop();revving=0;}
    }
}
