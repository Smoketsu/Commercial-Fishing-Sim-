using System;
using System.Collections.Generic;
using System.Linq;
using V=System.Numerics.Vector3;

namespace Minnow
{
    // Why the boat stopped following a drawn path. None while she is on it.
    public enum PathEnd : byte { None, Arrived, NetHome, Helm, Stopped, Crew, Overboard, Land, Stuck }

    // Help for a player sailing alone: steers the boat along a path drawn on the chart.
    // It moves only the wheel and the throttle lever, as a person at the helm would, and never the hull.
    // With the net out it brings the boat back beside the net's marker, so one person can work the winch.
    // Only the host has one. The one player aboard is always the host, so nothing about it is sent to anyone.
    public sealed class Autopilot
    {
        public const float Gap=3;        // Shortest distance between two drawn points, metres.
        public const float Shortest=10;  // Shortest path worth following, metres.
        public const float Slow=2.3f;    // Speed for setting the net and for bends, metres per second.
        public const float Quick=5.5f;   // Speed for travelling, metres per second.
        const float Ring=18;             // Radius of the turn round a school, metres. The whole net just fits round it.
        const float ComeBack=62;         // Metres of net out when the boat turns for the marker, if that much can be hooked.
        readonly V[] line;               // Points of the path on flat water. The first is where the boat was.
        readonly float[] along;          // Distance from the start to each point, metres.
        float trim;                      // Throttle that holds the present speed, learned on the way.
        int still;                       // Ticks with power on and the boat not moving.
        int braking;                     // Ticks spent stopping at the end of the path.
        bool netted;                     // The net has been in the water since the path began.
        public float Pace=Slow;          // Speed when not Fast, metres per second. A tutorial tows and pays out line slower.
        public bool Still;               // Keep still here until told otherwise. Set by a tutorial.
        public V? Beside;                // A buoy to bring alongside the longline's roller, world metres. Null for none. Set by a tutorial.
        public V? Chase;                 // A hooked fish to follow, world metres. Null for none. Set by a tutorial.
        public float Side;               // Degrees off the bow to keep that fish, below 0 to port, so its line stays clear of the hull.
        const float Apart=18;            // She comes this close to it, metres.
        bool away;                       // Sailing on to make room, because the buoy is inside her turning circle.
        public bool Fast;                // Travel at Quick. Bends, the net and land ahead still slow her down.
        public float Done {get;private set;}     // How far along the path the boat has come, metres.
        public bool Returning {get;private set;} // Going back to the net's marker instead of along the path.
        public bool Holding {get;private set;}   // Keeping still beside the net.
        public bool Waiting {get;private set;}   // Keeping still at the end of the path, with too little net out to close a ring.
        public float Length=>along[along.Length-1];
        public float Left=>MathF.Max(0,Length-Done);
        public int Count=>line.Length;
        public V At(int i)=>line[i];
        // Is point i still ahead of the boat?
        public bool Ahead(int i)=>along[i]>Done;

        // from: the boat. drawn: the points the player drew.
        public Autopilot(V from,IReadOnlyList<V> drawn)
        {
            line=new V[drawn.Count+1];along=new float[line.Length];
            line[0]=Fishery.Flat(from);
            for(int i=1;i<line.Length;i++)
            {
                line[i]=Fishery.Flat(drawn[i-1]);
                along[i]=along[i-1]+V.Distance(line[i-1],line[i]);
            }
        }
        // How many drawn points to leave out because the boat has already gone past them while they were being drawn.
        // boat: where she is. fore: where the bow points. drawn: the points the player drew.
        public static int Passed(V boat,V fore,IReadOnlyList<V> drawn)
        {
            bool Behind(int i)=>V.Dot(drawn[i]-boat,fore)<0;
            if(drawn.Count==0 || !Behind(0))return 0;
            // near: the nearest point of the first stretch, up to where the path clearly leads away. A ring that
            // comes back past the boat later stays whole, and so does a path drawn to go back.
            int near=0;float best=V.Distance(drawn[0],boat); // best: metres from the boat to that point.
            for(int i=1;i<drawn.Count;i++)
            {
                float gap=V.Distance(drawn[i],boat);
                if(gap<best){best=gap;near=i;}
                else if(gap>best+2*Gap)break;
            }
            return near<drawn.Count-1 && Behind(near) && !Behind(near+1)?near+1:near;
        }
        // Can the boat go straight from a to b? Looks for land, and for water too shallow for her keel.
        // pad: clear water wanted on each side, metres. deep: the bottom at a point, metres down.
        public static bool Clear(V a,V b,Func<V,float> deep,float pad=6.3f)
        {
            if(!Soundings.Leg(a,b,pad))return false;
            int n=Math.Max(1,(int)MathF.Ceiling(V.Distance(a,b)/4)); // One sounding every four metres.
            for(int i=0;i<=n;i++)if(deep(V.Lerp(a,b,(float)i/n))<Shoals.Draft+.6f)return false;
            return true;
        }
        // Place on the path a distance from its start. Past the end it is the last point.
        V Point(float distance)
        {
            int i=1;
            while(i<line.Length-1 && along[i]<distance)i++;
            float span=along[i]-along[i-1]; // Length of this piece.
            return span<=0?line[i]:V.Lerp(line[i-1],line[i],Math.Clamp((distance-along[i-1])/span,0,1));
        }
        // Moves Done to the nearest place a little further on. It never jumps to a later part that crosses this one.
        void Follow(V boat)
        {
            float best=float.MaxValue,start=Done; // best: metres from the boat to the nearest place so far.
            for(float d=start;d<=MathF.Min(Length,start+12);d+=.5f)
            {
                float gap=V.Distance(boat,Point(d));
                if(gap<best-.001f){best=gap;Done=d;}
            }
        }

