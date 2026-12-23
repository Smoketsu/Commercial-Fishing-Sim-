using System;
using static System.MathF;
using V=System.Numerics.Vector3;

namespace Minnow
{
    // Buttons on the navigator screen.
    public enum ChartTool : byte { None, Undo, Clear, Home, Grounds, Boat, Next, Mark, Meet, Closer, Wider, Close, Path, Speed }

    // The main game's navigator: buttons, advice and the reasons a button can't be used now.
    public sealed partial class Plotter
    {
        readonly struct Button
        {
            public readonly ChartTool Tool;    // What it does.
            public readonly int X,Y,W,H;       // Place on the screen, pixels from the top left.
            public readonly string Key,Label;  // Key that does the same, and the words. Key is empty when there is none.
            public Button(ChartTool tool,int x,int y,int w,int h,string key,string label)
            {Tool=tool;X=x;Y=y;W=w;H=h;Key=key;Label=label;}
        }
        static readonly Button[] buttons={
            new Button(ChartTool.Home,28,640,170,36,"H","GO HOME"),
            new Button(ChartTool.Undo,206,640,200,36,"BKSP","UNDO"),
            new Button(ChartTool.Clear,414,640,186,36,"X","CLEAR ALL"),
            new Button(ChartTool.Grounds,608,640,190,36,"G","GROUNDS"),
            new Button(ChartTool.Boat,806,640,170,36,"C","MY BOAT"),
            new Button(ChartTool.Next,984,640,188,36,"TAB","NEXT FISH"),
            new Button(ChartTool.Mark,750,568,206,54,"F","MARK FISH"),
            new Button(ChartTool.Meet,964,568,206,54,"I","MEET FISH"),
            new Button(ChartTool.Closer,688,462,36,36,"","+"),
            new Button(ChartTool.Wider,688,504,36,36,"","-"),
            new Button(ChartTool.Close,1050,28,122,36,"N","CLOSE"),
            new Button(ChartTool.Path,524,92,200,36,"P","DRAW PATH"),
            new Button(ChartTool.Speed,524,134,200,36,"R","SPEED"),
        };
        public ChartTool Hover;  // Button under the mouse, drawn brighter.
        public string Notice;    // Answer to the last thing the player tried. Shown in place of the advice while it is set.
        // A player alone can draw a path for the boat to follow. The rest is about that path.
        public bool Solo;        // Show its two buttons. Off when anyone else is aboard, and in the pier's look at the chart.
        public bool Drawing;     // The left mouse button draws instead of moving the chart.
        public bool Quick=true;  // Travel speed rather than net speed.
        public readonly PathPen Pen=new PathPen(); // The path under the mouse.
        public Autopilot Track;  // The path the boat is following now, or null.
        // Button at a pixel of the screen. x, y: from the top left. solo: the path buttons are shown too.
        public static ChartTool ToolAt(float x,float y,bool solo=false)
        {
            foreach(var b in buttons)if((solo || b.Tool<ChartTool.Path) && x>=b.X && x<b.X+b.W && y>=b.Y && y<b.Y+b.H)return b.Tool;
            return ChartTool.None;
        }
        // Why a change to the chart can't be made now, in words for the player, or null when it can.
        // s: the shared chart. f: the boat.
        public static string Why(Plot action,PlotState s,Frame f)
        {
            var e=s.Focus; // The fish picked on the sonar.
            switch(action)
            {
                case Plot.Add:case Plot.Insert:
                    return s.Route.Count>=5?"5 MARKERS IS THE MOST. REMOVE ONE FIRST":null;
                case Plot.Home:
                    return s.Route.Count>=5?"5 MARKERS IS THE MOST. REMOVE ONE FIRST":
                        s.Route.Count>0 && Inlet.Range(s.Route.At(s.Route.Count-1),Harbor.Berth)<1?"HOME IS ALREADY THE LAST MARKER":null;
                case Plot.Remove:return s.Route.Count==0?"NO MARKERS TO UNDO":null;
                case Plot.Clear:return s.Route.Count==0 && s.MarkNumber==0?"THE CHART IS ALREADY CLEAR":null;
                case Plot.Mark:
                    return e.Number==0 || !e.Live?"NO FISH ON THE SONAR YET":e.Conflict!=0?"TWO SCHOOLS CROSSING. LOOK FROM ANOTHER SIDE":
                        e.Progress<100?"KEEP THE FISH IN THE SONAR A MOMENT LONGER":!Soundings.Leg(f.Origin,e.Fix,0)?"LAND IS IN THE WAY":null;
                case Plot.Lead:
                    return e.Number==0?"NO FISH ON THE SONAR YET":e.Conflict!=0?"TWO SCHOOLS CROSSING. LOOK FROM ANOTHER SIDE":
                        e.Passes<2?"MOVE 12 M AND LOOK AT THE SAME FISH AGAIN":
                        !e.Predict(s.Tick,f.Origin,Fishery.Flat(f.Velocity).Length(),out _,out _)?"CAN NOT CATCH THEM AT THIS SPEED":null;
                default:return null;
            }
        }
        static bool Ready(ChartTool tool,PlotState s,Frame f)=>tool switch
        {
            ChartTool.Home=>Why(Plot.Home,s,f)==null,
            ChartTool.Undo=>Why(Plot.Remove,s,f)==null,
            ChartTool.Clear=>Why(Plot.Clear,s,f)==null,
            ChartTool.Mark=>Why(Plot.Mark,s,f)==null,
            ChartTool.Meet=>Why(Plot.Lead,s,f)==null,
            ChartTool.Next=>s.NextFish()>=0,
            _=>true
        };
        // ready: whether the button can be used now.
        void Press(Button b,bool ready)
        {
            bool hot=Hover==b.Tool;
            Fill(b.X,b.Y,b.W,b.H,hot?Teal:Rule);
            Fill(b.X+2,b.Y+2,b.W-4,b.H-4,hot?0x2C565B:ready?0x223F45:0x1A2C31);
            string label=b.Tool==ChartTool.Path?(Drawing?"CANCEL":Track!=null?"STOP BOAT":b.Label):
                b.Tool==ChartTool.Speed?(Quick?"SPEED FAST":"SPEED SLOW"):b.Label;
            int left=b.X+10,ink=ready?Chalk:0x6B8388;
            if(b.Key=="" ){Text(b.Label,b.X+b.W/2,b.Y+b.H/2,24,ink,b.W,true);return;}
            int cap=b.Key.Length==1?26:b.Key.Length*11+12; // Width of the key picture.
            Fill(left,b.Y+b.H/2-12,cap,24,ready?Chalk:0x6B8388);
            Text(b.Key,left+cap/2,b.Y+b.H/2,15,Ink,cap-6,true);
            Text(label,left+cap+10,b.Y+b.H/2,17,ink,b.W-cap-26);
        }
        // The path being drawn, or the part of the followed one that is still ahead. Red where it is too close to land.
        void PathLine(Frame f)
        {
            clip=true;V last=Fishery.Flat(f.Origin); // End of the piece before.
            void Leg(V to,int color){Line(East(last),North(last),East(to),North(to),color,0,2);last=to;}
            if(Drawing)for(int i=0;i<Pen.Points.Count;i++)Leg(Pen.Points[i],Pen.Blocked[i]?Hot:Amber);
            else if(Track!=null)
            {
                for(int i=0;i<Track.Count;i++)if(Track.Ahead(i))Leg(Track.At(i),Amber);
                Disk(East(last),North(last),6,Amber);Disk(East(last),North(last),3,Ink); // Where it ends.
            }
            clip=false;
        }
        // Draws everything over the chart. Arguments as in Draw.
        void Screen(Frame f,PlotState state,int seconds,bool red,int sea,int load,string alert)
        {
            bool pier=alert!=null && alert.StartsWith("PIER"); // Looking at the chart from the desk, with no boat to steer.
            Text($"HEADING {(f.Heading+360)%360:000}°",330,46,17,Chalk);
            Text($"{Harbor.Speed(f):F1} KN",560,46,17,Teal);
            Text(seconds<0?"PRACTICE":$"BUYER CLOSES IN {seconds/60:00}:{seconds%60:00}",700,46,17,seconds<120&&seconds>=0?Hot:Chalk,330);
            Route(f,state);PathLine(f);Sector(f,state);
            float cruise=Course.Cruise(f,red,sea,load); // Metres a second to plan with.
            if(Compare)Options(f,cruise);
            var r=state.Route;var t=state.Focus;
            bool clear=r.Length(f.Origin,out float length,false),back=r.Length(f.Origin,out float all,true);
            string advice=Drawing?"HOLD THE LEFT BUTTON AND DRAW THE WAY FROM THE BOAT":Track!=null && !pier?Track.Status(null).Replace("·","  "):pier?"DRAG TO LOOK AROUND. SET MARKERS AT THE CHART TABLE AT SEA":
                !clear?"LAND IS IN THE WAY. DRAG THE RED LINE AROUND IT":
                t.Live && Why(Plot.Lead,state,f)==null?"MEET FISH SETS A MARKER WHERE THEY WILL BE":
                t.Live && Why(Plot.Mark,state,f) is string wait?wait:
                r.Count==0?"CLICK THE CHART TO SET A MARKER. DRAG TO LOOK AROUND":"DRAG A MARKER TO MOVE IT. RIGHT CLICK REMOVES IT";
            bool urgent=alert!=null && !pier;
            Text(urgent?alert:Notice??advice,38,581,16,urgent||Notice==null&&!clear&&!Drawing&&Track==null?Hot:Notice!=null?Amber:Teal,680);
            int spare=seconds-(int)Ceiling(all/cruise)-15; // Seconds left after the route, the run home and docking.
            string trip=r.Count==0?"NO MARKERS":$"{r.Count} MARKER{(r.Count==1?"":"S")}{(clear?$"   {length:F0} M":"")}"; // A blocked route has no true length.
            string home=pier||!clear||seconds<0&&back?"":!back?(r.Count==0?"   /   LAND ON THE WAY HOME":"   /   LAND BETWEEN THE LAST MARKER AND HOME"):
                spare<0?$"   /   HOME {-spare} S TOO LATE":$"   /   HOME WITH {spare} S TO SPARE";
            Text(trip+home,38,609,15,home!=""&&(!back||spare<120)?Hot:Chalk,680);
            foreach(var b in buttons)
                if(b.Tool>=ChartTool.Path?Solo && !pier:!pier || b.Tool==ChartTool.Grounds || b.Tool==ChartTool.Closer || b.Tool==ChartTool.Wider)
                    Press(b,Ready(b.Tool,state,f));
        }
    }
}
