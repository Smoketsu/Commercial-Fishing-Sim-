using System;
using System.Collections.Generic;
using System.IO;
using System.Linq;
using UnityEngine;

namespace Minnow
{
    // The main menu. The options are painted on the boards of the bell buoy, and a panel on the right holds anything that needs
    // typing or explaining. MenuScene.cs draws the buoy and everything behind it. Guide: Docs/Main-Menu.md.
    public sealed partial class SeaTrial
    {
        enum Page { Home, Company, Join, Practice, Settings }
        /// <summary>One company this player can go on with.</summary>
        struct Saved { public string Slot,Captain,Note; }   // Save name, who runs it, and how it is doing.

        const string OnlinePref="minnow.online";            // Whether to host with a join code, kept on this computer.
        public MenuScene menuScene;                         // The buoy and its view. Set by TrialBuilder, null in older scenes.
        /// <summary>The character creation screen, on Tin Minnow's aft deck. Null when the crew models are missing.</summary>
        public CrewCreator creator {get;private set;}
        Page menuPage;
        int tab;                                            // Board picked on the Practice and Settings pages.
        int chosen=-1;                                      // Board under the pointer or picked with the arrow keys. -1: none.
        Vector2 pointer;                                    // Where the mouse was last, so arrow keys are not overruled by a still mouse.
        int menuFrame=-10;                                  // Last frame the menu was drawn.
        bool keyPage;                                       // The F1 menu shows the keys.
        bool wantOnline;                                    // Host with a join code. The real switch, online, is set only when hosting.
        Action pending;float pendingAt;                     // What a clicked board starts, and when, so the bell is heard first.
        readonly List<Saved> saves=new List<Saved>();       // Newest first.
        readonly List<(string text,Action act)> options=new List<(string,Action)>(); // What the boards say now, top to bottom.
        TrialMenu decks;                                    // The other practice decks. Null when the game was opened without them.
        Vector2 keyScroll,panelScroll;
        GUISkin menuSkin;                                   // Look of the panel. Made on first use.
        Texture2D ribbon;                                   // Behind the small words of the title. Made on first use.
        GUIStyle paint;                                     // Lettering of the boards and the title.
        readonly List<UnityEngine.Object> dressing=new List<UnityEngine.Object>(); // Made for the skin, destroyed with the game.

        static bool Linked=>!string.IsNullOrEmpty(Application.cloudProjectId); // Join codes work in this build.
#if UNITY_EDITOR || DEVELOPMENT_BUILD
        bool Scouting=>inlet && inlet.scrub;                // An editor tool is placing the camera.
#else
        const bool Scouting=false;
#endif
        static string SaveFolder=>Path.Combine(Application.persistentDataPath,
#if MINNOW_COMMERCIAL
            "Payday-Commercial");
#else
            "Payday");
#endif

        void PrepareMenu()
        {
            wantOnline=PlayerPrefs.GetInt(OnlinePref,1)!=0;
            decks=FindAnyObjectByType<TrialMenu>();
            if(!view.closet || !view.closet.wardrobe)return;
            var spot=new GameObject("Crew creator").transform;
            spot.SetParent(view.hull,false);
            // By the wheelhouse door, facing the stern and the morning sun, with nothing in the 4.6 m the camera needs.
            spot.SetLocalPositionAndRotation(new Vector3(0,0,-.9f),Quaternion.Euler(0,180,0));
            creator=spot.gameObject.AddComponent<CrewCreator>();
            creator.closet=view.closet;creator.eye=eyes;
        }
        void DisposeMenu(){foreach(var item in dressing)Destroy(item);}

        // Companies this player is the owner of. A damaged file or somebody else's is left out here, and left alone on disk.
        void FindSaves()
        {
            saves.Clear();
            if(!Directory.Exists(SaveFolder))return;
            foreach(string file in Directory.GetFiles(SaveFolder,"company-*.bin").OrderByDescending(File.GetLastWriteTimeUtc))
            {
                try
                {
                    var book=PortCodec.Load(file);
                    if(book.Members.Count==0 || Lacks(book))continue;
                    var owner=book.Members[0];
                    if(!Guid.TryParse(PlayerPrefs.GetString("minnow.profile."+owner.Name,""),out var id) || id!=owner.Profile)continue;
                    saves.Add(new Saved{Slot=Path.GetFileNameWithoutExtension(file).Substring("company-".Length),Captain=owner.Name,
                        Note=$"Contract {book.Period}, ${book.Cash}"});
                }
                catch(Exception e){Debug.LogWarning("Left out of the menu: "+file+". "+e.Message);}
                if(saves.Count==5)break;
            }
        }

