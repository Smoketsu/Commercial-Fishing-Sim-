using UnityEngine;
using UnityEngine.InputSystem;
using UnityEngine.SceneManagement;

namespace Minnow
{
    // First scene of the combined build. It opens the game at once, whose main menu lists the other decks and comes back here to
    // start one. Each still runs as its own practice scene. Guide: Docs/Main-Menu.md.
    public sealed class TrialMenu : MonoBehaviour
    {
        public const string Game="Tin Minnow";      // Title of the full game.
        public string[] titles, notes, scenes;
        public CrewCreator creator;                              // The character creation screen. Null when the crew models are missing.
        bool picked;
        float leaveBy;

        void Start()
        {
            // "-trial 3" or "-trial Blue Heron" skips the menu, for scripted launchers and tests.
            var args=System.Environment.GetCommandLineArgs();
            int at=System.Array.IndexOf(args,"-trial");
            if(at<0||at+1>=args.Length)
            {
                // The list below shows only in the editor and in a build without the game.
                int game=System.Array.IndexOf(titles,Game);
                if(!Application.isEditor && game>=0)Open(game);
                return;
            }
            int pick=int.TryParse(args[at+1],out int n)?n-1:System.Array.IndexOf(titles,args[at+1]);
            if(pick>=0&&pick<scenes.Length)Open(pick);
            else Debug.LogError("Unknown -trial "+args[at+1]);
        }

        void Open(int i)
        {
            picked=true;
            DontDestroyOnLoad(gameObject);
            SceneManager.LoadScene(scenes[i]);
        }

        void Update()
        {
            // shortcut: going back restarts the program so no trial's network or static state leaks into the next; replace with in-place unloading if trials ever share a session
            var k=Keyboard.current;
            if(picked && k!=null && k.leftCtrlKey.isPressed && k.leftShiftKey.isPressed && k.mKey.wasPressedThisFrame)
            {
                // The same keys crouch, sprint and tie up in Sea Trial, so one press must not end a crew's session.
                if(Time.unscaledTime>leaveBy){leaveBy=Time.unscaledTime+3;return;}
                Restart(-1);
            }
        }
        /// <summary>Starts the program again. i: the trial to open, or -1 for the main menu.</summary>
        public void Restart(int i)
        {
            string program=System.Diagnostics.Process.GetCurrentProcess().MainModule.FileName;
            if(i<0)System.Diagnostics.Process.Start(program);else System.Diagnostics.Process.Start(program,"-trial "+(i+1));
            Application.Quit();
        }

        void OnGUI()
        {
            if(picked && Time.unscaledTime>leaveBy || !picked && creator && creator.Open)return;
            float s=Mathf.Max(1,Screen.height/720f);
            GUI.matrix=Matrix4x4.Scale(new Vector3(s,s,1));
            float w=Screen.width/s,h=Screen.height/s;
            if(picked)
            {
                GUI.depth=-100;
                GUI.color=new Color(.04f,.09f,.12f,.92f);
                GUI.DrawTexture(new Rect(w/2-230,h/2-32,460,64),Texture2D.whiteTexture);
                GUI.color=Color.white;
                GUI.Box(new Rect(w/2-230,h/2-32,460,64),"\nPress Left Ctrl + Left Shift + M again to leave this trial.\nA host ends the session for everyone.");
                return;
            }
            GUI.color=new Color(.04f,.09f,.12f);
            GUI.DrawTexture(new Rect(0,0,w,h),Texture2D.whiteTexture);
            GUI.color=Color.white;
            var head=new GUIStyle(GUI.skin.label){fontSize=30,fontStyle=FontStyle.Bold,alignment=TextAnchor.MiddleCenter};
            var small=new GUIStyle(GUI.skin.label){fontSize=13,alignment=TextAnchor.MiddleCenter,wordWrap=true};
            var button=new GUIStyle(GUI.skin.button){fontSize=17};
            GUI.Label(new Rect(0,26,w,44),"COMMERCIAL FISHING  /  TEST BUILD",head);
            GUI.Label(new Rect(0,70,w,22),"Choose what to play. Everyone in a crew picks the same one.",small);
            float row=Mathf.Min(62,(h-170)/Mathf.Max(1,scenes.Length)),x=w/2-330,y=110;
            for(int i=0;i<scenes.Length;i++,y+=row)
            {
                if(GUI.Button(new Rect(x,y,250,row-12),titles[i],button))
                    Open(i);
                GUI.Label(new Rect(x+266,y,400,row-12),notes[i],new GUIStyle(small){alignment=TextAnchor.MiddleLeft});
            }
            GUI.Label(new Rect(0,h-50,w,22),"Left Ctrl + Left Shift + M, pressed twice, returns to the main menu from any trial (the program restarts).",small);
            if(creator && GUI.Button(new Rect(w-214,28,190,40),"Your crew member",button))creator.Show();
            if(GUI.Button(new Rect(w/2-60,h-28,120,24),"Quit"))Application.Quit();
        }
    }
}
