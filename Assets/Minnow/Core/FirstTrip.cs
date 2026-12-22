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
        /// What to do about the step, in one or two sentences. captain: this player signs for the company. helmed: someone has the wheel.
        /// rod: the phase of the rod this player holds, or null. ice: the chest is open. loose: fish lying on the deck.
        /// tied: the lines are on at the pier. name: the captain.
        /// </summary>
        public static string Advice(TripStep step,bool captain,bool helmed,RodPhase? rod,CatchHold hold,bool ice,int loose,bool tied,string name)=>step switch
        {
            TripStep.Crew=>"A company needs two to sail. Give a friend your join code, or go back and choose Learn to fish on your own.",
            TripStep.Sign=>captain?"You are the captain. Press the button below to agree to the target and leave the pier.":name+" is the captain and signs for everyone. Pick a job in the locker while you wait.",
            TripStep.Find=>helmed?"Steer for diving gulls. W and S set the engine, A and D steer. Ease off the engine beside the birds, because noise scares fish.":
                "Take the wheel with E and look for diving gulls. Someone else can hold N at the chart table to scan for fish.",
            TripStep.Catch=>rod switch
            {
                RodPhase.Waiting=>"Watch your float. Click when it goes right under, not when it only twitches.",
                RodPhase.Dip=>"Click now!",
                RodPhase.Fighting=>"Hold left mouse to reel. When the dial climbs, ease off with right mouse until the fish tires.",
                RodPhase.Alongside=>"Click to swing it aboard.",
                null=>"Stand at a numbered rail facing the gulls and press R to take the rod.",
                _=>"Face the gulls and click to cast."
            },
            TripStep.Ice=>hold.Carrier!=0?"Carry the box to the marked pad and press R to latch it.":
                hold.Stage==Pack.Closed?"Press R at the chest to lift the sealed box.":
                hold.Stage==Pack.Iced?"Press R at the chest to seal the box.":
                rod==RodPhase.Held?"Carry the fish to the green ice chest, open the lid with E and put it in with R.":
                loose>0 && hold.Count<4?"Press R by the fish, before it slides off the stern. Carry it to the green ice chest, open the lid with E and put it in with R.":
                ice?"Press R at the open chest to add ice, which stops the price dropping. Four fish fill a box.":
                "Open the green ice chest with E, then press R there to add ice.",
            TripStep.Home=>"Steer for the buyer, using the distance and heading at the top left. Being late halves the price.",
            TripStep.Sell=>tied?"Hold H until the sale goes through. That ends the day.":"Slow down between the four lamps, then press M to tie up.",
            TripStep.Pay=>captain?"Type a wage for everyone, then review and sign. Money left over stays with the company.":name+" enters everyone's wages and signs.",
            _=>"You know the job. Start or join a company from the main menu when your friends are ready."
        };
    }
}
