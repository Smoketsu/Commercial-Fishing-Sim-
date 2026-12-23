using System;

namespace Minnow
{
    public enum TripStep : byte { Crew, Sign, Find, Catch, Ice, Home, Sell, Pay, Done }

    /// <summary>
    /// Tells a new crew what to do next, from launch to their first sale. It reads only what every player already receives, so the
    /// whole crew sees the same step and nothing is saved or sent. SeaTrial.FirstTrip.cs draws it. Guide: Docs/Main-Menu.md.
    /// </summary>
    public static class FirstTrip
    {
        public const int HomeSeconds=300; // With this much of the day left, the crew is sent home if it has something to sell.

        // The list on screen, one line for each step but Done.
        public static readonly string[] Titles={"Get a second player","Sign the target","Find feeding fish","Catch mackerel","Ice and stow the catch","Head home","Tie up and sell","Pay the crew"};

        /// <summary>
        /// The step the crew is on. book: the company, or null in practice. left: ticks left in the day.
        /// fish: rods, schools and the ice chest. hull: the boat.
        /// </summary>
        public static TripStep Step(Company book,int left,Fishery fish,Frame hull)
        {
            if(book!=null && book.Stage!=TripStage.Sailing)
                return book.Stage==TripStage.Settlement?TripStep.Pay:!book.Planning || book.Stage==TripStage.Paid?TripStep.Done:
                    book.Crewed?TripStep.Sign:TripStep.Crew;
            var hold=fish.Hold;
            if(book!=null)
            {
                bool berthed=book.Lines>0 && Harbor.Inside(hull); // Back between the four lamps.
                if(book.Tied || berthed && hold.Total>0)return TripStep.Sell;
            }
            if(fish.Pending>0 || hold.Carrier!=0 || hold.Stage!=Pack.Filling || hold.Count>=4)return TripStep.Ice;
            if(book!=null && hold.Total>0 && (hold.Full || left<HomeSeconds*50))return hold.Count>0?TripStep.Ice:TripStep.Home;
            if(book==null && hold.Slots>0)return TripStep.Done;   // Practice has nowhere to sell.
            for(int i=0;i<6;i++)if(fish.At(i).Fishing)return TripStep.Catch; // A line is in the water.
            return Near(fish,hull)?TripStep.Catch:TripStep.Find;
        }
        /// <summary>A feeding school is within an easy cast of the boat.</summary>
        public static bool Near(Fishery fish,Frame hull)
        {
            for(int i=0;i<fish.SchoolCount;i++)
                if((fish.Centre(i)-Fishery.Flat(hull.Origin)).Length()<fish.Group(i).Radius(i)+14)return true; // A cast lands 5 to 19 m out.
            return false;
        }

        /// <summary>
        /// The crew's step as it is for one player: whoever still has a line out goes on catching while a crewmate ices a fish.
        /// pilot: this player has the wheel. rod: the phase of the rod they hold, or null.
        /// </summary>
        public static TripStep Own(TripStep crew,bool pilot,RodPhase? rod)=>crew==TripStep.Ice && !pilot &&
            rod is (RodPhase.Waiting or RodPhase.Dip or RodPhase.Fighting or RodPhase.Alongside)?TripStep.Catch:crew;
        /// <summary>
        /// What this player should do now at sea, in 8 words at most, or null when there is nothing to add. The prompt in the middle names the
        /// keys. step: their own, see Own. pilot: this player has the wheel. helmed: anyone has it. rod: the phase of the rod this player holds, or null.
        /// ice: the chest is open. loose: fish lying on the deck. tied: the lines are on at the pier. mine: this player carries the box.
        /// </summary>
        public static string Tip(TripStep step,bool pilot,bool helmed,RodPhase? rod,CatchHold hold,bool ice,int loose,bool tied,bool mine)=>step switch
        {
            TripStep.Find=>pilot?"Steer for the diving gulls":helmed?"Look out for diving gulls":"Take the wheel and find diving gulls",
            TripStep.Catch=>pilot?"Stop beside the gulls, noise scares fish":rod switch
            {
                RodPhase.Waiting=>"Strike when the float goes right under",
                RodPhase.Dip or RodPhase.Alongside=>null,                 // The prompt in the middle already says so.
                RodPhase.Fighting=>"Ease off when the dial climbs",
                RodPhase.Held=>"Put the fish in the ice chest",
                null=>loose>0?"Pick up the fish before it slides off":"Take a rod on the gulls' side",
                _=>"Face the gulls and cast"
            },
            TripStep.Ice=>pilot?"Hold still while they ice the fish":
                hold.Carrier!=0?mine?$"Latch the box on pad {hold.Slots+1}":"A crewmate is carrying the box":
                hold.Stage==Pack.Closed?"Carry the sealed box to a pad":
                hold.Stage==Pack.Iced?"Seal the box at the ice chest":
                rod==RodPhase.Held?"Put the fish in the ice chest":
                loose>0 && hold.Count<4?"Pick up the fish before it slides off":
                ice?"Add ice to keep the price up":"Open the ice chest and add ice",
            TripStep.Home=>pilot?"Steer home, the way is top left":helmed?null:"Take the wheel and head home",
            TripStep.Sell=>tied || helmed && !pilot?null:"Stop between the four lamps, then tie up",
            TripStep.Done=>"You know the job. Sail with friends next",
            _=>null
        };
        /// <summary>What to do at the desk, in one or two sentences. captain: this player signs for the company. name: the captain.</summary>
        public static string Advice(TripStep step,bool captain,string name)=>step switch
        {
            TripStep.Crew=>"A company needs two to sail. Give a friend your join code, or go back and choose Learn to fish on your own.",
            TripStep.Sign=>captain?"You are the captain. Press the button below to agree to the target and leave the pier.":name+" is the captain and signs for everyone. Pick a job in the locker while you wait.",
            TripStep.Pay=>captain?"Type a wage for everyone, then review and sign. Money left over stays with the company.":name+" enters everyone's wages and signs.",
            _=>null
        };

    }