        // One tick of steering. f: the hull. net: the net gear, or null. deep: as in Clear.
        // throttle, rudder: the boat's own lever and wheel, moved no faster than a hand would.
        public PathEnd Step(Frame f,NetGear net,Func<V,float> deep,ref float throttle,ref float rudder)
        {
            V boat=Fishery.Flat(f.Origin),fore=Fishery.Flat(f.Direction(V.UnitZ));fore=V.Normalize(fore); // fore: where the bow points.
            float speed=V.Dot(f.Velocity,fore);  // Speed ahead, metres per second.
            bool wet=net!=null && net.Count>0;   // Net in the water.
            netted|=wet;
            if(netted && !wet && (Holding || Returning))return net!=null && net.Drive==NetDrive.Cut?PathEnd.Stopped:PathEnd.NetHome;
            Follow(boat);
            float look=Math.Clamp(4*MathF.Abs(speed),11,20)*Deck.Pick(1,1.5f,2.5f); // How far ahead to aim, metres.
            V last=line[line.Length-1]-boat;     // From the boat to the last point.
            // The path is used up but she is well beside its end. She steers for the last point until she is close or has it
            // abeam. A turn brings any point abeam within half a circle, so she can't go round it.
            bool wide=!wet && braking==0 && Left<3 && last.Length()>Deck.Pick(3,4.5f,7) && V.Dot(last,fore)>0;
            float rest=wide?last.Length():Left;  // Way still to go, metres.
            bool over=rest<3;                    // At the end of the path.
            float want=Fast && !wet?Quick:Pace;  // Speed wanted, metres per second.
            float turn;                          // Wheel wanted, -1 port to 1 starboard.
            Returning=wet && !net.Pinned && net.Length>(over?net.Shortest:MathF.Max(ComeBack,net.Shortest));
            Holding=wet && (net.Pinned || net.MarkerReady || net.Drive==NetDrive.Recovering);
            Waiting=wet && over && !Holding && !Returning && net.Drive!=NetDrive.Paying;
            if(Holding || Waiting || Still){want=0;turn=0;}
            else if(Returning)
            {
                V to=f.Local(net.Top(0))-NetGear.Roller;to.Y=0; // Marker seen from the net roller, deck metres.
                if(to.Z<0 && to.Length()>12)turn=Circle(speed,f);   // Still behind. Keep turning to port, round the fish.
                else
                {
                    // Pass with the marker 1.8 m outside the roller, slower and slower. Back up a little if she went past.
                    turn=Math.Clamp(MathF.Atan2(to.X+1.8f,MathF.Max(1,to.Z))*3.2f,-1,1);
                    want=to.Z<-1?-.5f:Math.Clamp(to.Z*.16f,.15f,Slow);
                }
            }
            else if(Beside!=null)
            {
                V to=f.Local(Beside.Value)-LineRig.Guide;to.Y=0; // Buoy seen from the line roller, deck metres.
                float range=to.Length(),off=MathF.Atan2(to.X+1.8f,to.Z); // Metres to it, and radians to turn to pass 1.8 m outside it.
                if(range<14 && MathF.Abs(off)>.9f)away=true;else if(range>28)away=false;
                turn=away?0:Math.Clamp(off*3.2f,-1,1);
                want=away || range>20?Slow:range>8?1.4f:.6f;
            }
            else if(Chase!=null)
            {
                V to=Fishery.Flat(Chase.Value)-boat; // From the boat to the fish.
                turn=Math.Clamp(Danger.Delta(Soundings.Bearing(to)-Side,f.Heading)*.045f-f.Angular.Y*1.6f,-1,1);
                want=Math.Clamp((to.Length()-Apart)*.3f,0,Pace);
            }
            else if(over && wet)turn=Circle(speed,f); // The path is done and the net is going out. Ring to port.
            else
            {
                V aim=Point(Done+look)-boat;     // From the boat to a place further along the path.
                float off=aim.LengthSquared()<1?0:Danger.Delta(Soundings.Bearing(aim),f.Heading); // Degrees to turn. Below 0 is port.
                turn=Math.Clamp(off*.045f-f.Angular.Y*1.6f,-1,1);
                V after=Point(Done+2*look)-Point(Done+look); // The path beyond that place.
                float bend=after.LengthSquared()<1?0:Danger.Delta(Soundings.Bearing(after),f.Heading);
                float sharp=Math.Clamp((MathF.Max(MathF.Abs(off),MathF.Abs(bend))-20)/40,0,1); // 0 straight on, 1 a hard turn.
                want=MathF.Min(want+(Pace-want)*sharp,MathF.Max(.5f,MathF.Sqrt(2*Deck.Pick(.3f,.15f,.1f)*rest)));
                if(over)
                {
                    want=turn=0;braking++;
                    if(MathF.Abs(speed)<.35f || braking>1500)return PathEnd.Arrived;
                }
            }
            // Land guard. The path is clear, but wind or a tight bend can carry her off it.
            V way=Fishery.Flat(f.Velocity);
            if(way.Length()>.5f && want>0)
            {
                V run=V.Normalize(way);          // Direction she is really moving.
                float bow=Hydro.Sample(9).Z;     // Metres from the middle of the boat to the bow.
                if(!Clear(boat,boat+run*(bow+1.5f*way.Length()+1),deep,2)){throttle=rudder=0;return PathEnd.Land;}
                if(!Clear(boat,boat+run*(bow+5*way.Length()),deep,2))want=MathF.Min(want,Slow*.7f);
            }
            float miss=want-speed;               // Speed still to gain.
            if(want!=0)trim=Math.Clamp(trim+.15f*miss*Motor.Dt,-.1f,.9f);
            float lever=want==0?Math.Clamp(-.4f*speed,-.4f,.2f):Math.Clamp(trim+.35f*miss,-.45f,.95f); // Throttle wanted.
            if(want==0)trim=0;
            throttle+=Math.Clamp(lever-throttle,-.54f*Motor.Dt,.54f*Motor.Dt);
            rudder+=Math.Clamp(turn-rudder,-.08f,.08f);
            still=MathF.Abs(speed)<.3f && throttle>.35f?still+1:0;
            return still>500?PathEnd.Stuck:PathEnd.None;
        }
        // Wheel for a steady turn to port of radius Ring. speed: metres per second ahead.
        static float Circle(float speed,Frame f)
        {
            float rate=-MathF.Max(.5f,speed)/Ring; // Turning speed wanted, radians per second.
            return Math.Clamp(-.88f+(rate-f.Angular.Y)*6,-1,0);
        }

