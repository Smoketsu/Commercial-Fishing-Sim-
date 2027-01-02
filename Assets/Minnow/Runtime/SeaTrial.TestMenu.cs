// The test menu is in every build unless MINNOW_NO_TEST_MENU is added to
// Project Settings > Player > Scripting Define Symbols. Add it for a serious playthrough.
#if !MINNOW_NO_TEST_MENU
using System;
using System.Linq;
using UnityEngine;

namespace Minnow
{
    public sealed partial class SeaTrial
    {
        public void HostTestSession()=>TestConnect(true);
        public void JoinTestSession()=>TestConnect(false);
        // host: start or resume a test company here. Otherwise join a friend's.
        void TestConnect(bool host)
        {
            testRequest=true;
            try{Connect(host,host);}
            finally{testRequest=false;} // The ordinary buttons must never inherit it.
        }

        // Tools panel and the TEST COMPANY strip. A component of its own so it draws over the desk.
        // No button here sends anything to another player. The host changes its own game, and guests see the result
        // through the normal updates, so a guest has no order to send or forge.
        public sealed class TestMenu : MonoBehaviour
        {
            internal SeaTrial trial;     // The game this menu belongs to.
            bool open;                   // Panel unfolded. At sea it shows only while the F1 menu is up.
            string note="";              // Result of the last button, shown at the top of the panel.
            int contract=1,day=1;        // Day picked on the panel, not yet applied.
            Vector2 scroll;              // Panel scroll position.
            GUIStyle strip;              // Text of the TEST COMPANY strip. Made on first use.
            static readonly int[] Minutes={15,10,5,2}; // Choices for the time left.
            static readonly string[] contracts=Enumerable.Range(1,Payday.TestContracts).Select(n=>n.ToString()).ToArray(); // One button for each contract the menu can jump to.

            // This player hosts, and the company was started as a test. Checked again inside every ledger change.
            public bool Allowed=>trial.net.IsHost && trial.local!=null && trial.company!=null && trial.company.Book.Testing;
            // Every player in a test company sees the strip, guests included.
            public bool Marked=>trial.local!=null && trial.board!=null && trial.board.Testing;

            const float Bar=14;          // Height of the yellow strip, menu units.
            void OnGUI()
            {
                if(!trial || trial.evidence!=null)return;
                GUI.depth=-50; // In front of the game's own screens.
                GUI.matrix=Matrix4x4.Scale(Vector3.one*Mathf.Min(Screen.width/1120f,Mathf.Clamp(Screen.height/850f,.65f,1.7f)));
                float width=Screen.width/GUI.matrix.m00,height=Screen.height/GUI.matrix.m11; // Screen size in menu units.
                if(!Marked)return; // The main menu starts it, under Practice and More.
                bool pier=trial.AtPier; // In port. Otherwise at sea.
                bool desk=pier && !trial.Walking && !trial.reviewing; // The desk is on screen.
                bool ready=Allowed && !trial.latest.RecoveryClock.Active && (pier?desk:trial.menu); // The tools can be opened now.
                var bar=new Rect(0,desk?height-Bar:0,width,Bar); // The strip. At the bottom of the desk, whose tabs are at the top.
                Strip(bar,ready?"   /   CLICK HERE FOR TEST TOOLS":Allowed && !pier?"   /   F1 FOR TEST TOOLS":"");
                if(!ready)return;
                if(GUI.Button(bar,GUIContent.none,GUIStyle.none))open=!open; // The strip is the button, so nothing else is covered.
                if(open)Panel(new Rect(8,58,292,Mathf.Min(660,height-70)),pier);
            }
            // bar: where it goes. how: the way to open the tools, or nothing.
            void Strip(Rect bar,string how)
            {
                if(strip==null)strip=new GUIStyle(GUI.skin.label){fontSize=10,fontStyle=FontStyle.Bold,
                    alignment=TextAnchor.MiddleCenter,padding=new RectOffset()};
                strip.normal.textColor=deep;
                GUI.color=honey;GUI.DrawTexture(bar,Texture2D.whiteTexture);GUI.color=Color.white;
                GUI.Label(bar,"TEST COMPANY   /   NOT A REAL SAVE"+how,strip);
            }

