using UnityEngine;
using UnityEngine.InputSystem;
using Unity.Netcode;
using Unity.Netcode.Transports.UTP;
using System.IO;
using System.Collections.Generic;
using Vec=UnityEngine.Vector3;
using V=System.Numerics.Vector3;
using Minnow.Marine.Seine;

namespace Minnow.Marine
{
    [DefaultExecutionOrder(100)]
    public sealed partial class MarineStation:MonoBehaviour
    {
        public static MarineStation Active;
        public NetworkManager Net;
        public UnityTransport Transport;
        public Camera Eyes;
        public GameObject[] Models;
        public Material Steel,Glove,Sea,Line,Guide;
        public Texture2D Board,HandlingBoard;
        public MarinePeer Local;
        public Practice Host{get;private set;}
        readonly MarinePeer[] peers=new MarinePeer[7];
        readonly MarineRig[] pool=new MarineRig[16];
        readonly List<Transform> web=new List<Transform>();
        readonly Display remote=new Display();
        readonly Transform[] hands=new Transform[2];
        Transform tile,deck,poster,chart,rod,braid,chest,lid,bench,rail,stand,bandA,bandB;
        RecordBook book;
        RailHud meter;
        Waters area=Waters.GullInlet;
        Season season;
        string address="127.0.0.1",trouble="";
        bool connecting;
        int seat,sequence,epoch,frame,lastBits=-1;
        float aim=90,lift=10,sim;
        int guide;
        bool records,chartView,regionalRecords=true;
        Display State=>Net.IsServer?Host?.View:remote;
        static Vec Unity(V p)=>new Vec(p.X,p.Y,p.Z);
        Transform Shape(string title,Vec p,Vec size,Material material,PrimitiveType type=PrimitiveType.Cube){
            var go=GameObject.CreatePrimitive(type);go.name=title;go.transform.position=p;go.transform.localScale=size;
            Destroy(go.GetComponent<Collider>());go.GetComponent<Renderer>().sharedMaterial=material;return go.transform;
        }
        static void Span(Transform bar,Vec a,Vec b,float width){
            bar.position=(a+b)*.5f;
            if((a-b).sqrMagnitude>.0000001f)bar.rotation=Quaternion.FromToRotation(Vec.up,b-a);
            bar.localScale=new Vec(width,(a-b).magnitude,width);
        }
        void Awake(){
            Active=this;meter=new RailHud();
            Net.ConnectionApprovalCallback=Approve;
            book=new RecordBook(Path.Combine(Application.persistentDataPath,"Marine18Practice"),1);
            epoch=PlayerPrefs.GetInt("Marine18Practice-Epoch",0);
            tile=Shape("Practice surface",new Vec(0,-.06f,10),new Vec(140,.12f,140),Sea);
            deck=Shape("Deck",new Vec(0,-.09f,-1),new Vec(4,.18f,3.3f),Steel);
            rail=Shape("Hauling roller",new Vec(0,.69f,.54f),new Vec(3.7f,.09f,.1f),Line);
            bench=Shape("Receiving bench 1.60 m",new Vec(.52f,.72f,0),new Vec(1.6f,.1f,.87f),Steel);
            stand=Shape("Cradle",new Vec(0,.7f,0),new Vec(1.88f,.09f,.94f),Steel);
            bandA=Shape("Fore strap",new Vec(-.31f,.76f,0),new Vec(.09f,.02f,.96f),Glove);
            bandB=Shape("Aft strap",new Vec(.31f,.76f,0),new Vec(.09f,.02f,.96f),Glove);
            chest=Shape("Chest",new Vec(1.32f,.33f,0),new Vec(.62f,.65f,.72f),Steel);
            lid=Shape("Lid",new Vec(1.32f,.7f,0),new Vec(.64f,.04f,.74f),Line);
            chart=Shape("Chart shelf",new Vec(5,.7f,0),new Vec(2,.07f,1),Steel);
            poster=Shape("Field guide",new Vec(5,1.27f,.26f),new Vec(1.55f,.872f,1),Guide,PrimitiveType.Quad);
            rod=Shape("Rod",default,Vec.one,Steel);braid=Shape("Lead",default,Vec.one,Line);
            for(int j=0;j<2;j++){
                var hand=hands[j]=Shape("Palm",default,new Vec(.14f,.1f,.11f),Glove,PrimitiveType.Sphere);
                for(int f=0;f<4;f++){
                    var finger=Shape("Grip",default,new Vec(.025f,.088f,.031f),Glove,PrimitiveType.Capsule);
                    finger.SetParent(hand,true);finger.localPosition=new Vec((f-1.5f)*.21f,.34f,-.39f);
                }
            }
            for(int j=0;j<128*3;j++)web.Add(Shape("Panel",default,Vec.one,j%3==1?Glove:Steel));
            SetVisible(false,false,false,false);
            AimAt(new Vec(5,1.27f,-.65f),poster.position);
        }
        void Approve(NetworkManager.ConnectionApprovalRequest req,NetworkManager.ConnectionApprovalResponse res){
            res.Approved=Net.ConnectedClientsIds.Count<6;res.CreatePlayerObject=res.Approved;res.Pending=false;
        }
        bool closeView=true;
        void Connect(int mode,int filmSeed=-1){
            if(Net.IsListening||Net.ShutdownInProgress)return;
            if(mode<0&&(!System.Net.IPAddress.TryParse(address,out var ip)||
                ip.AddressFamily!=System.Net.Sockets.AddressFamily.InterNetwork)){
                trouble="Enter the host IPv4 address.";return;
            }
            closeView=true;trouble="";connecting=true;remote.Forget();seat=0;lastBits=-1;
            Transport.SetConnectionData(mode<0?address:"127.0.0.1",7788,"0.0.0.0");
            if(mode<0){if(!Net.StartClient())Leave("Could not start networking.");return;}
            PlayerPrefs.SetInt("Marine18Practice-Epoch",++epoch);PlayerPrefs.Save();
            Host=new Practice(epoch,mode,filmSeed<0?Random.Range(0,2):filmSeed,book,area,season,filmSeed>=0);
            if(!Net.StartHost())Leave("Could not host. Another program may be using port 7788.");
        }
        void Leave(string message){
            Cursor.lockState=CursorLockMode.None;if(Net.IsListening)Net.Shutdown();
            Host=null;ReturnToGuide();guide=0;records=chartView=connecting=false;
            remote.Forget();seat=0;lastBits=-1;trouble=message;
        }
        public void Register(MarinePeer p){
            for(int i=1;i<=6;i++)if(!peers[i]){peers[i]=p;p.Seat=i;Host.Join(i);if(i==1)seat=i;return;}
        }
        public void Remove(MarinePeer p){
            if(Local==p)Local=null;
            if(p.Seat<=0||peers[p.Seat]!=p)return;
            Host?.Leave(p.Seat);peers[p.Seat]=null;
        }
        public void Receive(int player,byte[] bytes){if(!Net.IsServer&&remote.Read(bytes))seat=player;}
        void AimAt(Vec from,Vec point){Eyes.transform.position=from;Eyes.transform.LookAt(point);}
        void SetVisible(bool gear,bool handling,bool net,bool haul){
            tile.gameObject.SetActive(gear||handling||haul);deck.gameObject.SetActive(handling||haul);
            rail.gameObject.SetActive(haul);rod.gameObject.SetActive(gear);
            braid.gameObject.SetActive(gear||haul);
            foreach(var part in web)if(part.gameObject.activeSelf!=net)part.gameObject.SetActive(net);
            chest.gameObject.SetActive(handling);lid.gameObject.SetActive(handling);
            foreach(var hand in hands)hand.gameObject.SetActive(handling||haul);
            bench.gameObject.SetActive(haul);stand.gameObject.SetActive(haul);
            bandA.gameObject.SetActive(haul);bandB.gameObject.SetActive(haul);
        }
        void Update(){
            if(Keyboard.current!=null&&Keyboard.current.f7Key.wasPressedThisFrame)ToggleFilm();
            if(!Net.IsListening&&connecting){Leave("The host left or did not answer. "+Net.DisconnectReason);return;}
            if(!Net.IsListening){if(comparison!=0)CompareStep();else Observe();return;}
            var k=Keyboard.current;var m=Mouse.current;
            if(k!=null&&m!=null){
                if(k.escapeKey.wasPressedThisFrame){Leave("");return;}
                if(k.f1Key.wasPressedThisFrame){guide=(guide+1)%3;records=false;}
                if(k.f2Key.wasPressedThisFrame){guide=0;records=!records;}
                chartView=k.tabKey.isPressed;
                if(k.cKey.wasPressedThisFrame)closeView=!closeView;
                var state=State;
                Cursor.lockState=state!=null&&state.Mode==5?CursorLockMode.Locked:CursorLockMode.None;
                if(Local&&state!=null&&state.Tick>=0){
                    var mouse=m.delta.ReadValue();
                    aim=Mathf.Clamp(aim+mouse.x*.11f,25,155);lift=Mathf.Clamp(lift-mouse.y*.08f,0,16);
                    Keys b=0;
                    if(m.leftButton.isPressed)b|=Keys.Click|Keys.Reel;
                    if(m.rightButton.isPressed)b|=Keys.Ease;
                    if(k.eKey.isPressed)b|=Keys.Use;if(k.rKey.isPressed)b|=Keys.Grab;
                    if(k.gKey.isPressed)b|=Keys.Drop;if(k.lKey.isPressed)b|=Keys.Gloves;
                    if(k.iKey.isPressed)b|=Keys.Ice;if(k.tKey.isPressed)b|=Keys.Chest;
                    if(k.digit2Key.isPressed)b|=Keys.Run;if(k.digit4Key.isPressed)b|=Keys.Pay;
                    if(k.aKey.isPressed)b|=Keys.Turn;if(k.qKey.isPressed)b|=Keys.Help;
                    if(k.pKey.isPressed)b|=Keys.Prepare;if(k.bKey.isPressed)b|=Keys.Bait;
                    if(lastBits!=(int)b||Time.frameCount%4==0){
                        Local.IntentRpc(state.Epoch,++sequence,(int)b,aim,lift);lastBits=(int)b;
                    }
                }
            }
            if(Net.IsServer&&Host!=null){
                sim+=Mathf.Min(.15f,Time.deltaTime);
                while(sim>=.02f){
                    sim-=.02f;Host.Step();
                    if(++frame%4==0){
                        var bytes=Host.View.Write();
                        for(int i=2;i<=6;i++)if(peers[i])peers[i].ViewRpc(i,bytes);
                    }
                }
            }
            if(State!=null&&State.Tick>=0)Draw(State);
        }
        void Draw(Display v){
            bool net=v.Mode>=7&&v.Mode<=9,haul=v.Mode==10,handling=v.Mode==5&&v.Event=="Deck",gear=v.Mode==5&&!handling;
            SetVisible(gear,handling,net,haul);
            if(v.Mode==3||v.Mode==4)tile.gameObject.SetActive(true);
            poster.gameObject.SetActive(chartView);chart.gameObject.SetActive(chartView);
            Vec center=default;
            for(int i=0;i<16;i++){
                if(i>=v.Count){if(pool[i])pool[i].gameObject.SetActive(false);continue;}
                var p=v.Fish[i];var pos=Unity(p.P);center+=pos;
                var rig=pool[i];
                bool atl=Regional.Atlantic(v.Area);
                bool created=!rig||rig.Species!=p.Kind||rig.Atlantic!=atl;
                if(created){
                    if(rig)Destroy(rig.gameObject);
                    rig=pool[i]=Instantiate(Models[(int)p.Kind-1+(i>=4?5:0)+(atl?10:0)]).GetComponent<MarineRig>();rig.Phase=i*2.35f;
                    rig.transform.position=pos;
                }
                rig.gameObject.SetActive(!chartView);rig.Effort=p.Beat;
                var t=rig.transform;t.position=Vec.Lerp(t.position,pos,Mathf.Min(1,Time.deltaTime*24));
                var f=Unity(p.Forward);
                if(f.sqrMagnitude>.00001f){
                    var q=Quaternion.LookRotation(f.normalized,Vec.up)*Quaternion.Euler(0,90,0)*Quaternion.Euler(p.Bank,0,0);
                    rig.Steer=created?0:Mathf.Clamp(Vec.Dot(t.forward,f),-1,1);
                    t.rotation=created?q:Quaternion.Slerp(t.rotation,q,Time.deltaTime*12);
                }
                t.localScale=Vec.one*p.Length;
            }
            center/=Mathf.Max(1,v.Count);
            if(v.Event==Practice.Tracking&&v.Count==1&&closeView){
                // Follow the real hook, leaving the other player's camera independent.
                SetVisible(false,false,false,false);
                braid.gameObject.SetActive(true);
                Vec axis=pool[0].transform.rotation*Vec.right;
                Vec side=Vec.Cross(axis,Vec.up).normalized;
                float range=Mathf.Max(.58f,v.Fish[0].Length*1.18f);
                float rise=v.Fish[0].Kind==StockKind.Halibut?.83f:.27f;
                var focus=pool[0].transform.position;
                AimAt(focus+(side+Vec.up*rise)*range,focus);
            }else if(net){
                var g=new Net(v.NetTime,v.Mode==9?.18f:1.4f,4,v.Mode==8?9:v.Mode==9?3:2);
                for(int j=0;j<128;j++){
                    var (a,b)=g.Edge((Seine.Net.Tau-g.Gap)*j/128);var(c,d)=g.Edge((Seine.Net.Tau-g.Gap)*(j+1)/128);
                    Span(web[3*j],Unity(a),Unity(b),.011f);Span(web[3*j+1],Unity(a),Unity(c),.045f);
                    Span(web[3*j+2],Unity(b),Unity(d),.032f);
                }
                AimAt(center+new Vec(-2,2,-4.1f),center);
            }else if(gear){
                AimAt(new Vec(0,1.65f,-.48f),new Vec(0,.42f,4));
                var tip=new Vec(v.Pull*.76f,1.5f-.5f*v.Load-v.Lift*.016f,1.48f);
                Span(rod,new Vec(-.18f,1.04f,.09f),tip,.024f);Span(braid,tip,Unity(v.Tip),.006f);
            }else if(handling||haul){
                AimAt(new Vec(0,1.78f,-1.62f),new Vec(0,.78f,0));
                for(int j=0;j<2;j++)hands[j].position=Unity(HandOff.Palm(j+1))+Vec.down*(j+1==v.Holder ? .055f:.21f);
                lid.rotation=Quaternion.Euler(v.Prompt.Contains("open")?82:0,0,0);
                if(haul){
                    stand.gameObject.SetActive(!v.Prompt.Contains("ice"));
                    Span(braid,new Vec(0,.82f,.55f),new Vec(v.Tip.X,-.1f,1+Mathf.Abs(v.Tip.Z)),.016f);
                    bench.gameObject.SetActive(v.Prompt.Contains("ice"));
                }
            }else if(v.Mode<3&&v.Area!=Waters.Unspecified)AimAt(center+new Vec(0,.36f,v.Mode==1?-1.94f:-2.86f),center);
            else if(v.Mode==3)AimAt(new Vec(0,1.17f,-2.96f),new Vec(0,.48f,0));
            else if(v.Mode==4)AimAt(new Vec(0,1.85f,-2.15f),new Vec(0,.08f,0));
            else AimAt(center+new Vec(0,1.25f,-5.6f),center);
            if(chartView)AimAt(new Vec(5,1.27f,-.65f),poster.position);
        }
        void LateUpdate(){
            if(!Net.IsListening)return;
            var v=State;
            if(v==null||v.Event!=Practice.Tracking||v.Count!=1||!pool[0])return;
            var origin=v.Mode==5?new Vec(v.Pull*.76f,1.5f-.5f*v.Load-v.Lift*.016f,1.48f):new Vec(0,.82f,.55f);
            Span(braid,origin,pool[0].Mouth.position,Mathf.Clamp(v.Fish[0].Length*.006f,.002f,.008f));
        }
        void OnGUI(){
            float z=Mathf.Min(Screen.width/1280f,Screen.height/720f);GUI.matrix=Matrix4x4.Scale(new Vec(z,z,1));
            var text=new GUIStyle(GUI.skin.label){fontSize=21,wordWrap=true};
            GUI.Box(new Rect(16,15,1248,86),"");
            GUI.Label(new Rect(34,26,1210,36),"MINNOW     /     MARINE SPECIES     +     1.8      •      PRACTICE ONLY",text);
            if(!Net.IsListening){
                Cursor.lockState=CursorLockMode.None;
                if(comparison!=0){CompareMenu(text);return;}
                if(observer!=null){Survey(text);return;}
                if(GUI.Button(new Rect(470,663,284,38),"Solo    /    Compare oceans"))Compare(StockKind.Mackerel);
                if(GUI.Button(new Rect(32,384,249,38),"Solo    /    Blind recognition")){observer=new Calls(Random.Range(0,999999),Path.Combine(Application.persistentDataPath,"Marine18Practice",Regional.Atlantic(area)?"calls-atlantic.csv":"calls-pacific.csv"),Regional.Atlantic(area));SetVisible(true,false,false,false);}
                if(GUI.Button(new Rect(32,663,249,38),Regional.Place(area)+"   >"))area=(Waters)((int)area%6+1);
                if(GUI.Button(new Rect(294,663,158,38),season+"   >"))season=season==Season.Summer?Season.Winter:Season.Summer;
                GUI.Label(new Rect(34,60,1200,38),Regional.Place(area)+"    /    "+season+"    •    Select waters and season below to change drills.",text);
                string[] modes={"Mackerel","Herring","Pollock","Cod","Halibut","Blind rod","", "Closing set","Side open","Shallow hem","Hook 07"};
                for(int i=0;i<modes.Length;i++)if(Regional.Allows(area,i)&&GUI.Button(new Rect(32,126+i*43,249,38),"Host    /    "+modes[i]))Connect(i);
                if(Regional.Has(area,StockKind.Mackerel)&&GUI.Button(new Rect(949,126,300,38),"Line camera    /    Mackerel"))Connect(5,0);
                if(Regional.Has(area,StockKind.Pollock)&&GUI.Button(new Rect(949,169,300,38),"Line camera    /    Pollock"))Connect(5,1);
                if(Regional.Allows(area,10)&&GUI.Button(new Rect(949,212,300,38),"Line camera    /    Hook 07"))Connect(10,0);
                address=GUI.TextField(new Rect(32,614,155,32),address,48);
                if(GUI.Button(new Rect(192,614,91,32),"Join"))Connect(-1);
                GUI.Label(new Rect(294,614,640,38),trouble,text);
                return;
            }
            var v=State;if(v==null||v.Tick<0){GUI.Label(new Rect(34,61,1200,42),"Joining crew    /    Esc to leave",text);return;}
            GUI.Label(new Rect(34,61,1200,42),$"{Regional.Place(v.Area)}   ·   {v.Season}   /   Seat {seat}   /   {v.Prompt}",text);
            GUI.Box(new Rect(16,595,1248,114),"");
            string controls=v.Mode==5?(v.Event=="Deck"?"L gloves    Click throw    Hold R catch    G drop    E lid    I deposit    T toss at chest":"Click strike or lift    Hold left to reel    Right to ease    Mouse to track and pump"):
                v.Mode==10?"2 haul    4 ease    Right brake    A align    E test / support / transfer / ice    Q assist":
                v.Mode>=7?"Watch the seam and weighted edge. E transfers four at a time after closure.":"Hold left mouse to disturb the school.    "+v.Event;
            if(v.Event==Practice.Standby)controls="Line camera drill    /    E starts the run on the host. C changes your own view.";
            else if(v.Event==Practice.Tracking)controls="C camera    /    "+controls;
            GUI.Label(new Rect(36,610,1200,44),controls,text);
            GUI.Label(new Rect(36,662,1200,36),"Tab   Chart    /    F1   Guide pages    /    F2   Host records    /    F7   Film    /    Esc   Leave",text);
            if(v.Mode==5&&v.Event!="Deck"){
                meter.Draw(v.Load,v.Pull);
                GUI.Label(new Rect(965,475,252,70),$"Load {v.Load:P0}   {v.Slack:0.00} m\n{(v.Pull<-.1f?"Follow left":v.Pull>.1f?"Follow right":"Steady")}",text);
            }
            if(guide!=0)GUI.DrawTexture(new Rect(25,18,1230,688),guide==1?Board:HandlingBoard,ScaleMode.ScaleToFit);
            if(records){
                GUI.DrawTexture(new Rect(25,100,1230,458),Texture2D.blackTexture);
                if(GUI.Button(new Rect(48,123,252,38),regionalRecords?Regional.Place(v.Area)+"   >":"All waters   >"))regionalRecords=!regionalRecords;
                GUI.Label(new Rect(324,126,900,65),"Best lengths   /   mm   •   grams   •   area and season   •   gear   •   crew",text);
                for(int j=1;j<=5;j++)GUI.Label(new Rect(48,182+62*j,1190,55),Net.IsServer?
                    book.Best((StockKind)j,regionalRecords?v.Area:Waters.Unspecified)??((StockKind)j+"    —"):"Host practice journal",text);
            }
        }
    }
}