        void Turn(Page to)
        {
            if(menuPage==Page.Settings)SaveComfort();
            menuPage=to;chosen=-1;Pick(0);
            if(!ValidPort(port))port="7777";                // Their boxes may be out of sight on the new page.
            if(!ValidPort(joinPort))joinPort="7777";
            if(to==Page.Home || to==Page.Company)FindSaves();
            if(to==Page.Join && Linked && address=="127.0.0.1")address=""; // Friends send a code, not this computer's own address.
        }
        // Opens another part of the same page. to: which one. The name is checked, as only some parts show its box.
        void Pick(int to)
        {
            tab=to;Keys.Forget();panelScroll=keyScroll=default;
            if(Payday.ValidName(skipper))return;
            skipper=PlayerPrefs.GetString(Application.isEditor?"minnow.editor":"minnow.name",""); // The last name that worked.
            if(!Payday.ValidName(skipper))skipper="Captain";
        }
        static bool ValidPort(string typed)=>ushort.TryParse(typed,out var number) && number!=0;
        // Every click rings the bell.
        void Ding(){if(menuScene)menuScene.Ring(bell,Level(Bus.Alerts));}
        // host: with a join code when the player wants one. Joining and solo practice never need it.
        void Begin(Action start,bool host=false)
        {
            pending=()=>{online=host && wantOnline && Linked;if(!host && !ValidPort(port))port="7777";start();};pendingAt=Time.unscaledTime+.45f;
        }
        // Runs what a board started, once the bell has been heard. Called every frame the menu is up.
        void StartPending()
        {
            if(pending==null || Time.unscaledTime<pendingAt)return;
            var start=pending;pending=null;start();
        }
        void Resume(Saved save){slotName=save.Slot;skipper=save.Captain;}

        // What the boards say.
        void Fill()
        {
            options.Clear();
            void Add(string text,Action act)=>options.Add((text,act));
            switch(menuPage)
            {
                case Page.Home:
                    void Learn()=>Add("LEARN TO FISH",()=>Begin(HostTrial));
                    if(saves.Count>0)Add("CONTINUE",()=>{Resume(saves[0]);Begin(()=>Connect(true,true),true);});
                    else Learn(); // A first launch starts here.
                    Add("START A COMPANY",()=>Turn(Page.Company));
                    Add("JOIN A CREW",()=>Turn(Page.Join));
                    if(saves.Count>0)Learn();
                    Add("PRACTICE",()=>Turn(Page.Practice));
                    if(creator)Add("YOUR CREW MEMBER",()=>Begin(creator.Show));
                    Add("SETTINGS",()=>Turn(Page.Settings));
                    break;
                case Page.Company:
                    Add(saves.Any(s=>s.Slot==slotName)?"RESUME":"SET SAIL",()=>Begin(()=>Connect(true,true),true));break;
                case Page.Join:
                    Add("JOIN",()=>Begin(()=>Connect(false)));break;
                case Page.Practice:
                    foreach(var row in Lessons)if(row.name!="NORTHBOUND" || HasNorthbound)
                        {string name=row.name;Add(name,()=>Pick(Array.FindIndex(Lessons,l=>l.name==name)));}
                    break;
                case Page.Settings:
                    Add("KEYS",()=>Pick(0));Add("VIEW",()=>Pick(1));Add("SOUND AND HUD",()=>Pick(2));break;
            }
        }
        // The practice boards, and what the panel says about each.
        static readonly (string name,string about)[] Lessons={
            ("FISHING","Rods and mackerel on Tin Minnow, with schools that move with the seed. Learn to fish on the first page keeps them still."),
            ("NETS","Set the ring net round a school, close it and haul. One steers, one works the winch. Alone, the autopilot steers."),
            ("LONGLINE","Bait a tub, run the line out, then haul it and land the fish."),
            ("BLUE HERON","The second boat: her trawl, the sorting deck and the hold."),
            ("ICE STRAIT","Freezing spray. Knock the ice off before she leans."),
            ("NORTHBOUND","The crab boat: set and lift pots, sort crab and keep it alive."),
            ("MORE","Other practice decks and the tools for testers.")};

