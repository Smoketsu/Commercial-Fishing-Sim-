using System.Collections;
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
        bool loading;                                            // The picked scene is on its way in.

        void Start()
        {
            Debug.Log($"First scene up after {Time.realtimeSinceStartup:F1} s"); // Tells a slow first scene from a slow game scene.
            if(!Application.isEditor)
            {
                // An update is moving this game's files, or a power cut stopped one that now goes on. Its script opens the game when it is done.
                string folder=System.IO.Path.GetDirectoryName(Application.dataPath); // Where Minnow.exe is.
                if(Updater.Swapping(folder) || Updater.ReadStamp(Application.dataPath,out _,out _) && Updater.Resume(folder,System.Diagnostics.Process.GetCurrentProcess().Id)){picked=loading=true;Application.Quit();return;}
            }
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
            picked=loading=true;
            DontDestroyOnLoad(gameObject);
            StartCoroutine(Load(scenes[i]));
        }

        // In the background, because the first start from a hard disk reads for half a minute and a window that answers nothing looks broken.
        IEnumerator Load(string scene)
        {
            yield return null;yield return null;                 // Two frames to draw LOADING. Its fonts might otherwise wait for the whole scene.
            var usual=Application.backgroundLoadingPriority;     // Put back afterwards, or loading during play would take more of each frame.
            Application.backgroundLoadingPriority=ThreadPriority.High; // Nothing else runs meanwhile.
            int sync=QualitySettings.vSyncCount;                 // Put back afterwards too.
            bool measuring=System.Array.IndexOf(System.Environment.GetCommandLineArgs(),"-vesselRun")>=0; // That run turns it off for good, without picking a rate.
            QualitySettings.vSyncCount=0;                        // Loading goes on in small steps between frames, and waiting for the screen would hold up each one.
            Debug.Log($"Game scene asked for after {Time.realtimeSinceStartup:F1} s");
            AsyncOperation load=null;                            // Stays null when the scene is not in the build. The list comes back then.
            try{load=SceneManager.LoadSceneAsync(scene);}
            catch(System.Exception e){Debug.LogException(e);}
            if(load!=null)load.completed+=_=>{Application.backgroundLoadingPriority=usual;if(Application.targetFrameRate<0 && !measuring)QualitySettings.vSyncCount=sync;loading=false;}; // A recording script picks its own rate in Awake, and keeps it.
            else {Application.backgroundLoadingPriority=usual;QualitySettings.vSyncCount=sync;picked=loading=false;}
        }

        void Update()
        {
            if(SeaTrial.UpdateLeaving){Application.Quit();return;} // The script waits for that, swaps the files and starts the game again.
            // shortcut: going back restarts the program so no trial's network or static state leaks into the next; replace with in-place unloading if trials ever share a session
            var k=Keyboard.current;
            if(picked && !loading && k!=null && k.leftCtrlKey.isPressed && k.leftShiftKey.isPressed && k.mKey.wasPressedThisFrame)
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
            if(!loading && picked && Time.unscaledTime>leaveBy || !picked && creator && creator.Open)return;
            float s=Mathf.Max(1,Screen.height/720f);
            GUI.matrix=Matrix4x4.Scale(new Vector3(s,s,1));
            float w=Screen.width/s,h=Screen.height/s;
            if(loading){MenuLook.Head(new Rect(0,h/2-30,w,60),"LOADING",40,MenuLook.Cream,TextAnchor.MiddleCenter);return;}
            if(picked)
            {
                GUI.depth=-100;
                GUI.color=new Color(.04f,.09f,.12f,.92f);
                GUI.DrawTexture(new Rect(w/2-230,h/2-32,460,64),Texture2D.whiteTexture);
                GUI.color=Color.white;
                GUI.Box(new Rect(w/2-230,h/2-32,460,64),"\nPress Left Ctrl + Left Shift + M again to leave this trial.\nA host ends the session for everyone.");
                return;
            }
            GUI.skin=MenuLook.Skin;
            MenuLook.Fill(new Rect(0,0,w,h),MenuLook.Panel);
            MenuLook.Head(new Rect(0,22,w,44),GameName.Full+"  /  TEST BUILD",30,MenuLook.Cream,TextAnchor.MiddleCenter);
            MenuLook.Say(new Rect(0,68,w,26),"Everyone in a crew picks the same one.",MenuLook.Soft,17,TextAnchor.MiddleCenter);
            float row=Mathf.Min(62,(h-170)/Mathf.Max(1,scenes.Length)),x=w/2-330,y=110; // Height of a row, left edge, and top of the next row.
            for(int i=0;i<scenes.Length;i++,y+=row)
            {
                if(MenuLook.Board(new Rect(x,y,250,row-12),titles[i],MenuLook.Teal,19))
                    Open(i);
                MenuLook.Say(new Rect(x+266,y,400,row-12),notes[i],MenuLook.Cream,15,TextAnchor.MiddleLeft);
            }
            MenuLook.Say(new Rect(0,h-62,w,22),"Left Ctrl + Left Shift + M, pressed twice, returns to the main menu from any trial.",MenuLook.Soft,15,TextAnchor.MiddleCenter);
            if(creator && MenuLook.Board(new Rect(w-214,24,190,40),"YOUR CREW MEMBER",MenuLook.Teal,17))creator.Show();
            if(MenuLook.Board(new Rect(w/2-60,h-38,120,32),"QUIT",MenuLook.Red,16))Application.Quit();
        }
    }
}
