#if !MINNOW_NO_TEST_MENU
using System.Collections;
using System.IO;
using System.Reflection;
using NUnit.Framework;
using UnityEngine;
using UnityEngine.SceneManagement;
using UnityEngine.TestTools;

namespace Minnow
{
    // Opens every page of the desk, the menu at sea and the settings, and saves a picture of each when there is a screen.
    // A page that throws fails the test. A person still has to look at the pictures. Guide: Docs/Menus.md.
    public sealed class MenuImages
    {
        const BindingFlags Hidden=BindingFlags.Instance|BindingFlags.NonPublic; // Private members of the running game.

        [UnityTest,Timeout(180000)]
        public IEnumerator EveryPage()
        {
            yield return SceneManager.LoadSceneAsync("Assets/MinnowGenerated/SeaTrial.unity");
            var trial=SeaTrial.Active;
            string slot="qa"+System.Guid.NewGuid().ToString("N").Substring(0,14); // Throwaway save name.
            string path=Path.Combine(Application.persistentDataPath,"Payday-Test","company-"+slot+".bin");
            string folder=Path.Combine(Application.temporaryCachePath,"Menus");   // Where the pictures go.
            bool screen=SystemInfo.graphicsDeviceType!=UnityEngine.Rendering.GraphicsDeviceType.Null && !Application.isBatchMode;
            FieldInfo Field(string name)=>typeof(SeaTrial).GetField(name,Hidden);
            // Sets a field of the game. An enum is named by its word.
            void Set(string name,object value)
            {
                var field=Field(name);
                field.SetValue(trial,field.FieldType.IsEnum && value is string word?System.Enum.Parse(field.FieldType,word):value);
            }
            IEnumerator Picture(string name,float wait=.4f) // wait: seconds for what the page loads.
            {
                yield return new WaitForSecondsRealtime(wait);
                if(!screen)yield break;
                yield return new WaitForEndOfFrame();
                var shot=ScreenCapture.CaptureScreenshotAsTexture();
                Directory.CreateDirectory(folder);
                File.WriteAllBytes(Path.Combine(folder,name+".png"),shot.EncodeToPNG());
                Object.Destroy(shot);
            }
            try
            {
                yield return new WaitForSecondsRealtime(1);
                var turn=typeof(SeaTrial).GetMethod("Turn",Hidden); // Opens a page of the main menu, as a board does.
                var pages=turn.GetParameters()[0].ParameterType;
                foreach(var (page,tabs) in new[]{("Company",1),("Join",1),("Practice",7),("Settings",3)})for(int i=0;i<tabs;i++)
                {
                    turn.Invoke(trial,new[]{System.Enum.Parse(pages,page)});
                    Set("tab",i);yield return Picture($"0 Main menu {page} {i+1}");
                }
                turn.Invoke(trial,new[]{System.Enum.Parse(pages,"Home")});

                Set("slotName",slot);
                trial.HostTestSession();
                yield return new WaitForSecondsRealtime(2);
                var company=(Payday)Field("company").GetValue(trial);
                yield return Picture("1 Trip, first day",4); // The chart is painted in the background.
                Assert.That(company.TestMoney(20000,300),Is.True);
                Assert.That(company.TestDay(3,1),Is.True,"three jobs to pick from");
                for(int i=0;i<3;i++){Set("deskTab","Trip");Set("offer",i);yield return Picture($"1 Trip, job {i+1}",4);}
                foreach(string item in new[]{"Winch2","Net","LineKit","Heron","Northbound"})
                {
                    Set("deskTab","Shop");Set("quoted",item);yield return Picture("2 Shop "+item);
                }
                foreach(string tab in new[]{"Crew","Training","Pay"}){Set("deskTab",tab);yield return Picture("3 "+tab,1);}
                Assert.That(company.TestDay(1,2),Is.True);
                foreach(string tab in new[]{"Trip","Pay"}){Set("deskTab",tab);yield return Picture("4 Day two "+tab,tab=="Trip"?4:.6f);}

                trial.PortRequest(1,new PortOrder{Action=PortAction.Depart,Revision=company.Book.Revision});
                yield return new WaitForSecondsRealtime(1);
                Assert.That(trial.Ledger.Stage,Is.EqualTo(TripStage.Sailing));
                Set("menu",true);
                foreach(string page in new[]{"Keys","Voice","Settings"}){Set("pausePage",page);yield return Picture("5 At sea "+page);}
                Set("pausePage","Keys");Set("keyPage",true);yield return Picture("5 At sea change keys");
                Set("keyPage",false);Set("menu",false);
                if(screen)Debug.Log("Menu pictures in "+folder);
            }
            finally
            {
                trial.net.Shutdown();
                foreach(string suffix in new[]{"",".lock",".new"})File.Delete(path+suffix);
            }
            // The practice page is there only without a company.
            yield return new WaitForSecondsRealtime(1);
            trial.HostTrial();
            yield return new WaitForSecondsRealtime(2);
            Set("menu",true);Set("pausePage","Practice");yield return Picture("6 Practice tools");
            trial.net.Shutdown();
        }
    }
}
#endif
