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
        /// What this player should do now at sea, in 8 words at most, or null when there is nothing to add. The prompt in the middle names the
        /// keys. pilot: this player has the wheel. helmed: anyone has it. rod: the phase of the rod this player holds, or null.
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
                hold.Carrier!=0?mine?$"Latch the box on pad {hold.Slots+1}":"The box is on its way to a pad":
                hold.Stage==Pack.Closed?"Carry the sealed box to a pad":
                hold.Stage==Pack.Iced?"Seal the box at the ice chest":
                rod==RodPhase.Held?"Put the fish in the ice chest":
                loose>0 && hold.Count<4?"Pick up the fish before it slides off":
                ice?"Add ice to keep the price up":"Open the ice chest and add ice",
            TripStep.Home=>pilot?"Steer home, the way is top left":helmed?null:"Take the wheel and head home",
            TripStep.Sell=>tied?null:"Stop between the four lamps, then tie up",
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

        public const int Lessons=3;       // How often a player does a step before its tip stays away.
        /// <summary>How often this player has finished a step. marks: two bits for each step, kept on their computer.</summary>
        public static int Learned(int marks,TripStep step)=>marks>>2*(int)step&3;
        /// <summary>The marks after the crew went from one step to another. Going back, such as from Catch to Find, finishes nothing.</summary>
        public static int Mark(int marks,TripStep from,TripStep to)=>
            to==from || to<from && from!=TripStep.Ice && from!=TripStep.Done || Learned(marks,from)>=Lessons?marks:marks+(1<<2*(int)from);
    }
}
