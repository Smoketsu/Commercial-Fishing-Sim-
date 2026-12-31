using System;

namespace Minnow
{
    /// <summary>What a line at the top of the view is about, worst first. Two lines equally urgent are shown in this order.</summary>
    public enum DangerKind : byte {Swim,Sinking,Overboard,Kraken,Squall,Ground,Flood,Sharks,Pelicans,Power,Engine,Shore,Launch,Status}
    /// <summary>How soon to act. Calm: good to know, teal. Soon: orange. Now: red.</summary>
    public enum Urgency : byte {Calm,Soon,Now}

    public struct DangerLine
    {
        public DangerKind Kind;
        public Urgency Level;
        public string Text;       // What to do, 8 words at most. Keys as in PromptLine.
        public float Fill;        // Bar under the words from 0 to 1, or -1 for none.
    }

    /// <summary>
    /// The lines at the top of the view: the worst two of everything that is wrong, and the words for them.
    /// SeaTrial.Danger.cs adds what it finds and draws what is left. Guide: Docs/Prompts.md.
    /// </summary>
    public sealed class DangerLines
    {
        public const int Most=2;                              // Lines shown at once.
        readonly DangerLine[] lines=new DangerLine[Most];     // The worst so far, worst first.
        public int Count {get;private set;}                   // How many of lines are in use.
        public DangerLine At(int i)=>lines[i];
        public void Clear()=>Count=0;
        /// <summary>Keeps the line if it is among the worst two. A null text adds nothing.</summary>
        public void Add(DangerKind kind,Urgency level,string text,float fill=-1)
        {
            if(string.IsNullOrEmpty(text))return;
            int at=0;                                         // Place of the new line.
            while(at<Count && (lines[at].Level>level || lines[at].Level==level && lines[at].Kind<=kind))at++;
            if(at==Most)return;
            Count=Math.Min(Most,Count+1);
            for(int i=Count-1;i>at;i--)lines[i]=lines[i-1];
            lines[at]=new DangerLine{Kind=kind,Level=level,Text=text,Fill=fill};
        }

