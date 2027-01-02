using System.Collections;
using System.IO;
using System.Reflection;
using NUnit.Framework;
using UnityEngine;
using UnityEngine.InputSystem;
using UnityEngine.Rendering.HighDefinition;
using UnityEngine.InputSystem.LowLevel;
using UnityEngine.SceneManagement;
using UnityEngine.TestTools;

namespace Minnow
{
    // The main menu, the changeable keys and the first-trip guide in the real scene. Also saves pictures when there is a screen.
    public sealed class MainMenuSmoke
    {
        const BindingFlags Private=BindingFlags.Instance|BindingFlags.NonPublic;
        const string Pref="minnow.keys";                    // Where the game keeps the keys.
        static FieldInfo Field(string name)=>typeof(SeaTrial).GetField(name,Private); // Private field of the running game.

        [UnityTest]
        public IEnumerator BuoyCarriesTheMenuUntilATripStarts()
        {
            yield return SceneManager.LoadSceneAsync("Assets/MinnowGenerated/SeaTrial.unity");
            var trial=SeaTrial.Active;
            yield return new WaitForSecondsRealtime(2);
            var scene=trial.menuScene;
            Assert.That(scene && scene.gameObject.activeInHierarchy,Is.True,"generate Sea Trial again to get the buoy");
            int first=((ICollection)Field("saves").GetValue(trial)).Count>0?7:6; // Boards on the first page, with the crew member. Continue comes with a saved company.
            Assert.That(trial.creator,Is.Not.Null,"generate Sea Trial again to get the crew models");
            for(int i=0;i<MenuScene.Boards;i++)
            {
                bool used=i<first || i==MenuScene.Quit;
                bool seen=scene.Face(i,trial.eyes,out var middle,out var right,out var down);
                if(Application.isBatchMode && SystemInfo.graphicsDeviceType==UnityEngine.Rendering.GraphicsDeviceType.Null)continue;
                Assert.That(seen,Is.EqualTo(used),"board "+i);
                if(!seen)continue;
                Assert.That(middle.x-right.magnitude>0 && middle.x+right.magnitude<Screen.width*.6f,Is.True,"board "+i+" is beside the panel");
                Assert.That(middle.y>0 && middle.y<Screen.height,Is.True,"board "+i+" is on screen");
                Assert.That(right.x>0 && down.y>0,Is.True,"board "+i+" faces the player, the right way up");
                Assert.That(right.x,Is.GreaterThan(down.y*2),"board "+i+" is wide enough to read");
            }
            Assert.That(Vector3.Distance(trial.view.hull.position,trial.eyes.transform.position),Is.InRange(100f,160f),"Tin Minnow is far off");
            Assert.That(trial.inlet.enabled,Is.False,"the menu has its own view, so the inlet rests");
            var sun=trial.ocean.sun;
            Assert.That(-sun.transform.forward.y,Is.InRange(.05f,.2f),"a low sun");
            // Weather that changes behind the menu must not show there, and must be there when the menu goes.
            trial.ocean.Set(0,1,1);
            // The weather writes its light while it changes, and the menu puts its own back later in each frame, before anything is drawn.
            // This test looks in between, so it waits until the weather is done.
            float wait=(trial.ocean.settings?trial.ocean.settings.lightSeconds:6)+.5f; // Seconds.
            yield return new WaitForSeconds(wait);
            Assert.That(sun.intensity,Is.EqualTo(22000).Within(1),"the menu keeps its own light");
            scene.Hide();
            Assert.That(sun.intensity,Is.EqualTo(30000).Within(1),"the light of a cloudy day");
            trial.ocean.Set(0,1,0);
            yield return null;yield return null;
            foreach(var part in scene.GetComponentsInChildren<MeshRenderer>(true))
                Assert.That(part.sharedMaterials.Length,Is.EqualTo(1),part.name+" has parts without the menu's textures");
            // Whether the boat's hull wears its stronger menu colours.
            bool Painted()
            {
                var block=new MaterialPropertyBlock();
                foreach(var part in trial.view.hull.GetComponentsInChildren<Renderer>(true))
                    for(int i=0;i<part.sharedMaterials.Length;i++)
                    {
                        if(!part.sharedMaterials[i] || part.sharedMaterials[i].name!="Hull-Skin")continue;
                        part.GetPropertyBlock(block,i);
                        if(!block.isEmpty)return true;
                    }
                return false;
            }
            Assert.That(Painted(),Is.True,"the boat is painted for the menu");
            yield return Picture("Home");
            // The shark comes only now and then, so call it.
            typeof(MenuScene).GetField("passAt",Private).SetValue(scene,Time.time-5);
            yield return null;yield return null;
            var shark=(Transform)typeof(MenuScene).GetField("shark",Private).GetValue(scene);
            Assert.That(shark.gameObject.activeSelf,Is.True,"a shark is passing");
            Assert.That(shark.position.y,Is.InRange(-1f,1f),"with its fin out of the water");
            yield return Picture("Shark");
            var turn=typeof(SeaTrial).GetMethod("Turn",Private); // Opens a page, as a board does.
            var pages=turn.GetParameters()[0].ParameterType;
            foreach(string name in new[]{"Company","Join","Practice","Settings"})
            {
                turn.Invoke(trial,new[]{System.Enum.Parse(pages,name)});
                yield return new WaitForSecondsRealtime(.3f);
                Assert.That(((ICollection)Field("options").GetValue(trial)).Count,Is.LessThanOrEqualTo(MenuScene.Quit),name+" has more boards than the buoy");
                yield return Picture(name);
                if(name!="Practice")continue;
                // The second half of the practice boards, behind More.
                var lessons=(System.Array)typeof(SeaTrial).GetField("Lessons",BindingFlags.Static|BindingFlags.NonPublic).GetValue(null);
                typeof(SeaTrial).GetMethod("Pick",Private).Invoke(trial,new object[]{lessons.Length-1});
                yield return new WaitForSecondsRealtime(.3f);
                Assert.That(((ICollection)Field("options").GetValue(trial)).Count,Is.InRange(2,MenuScene.Quit),"the second half of the practice boards");
                yield return Picture("Practice, more");
            }
            turn.Invoke(trial,new[]{System.Enum.Parse(pages,"Home")});
            trial.creator.Show();
            yield return new WaitForSecondsRealtime(1.5f);
            Assert.That(Vector3.Distance(trial.eyes.transform.position,trial.creator.transform.position),Is.LessThan(6),"the camera is at the crew member");
            yield return Picture("Your crew member");
            trial.creator.Leave();
            yield return new WaitForSecondsRealtime(.3f);
            Assert.That(Vector3.Distance(trial.eyes.transform.position,trial.creator.transform.position),Is.GreaterThan(90),"and back at the buoy");
            // Boxes left empty on another page must not stop a start from the first page, which does not show them.
            foreach(string name in new[]{"port","joinPort","skipper"})Field(name).SetValue(trial,"");
            turn.Invoke(trial,new[]{System.Enum.Parse(pages,"Home")});
            foreach(string name in new[]{"port","joinPort","skipper"})Assert.That(Field(name).GetValue(trial),Is.Not.EqualTo(""),name);
            scene.Ring(FieldAudio.Load("Bell"),0);
            yield return new WaitForSecondsRealtime(.3f);
            yield return Picture("Rung");

            trial.HostTrial();
            yield return new WaitForSecondsRealtime(2);
            Assert.That(trial.net.IsHost,Is.True);
            Assert.That(scene.gameObject.activeSelf,Is.False,"no menu at sea");
            Assert.That(trial.inlet.enabled,Is.True,"the inlet is back");
            Assert.That(trial.eyes.GetComponent<HDAdditionalCameraData>().antialiasing,Is.EqualTo(HDAdditionalCameraData.AntialiasingMode.None),"the camera has its own setting back");
            Assert.That(Painted(),Is.False,"and so is her own paint");
            Assert.That(sun.intensity,Is.GreaterThan(50000),"and so is the light of day");
            Assert.That(trial.view.hull.position.magnitude,Is.LessThan(20),"Tin Minnow is back");
            yield return Picture("First trip");
            trial.net.Shutdown();
            yield return new WaitForSecondsRealtime(1.5f);
            Assert.That(scene.gameObject.activeSelf,Is.True,"back to the menu");
        }