    /// <summary>
    /// Counts how often a player finished each step, so a tip they know stays away. A step counts once a trip at most: the boat drifts in and
    /// out of a school, and every fish is iced by itself. Ice counts when a box is latched, so the tips for sealing and carrying it are seen.
    /// </summary>
    public sealed class TripLessons
    {
        public const int Enough=3;        // Times a step is done before its tip stays away.
        public int Marks;                 // Two bits for each step, kept on the player's computer.
        int done;                         // One bit for each step already counted on this trip.
        TripStep? last;                   // The step at the last look, or null before the first.
        int epoch,generation,boxes;       // Trial, checkpoint of the company and latched boxes at the last look.
        Guid company;                     // Company at the last look, empty in practice.

        public int Times(TripStep step)=>Marks>>2*(int)step&3;
        /// <summary>The tip for this step stays away. The closing words of practice go with the box they are about.</summary>
        public bool Known(TripStep step)=>Times(step==TripStep.Done?TripStep.Ice:step)>=Enough;
        static bool AtSea(TripStep? step)=>step>=TripStep.Find && step<=TripStep.Sell;
        void Count(TripStep step)
        {
            if((done&1<<(int)step)!=0 || Times(step)>=Enough)return;
            done|=1<<(int)step;Marks+=1<<2*(int)step;
        }
        /// <summary>
        /// Looks at the crew's step now. trial: goes up when a trip starts or ends, and at a restart or rescue. book: the company, or null in
        /// practice. hold: the fish aboard and the boxes on the pads. Returns whether Marks changed.
        /// </summary>
        public bool See(TripStep step,int trial,Company book,CatchHold hold)
        {
            int before=Marks;
            var id=book?.Trade?.Id??Guid.Empty;
            int commit=book?.Generation??0;
            bool same=last!=null && id==company,moved=trial!=epoch;
            // Leaving the pier and selling each start a new trial with the next checkpoint. Nothing else carries on across one.
            bool on=same && (!moved || commit==generation+1 && (last==TripStep.Sign && AtSea(step) || last==TripStep.Sell && step==TripStep.Pay));
            bool empty=step==TripStep.Sell && hold.Total==0 && last<=TripStep.Catch; // Back at the pier without a fish.
            if(on && !empty && step>last && last!=TripStep.Ice && (step!=TripStep.Pay || last==TripStep.Sell))Count(last.Value); // A sinking also leads to Pay.
            if(on && !moved && hold.Slots>boxes)Count(TripStep.Ice);
            if(!on || AtSea(step) && !AtSea(last))done=0; // A new trip.
            if(on && last==TripStep.Sign && step==TripStep.Catch)Count(TripStep.Find); // It starts beside a school.
            last=step;epoch=trial;company=id;generation=commit;boxes=hold.Slots;
            return Marks!=before;
        }
    }
}