        static string Side(bool left)=>left?"left":"right";
        // What helps against the water. pumping: the pump runs. waiting: it is switched on but has no power.
        static string Bail(Bilge b,bool pumping,bool waiting)=>
            !pumping && b.Holes==3?(waiting?"power":"start")+" the pump, patch both sides": // Both leaks let in more than the pump takes out.
            waiting?"free power for the pump":!pumping?"start the pump":b.Holes==3?"patch both sides":
            b.Holes!=0?$"patch the {Side(b.Open(Bilge.Port))} side":"keep pumping";
        /// <summary>The line about water in the boat. waiting: the pump is on at the switchboard but gets no power.</summary>
        public void Flood(Bilge b,bool waiting)
        {
            bool pumping=b.Pump!=0;
            bool red=b.Alarm || b.Holes==3;                       // Nearly full, or two leaks.
            int seconds=Math.Max(0,Bilge.Grace-b.Critical+49)/50; // Until she sinks.
            if(b.Critical>0)Add(DangerKind.Sinking,Urgency.Now,$"Sinking in {seconds}s: {Bail(b,pumping,waiting)}",1-b.Critical/(float)Bilge.Grace);
            else if(b.Holes!=0 || b.Alarm)Add(red && b.Holes!=0?DangerKind.Sinking:DangerKind.Flood, // Water still coming in can end the trip, so it goes before a swimmer.
                red?Urgency.Now:Urgency.Soon,"Flooding: "+Bail(b,pumping,waiting),b.Points/100);
            else if(b.Total>0)Add(DangerKind.Flood,pumping?Urgency.Calm:Urgency.Soon,pumping?"Pumping out the last water":"Water aboard: "+Bail(b,false,waiting),b.Points/100);
        }
        /// <summary>
        /// The line about a coming squall. helm: the player steers. safe: braced or indoors. knots: speed of the boat.
        /// turn: degrees from the bow to the wind, negative to the left. The limits are those of Watch.Impact.
        /// </summary>
        public void Squall(float seconds,bool helm,bool safe,float knots,float turn,float fill)
        {
            bool steady=knots<=5 || Math.Abs(turn)<=45;       // She meets it slowly or bow first, so it does no damage.
            string act=helm?Math.Abs(turn)<=45?"hold this course":steady?"stay slow":$"turn {Side(turn<0)} or slow down":safe?"hold on":null;
            bool ready=helm?steady:safe;                      // Nothing more to do.
            string when=float.IsInfinity(seconds)?"Squall close":$"Squall in {(int)MathF.Ceiling(seconds)}s";
            Add(DangerKind.Squall,!ready && seconds<=10?Urgency.Now:Urgency.Soon,act!=null?$"{when}: {act}":when+"    Hold Q  Brace",fill);
        }
        /// <summary>
        /// The line about the kraken. seconds: left of this stage. suckers: still stuck. safe: at the wheel, indoors, or holding on.
        /// fill: share of the stage still left.
        /// </summary>
        public void Kraken(KrakenStage stage,float seconds,int suckers,bool safe,float fill)
        {
            int s=(int)MathF.Ceiling(seconds);
            if(stage==KrakenStage.Warning)Add(DangerKind.Kraken,s<=10?Urgency.Now:Urgency.Soon,$"Something below in {s}s: move away",fill);
            else if(stage==KrakenStage.Grip)Add(DangerKind.Kraken,Urgency.Now,$"Kraken: pop {(suckers==1?"one sucker":suckers+" suckers")} in {s}s",fill);
            else if(stage==KrakenStage.Leaving)Add(DangerKind.Kraken,Urgency.Calm,"The kraken lets go");
            else if(stage==KrakenStage.Lift || stage==KrakenStage.Flight)
                Add(DangerKind.Kraken,safe?Urgency.Soon:Urgency.Now,safe?"The kraken throws the boat: hold on":"The kraken throws the boat    Hold Q  Brace",fill);
        }
        /// <summary>The line about pelicans that steal from the catch. seconds: in which more can come down. stolen: fish they have. fill: share of the time still left.</summary>
        public void Pelicans(float seconds,int stolen,float fill)
        {
            int s=(int)MathF.Ceiling(seconds);
            Add(DangerKind.Pelicans,s>0?Urgency.Soon:Urgency.Calm,s>0?$"Pelicans after the catch: {s}s, {stolen} stolen":$"The pelicans leave, {stolen} stolen",s>0?fill:-1);
        }
        /// <summary>The pelicans are gone, but the sale did not go through. tied: the boat still lies on her lines.</summary>
        public void NotSold(bool tied)=>Add(DangerKind.Pelicans,Urgency.Soon,tied?"Not sold: hold H to try again":"Not sold: tie up again, then sell");
        /// <summary>
        /// The line about weed in the intake: the next thing to do. open: the hatch is open. busy: somebody has the hook,
        /// you or a crewmate. left: strands still in the strainer. The bigger boats have no hatch.
        /// </summary>
        public void Intake(bool open,bool busy,int left)=>Add(DangerKind.Engine,Urgency.Soon,"Weed in the intake: "+
            (!open?"open the hatch":!busy?Deck.Big?"clear it in the engine room":"clear it at the hatch":left==1?"one strand left":left+" strands left"));
        /// <summary>The line about shallow water. under, ahead: metres below the keel here and the least on this course.</summary>
        public void Depth(float under,float ahead)
        {
            if(ahead>=Shoals.Shallow)return;
            bool red=ahead<Shoals.Shoaling,rising=ahead<under-.5f; // rising: it gets shallower on this course.
            Add(DangerKind.Ground,red?Urgency.Now:Urgency.Soon,rising?red?"Shore ahead: turn or stop":"Shallow ahead: slow down":
                red?"Very shallow: turn to deep water":$"Shallow: {under:F1} m under the keel",Math.Clamp(under/Shoals.Shallow,0,1));
        }
        /// <summary>
        /// The way home in one line, or null when the boat may tie up. metres, bearing: to the buyer. spare: seconds left on arrival,
        /// negative when late, null while the boat is not closing. clear: no land between. hurry: it is time to go.
        /// </summary>
        public static string WayHome(bool inside,float knots,float limit,float metres,int bearing,int? spare,bool clear,bool hurry)
        {
            if(inside)return knots<limit?null:$"Slow down: {Math.Max(MathF.Ceiling(knots*10)/10,limit+.1f):F1} of {limit:0.#} kn";
            string rest=!clear?"   land between":spare is int s?$"   {Math.Abs(s)} s {(s<0?"late":"spare")}":"";
            return $"{(hurry?"Head home: ":"")}{metres:F0} m   {bearing:000}°{rest}";
        }
    }
}