        void MainMenu(float width,float height)
        {
            if(Time.frameCount-menuFrame>1 && Event.current.type==EventType.Layout){Turn(Page.Home);pending=null;} // Just back from a trip.
            menuFrame=Time.frameCount;
            if(creator && creator.Open)return;              // It fills the screen with its own rows.
            DressMenu();
            var old=GUI.skin;GUI.skin=menuSkin;
            if(Event.current.type==EventType.Layout)Fill();
            Title(width);
            if(menuPage!=Page.Home)SidePanel(width,height);
            bool stop=running || dialing;                   // Connecting, so the last board cancels.
            Boards(stop);
            if(status!="Ready" && status!="Connected")
            {
                var bar=new Rect(width-470,height-62,440,48);
                Solid(bar.x,bar.y,bar.width,bar.height,new Color(deep.r,deep.g,deep.b,.92f));Solid(bar.x,bar.y,4,bar.height,honey);
                GUI.Label(new Rect(bar.x+16,bar.y+4,bar.width-24,bar.height-6),status);
            }
            GUI.skin=old;
        }
        // The game's name in the top right corner: large cream letters on a dark rim, and a red ribbon. The words are in GameName.
        void Title(float width)
        {
            if(Event.current.type!=EventType.Repaint)return;
            bool home=menuPage==Page.Home;                  // The other pages have a panel below, so the name is smaller there.
            const float Room=470,Gap=.9f,Flag=.54f;         // Widest line, distance between lines and height of the ribbon. The last two are shares of the letters' size.
            int lines=GameName.Lines.Length;
            paint.fontSize=100;float widest=1;
            foreach(string line in GameName.Lines){measure.text=line;widest=Mathf.Max(widest,paint.CalcSize(measure).x);}
            int size=Mathf.FloorToInt(Mathf.Min((home?172:122)/(lines*Gap+Flag),100*Room/widest));
            float middle=width-(home?295:250),top=home?26:14,high=size*1.3f; // high: room for one line, so no letter is cut off.
            Rect Line(int i)=>new Rect(middle-320,top+size*Gap*(i+.5f)-high/2,640,high);
            for(int i=0;i<lines;i++)Rim(Line(i),GameName.Lines[i],size);
            for(int i=0;i<lines;i++)
            {
                const int Bands=8;                          // Cream above runs into gold below, in steps too small to see.
                var all=Line(i);
                for(int b=0;b<Bands;b++)
                {
                    float from=b==0?0:.25f+.5f*b/Bands; // Where this step starts, as a share of the line's height.
                    // It runs on to the foot and the next step covers the rest, so no gap can show the dark rim between two steps.
                    GUI.BeginClip(new Rect(all.x,all.y+all.height*from,all.width,all.height*(1-from)));
                    Lettering(new Rect(0,-all.height*from,all.width,all.height),GameName.Lines[i],size,
                        Color.Lerp(new Color(1,.97f,.87f),new Color(1,.8f,.52f),(b+.5f)/Bands));
                    GUI.EndClip();
                }
            }
            if(GameName.Ribbon=="")return;
            int small=Mathf.RoundToInt(size*.34f);
            string words=string.Join(" ",GameName.Ribbon.ToCharArray()); // Letters set wide.
            paint.fontSize=small;measure.text=words;
            float tall=size*Flag,wide=Mathf.Max(paint.CalcSize(measure).x+tall*2.4f,widest*size/160);
            if(!ribbon)ribbon=Ribbon(wide/tall);
            var at=new Rect(middle-wide/2,top+size*(lines*Gap+.03f),wide,tall);
            GUI.DrawTexture(at,ribbon);
            Lettering(at,words,small,new Color(1,.95f,.82f));
        }
        // The dark rim behind large letters, thicker below. size: height of the letters.
        void Rim(Rect at,string text,int size)
        {
            float rim=size*.1f;
            for(int layer=0;layer<2;layer++)for(int i=0;i<16;i++)
            {
                float a=i*Mathf.PI/8;                       // Sixteen copies in a circle, then sixteen a little lower.
                Lettering(new Rect(at.x+rim*Mathf.Cos(a),at.y+rim*Mathf.Sin(a)+layer*size*.07f,at.width,at.height),text,size,new Color(.02f,.12f,.18f));
            }
        }
        // Paints a red ribbon with pointed ends and a dark rim. shape: its width as a share of its height.
        Texture2D Ribbon(float shape)
        {
            const int Tall=96;                              // Pixels.
            int wide=Mathf.RoundToInt(Tall*shape);
            float half=Tall/2f,tip=Tall*.36f,slant=Mathf.Sqrt(1+tip*tip/(half*half)); // tip: length of a point. slant: turns a sideways distance into one straight from its edge.
            var t=new Texture2D(wide,Tall,TextureFormat.RGBA32,true){hideFlags=HideFlags.HideAndDontSave,wrapMode=TextureWrapMode.Clamp};
            var dots=new Color[wide*Tall];
            for(int y=0;y<Tall;y++)for(int x=0;x<wide;x++)
            {
                float up=Mathf.Abs(y+.5f-half),aside=Mathf.Abs(x+.5f-wide/2f);
                float inside=Mathf.Min(half-1-up,(wide/2f-1-aside-tip*up/half)/slant); // Pixels from the edge.
                var c=Color.Lerp(new Color(.02f,.12f,.18f),new Color(.88f,.27f,.14f),inside-9);
                c.a=Mathf.Clamp01(inside+.5f);dots[y*wide+x]=c;
            }
            t.SetPixels(dots);t.Apply();dressing.Add(t);return t;
        }
        // Words in the menu's own letters.
        void Lettering(Rect at,string text,int size,Color color)
        {
            // The release build shows text darker than its colour, as if it were a linear one. gamma undoes that.
            paint.alignment=TextAnchor.MiddleCenter;paint.fontSize=size;paint.normal.textColor=color.gamma;GUI.Label(at,text,paint);
        }

