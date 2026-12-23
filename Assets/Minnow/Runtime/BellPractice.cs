using UnityEngine;
using UnityEngine.InputSystem;
using V=System.Numerics.Vector3;
using static Minnow.BellWater;

namespace Minnow
{
    // Scene-local, single computer. No SeaTrial bootstrap, RPC, company store or global volume edits.
    public sealed partial class BellPractice : MonoBehaviour
    {
        public Vessel ship;
        public Camera eyes;
        public Ocean ocean;
        public ShipView view;
        public int seed=83;
        public BellTrip Session=>trip;
        BellTrip trip;
        bool sailing,fog,external,scan,mute,waitRelease,fogRun;
        BellReport report;
        public bool FogRun=>fogRun;
        public void SetFogRun(bool enabled)
        {
            if(sailing)return;
            fogRun=enabled;
            if(enabled)fog=false;
            report=default;
        }
        int route=1,drag=-1,pierView;
        float lastChart,lastDash,oldStep,glance,lean,dashLook;
        V safe;
        ulong seat=2;
        string notice="";
        float noticeTo;
        Plotter chart;
        HelmFace gauges;
        HelmReadout reading;
        Texture2D mapTexture,dash;
        float Scale=>Plotter.Fit(Screen.width,Screen.height,1);
        void Start()
        {
            if(visiting)return;
            oldStep=Time.fixedDeltaTime;Time.fixedDeltaTime=Motor.Dt;
            view.NoFloods=true; // Its night opens the camera and has a mast light of its own.
            mapTexture=new Texture2D(Plotter.W,Plotter.H,TextureFormat.RGBA32,false);
            dash=new Texture2D(HelmFace.Width,HelmFace.Height,TextureFormat.RGBA32,false);
            gauges=new HelmFace(view.lettering.bytes);
            var props=new MaterialPropertyBlock();
            props.SetTexture("_BaseColorMap",dash);props.SetTexture("_EmissiveColorMap",dash);
            view.panel.SetPropertyBlock(props);view.panel.enabled=true;
            ocean.Set(0,1,1);Scenery();StartWeather();ResetPier();
        }
        void ResetPier()
        {
            LeaveNight();
            dashLook=0;
            sailing=scan=external=waitRelease=false;seat=2;glance=lean=0;ocean.LocalSea(0);pierView=0;drag=-1;lastBell=-1;noticeTo=0;
            report=default;
            foreach(var a in bells)a.Stop();
            ship.ResetAtSea(false);safe=Harbor.Berth;
            ship.body.position=safe.U()+Vector3.up*.8f;
            ship.body.rotation=Quaternion.Euler(0,Soundings.Bearing(Routes[route][1]-safe),0);
            trip=new BellTrip(seed);trip.Route(route,false,safe);
            chart=Plotter.Bank(view.lettering.bytes);lastChart=lastDash=0;reading=default;
            view.Idle();view.fish.Hide();
        }
        public void Depart()
        {
            if(sailing)return;
            var q=ship.body.rotation;
            ship.ResetAtSea(true);ship.body.position=safe.U()+Vector3.up*.8f;ship.body.rotation=q;
            sailing=true;chart.Compare=false;lastChart=0;
        }
        void Announce(string s){notice=s;noticeTo=Time.time+3;}
        void Update()
        {
            var k=Keyboard.current;
            if(k==null||trip==null)return;
            if(k.f8Key.wasPressedThisFrame){ResetPier();return;}
            if(!sailing&&k.pKey.wasPressedThisFrame){StartNightReturn();return;}
            if(!sailing&&k.lKey.wasPressedThisFrame)SetFogRun(!fogRun);
            if(k.fKey.wasPressedThisFrame)
            {
                if(fogRun&&sailing)Announce("Fog run active   /   F8 to leave   •   L at pier to disable");
                else{SetFogRun(false);fog=!fog;}
            }
            if(k.uKey.wasPressedThisFrame)
            {
                mute=!mute;
                foreach(var a in GetComponentsInChildren<AudioSource>())a.mute=mute;
                engine.mute=mute;
            }
            if(trip.Done)return;
            if(k.gKey.wasPressedThisFrame){chart.Compare=!chart.Compare;lastChart=0;}
            if(!sailing)
            {
                if(!chart.Compare&&k.cKey.wasPressedThisFrame)pierView=(pierView+1)%4;
                if(k.pageUpKey.wasPressedThisFrame){seed++;ResetPier();}
                int i=k.digit1Key.wasPressedThisFrame?0:k.digit2Key.wasPressedThisFrame?1:k.digit3Key.wasPressedThisFrame?2:k.digit4Key.wasPressedThisFrame?3:-1;
                if(i>=0)
                {
                    route=i;trip.Route(i,false,safe);lastChart=0;
                    ship.body.rotation=Quaternion.Euler(0,Soundings.Bearing(Routes[i][1]-safe),0);
                }
                if(k.enterKey.wasPressedThisFrame)Depart();
                return;
            }
            var f=ship.Pose;
            scan=k.nKey.isPressed;
            float look=(k.rightArrowKey.isPressed?1:0)-(k.leftArrowKey.isPressed?1:0);
            float angle=scan?0:k.leftShiftKey.isPressed?115:k.leftCtrlKey.isPressed?36:70;
            glance=Mathf.MoveTowards(glance,look*angle,Time.deltaTime*95);
            lean=Mathf.MoveTowards(lean,angle==36?.36f*look:0,Time.deltaTime*.82f);
            if(scan&&k.hKey.isPressed)waitRelease=true;
            if(!k.hKey.isPressed)waitRelease=false;
            if(k.vKey.wasPressedThisFrame){seat=seat==1?2UL:1UL;report=default;Announce("Chart handoff / resolve again");}
            if(k.cKey.wasPressedThisFrame)
            {
                if(scan)chart.Center=Fishery.Flat(f.Origin);
                else external=!external;
            }
            // A deliberate glance at the physical controls. Preserve the normal horizon and FOV.
            bool checkDash=NightReturn && !external && !scan && !chart.Compare && k.downArrowKey.isPressed;
            dashLook=Mathf.MoveTowards(dashLook,checkDash?1:0,Time.deltaTime*4);
            if((fogRun||NightReturn)&&k.qKey.wasPressedThisFrame&&!chart.Compare)
            {
                if(scan)
                {
                    if(!report.Send(trip.Nav.Display,f.Origin))Announce("No clear course   /   Check route");
                }
                else if(!report.ReadBack(trip.Nav.Display,f.Origin))
                    Announce("Hold N and tap Q for a fresh course report");
            }
            if(k.yKey.wasPressedThisFrame)
                Announce(trip.Route(route,true,f.Origin)?"Retrace "+Names[route]:"No clear join / plot a bend");
            if(scan)
            {
                if(!chart.Compare)ChartInput(k,f);
                return;
            }
            drag=-1;
            if(k.mKey.wasPressedThisFrame)trip.Tie(f);
            if(k.rKey.wasPressedThisFrame)trip.Cast(f,true);
            if(k.tKey.wasPressedThisFrame)trip.Cast(f,false);
            if(k.bKey.wasPressedThisFrame)trip.Brake();
            if(k.xKey.wasPressedThisFrame)trip.Cut();
            if(k.kKey.wasPressedThisFrame)trip.Pack();
        }
        void ChartInput(Keyboard k,Frame f)
        {
            var p=trip.Nav.Display;
            if(k.tabKey.wasPressedThisFrame)for(int i=1;i<=4;i++)
            {
                int j=(p.Selected+i)%4;
                if(p.At(j).Number!=0){trip.PlotAt(Plot.Select,f,default,j);break;}
            }
            if(k.hKey.wasPressedThisFrame)trip.PlotAt(Plot.Home,f);
            if(k.iKey.wasPressedThisFrame)trip.PlotAt(Plot.Lead,f);
            if(k.backspaceKey.wasPressedThisFrame)trip.PlotAt(Plot.Remove,f);
            if(k.xKey.wasPressedThisFrame)trip.PlotAt(Plot.Clear,f);
            var m=Mouse.current;if(m==null)return;
            if(m.middleButton.wasPressedThisFrame)trip.PlotAt(Plot.Mark,f);
            Vector2 mouse=m.position.ReadValue();
            float x=(mouse.x-Screen.width*.5f)/Scale+Plotter.W*.5f;
            float y=(Screen.height*.5f-mouse.y)/Scale+Plotter.H*.5f;
            if(!Plotter.OnMap(x,y)){drag=-1;return;}
            float scroll=m.scroll.ReadValue().y;
            if(scroll!=0)
            {
                V point=chart.World(x,y);
                chart.Zoom=Mathf.Clamp(chart.Zoom*(scroll>0?1.28f:.78125f),.3f,5);
                chart.Center+=point-chart.World(x,y);
            }
            if(m.rightButton.isPressed)
            {
                Vector2 d=m.delta.ReadValue()/(Scale*chart.Zoom);
                chart.Center-=Soundings.At(d.x,d.y);
            }
            chart.Center.X=Mathf.Clamp(chart.Center.X,-225,1775);chart.Center.Z=Mathf.Clamp(chart.Center.Z,-396,1104);
            if(m.leftButton.wasPressedThisFrame)
            {
                drag=chart.Pick(p.Route,x,y);
                if(drag==-1)drag=k.leftShiftKey.isPressed?-3:-2;
            }
            if(drag!=-1&&m.leftButton.wasReleasedThisFrame)
            {
                trip.PlotAt(drag==-3?Plot.Insert:drag==-2?Plot.Add:Plot.Revise,f,chart.World(x,y),Mathf.Max(drag,0));drag=-1;
            }
        }
        void FixedUpdate()
        {
            if(!sailing||trip.Done)return;
            var k=Keyboard.current;var w=trip.Boat;
            var f=ship.Pose;
            if(!Map.Leg(safe,f.Origin))
            {
                ship.body.position=safe.U()+Vector3.up*f.Origin.Y;
                ship.body.linearVelocity=Vector3.zero;w.Throttle=0;f=ship.Pose;
                Announce("Grounding guard / reverse or turn away");
            }
            else safe=Fishery.Flat(f.Origin);
            if(k!=null&&!trip.Tied)
            {
                float drive=(k.wKey.isPressed?1:0)-(k.sKey.isPressed?1:0);
                w.Throttle=k.spaceKey.isPressed?0:Mathf.Clamp(w.Throttle+drive*.54f*Motor.Dt,-.55f,1);
                w.Rudder=Mathf.MoveTowards(w.Rudder,(k.dKey.isPressed?1:0)-(k.aKey.isPressed?1:0),.05f);
            }
            else w.Throttle=w.Rudder=0;
            trip.Step(f,scan?seat:0,k!=null&&!waitRelease&&k.hKey.isPressed,k!=null&&!scan&&k.jKey.isPressed);
            if(trip.Done){ship.body.isKinematic=true;return;}
            ocean.LocalSea(.34f*BellPassage.Exposure(f.Origin));
            ship.Drive(w,ocean);
            int extra=trip.Loose-w.Fishing.Hold.Count;
            if(extra>0)ship.body.AddForceAtPosition(Physics.gravity*(.6f*extra),f.World(new V(-1.64f,.642f,-.35f)).U());
            if(trip.Tied)ship.HoldLines(trip.Day.TiePoint);
            chart.Trace(f.Origin);
        }
        void LateUpdate()
        {
            if(trip==null)return;
            Frame f=ship.Pose;var w=trip.Boat;
            view.Show(new Snapshot{Hull=f,Box=w.Box,Throttle=w.Throttle,Rudder=w.Rudder,Lamp=(byte)(NightReturn?1:0)},1,false,default);
            view.Mooring(trip.Tied);
            var cam=eyes.transform;
            Vector3 bow=Quaternion.Euler(0,f.Heading,0)*Vector3.forward;
            if(!sailing)
            {
                if(pierView==3)
                {
                    cam.position=P(256,335).U()+Vector3.up*4;
                    cam.LookAt(P(214,439).U()+Vector3.up*9);
                }
                else if(pierView==2)
                {
                    cam.position=P(310,386).U()+Vector3.up*78;
                    cam.LookAt(P(165,304).U()+Vector3.up*5);
                }
                else if(pierView==1)
                {
                    cam.position=P(248,266).U()+Vector3.up*3.2f;
                    cam.LookAt(P(184,302).U()+Vector3.up*12);
                }
                else
                {
                    cam.position=P(252,284).U()+Vector3.up*5;
                    cam.LookAt(P(183,304).U()+Vector3.up*4);
                }
            }
            else if(external)
            {
                cam.position=f.Origin.U()-bow*16+Vector3.up*7;
                cam.LookAt(f.Origin.U()+bow*5+Vector3.up*1.5f);
            }
            else
            {
                float tilt=Mathf.SmoothStep(0,1,dashLook);
                cam.position=f.World(Deck.Pilot+V.UnitY*Deck.Eye(1)+V.UnitX*(lean*(1-tilt))).U();
                var attitude=Quaternion.LookRotation(f.Direction(V.UnitZ).U(),f.Direction(V.UnitY).U());
                float pitch=Mathf.Lerp(7,-1,Mathf.Abs(glance)/65);
                cam.rotation=attitude*Quaternion.Euler(Mathf.Lerp(pitch,39,tilt),glance*(1-tilt),0);
            }
            if(sailing&&!trip.Done)ocean.contact.Show(f,1,trip.Sea.Tick*.02f,w.Throttle,eyes,false);
            Weather();AnimatePort(f);
            reading.Sample(f,w.Throttle,w.Rudder,default,default,0,1,Time.deltaTime);
            if(Time.time>=lastDash)
            {
                lastDash=Time.time+.06f;gauges.Paint(reading);
                dash.LoadRawTextureData(gauges.Pixels);dash.Apply(false,false);
            }
            if((scan||chart.Compare)&&Time.time>=lastChart)
            {
                lastChart=Time.time+.16f;
                var p=trip.Nav.Display;
                if(p.Cone==0){p.Cone=64;p.Reach=120;}
                chart.Draw(f,p,(trip.Left+49)/50,false,0,trip.OnBoard,!sailing?"PIER / ROUTE PLAN":trip.Warning!=0?"BUYER CLOSING":null);
                mapTexture.LoadRawTextureData(chart.Pixels);mapTexture.Apply(false,false);
            }
        }
        string Bell(Frame f,V p,string name)
        {
            float d=Inlet.Range(f.Origin,p);
            if(d>355)return "";
            float a=Danger.Delta(Soundings.Bearing(p-f.Origin),f.Heading);
            return $"   {name}  {(a<0?"PORT":"STBD")} {Mathf.Abs(a):0}°  {d:0} m";
        }
        void OnGUI()
        {
            if(trip==null)return;
            float width=Screen.width,h=Screen.height;
            var f=ship.Pose;
            void Bar(float y,string s,int size=16)
            {
                var skin=new GUIStyle(GUI.skin.box){fontSize=Mathf.Min(size,(int)(width/65)),alignment=TextAnchor.MiddleCenter};
                skin.normal.textColor=Color.white;
                GUI.Box(new Rect(8,y,width-16,29),s,skin);
            }
            if(trip.Done)
            {
                Bar(h*.44f,$"{trip.Log}    |    Cash ${trip.Sold}    |    Credit ${trip.Credit}    |    F8  Pier    •    no save",20);return;
            }
            if(scan||chart.Compare)
            {
                float x=Plotter.W*Scale,y=Plotter.H*Scale;
                GUI.DrawTexture(new Rect((width-x)/2,(h-y)/2,x,y),mapTexture);
                if(!sailing)Bar(h-30,"1–4  Choose   /   G  Close comparison   /   Enter  Depart");
                else if((fogRun||NightReturn)&&scan&&!chart.Compare)
                {
                    bool sent=report.Valid(trip.Nav.Display,f.Origin);
                    Bar(h-30,$"Q  {(sent?"Report sent  /  Release N for readback":"Call course and depth")}    •    Bottom {Map.Depth(f.Origin):0.0} m    /    HDG {f.Heading:000}°");
                }
                else if(!scan)Bar(h-30,"G  Close comparison   /   Buyer clock running");
                return;
            }
            if(!sailing)
            {
                Bar(15,$"BELL QUAY     /     LOCAL PRACTICE    •    Seed {seed}    /    Page Up  Next day    /    {(fogRun?"L  Fog run ON":"L  Fog run OFF    /    F  "+(fog?"Fog":"Overcast"))}    /    G  Compare",20);
                Bar(h-160,"P   Night return   /   Outer Rib   •   Six boxes aboard   •   Buyer closes in 6:50",18);
                Bar(h-128,"1  Inside Bells   •   2  Outer Rib   •   3  North Run   •   4  West lip");
                Bar(h-96,$"{Names[route]}   /   {Distance(Routes[route]):0} m   /   "+(route==0?"Lee mackerel • rods":route==1?"Herring • teeth to port":"Herring • wide and exposed"));
                Bar(h-64,"Enter  Depart  /  WASD  Helm  /  Arrows  Look (Ctrl lean, Shift aft)  /  Space  Neutral  /  Hold N  Chart  /  C  Pier views  /  F8  Reset");
                return;
            }
            if(external)GUI.DrawTexture(new Rect(12,h-255,300,129),dash);
            var r=trip.Nav.Display.Route;
            string cue="N  Chart   /   Y  Retrace";
            if(NightReturn&&r.Count==0)cue="Bell Quay  /  Check lamps";
            if(r.Count>0)cue=BellTrip.Length(f.Origin,r,out _)?
                $"Steer {Soundings.Bearing(r.A-f.Origin):000}°  /  {Inlet.Range(f.Origin,r.A):0} m":"BLOCKED  /  plot bend";
            if(fogRun)cue=$"HDG {f.Heading:000}°   /   {Harbor.Speed(f):0.0} kn   /   N + Q  Mate";
            int left=(trip.Left+49)/50;float eta=trip.HomeSeconds(f);
            string margin=eta<0?"Plot return":$"{left-eta:+0;-0;0} s after return";
            Bar(8,$"{(trip.Warning==2?"FINAL 30":trip.Warning==1?"CLOSING":"BUYER")}  {left/60:00}:{left%60:00}    |    {cue}    |    {margin}    |    {trip.Boxes}/6 latched",18);
            string sound;
            if(fogRun||NightReturn)
            {
                sound=report.Line(trip.Nav.Display,f.Origin);
                // The caption follows the audible strike. It conveys neither exact bearing nor range.
                if(lastBell>=0 && trip.Sea.Tick%200<105)
                {
                    bool single=lastBell%2==0;var mark=single?Low:Pair;
                    if(Inlet.Range(f.Origin,mark)<355)
                    {
                        bool port=V.Dot(mark-f.Origin,f.Direction(V.UnitX))<0;
                        Bar(104,$"{(single?"Single bell":"Double bell")}    /    {(port?"Port":"Starboard")}");
                    }
                }
            }
            else sound=Bell(f,Low,"● Single")+Bell(f,Pair,"◇ Pair");
            if(sound!="")Bar(40,sound);
            if(Map.Clearance(f.Origin)<40&&!Harbor.Inside(f))Bar(72,"SHOAL OR MARK   /   Check track and slow down");
            string order=trip.Tied?"Lines on   /   Hold H to sell":Harbor.Safe(f)?"Inside lamps   /   M to tie":
                Harbor.Inside(f)?"Ease below 2 kn before tying":Inlet.Range(f.Origin,Harbor.Berth)<90?
                "Line up between the four lamps   /   Slow below 2 kn":"N + Q   Mate call   /   Q   Read back";
            Bar(h-100,Time.time<noticeTo?notice:NightReturn?order:trip.Log+$"    /    Set {trip.Progress}%   Wet {trip.Pending}   Deck {trip.Loose}   Secured {trip.Fish}");
            Bar(h-68,NightReturn?$"Bell Quay   /   {trip.Fish} herring   •   {Harbor.Speed(f):0.0} kn   •   N  Chart  /  Space  Neutral"+(external?"":"  /  Hold Down  Instruments"):"N  Chart    Y  Return bends    T  Pocket    R  Rod    B  Brake    Hold J  Haul    K  Latch    X  Cut");
            Bar(h-36,$"M  Tie   /   Hold H  Sell {trip.HoldTicks*100/43}%    •    {(fogRun?"Fog run":"F  Fog")}   U  Local sound   C  Camera   V  Swap mate   F8  Reset");
        }
        void OnDestroy()
        {
            if(helmLamp)Destroy(helmLamp.gameObject);
            if(oldStep>0)Time.fixedDeltaTime=oldStep;
            if(dash)Destroy(dash);if(mapTexture)Destroy(mapTexture);
            if(shiftMesh)Destroy(shiftMesh);
            if(breakMesh)Destroy(breakMesh);
            if(feedMesh)Destroy(feedMesh);
            EndWeather();
            if(coastSkin)Destroy(coastSkin);
            if(coastCollision)Destroy(coastCollision);
            foreach(var m in paints.Values)Destroy(m);
            foreach(var m in GetComponentsInChildren<MeshFilter>(true))
                if(m.sharedMesh&&(m.sharedMesh.name=="Bell waterfront"||m.sharedMesh.name=="Basalt facets"||m.sharedMesh.name=="Bell shore wall"||m.sharedMesh.name=="Quay or ledge"))Destroy(m.sharedMesh);
        }
    }
}
