using System.Linq;
using Unity.Netcode;
using UnityEngine;

namespace Minnow
{
    // The menu during a trip, on Esc or F1: boards on the left, and the page they open on the right. The game keeps running behind it.
    // MenuLook.cs holds the look. Guide: Docs/Menus.md.
    public sealed partial class SeaTrial
    {
        enum PausePage { Keys, Voice, Settings, Practice }
        PausePage pausePage;                    // The page on the right.
        Vector2 trialScroll;                    // Of the practice page.

        void PauseMenu()
        {
            var old=GUI.matrix;                 // Put back at the end.
            float s=Mathf.Min(Screen.width/PageWide,Screen.height/PageHigh); // Pixels to a page unit, as at the desk.
            GUI.matrix=Matrix4x4.Scale(new Vector3(s,s,1));
            GUI.skin=MenuLook.Skin;
            float w=Screen.width/s,h=Screen.height/s,x=(w-PageWide)/2+90; // Size of the screen, and the left edge of the boards.
            MenuLook.Fill(new Rect(0,0,w,h),new Color(.02f,.07f,.1f,.6f));
            MenuLook.Head(new Rect(x,52,350,60),"MENU",54,MenuLook.Cream);
            float y=130;                        // Top of the next board.
            bool Board(string text,Color paint)
            {
                bool pressed=MenuLook.Board(new Rect(x,y,350,72),text,paint,30);y+=86;
                return pressed;
            }
            void Open(string text,PausePage to)
            {
                if(!Board(text,pausePage==to?MenuLook.Blue:MenuLook.Teal))return;
                pausePage=to;keyPage=false;Keys.Forget();GUIUtility.keyboardControl=0;
            }
            if(Board("RESUME",MenuLook.Orange))ClosePause();
            Open("KEYS",PausePage.Keys);
            Open("VOICE",PausePage.Voice);
            Open("SETTINGS",PausePage.Settings);
            if(board==null)Open("PRACTICE",PausePage.Practice);
            else if(pausePage==PausePage.Practice)pausePage=PausePage.Keys;
            bool sure=Time.unscaledTime-leaveAsked<4; // Pressed once, not long ago.
            if(Apart(Board(sure?"REALLY?":"LEAVE GAME",MenuLook.Red)))
            {
                if(sure){leaveAsked=-9;net.Shutdown();}else leaveAsked=Time.unscaledTime;
            }
            if(joinCode!="" && net.IsHost)
            {
                var card=new Rect(x,h-206,350,150);
                MenuLook.Box(card,MenuLook.Ink,16);
                MenuLook.Head(new Rect(card.x+24,card.y+14,302,50),"CODE "+joinCode,38,MenuLook.Cream);
                if(MenuLook.Board(new Rect(card.x+24,card.y+78,302,54),"COPY",MenuLook.Teal,24))GUIUtility.systemCopyBuffer=joinCode;
            }
            // Top of the page. It moves down to leave room for the warnings, which DangerHud draws 45 menu units apart from 16 on.
            float top=dangers.Count==0?40:(16+45*dangers.Count)*old.m11/s+6;
            var panel=new Rect(x+374,top,1046,h-40-top);
            MenuLook.Box(panel,MenuLook.Panel,16);
            var a=new Rect(panel.x+34,panel.y+26,panel.width-68,panel.height-52); // Room for the page.
            switch(pausePage)
            {
                case PausePage.Keys:KeysPage(a);break;
                case PausePage.Voice:
                    MenuLook.Head(new Rect(a.x,a.y,a.width,44),"Voice",34,MenuLook.Cream);
                    Column(new Rect(a.x,a.y+58,Mathf.Min(620,a.width),a.height-58),VoiceControls);break;
                case PausePage.Settings:
                    Column(new Rect(a.x,a.y,470,a.height),()=>{panelScroll=GUILayout.BeginScrollView(panelScroll);ComfortOptions();GUILayout.EndScrollView();});
                    Column(new Rect(a.xMax-470,a.y,470,a.height),DeckOptions);break;
                case PausePage.Practice:Column(new Rect(a.x,a.y,620,a.height),PracticeTools);break;
            }
            GUI.matrix=old;
        }
        static void Column(Rect at,System.Action draw){MenuLook.Area(at);draw();GUILayout.EndArea();}
        void ClosePause(){menu=false;keyPage=false;Keys.Forget();SaveComfort();Lock();}