        // stop: the bottom board cancels the connection, and the others wait.
        void Boards(bool stop)
        {
            var e=Event.current;
            bool idle=!Busy && pending==null;               // The boards may be used.
            string last=stop?"CANCEL":menuPage==Page.Home?"QUIT":"BACK";
            Action leave=stop?(Action)CancelStart:menuPage==Page.Home?(Action)(()=>Begin(Application.Quit)):()=>Turn(Page.Home);
            void Press(int board)
            {
                bool bottom=board==MenuScene.Quit;
                if(!bottom && (!idle || board>=options.Count) || bottom && !stop && !idle)return;
                Ding();(bottom?leave:options[board].act)();
            }
            // Arrow keys and Enter work too, unless a text box or the key page is using the keyboard.
            if(e.type==EventType.KeyDown && GUIUtility.keyboardControl==0 && !Keys.Busy)
            {
                int count=options.Count+1,now=chosen==MenuScene.Quit?options.Count:chosen; // Boards in use, and which one is picked.
                if(e.keyCode==KeyCode.DownArrow)now=(now+1)%count;
                else if(e.keyCode==KeyCode.UpArrow)now=now<=0?count-1:now-1;
                else if((e.keyCode==KeyCode.Return || e.keyCode==KeyCode.KeypadEnter) && chosen>=0){e.Use();Press(chosen);return;}
                else if(e.keyCode==KeyCode.Escape && menuPage!=Page.Home){e.Use();Press(MenuScene.Quit);return;}
                else now=-2;
                if(now>=-1){chosen=now==options.Count?MenuScene.Quit:now;e.Use();}
            }
            var old=GUI.matrix;
            bool moved=false;int under=-1;                  // The mouse has moved, and the board it is on.
            if(e.type==EventType.Repaint)
            {
                GUI.matrix=Matrix4x4.identity;moved=(e.mousePosition-pointer).sqrMagnitude>1;pointer=e.mousePosition;
            }
            for(int i=0;i<MenuScene.Boards;i++)
            {
                bool bottom=i==MenuScene.Quit,used=bottom || i<options.Count;
                if(menuScene && e.type==EventType.Layout)menuScene.Hang(i,used);
                if(!used)continue;
                string text=bottom?last:options[i].text;
                Rect face;                                  // The board in its own units, one to a pixel, or plain on the left without a buoy.
                if(menuScene && menuScene.gameObject.activeSelf)
                {
                    if(!menuScene.Face(i,eyes,out var middle,out var right,out var down))continue;
                    var m=Matrix4x4.identity;Vector2 x=right.normalized,y=down.normalized;
                    m.m00=x.x;m.m10=x.y;m.m01=y.x;m.m11=y.y;m.m03=middle.x;m.m13=middle.y;
                    GUI.matrix=m;
                    face=new Rect(-right.magnitude,-down.magnitude,2*right.magnitude,2*down.magnitude);
                }
                else
                {
                    GUI.matrix=old;face=new Rect(40,(bottom?7:i)*62+130,300,48);
                    Solid(face.x,face.y,face.width,face.height,chosen==i?new Color(.1f,.4f,.36f):deep);
                }
                if(face.Contains(e.mousePosition))
                {
                    under=i;
                    if(e.type==EventType.MouseDown && e.button==0){e.Use();GUIUtility.keyboardControl=0;GUI.matrix=old;Press(i);return;}
                }
                if(e.type!=EventType.Repaint)continue;
                // Dark letters on the plank, cream on the painted boards.
                var ink=bottom?new Color(.27f,.1f,.03f):new Color(.96f,.9f,.72f);
                if(!idle && !(bottom && stop))ink.a=.45f;
                int size=Mathf.Max(8,Mathf.RoundToInt(face.height*(bottom?.56f:.72f)));
                paint.fontSize=size;measure.text=text;
                float wide=paint.CalcSize(measure).x,room=face.width*.8f; // Long words shrink to fit between the nails.
                if(wide>room)size=Mathf.Max(8,Mathf.FloorToInt(size*room/wide));
                Lettering(face,text,size,ink);
            }
            GUI.matrix=old;
            if(moved)chosen=under;
        }

