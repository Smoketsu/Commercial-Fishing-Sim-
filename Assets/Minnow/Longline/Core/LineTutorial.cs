using System;
using System.Linq;
using V=System.Numerics.Vector3;

namespace Minnow.Longline
{
    /// <summary>The tutorial for Tin Minnow's longline. The others are in Core/Tutorial.cs. Guide: Docs/Tutorials.md.</summary>
    public static class LineTutorial
    {
        const int Ground=1;                           // Long ledge in BottomGround.All: cod, with open water all round.
        const float Course=120;                       // Way she points and runs the line out, degrees. The current then keeps the marker near the rail.
        const float Pace=1.5f;                        // Speed while the hooks go out, metres a second. 3 knots.
        const float Soak=60;                          // Seconds the line lies on the bottom, as in KitGuide's tip.
        const float Near=4.3f;                        // A marker this close to the roller can be hooked, metres. The rule allows 4.7.
        const float Close=3.2f;                       // She comes this close before she stops for it.

        /// <summary>w: the host's rules. kit: the line and its fish, or null before the first tick.</summary>
        public static Tutorial Make(Watch w,Func<DeckKit> kit)
        {
            Set S()=>kit()?.Gear;
            V start=BottomGround.All[Ground].Point-Soundings.Unit(Course)*24;
            bool At(Stage s)=>S()!=null && S().Stage>=s && S().Stage!=Stage.Closed; // A line given up has got nowhere.
            bool Out(EndPhase p)=>S()!=null && (S().Phase>=p || At(Stage.Soak)); // This far with the two ends.
            bool All()=>S().Released==S().Hooks.Length; // Every hook is over the side.
            V pen=default;                            // Where the cod lie, world metres.
            void Help(Frame hull)
            {
                var s=S();if(s==null)return;
                // The cod lie along the way she is about to go, also when a second line is set further on.
                if(s.Released==0)pen=Fishery.Flat(hull.Origin)+Soundings.Unit(Course)*24;
                Tutorial.Keep(w.Grounds.Groups.First(g=>g!=null && g.Species==StockKind.Cod),pen);
                if(!s.Snagged)foreach(var h in s.Hooks)h.Snag=false; // A snag needs someone at the wheel to clear it.
                bool sail=s.Stage==Stage.Setting && s.Phase>=EndPhase.FloatA || s.Stage>=Stage.Soak && s.Stage<Stage.Done;
                if(!sail){if(w.Led)w.DropPath(PathEnd.Arrived);return;}
                w.Lead(hull.Origin+Soundings.Unit(Course)*(s.Stage>=Stage.Soak?12:80),hull,Pace); // Further than the line reaches. From the soak on she only holds still or goes to the buoy.
                if(!w.Led)return;                     // The player has the wheel or drew a path, or land is in the way.
                bool paying=s.Stage==Stage.Setting && s.Phase==EndPhase.Paying && !All() && s.Crossed==0;
                bool fetch=s.Stage==Stage.Soak && KitGuide.Gap(s,s.B)>(w.Path.Beside!=null?Close:Near);
                w.Path.Beside=fetch?s.B:(V?)null;
                w.Path.Still=!paying && !fetch;
            }
            Func<V?> rail=()=>LineRig.Control,tub=()=>LineRig.TubA.Centre+V.UnitY*.5f,chest=()=>IceStation.Opening;
            return new Tutorial(TutorialKind.Line,"Alone? Set 3 kn, then leave the wheel",new[]{
                new TutorialStep("Bait every hook",()=>S()!=null && S().Stage!=Stage.Closed && S().Baited==S().Hooks.Length || At(Stage.Setting),()=>S()?.Stage==Stage.Closed?rail():tub()),
                new TutorialStep("Throw the first marker",()=>Out(EndPhase.CastA) && At(Stage.Setting),rail,fact:""),
                new TutorialStep("Drop the first weight",()=>Out(EndPhase.LeadDown),rail,fact:""),
                new TutorialStep("Pay out the hooks",()=>All() || At(Stage.Soak),rail,"The boat steers herself here"),
                new TutorialStep("Drop the end weight",()=>Out(EndPhase.TailDown),rail,fact:""),
                new TutorialStep("Throw the second marker",()=>Out(EndPhase.CastB),rail,fact:""),
                new TutorialStep("Let it soak a minute",()=>At(Stage.Picked) || At(Stage.Soak) && S().Settled && S().SoakTime>=Soak),
                new TutorialStep("Hook the marker",()=>At(Stage.Picked),rail,fact:""),
                new TutorialStep("Bring the end aboard",()=>At(Stage.Haul),rail),
                new TutorialStep("Haul, and take each hook",()=>At(Stage.Tail),rail),
                new TutorialStep("Ice the last fish",()=>!KitGuide.OnDeck(S()),chest,fact:""),
                new TutorialStep("Coil the line",()=>At(Stage.Done),rail,fact:"")},
                // Back to the start with a new line. After giving one up, the gear's tip under the first step says how to get it.
                Help,at=>S()!=null && (S().Stage==Stage.Closed || at>1 && S().Stage==Stage.Rack)?0:at,start,Course);
        }
    }
}