        // The keys for the boat and the gear this player has now, or the list to change them.
        void KeysPage(Rect a)
        {
            MenuLook.Head(new Rect(a.x,a.y,500,44),"Keys",34,MenuLook.Cream);
            if(MenuLook.Board(new Rect(a.xMax-230,a.y-4,230,50),keyPage?"DONE":"CHANGE KEYS",MenuLook.Teal,22)){keyPage=!keyPage;Keys.Forget();}
            if(keyPage){Column(new Rect(a.x,a.y+64,Mathf.Min(720,a.width),a.height-64),KeyOptions);return;}
            if(Event.current.type!=EventType.Repaint)return;
            var groups=MenuWords.Keys(Deck.Boat,Rigged,IceNow!=null,Powered,board==null);
            const int columns=3;
            const float line=34,title=46,gap=18; // Heights of a key, of a group's name, and between two groups.
            float all=groups.Sum(g=>title+g.Lines.Length*line+gap),room=a.height-70; // Height of every group in one column, and of the page.
            float wide=a.width/columns,x=a.x,y=a.y+70;
            for(int i=0,column=0;i<groups.Count;i++)
            {
                float high=title+groups[i].Lines.Length*line; // Of this group.
                // Starts a new column when this one is full, or has its share.
                if(column<columns-1 && y>a.y+70 && (y+high>a.y+70+room || y-a.y-70>=all/columns-high/2)){column++;x+=wide;y=a.y+70;}
                MenuLook.Head(new Rect(x,y,wide-20,36),groups[i].Title,25,MenuLook.Gold);
                y+=title;
                foreach(string text in groups[i].Lines)
                {
                    var part=PromptLine.Read(text)[0];
                    const float side=122;       // Room for the pictures of the keys.
                    float keys=0;               // Their width.
                    foreach(string key in part.Keys)keys+=DrawKey(key,0,0,19,false)+3;
                    float at=x+side-keys,mid=y+line/2; // Left edge of the next key, and the middle of the line.
                    foreach(string key in part.Keys)at+=DrawKey(key,at,mid,19,true)+3;
                    MenuLook.Say(new Rect(x+side+10,y,wide-side-16,line),(part.Before==""?"":part.Before+": ")+part.Words,MenuLook.Cream,17,TextAnchor.MiddleLeft);
                    y+=line;
                }
                y+=gap;
            }
        }

        // Drills and switches for practice, where there is no company to spoil.
        void PracticeTools()
        {
            trialScroll=GUILayout.BeginScrollView(trialScroll);
            MenuLook.Title("Practice");
            view.heightTrial=MenuLook.Row(view.heightTrial,"SHORT","AVERAGE","TALL");
            if(MenuLook.Board("GO OVERBOARD  (F6)"))local.UseRpc(ActionKey.Overboard);
            if(MenuLook.Board("BACK ABOARD  (F7)"))local.UseRpc(ActionKey.Respawn);
            if(net.IsHost)
            {
                bool alone=net.ConnectedClientsIds.Count==1; // Nobody has joined.
                bool pranks=MenuLook.Switch(sim.Pranks,"Crew pranks");
                if(pranks!=sim.Pranks)
                {
                    allowPranks=pranks;sim.SetPranks(pranks);PlayerPrefs.SetInt("minnow.pranks",pranks?1:0);
                }
                MenuLook.Title("Drills");
                if(MenuLook.Board("SINKING AND TOW  (F2)"))ReturnDrill(ReturnKind.Sinking);
                if(MenuLook.Board("MOVING SQUALL"))Drill(false,true);
                if(MenuLook.Board("SQUALL  (F4)"))Drill(false);
                if(MenuLook.Board("TWO LEAKS  (F5)"))Drill(true);
                if(Deck.Boat==Boat.BlueHeron && MenuLook.Board("KRAKEN  (CTRL+F4)"))KrakenDrill();
                if(alone)GUILayout.Label("F10  Practice mate\nF11  Catch drill");
                if(NetFishing)GUILayout.Label("Delete  Winch power");
                else if(Rigged is RailKit.Longline or RailKit.Gill)GUILayout.Label("Delete  Hauler power");
                else if(Rigged==RailKit.Squid)GUILayout.Label("Delete  Lamp power");
                GUILayout.Label("Insert  Power trial\nHome  Warm intake\nEnd  Jam cutter");
                MenuLook.Title("Sea");
                int sea=MenuLook.Row(-1,"CALM  (1)","SWELL  (2)","STORM  (3)");
                if(sea>=0)Preset(sea);
                float gain=MenuLook.Slide("Wave height",ocean.Gain,.1f,1.35f);
                int weather=MenuLook.Row(ocean.Weather,"CLEAR","OVERCAST","FOG");
                if(!sim.Risk.Spatial)ocean.Set(ocean.SeaState,gain,weather);
                if(alone && ocean.contact && MenuLook.Board("OCEAN: "+Loud(oceanNames[oceanMode])))SetOceanMode((oceanMode+1)%oceanNames.Length);
                MenuLook.Title("Boat");
                sim.Throttle=MenuLook.Slide("Throttle",sim.Throttle,-.55f,1);
                if(MenuLook.Board("STOP THE BOAT")){vessel.body.linearVelocity=Vector3.zero;sim.Throttle=0;}
                int weight=MenuLook.Row(-1,"WEIGHT TO PORT","NO WEIGHT","WEIGHT TO STARBOARD");
                if(weight>=0)sim.Shift(weight-1,previous);
                if(MenuLook.Board("TOTE BACK TO STARBOARD  (F9)"))sim.Box.Restore();
                if(MenuLook.Board("RESET BOAT AND CREW  (F8)"))ResetTrial();
            }
            GUILayout.EndScrollView();
        }
    }
}