        bool Press(string text,float high=36)
        {
            if(!GUILayout.Button(text,GUILayout.Height(high)))return false;
            Ding();return true;
        }
        static string Field(string label,string value,int most){GUILayout.Label(label);return GUILayout.TextField(value,most);}
        void OnlineChoice(string label)
        {
            if(!Linked){GUILayout.Label("This build has no online service. Friends join with your IP address and port.");port=Field("Port",port,5);return;}
            bool on=GUILayout.Toggle(wantOnline,label);
            if(on!=wantOnline){wantOnline=on;PlayerPrefs.SetInt(OnlinePref,on?1:0);Ding();}
            if(!wantOnline)port=Field("Port, for friends who join by IP address",port,5);
        }
        // Who to join: a code, or an address with its port.
        void JoinFields()
        {
            bool direct=JoinCode.IsAddress(address);        // Read before the box, so typing cannot add a box halfway through an event.
            address=Field("Join code, or the host's IP address",address,48);
            if(direct)joinPort=Field("The host's port",joinPort,5);
        }
        void SidePanel(float width,float height)
        {
            var area=new Rect(width-470,166,440,Mathf.Max(200,height-240));
            Solid(area.x,area.y,area.width,area.height,new Color(deep.r,deep.g,deep.b,.9f));Solid(area.x,area.y,area.width,4,honey);
            GUILayout.BeginArea(new Rect(area.x+18,area.y+16,area.width-36,area.height-28));
            GUI.enabled=!Busy && pending==null;             // Locks the text too, so it cannot change while a join code is looked up.
            if(menuPage!=Page.Settings)panelScroll=GUILayout.BeginScrollView(panelScroll);
            switch(menuPage)
            {
                case Page.Company:
                    GUILayout.Label("<b>Run your own boat.</b> A company needs two players to sail. The captain signs each contract, and everyone is paid from the catch.");
                    skipper=Field("Your name. Use the same one every time.",skipper,16);
                    slotName=Field("Company name. A new name starts a new company.",slotName,16);
                    OnlineChoice("Get a join code for friends");
                    allowPranks=GUILayout.Toggle(allowPranks,"Allow crew pranks");
#if MINNOW_COMMERCIAL
                    ledgerOnly=GUILayout.Toggle(ledgerOnly,"Host simulated fittings");
#endif
                    if(saves.Count>0)GUILayout.Label("<b>Your companies</b>");
                    foreach(var save in saves)if(Press($"{save.Slot}     {save.Captain}     {save.Note}",30))Resume(save);
                    break;
                case Page.Join:
                    GUILayout.Label("<b>Sail with a friend.</b> Ask the host for their join code. It is on their desk and in their F1 menu.");
                    skipper=Field("Your name. Use the same one every time.",skipper,16);
                    JoinFields();break;
                case Page.Practice:PracticePanel();break;
                case Page.Settings:
                    if(tab==0)KeyOptions();
                    else if(tab==1){panelScroll=GUILayout.BeginScrollView(panelScroll);ComfortOptions();GUILayout.EndScrollView();}
                    else {DeckOptions();GUILayout.Label("Microphone and crew volume are in the F1 menu during a trip.");GUILayout.Label("The Sounding's map: © OpenStreetMap contributors and Overture Maps Foundation (openstreetmap.org/copyright). Heights: U.S. Geological Survey, and Terrain Tiles.");}
                    break;
            }
            if(menuPage!=Page.Settings)GUILayout.EndScrollView();
            GUI.enabled=true;
            GUILayout.EndArea();
        }
        void PracticePanel()
        {
            var lesson=Lessons[tab];
            GUILayout.Label("<b>"+lesson.name+"</b>\n"+lesson.about);
            if(lesson.name=="MORE"){MorePanel();return;}
            Action host=null,join=null;
            switch(lesson.name)
            {
                case "FISHING":host=DynamicTrial;join=()=>Connect(false);break;
                case "NETS":host=HostNetFishing;join=()=>Connect(false,netRig:true,catching:true);break;
                case "LONGLINE":host=HostLineTrial;join=()=>Connect(false,lineRig:true);break;
                case "BLUE HERON":host=HostHeronTrial;join=()=>Connect(false,boat:Boat.BlueHeron);break;
                case "ICE STRAIT":ExpectIceCoast();host=()=>HostIceTrial(Boat.TinMinnow);join=JoinIceTrial;break;
                case "NORTHBOUND":host=HostNorthboundTrial;join=()=>Connect(false,boat:Boat.Northbound);break;
            }
            if(Press("Start"))Begin(host);
            if(lesson.name=="ICE STRAIT")
            {
                if(Press("Start on the Blue Heron"))Begin(()=>HostIceTrial(Boat.BlueHeron));
                if(HasNorthbound && Press("Start on the Northbound"))Begin(()=>HostIceTrial(Boat.Northbound));
            }
            GUILayout.Space(10);
            OnlineChoice("Get a join code for friends");
            if(Press("Start with friends"))Begin(host,true);
            if(lesson.name=="FISHING" && Press("Learn to fish with friends"))Begin(HostTrial,true); // The schools that stay put.
            if(lesson.name=="ICE STRAIT")
            {
                if(Press("Start on the Blue Heron with friends"))Begin(()=>HostIceTrial(Boat.BlueHeron),true);
                if(HasNorthbound && Press("Start on the Northbound with friends"))Begin(()=>HostIceTrial(Boat.Northbound),true);
            }
            GUILayout.Space(10);
            JoinFields();
            if(Press("Join a friend's practice"))Begin(join);
            GUILayout.Space(10);
            testSeed=Field("Seed. The same number gives the same day.",testSeed,11);
        }
        void MorePanel()
        {
            OnlineChoice("Get a join code for friends");
            JoinFields();                                   // Both serve every button below.
            GUILayout.Space(10);
            if(Press("Net gear only, without fish"))Begin(HostNetTrial);
            if(Press("Net gear only with friends"))Begin(HostNetTrial,true);
            if(Press("Join a friend's net gear practice"))Begin(()=>Connect(false,false,true));
#if !MINNOW_NO_TEST_MENU
            GUILayout.Label("<b>Test company</b>  Add money, fit any gear, pick the day, weather and time, and sail alone. Its saves are separate.");
            skipper=Field("Your name",skipper,16);slotName=Field("Company name",slotName,16);
            if(Press("Start or resume a test company"))Begin(HostTestSession,true);
            if(Press("Join a friend's test company"))Begin(JoinTestSession);
#endif
#if MINNOW_COMMERCIAL && (UNITY_EDITOR || DEVELOPMENT_BUILD)
            if(Press("New test company with the first contract cleared"))Begin(HostTestCompany);
#endif
            if(!decks || Application.isEditor)return;       // A restart there would open a second editor.
            GUILayout.Label("<b>Practice decks</b>  The game restarts to open one. Left Ctrl + Left Shift + M, pressed twice, comes back here.");
            for(int i=0;i<decks.titles.Length;i++)
            {
                if(decks.titles[i]==TrialMenu.Game)continue;
                int pick=i;                                 // The loop moves on before the click is acted on.
                if(Press(decks.titles[i],30))Begin(()=>decks.Restart(pick));
                GUILayout.Label(decks.notes[i]);
            }
        }
        // Every key a player can change. Shared by the main menu and F1.
        void KeyOptions()
        {
            Keys.Shown();
            GUILayout.Label(Keys.Waiting!=null?"<b>Press the new key.</b> Esc keeps the old one.":
                Keys.Note!=""?Keys.Note:"Click a key to change it. If the new one is taken, the two trade places.");
            keyScroll=GUILayout.BeginScrollView(keyScroll);
            foreach(var row in KeyMap.Rows)
            {
                GUILayout.BeginHorizontal();
                GUILayout.Label(row.Job);
                if(GUILayout.Button(Keys.Waiting==row.Name?"...":Keys.For(row.Name),GUILayout.Width(110))){if(local==null)Ding();Keys.Ask(row.Name);GUIUtility.keyboardControl=0;}
                GUILayout.EndHorizontal();
            }
            GUILayout.EndScrollView();
            bool was=GUI.enabled;GUI.enabled=was && Keys.Changed;
            if(GUILayout.Button("Back to the standard keys")){if(local==null)Ding();Keys.Reset();}
            GUI.enabled=was;
            GUILayout.Label("The mouse, Esc, F1 to F11 and 1 to 3 stay as they are.");
        }