        [UnityTest]
        public IEnumerator ChangedKeysReachTheGame()
        {
            string old=PlayerPrefs.GetString(Pref,"");      // The tester's own keys, put back at the end.
            var board=InputSystem.AddDevice<Keyboard>();
            // Lets the pretend keyboard work while another window has the focus. Both are put back at the end.
            var settings=InputSystem.settings;
            var away=settings.backgroundBehavior;var editor=settings.editorInputBehaviorInPlayMode;
            settings.backgroundBehavior=InputSettings.BackgroundBehavior.IgnoreFocus;
            settings.editorInputBehaviorInPlayMode=InputSettings.EditorInputBehaviorInPlayMode.AllDeviceInputAlwaysGoesToGameView;
            try
            {
                PlayerPrefs.SetString(Pref,"E=F;F=E");
                yield return SceneManager.LoadSceneAsync("Assets/MinnowGenerated/SeaTrial.unity");
                yield return null;
                Assert.That(Keys.Changed,Is.True);
                InputSystem.QueueStateEvent(board,new KeyboardState(Key.F));
                InputSystem.Update();
                Assert.That(board.eKey.isPressed,Is.True,"F now does the job of E");
                Assert.That(board.fKey.isPressed,Is.False,"and not its own");
                InputSystem.QueueStateEvent(board,new KeyboardState(Key.E,Key.W));
                InputSystem.Update();
                Assert.That(board.fKey.isPressed && board.wKey.isPressed && !board.eKey.isPressed,Is.True,"E does the job of F, and W is untouched");
                InputSystem.QueueStateEvent(board,new KeyboardState());
                InputSystem.Update();

                // Choosing a key: a key held since before is not the choice, and its release still reaches the game.
                InputSystem.QueueStateEvent(board,new KeyboardState(Key.W,Key.Q));
                InputSystem.Update();
                Keys.Ask("R");
                InputSystem.QueueStateEvent(board,new KeyboardState(Key.W));
                InputSystem.Update();
                Assert.That(Keys.Waiting,Is.EqualTo("R"),"a held key is not a choice");
                Assert.That(board.qKey.isPressed,Is.False,"Q was released");
                // The new press is taken for the setting and never reaches the game. W, held through the change, must be pressed again.
                InputSystem.QueueStateEvent(board,new KeyboardState(Key.W,Key.L));
                InputSystem.Update();
                Assert.That(board.wKey.isPressed,Is.False,"held through the change");
                Assert.That(Keys.Waiting,Is.Null);
                Assert.That(board.lKey.isPressed || board.rKey.isPressed,Is.False);
                InputSystem.QueueStateEvent(board,new KeyboardState());
                InputSystem.Update();
                InputSystem.QueueStateEvent(board,new KeyboardState(Key.L));
                InputSystem.Update();
                Assert.That(board.rKey.isPressed,Is.True,"L now does the job of R");
                Keys.Ask("T");
                for(int i=0;i<4;i++)yield return null;      // The key page is not on screen, so nothing may be chosen.
                Assert.That(Keys.Waiting,Is.Null,"forgotten without the key page");
                Keys.Reset();
                Assert.That(Keys.Changed,Is.False);

                // While the prompt offers R on E, a press of E is R until it is released, also when the prompt is gone by then.
                // The boat's display is not drawn here, so nothing else lends a key.
                InputSystem.QueueStateEvent(board,new KeyboardState());
                InputSystem.Update();
                Keys.Lend("R");
                InputSystem.QueueStateEvent(board,new KeyboardState(Key.E));
                InputSystem.Update();
                Assert.That(board.rKey.isPressed && !board.eKey.isPressed,Is.True,"E stands in for R");
                for(int i=0;i<4;i++)yield return null;
                InputSystem.QueueStateEvent(board,new KeyboardState(Key.E,Key.W));
                InputSystem.Update();
                Assert.That(board.rKey.isPressed && !board.eKey.isPressed,Is.True,"and stays R while it is held");
                InputSystem.QueueStateEvent(board,new KeyboardState());
                InputSystem.Update();
                Assert.That(board.rKey.isPressed,Is.False,"released");
                InputSystem.QueueStateEvent(board,new KeyboardState(Key.E));
                InputSystem.Update();
                Assert.That(board.eKey.isPressed && !board.rKey.isPressed,Is.True,"E is itself again");
                // A prompt with a real E takes over at once, without waiting for the loan to run out.
                InputSystem.QueueStateEvent(board,new KeyboardState());
                InputSystem.Update();
                Keys.Lend("R");Keys.Lend(null);
                InputSystem.QueueStateEvent(board,new KeyboardState(Key.E));
                InputSystem.Update();
                Assert.That(board.eKey.isPressed && !board.rKey.isPressed,Is.True,"the new prompt's own E");
                Keys.Lend("R");
                InputSystem.QueueStateEvent(board,new KeyboardState(Key.E,Key.W));
                InputSystem.Update();
                Assert.That(board.eKey.isPressed && !board.rKey.isPressed,Is.True,"and a press under way keeps its meaning");
            }
            finally
            {
                InputSystem.RemoveDevice(board);
                settings.backgroundBehavior=away;settings.editorInputBehaviorInPlayMode=editor;
                PlayerPrefs.SetString(Pref,old);PlayerPrefs.Save();
            }
        }