            // done: whether the game accepted the change. ok, refused: what to tell the host.
            void Say(bool done,string ok,string refused="Not possible right now")=>note=done?ok:refused;
            // Makes one change to the books and sends the new books to everyone.
            void Book(Func<Payday,bool> change,string ok)
            {
                if(!Allowed || trial.returnClock.Active)return;
                var before=trial.company.Book.Stage; // Stage before the change, for the normal transition code.
                Say(change(trial.company),ok,trial.company.Frozen?trial.company.Error:"Not possible right now");
                trial.PortTransition(before);
            }
            void Panel(Rect area,bool pier)
            {
                GUI.color=new Color(deep.r,deep.g,deep.b,.96f);GUI.DrawTexture(area,Texture2D.whiteTexture);GUI.color=Color.white;
                GUILayout.BeginArea(area,GUI.skin.box);
                GUILayout.Label("<b>TEST TOOLS    /    Host only</b>");
                if(note!="")GUILayout.Label(note);
                scroll=GUILayout.BeginScrollView(scroll);
                if(pier)PortTools();else SeaTools();
                GUILayout.EndScrollView();
                GUILayout.EndArea();
                // Clicks that miss a button must not reach the desk underneath.
                var e=Event.current;
                if((e.isMouse || e.type==EventType.ScrollWheel) && area.Contains(e.mousePosition))e.Use();
            }
            void PortTools()
            {
                var b=trial.company.Book;
                if(trial.company.Frozen){GUILayout.Label("A save failed. Retry it on the desk first.");return;}
                GUILayout.Label($"<b>Money</b>    Company ${b.Cash}");
                GUILayout.BeginHorizontal();
                if(GUILayout.Button("+ $1,000"))Book(p=>p.TestMoney(1000,0),"Added $1,000 to the company");
                if(GUILayout.Button("+ $10,000"))Book(p=>p.TestMoney(10000,0),"Added $10,000 to the company");
                GUILayout.EndHorizontal();
                if(GUILayout.Button("+ $1,000 to every wallet aboard"))Book(p=>p.TestMoney(0,1000),"Added $1,000 to each wallet");

                GUILayout.Space(8);GUILayout.Label("<b>Boat gear</b>    Free. Fitted when you next depart.");
                // Straight from the game's own list, so new gear appears here by itself.
                foreach(Installation item in Enum.GetValues(typeof(Installation)))
                {
                    if(item==Installation.Northbound && !trial.HasNorthbound)continue; // A company with her cannot open without her model.
                    bool has=trial.company.Book.Trade.Owns(item);
                    if(GUILayout.Toggle(has,$" {MenuWords.Name(item)}{(Aboard(item)?"":"    (books only)")}")!=has)
                        Book(p=>p.TestGear(item,!has),has?$"{item} removed":$"{item} added");
                }
                GUILayout.Label("Books only: the company owns it, but the boat has nothing to show or use for it yet.");

                GUILayout.Space(8);GUILayout.Label("<b>Crew</b>");
                if(GUILayout.Button("All personal gear and full training for all"))Book(p=>p.TestCrew(),"Crew equipped and trained");

                GUILayout.Space(8);GUILayout.Label("<b>Contract and day</b>    Money, gear and crew carry over.");
                contract=1+GUILayout.Toolbar(contract-1,contracts);
                day=1+GUILayout.Toolbar(day-1,new[]{"Day 1","2","3"});
                if(GUILayout.Button($"Go to contract {contract}, day {day}"))
                    Book(p=>p.TestDay(contract,day),$"Now at contract {contract}, day {day}");
                GUILayout.Label("Depart from the desk as usual. You can go alone. Weather, time and fish are here at sea, under F1.");
            }
            void SeaTools()
            {
                var sim=trial.sim;
                if(!trial.Sailing){GUILayout.Label("Wait for the trip to start.");return;}
                GUILayout.Label($"<b>Time left</b>    {trial.company.Left/3000}:{trial.company.Left/50%60:00}    Forward only");
                GUILayout.BeginHorizontal();
                foreach(int m in Minutes)
                    if(GUILayout.Button(m+" min"))Skip(m*60);
                if(GUILayout.Button("10 s"))Skip(10);
                GUILayout.EndHorizontal();

                GUILayout.Space(8);GUILayout.Label("<b>Sea</b>    Replaces today's own storm.");
                GUILayout.BeginHorizontal();
                if(GUILayout.Button("Calm"))Sea(0,"Calm sea");
                if(GUILayout.Button("Swell"))Sea(1,"Swell");
                if(GUILayout.Button("Storm"))Sea(2,"Storm");
                GUILayout.EndHorizontal();
                GUILayout.Label("Sky");
                int sky=trial.ocean.Weather,pick=GUILayout.Toolbar(sky,new[]{"Clear","Overcast","Fog"}); // Current and chosen sky.
                if(pick!=sky)
                {
                    Sea(trial.ocean.SeaState,""); // Ends any storm, which would set the sky back.
                    trial.ocean.Set(trial.ocean.SeaState,trial.ocean.Gain,pick);note="Sky changed";
                }
                GUILayout.BeginHorizontal();
                if(GUILayout.Button("Moving storm"))Say(trial.Drill(false,true),"A storm front is coming in");
                if(GUILayout.Button("Squall"))Say(trial.Drill(false),"Squall in 25 seconds");
                GUILayout.EndHorizontal();
                if(GUILayout.Button("Two leaks"))Say(trial.Drill(true),"Both seams are leaking");
                if(GUILayout.Button("Run aground ahead"))Say(trial.Strand(),"Aground on the first beach ahead","Point the bow at a natural shore first");

                if(GUILayout.Button("Sharks"))Say(trial.SharkDrill(),"Sharks will come once the net is out, away from squalls and leaks",
                    "Fit the net to Tin Minnow first, or wait until these sharks leave");
                if(Deck.Boat==Boat.BlueHeron && GUILayout.Button("Kraken"))Say(trial.KrakenDrill(),"The kraken takes hold in 25 seconds",
                    "It needs deep water in reach, no squall within 190 seconds, a dry boat that floats free, and no other danger");

                if(GUILayout.Button("Pelicans"))Say(trial.PelicanDrill(),"Pelicans come when you sell at least 8 boxed fish","They are here already");
                if(GUILayout.Button("Sea junk ahead"))Say(trial.JunkDrill(),"A piece of sea junk appears ahead once she sails above 5 knots","Finish the one that is here first");
                if(GUILayout.Button("All the finds on the roof"))Say(trial.RoofDrill(),"The duck, gnome, disco ball, flamingo and trophy are on the wheelhouse roof","They are all there already");

                GUILayout.Space(8);GUILayout.Label("<b>Fish</b>");
                // The chest and its pads are Tin Minnow's. The Heron keeps her catch in crates in the hold.
                if(Deck.Big)GUILayout.Label(Deck.Pick("","The Blue Heron has no ice chest to fill. Catch fish with her "+(Region.Now.Id==RegionId.NoioBay?"poles.":"net."),
                    "The Northbound has no ice chest to fill. Catch crab with her pots."));
                if(sim.Crab!=null && GUILayout.Button("Pots in the water are ready to lift"))
                    Say(sim.Crab.Ripen(),"Every pot in the water has soaked long enough","No pot is in the water");
                if(!Deck.Big && GUILayout.Button("Fill the ice chest and all free pads"))
                {
                    // Iced longline or net fish still need a pad of their own, or the sale would be refused.
                    bool loose=trial.kit!=null && trial.kit.Iced.Count>0 || trial.haul!=null && trial.haul.Count(Berth.Iced)>0;
                    Say(!loose && sim.TestFill(trial.board?.Contract.Fish==MarketFish.Pollock),"Every free pad has a sealed box of fish",
                        loose?"Finish the open box of iced fish first":"Already full, or someone is holding a fish or a box");
                }
            }
            // seconds: time left in the day after the skip.
            void Skip(int seconds)
            {
                bool done=trial.company.TestTime(seconds*50,ref trial.sim.Fishing);
                trial.publish|=done;
                Say(done,"Skipped ahead","Less time than that is left already");
            }
            // index: 0 calm, 1 swell, 2 storm, as in practice. text: what to tell the host.
            void Sea(int index,string text)
            {
                // Preset only clears a moving storm. This also ends a squall that is counting down.
                trial.sim.Risk.Practice(false);trial.sim.Risk.Until=-3000;
                trial.ocean.Set(index,1,index);note=text;
            }
            // Gear that is really in the game. Add an item to RealFit when its model and controls join the company game.
            bool Aboard(Installation item)=>trial.RealFit(item);
        }
    }
}
#endif