        // What the crew reads while she steers herself.
        public string Status(NetGear net)=>Holding?(net!=null && net.MarkerReady?"Autopilot · Marker alongside, hook it":"Autopilot · Holding still for the net"):
            Still?"Autopilot · Holding still":Chase!=null?"Autopilot · Following the fish":
            Returning || Beside!=null?"Autopilot · Going back to the marker":
            Waiting?"Autopilot · Holding still, pay out more net":
            Left<3 && netted?"Autopilot · Circling the fish":$"Autopilot · {Left:F0} m to go";
        // Words for the end of a path, or null when there is nothing to tell.
        public static string Words(PathEnd end)=>end switch
        {
            PathEnd.Arrived=>"Autopilot off · End of the path",
            PathEnd.NetHome=>"Autopilot off · Net aboard",
            PathEnd.Helm=>"Autopilot off · You have the wheel",
            PathEnd.Stopped=>"Autopilot off",
            PathEnd.Crew=>"Autopilot off · It only works alone",
            PathEnd.Overboard=>"Autopilot off · Engine stopped",
            PathEnd.Land=>"Autopilot off · Too close to land",
            PathEnd.Stuck=>"Autopilot off · The boat is stuck",
            _=>null
        };
    }

    // A path while it is being drawn on the chart. Only on the screen of the player who draws it.
    public sealed class PathPen
    {
        public readonly List<V> Points=new List<V>();       // Drawn so far, in world metres. The boat's place is not in it.
        public readonly List<bool> Blocked=new List<bool>();// Is the piece that ends at each point too close to land?
        public bool Open=>!Blocked.Contains(true);
        // Adds the place under the mouse once it is far enough from the last one. boat: where the path starts. gap: that distance, metres.
        public void Move(V p,V boat,float gap,Func<V,float> deep)
        {
            V last=Points.Count>0?Points[Points.Count-1]:Fishery.Flat(boat);
            if(Points.Count>0 && V.Distance(last,p)<gap)return;
            Points.Add(p);Blocked.Add(!Autopilot.Clear(last,p,deep));
        }
        public void Clear(){Points.Clear();Blocked.Clear();}
    }