        // The left button at the shrimp table, from the mouse to the host's rules. It once raised the hands to catch a fish instead.
        [UnityTest]
        public IEnumerator LeftButtonGrabsAtTheShrimpTable()
        {
            var board=InputSystem.AddDevice<Keyboard>();var mouse=InputSystem.AddDevice<Mouse>();
            var settings=InputSystem.settings;
            var away=settings.backgroundBehavior;var editor=settings.editorInputBehaviorInPlayMode;
            settings.backgroundBehavior=InputSettings.BackgroundBehavior.IgnoreFocus;
            settings.editorInputBehaviorInPlayMode=InputSettings.EditorInputBehaviorInPlayMode.AllDeviceInputAlwaysGoesToGameView;
            try
            {
                yield return SceneManager.LoadSceneAsync("Assets/MinnowGenerated/SeaTrial.unity");
                var trial=SeaTrial.Active;
                trial.HostHeronTrial();
                var watch=(Watch)Field("sim").GetValue(trial);
                // Wait until the host's own player is aboard: joining puts them at their spawn place. At most 20 s.
                for(float end=Time.realtimeSinceStartup+20;(watch.Ship==null || watch.Crew[0].Id==0) && Time.realtimeSinceStartup<end;)yield return null;
                yield return new WaitForSecondsRealtime(2);
                if(!Application.isFocused)Assert.Ignore("The game reads no input without the focus. Click the Game view and run this again.");
                Assert.That(watch.Ship!=null && watch.Crew[0].Id!=0,Is.True,"Blue Heron practice is running with a player aboard");
                trial.view.heightTrial=1; // Average height. The pitch below is worked out for it.
                Field("roll").SetValue(trial,1f); // The camera leans as far as the boat, so the yaw and pitch below are deck directions.
                var table=watch.Ship.Trawl.Table;
                var feet=new System.Numerics.Vector3(-1.4f,0,5.17f-HeronHull.Mid);feet.Y=Deck.Floor(feet); // Where a player stands to sort.
                watch.Crew[0].Board(feet);
                table.Load(4,0,1,3); // One small fish, so nothing pinches.
                bool held=false;     // The hand took it.
                int frames=0,lost=0; // Frames so far, and those in which another mouse had taken over from the test's.
                string seen="no press reached the host"; // What the host had at the latest press, for the failure message.
                // start: when the presses began, in seconds.
                for(float start=Time.realtimeSinceStartup;Time.realtimeSinceStartup<start+8 && !held;frames++)
                {
                    if(Mouse.current!=mouse)lost++;
                    board.MakeCurrent();mouse.MakeCurrent(); // Every frame: the PC's own mouse takes over whenever it moves.
                    var to=table.Strays[0].At-new System.Numerics.Vector2(feet.X,feet.Z+HeronHull.Mid); // From the feet to the fish.
                    Field("yaw").SetValue(trial,Mathf.Repeat(Mathf.Atan2(to.X,to.Y)*Mathf.Rad2Deg,360));
                    Field("pitch").SetValue(trial,Mathf.Atan2(Minnow.Heron.ShrimpTable.Eye-Minnow.Heron.ShrimpTable.Top-Minnow.Heron.ShrimpTable.Over,to.Length())*Mathf.Rad2Deg);
                    // Half a second up, half a second down. Every grab needs a new press, so one that misses gets another try.
                    bool down=(Time.realtimeSinceStartup-start)%1>.5f;
                    InputSystem.QueueStateEvent(mouse,down?new MouseState().WithButton(MouseButton.Left):new MouseState());
                    yield return null;
                    held=table.Strays[0].Seat==0;
                    var hand=watch.Ship.Plant.Crew[0]; // The sailor as the table sees them.
                    if(hand.Input.Has(Buttons.Reel))
                        seen=$"at {hand.Pos}, yaw {hand.Yaw:F1}, pitch {hand.Pitch:F1}, {watch.Crew[0].Mode}, {watch.Crew[0].Hands}, "+
                            $"at the table {Minnow.Heron.ShrimpTable.At(hand)}, hand on {Minnow.Heron.ShrimpTable.Aim(hand.Pos,hand.Yaw,hand.Pitch)}, fish at {table.Strays[0].At}";
                }
                Assert.That((bool)Field("raised").GetValue(trial),Is.False,"no hands up for a thrown fish on this boat");
                Assert.That(held,Is.True,$"the fish is in the hand. Host at the latest press: {seen}. "+
                    $"Test mouse button {mouse.leftButton.isPressed}, another mouse took over in {lost} of {frames} frames, menu {Field("menu").GetValue(trial)}, focus {Application.isFocused}");
            }
            finally
            {
                InputSystem.RemoveDevice(mouse);InputSystem.RemoveDevice(board);
                settings.backgroundBehavior=away;settings.editorInputBehaviorInPlayMode=editor;
                if(SeaTrial.Active && SeaTrial.Active.net.IsListening)SeaTrial.Active.net.Shutdown();
            }
            yield return null;
        }

        static IEnumerator Picture(string name)
        {
            if(SystemInfo.graphicsDeviceType==UnityEngine.Rendering.GraphicsDeviceType.Null)yield break;
            yield return new WaitForEndOfFrame();
            string folder=Path.Combine(Application.temporaryCachePath,"MainMenu"); // Same place as the other tests' pictures.
            Directory.CreateDirectory(folder);
            var shot=ScreenCapture.CaptureScreenshotAsTexture();
            File.WriteAllBytes(Path.Combine(folder,name+".png"),shot.EncodeToPNG());
            Object.Destroy(shot);
            Debug.Log("Picture: "+Path.Combine(folder,name+".png"));
        }
    }
}
