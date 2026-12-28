using System.IO;
using UnityEngine;

namespace Minnow
{
    // The box on the main menu that offers a newer version of the game. The work is done in Core/Updater.cs. Guide: Docs/Updates.md.
    public sealed partial class SeaTrial
    {
        static Updater updater;                             // One for as long as the game runs, so a download goes on during a trip. Null in a build without a version.
        static int gameVersion;                             // The number of this build, shown on the main menu.
        Updater.Step updateStep;                            // What the box shows. Read once a frame, because the work changes it at any time.

        static void StartUpdater()
        {
            if(updater!=null || Application.isEditor || !Updater.ReadStamp(Application.dataPath,out gameVersion,out string key))return;
            updater=new Updater(Updater.Site,Path.GetDirectoryName(Application.dataPath),gameVersion,key,note=>Debug.Log("[Update] "+note));
            updater.Look();
        }
        /// <summary>The swap script waits for this game to close. TrialMenu asks every frame, on every page and in every trial.</summary>
        public static bool UpdateLeaving=>updater!=null && updater.Now==Updater.Step.Leaving;
        /// <summary>From the press on Restart until the game closes. The other boards are off meanwhile.</summary>
        static bool Restarting=>updater!=null && (updater.Now==Updater.Step.Starting || updater.Now==Updater.Step.Leaving);
        static string Megabytes(double bytes)=>Mathf.Max(1,(float)(bytes/1e6)).ToString("0")+" MB";

        // foot: the lower edge of the box.
        void UpdateBox(float width,float foot)
        {
            if(updater==null)return;
            if(status=="Ready" || status=="Connected")MenuLook.Say(new Rect(width-250,foot+8,220,22),"Version "+gameVersion,MenuLook.Soft,15,TextAnchor.MiddleRight);
            if(Event.current.type==EventType.Layout)updateStep=updater.Now;
            if(updateStep==Updater.Step.Looking || updateStep==Updater.Step.None)return;
            string head,about="",main="",other="";          // The title, the words below it and the one or two boards.
            bool moving=false;                              // Shows a bar.
            switch(updateStep)
            {
                case Updater.Step.Found:
                    head=$"VERSION {updater.NewVersion} IS OUT";main="DOWNLOAD "+Megabytes(updater.Download);
                    about=(updater.Notes+"\nA crew needs the same version to play together.").Trim();break;
                case Updater.Step.Fetching:
                    head=$"DOWNLOADING VERSION {updater.NewVersion}";other="CANCEL";moving=true;
                    about=$"{Megabytes(updater.Download*(double)updater.Share)} of {Megabytes(updater.Download)}. You can play meanwhile.";break;
                case Updater.Step.Building:
                    head=$"PREPARING VERSION {updater.NewVersion}";other="CANCEL";moving=true;
                    double left=updater.Left;               // Seconds, or -1 while it is too early to tell.
                    about="You can play meanwhile."+(left<0?"":left<60?" Less than a minute left.":$" About {left/60+.5:0} minutes left.");break;
                case Updater.Step.Failed:
                    head="THE UPDATE FAILED";about=updater.Problem;main="TRY AGAIN";other="OPEN WEBSITE";break;
                default:                                    // Ready, Starting and Leaving.
                    head=$"VERSION {updater.NewVersion} IS READY";main=updateStep==Updater.Step.Ready?"RESTART TO UPDATE":"RESTARTING...";break;
            }
            float words=about==""?0:Mathf.Min(150,MenuLook.SayHeight(about,404,16)+10); // Height of the words, so long notes cannot reach the title.
            float high=62+words+(moving?22:0)+50;
            var box=new Rect(width-470,foot-high,440,high);
            MenuLook.Box(box,MenuLook.Panel,16);
            MenuLook.Head(new Rect(box.x+18,box.y+12,404,34),head,24,MenuLook.Gold);
            if(words>0)
            {
                GUI.BeginClip(new Rect(box.x+18,box.y+50,404,words));
                MenuLook.Say(new Rect(0,0,404,words),about,MenuLook.Cream,16);
                GUI.EndClip();
            }
            if(moving)
            {
                var bar=new Rect(box.x+18,box.y+52+words,404,12);
                MenuLook.Box(bar,MenuLook.Ink,6);
                MenuLook.Box(new Rect(bar.x,bar.y,Mathf.Max(12,bar.width*updater.Share),12),MenuLook.Good,6);
            }
            float y=box.yMax-54,wide=main!="" && other!=""?197:404; // Top and width of the boards.
            bool free=!Busy && pending==null && !Restarting;
            if(main!="" && MenuLook.Board(new Rect(box.x+18,y,wide,42),main,MenuLook.Orange,19,free))
            {
                Ding();
                if(updateStep!=Updater.Step.Ready)updater.Fetch();
                else {PlayerPrefs.Save();updater.Install(System.Diagnostics.Process.GetCurrentProcess().Id);}
            }
            if(other!="" && MenuLook.Board(new Rect(box.xMax-18-wide,y,wide,42),other,MenuLook.Teal,19,free))
            {
                Ding();
                if(updateStep==Updater.Step.Failed)Application.OpenURL(Updater.Site);else updater.Cancel();
            }
        }
    }
}