        // Makes the panel's look from Unity's own skin on first use. Only works inside OnGUI.
        void DressMenu()
        {
            if(menuSkin)return;
            Texture2D Fill(Color c)
            {
                var t=new Texture2D(1,1){hideFlags=HideFlags.HideAndDontSave};
                t.SetPixel(0,0,c);t.Apply();dressing.Add(t);return t;
            }
            menuSkin=Instantiate(GUI.skin);menuSkin.hideFlags=HideFlags.HideAndDontSave;dressing.Add(menuSkin);
            var label=menuSkin.label;label.fontSize=15;label.wordWrap=true;label.richText=true;label.normal.textColor=paper;
            var button=menuSkin.button;button.fontSize=16;button.fontStyle=FontStyle.Bold;button.border=new RectOffset();
            button.normal.background=Fill(new Color(.07f,.32f,.29f));button.hover.background=button.focused.background=Fill(new Color(.1f,.44f,.39f));
            button.active.background=Fill(honey);button.active.textColor=deep;
            button.normal.textColor=button.hover.textColor=button.focused.textColor=paper;
            var field=menuSkin.textField;field.fontSize=18;field.border=new RectOffset();field.padding=new RectOffset(8,8,5,5);
            field.normal.background=field.hover.background=Fill(new Color(.02f,.06f,.085f));field.focused.background=Fill(new Color(.05f,.17f,.2f));
            field.normal.textColor=field.hover.textColor=field.focused.textColor=paper;
            var toggle=menuSkin.toggle;toggle.fontSize=15;
            toggle.normal.textColor=toggle.onNormal.textColor=toggle.hover.textColor=toggle.onHover.textColor=paper;
            var font=Resources.Load<Font>("LilitaOne");
            if(!font)Debug.LogWarning("LilitaOne is missing from Runtime/Resources, so the menu uses the standard font.");
            paint=new GUIStyle(label){font=font,wordWrap=false,richText=false,padding=new RectOffset(),margin=new RectOffset(),clipping=TextClipping.Overflow};
        }
    }
}