    public sealed partial class Watch
    {
        public Autopilot Path {get;private set;}       // The path being followed, or null. Host only.
        public PathEnd PathOver {get;private set;}     // Why the last one ended.
        public int PathOverFor {get;private set;}      // Ticks since then.
        // Exactly one person in the crew, not counting the hired deckhand. One in the water still counts, so nobody aboard is left watching an autopilot.
        public bool Solo
        {
            get{int n=0;foreach(var s in Crew)if(s.Player)n++;return n==1;}
        }
        // Ends the path. The throttle and the wheel go to zero unless the player took the helm.
        public void DropPath(PathEnd why)
        {
            if(Path==null)return;
            Path=null;PathOver=why;PathOverFor=0;
            if(why!=PathEnd.Helm)Throttle=Rudder=0;
        }
        // Starts along a path drawn at the chart table. Returns why it can't, in words for the chart, or null when she is under way.
        // id: who drew it. drawn: points in world metres. fast: travel speed rather than net speed.
        public string TakePath(ulong id,IReadOnlyList<V> drawn,bool fast,Frame f)
        {
            int i=Find(id);
            if(i<0 || id==0 || Readings.Navigator!=i+1)return "STAND AT THE CHART TABLE";
            if(!Solo)return "THE BOAT STEERS ITSELF ONLY WHEN YOU SAIL ALONE";
            if(Risk.End!=Loss.None || Aground || Held || Tug.Stage==TowStage.Tying || Tug.Stage==TowStage.Towing)return "NOT WHILE AGROUND OR UNDER TOW";
            if(Anchored!=AnchorState.Up)return "RAISE THE ANCHOR FIRST. PRESS X AT THE WHEEL";
            if(drawn.Count==0)return "HOLD THE LEFT BUTTON AND DRAW THE WAY";
            V bow=Fishery.Flat(f.Direction(V.UnitZ)); // Where the boat points.
            var path=new Autopilot(f.Origin,drawn.Skip(Autopilot.Passed(Fishery.Flat(f.Origin),bow,drawn)).ToList()){Fast=fast};
            if(path.Length<Autopilot.Shortest)return "TOO SHORT. DRAW A LONGER PATH";
            for(int n=1;n<path.Count;n++)if(!Autopilot.Clear(path.At(n-1),path.At(n),Bottom))return "THE PATH IS TOO CLOSE TO LAND. DRAW IT AGAIN";
            Path=path;PathOver=PathEnd.None;Risk.Auto=0;Blocked=led=false;
            return null;
        }
        // Host, once a tick, after everything else that moves the wheel. f: the hull.
        void StepPath(Command[] inputs,Frame f)
        {
            if(Path==null)
            {
                PathOverFor++;
                if(Pilot!=0){Blocked=false;if(PathOver is PathEnd.Land or PathEnd.Stuck)PathOver=PathEnd.None;} // She has a hand at the wheel again.
                return;
            }
            int me=Array.FindIndex(Crew,s=>s.Player); // The one player's crew slot.
            if(!Solo){DropPath(PathEnd.Crew);return;}
            if(Danger.Wet(Crew[me].Mode) || Crew[me].Mode==Mode.Ghost){DropPath(PathEnd.Overboard);return;}
            if(Risk.End!=Loss.None || Tug.Stage==TowStage.Tying || Tug.Stage==TowStage.Towing){DropPath(PathEnd.Stopped);return;}
            if(braking || Anchored!=AnchorState.Up){DropPath(PathEnd.Stopped);return;} // The hard stop and the anchor want her still.
            // Holding a heading is steering too. Both leave the throttle where it is.
            if(Risk.Auto!=0 || Pilot==Crew[me].Id && (MathF.Abs(inputs[me].X)>.05f || MathF.Abs(inputs[me].Z)>.05f)){DropPath(PathEnd.Helm);return;}
            if(Held || Stuck>100){DropPath(PathEnd.Stuck);return;}
            var end=Path.Step(f,NetRig,Bottom,ref Throttle,ref Rudder);
            if(end!=PathEnd.None)DropPath(end);
        }
    }
}
