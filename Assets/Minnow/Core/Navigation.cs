using System;
using static System.MathF;
using V=System.Numerics.Vector3;

namespace Minnow
{
    // Public observations are estimates in world coordinates, never live school references.
    public struct Echo
    {
        public V Fix,Drift,Return;
        public int Number,Seen;
        public byte Progress,Layer,Lower,Strength,Passes,Conflict,Species;
        public float Age(int tick)=>Max(0,tick-Seen)*Motor.Dt;
        public float Error(int tick)=>(Conflict!=0?15:Passes>=2?2:Passes==1?6:11)+Age(tick)*.54f;
        public bool Live=>Progress>0;
        public bool Predict(int tick,V from,float speed,out V point,out float seconds)
        {
            return PredictOn(null,tick,from,speed,out point,out seconds);
        }
        internal bool PredictOn(IPracticeWater water,int tick,V from,float speed,out V point,out float seconds)
        {
            point=default;seconds=0;
            float age=Age(tick);
            if(Passes<2 || Conflict!=0 || age>24 || !Course.Meet(from,Fix+Drift*age,Drift,speed,out point,out seconds))return false;
            return age+seconds<=65 && (water?.Leg(Fix,point,0)??Soundings.Leg(Fix,point,0))
                && (water?.Leg(from,point,6.3f)??Soundings.Leg(from,point));
        }
    }
    public enum Plot : byte { Select,Mark,Add,Revise,Clear,Home,Lead,Insert,Remove,Drop }
    public struct Course
    {
        public V A,B,C,D,E;
        public int Count,Arrived;
        public V At(int i)=>i==0?A:i==1?B:i==2?C:i==3?D:E;
        public void Put(int i,V v)
        {switch(i){case 0:A=v;break;case 1:B=v;break;case 2:C=v;break;case 3:D=v;break;case 4:E=v;break;}}
        public bool Insert(int index,V point)
        {
            if(index<0||index>Count||Count>=5)return false;
            for(int i=Count;i>index;i--)Put(i,At(i-1));
            Put(index,point);Count++;Arrived=0;return true;
        }
        public void Remove(int index)
        {
            if(index<0||index>=Count)return;
            for(int i=index;i+1<Count;i++)Put(i,At(i+1));
            Count--;
        }
        // Makes a change to the markers. False when it can't be made, and for a change that isn't about markers.
        // index: marker to insert before, move or drop. p: the new place, world metres.
        public bool Change(Plot action,int index,V p)
        {
            switch(action)
            {
                case Plot.Home:return Insert(Count,Harbor.Berth);
                case Plot.Add:return Insert(Count,p);
                case Plot.Insert:return Insert(index,p);
                case Plot.Revise:if(index<0||index>=Count)return false;Put(index,p);return true;
                case Plot.Drop:if(index<0||index>=Count)return false;Remove(index);return true;
                case Plot.Remove:if(Count==0)return false;Remove(Count-1);return true;
                default:return false;
            }
        }
        public bool Length(V from,out float metres,bool home)
        {
            metres=0;from=Harbor.Start(from);
            for(int i=0;i<Count+(home?1:0);i++)
            {
                V end=i==Count?Harbor.Berth:At(i);
                if(!Soundings.Leg(from,end))return false;
                metres+=Inlet.Range(from,end);from=end;
            }
            return true;
        }
        // Use actual speed over ground once underway. At rest use a conservative
        // planning estimate, never multiply measured speed by the penalties again.
        public static float Cruise(Frame f,bool red,int sea,int load)
        {
            float speed=Fishery.Flat(f.Velocity).Length();
            return speed>.7f?speed:Planned(red,sea,load);
        }
        // Metres a second she can count on under engine. red: the breaker has tripped. sea: sea state. load: fish aboard. Only the first 24 count, Tin Minnow's full chest, because crab and the Blue Heron's racks run to hundreds.
        public static float Planned(bool red,int sea,int load)=>4.6f*(red?.5f:1)/(1+.12f*sea+.014f*Math.Min(load,24));
        public static bool Meet(V from,V fix,V v,float speed,out V point,out float seconds)
        {
            point=default;seconds=0;
            if(speed<.15f)return false;
            V p=Fishery.Flat(fix-from);
            float a=v.LengthSquared()-speed*speed,b=2*V.Dot(p,v),c=p.LengthSquared(),disc=b*b-4*a*c;
            if(disc<0 || c<.01f)return false;
            float den=-b+Sqrt(disc);
            if(den<=.00001f)return false;
            seconds=2*c/den;point=fix+v*seconds;
            return true;
        }
    }
    // Self-contained, replaceable 5 Hz baseline. Four acoustic tracks and 16
    // seconds of selected depth bins. Zero bin means no evidence at that time.
    public struct PlotState
    {
        public Echo A,B,C,D;
        public Course Route;
        public V Mark;
        public int MarkTick,MarkNumber,Epoch,Revision,Tick,Selected,Lease;
        public ulong Recent,Previous,Bottom,OldBottom,Deep,OldDeep;
        public byte Cone,Reach;
        public Echo At(int i)=>i==0?A:i==1?B:i==2?C:D;
        public Echo Focus=>At(Selected);
        public int NextFish() // Index of the next fish on the sonar after the picked one, or -1 without another.
        {
            for(int i=1;i<4;i++)if(At((Selected+i)%4).Number>0)return (Selected+i)%4;
            return -1;
        }
        public bool NewerThan(PlotState prior,int epoch)=>epoch==Epoch && Tick>0 &&
            (prior.Epoch!=Epoch || Tick>prior.Tick && Revision>=prior.Revision);
        public int Bin(int i,ulong lo,ulong hi)=>(int)(((i<16?lo:hi)>>(4*(i%16)))&15);
        // depth: metres of water under the boat. Each mark has four bits, so 15 is the deepest it can hold. The best sonar sees fish at 17 m.
        internal void Record(float depth)
        {
            void Push(ref ulong current,ref ulong past,int value)
            {past=(past<<4)|(current>>60);current=(current<<4)|(uint)value;}
            Push(ref Recent,ref Previous,Focus.Live?Math.Min(15,(Focus.Layer+9)/10):0);
            Push(ref Deep,ref OldDeep,Focus.Live?Math.Min(15,(Focus.Lower+9)/10):0);
            Push(ref Bottom,ref OldBottom,(int)Min(15,Round(depth/2)));
        }
    }

    public sealed class Navigator
    {
        public const float Near=20; // Metres from a marker that count as reaching it.
        const float AtMarker=7;      // Metres that count even when land lies between the boat and the marker after it.
        public PlotState Display;
        internal IPracticeWater Water;
        bool Leg(V a,V b,float pad=6.3f)=>Water?.Leg(a,b,pad)??Soundings.Leg(a,b,pad);
        sealed class Track
        {
            public int Id,Duration,BaseTick;
            public V BaseFix,Observer;
            public Echo Echo;
            public bool Hit;
        }
        readonly Track[] tracks={new Track(),new Track(),new Track(),new Track()};
        readonly FishSample[] samples=new FishSample[32];
        int series;
        ulong owner;
        public void Release()
        {
            owner=0;Display.Lease++;
            for(int i=0;i<4;i++)
            {
                var t=tracks[i];t.Duration=0;t.Echo.Progress=0;
                if(t.Echo.Passes==0)t.Echo=default;
            }
            Copy();
        }
        void Copy()
        {
            Display.A=tracks[0].Echo;Display.B=tracks[1].Echo;
            Display.C=tracks[2].Echo;Display.D=tracks[3].Echo;
        }
        public static bool Inside(Frame f,V p,int cone)
        {
            V d=Fishery.Flat(p-f.Origin);
            return d.Length()<=55 && (d.Length()<4 || Abs(Danger.Delta(Soundings.Bearing(d),f.Heading))<=cone*.5f);
        }
        public void Scan(Population sea,Frame f,ulong id,int wide,int deep,int sign)
        {
            int tick=Display.Tick=sea.Tick;
            V boat=Fishery.Flat(f.Origin);
            float gap=Display.Route.Count>0?Inlet.Range(boat,Display.Route.A):Near; // Metres to the next marker.
            // Early only when the way on is clear, so a marker that leads around land stays until the boat is round it.
            if(gap<Near && Leg(boat,Display.Route.A) && (gap<AtMarker || Display.Route.Count==1 || Leg(boat,Display.Route.B)))
            {Display.Route.Remove(0);Display.Route.Arrived=tick;Display.Revision++;}
            // Someone else at the sonar: orders meant for the last one no longer count, but what it has found stays.
            // It starts over only after nobody used it.
            if(id!=owner){if(id!=0 && owner!=0)Display.Lease++;else Release();owner=id;}
            if(id==0)return;
            int cone=Display.Cone=(byte)(Harbor.Speed(f)<=5?64+5*wide:38);
            float reach=12*(1+.05f*deep);
            Display.Reach=(byte)Round(reach*10);
            foreach(var t in tracks)t.Hit=false;
            for(int k=1;k<sea.Groups.Length;k++)
            {
                var s=sea.Groups[k];
                if(!Inside(f,s.Center,cone))continue;
                int n=sea.Query(k,tick,samples,out _),seen=0;
                V sum=default;
                float top=100,low=0;
                for(int j=0;j<n;j++)
                {
                    var q=samples[j];
                    if(q.Depth>reach || !Inside(f,q.Point,cone) || !(Water?.Beam(boat,q.Point,q.Depth)??Soundings.Beam(boat,q.Point,q.Depth)))continue;
                    top=Min(top,q.Depth);low=Max(low,q.Depth);seen++;sum+=q.Point;
                }
                if(seen==0)continue;
                // Blurred bearings at the edge of the beam can bias an initial fix.
                V fix=sum/seen;
                fix=Soundings.At(Round(fix.X),Round(fix.Z));
                int slot=-1,oldest=int.MaxValue;
                for(int j=0;j<4;j++)
                {
                    var t=tracks[j];
                    if(t.Id==k){slot=j;break;}
                    if(!t.Hit && !t.Echo.Live && t.Echo.Seen<oldest){oldest=t.Echo.Seen;slot=j;}
                }
                if(slot<0)continue;
                var tr=tracks[slot];
                // The hidden key only retains host attribution. Do not carry an old public
                // track across an implausible gap, even if the stock ID happens to agree.
                float age=tr.Echo.Age(tick);
                bool plausible=age<=60 && Inlet.Range(tr.Echo.Fix,fix)<=11+age*2.5f;
                if(tr.Id!=k || !plausible || tr.Echo.Number==0)
                {
                    tr.Id=k;tr.Echo=new Echo{Number=++series};tr.Duration=tr.BaseTick=0;
                }
                tr.Hit=true;
                int need=150-sign*15;
                ref Echo e=ref tr.Echo;
                e.Return=fix;
                e.Progress=(byte)Math.Min(100,Math.Max((int)e.Progress,++tr.Duration*100/need)); // Never back, as the next one may need longer.
                e.Layer=(byte)Max(1,Round(top*10));e.Lower=(byte)Min(Display.Reach,Round(low*10));
                if(e.Passes>0 && e.Progress<100)
                {
                    // Keep the resolved chart fix frozen until reacquisition. The sector still follows the new echo.
                    continue;
                }
                e.Fix=fix;e.Seen=tick;
                e.Strength=(byte)(seen>=12?3:seen>=5?2:1);
                if(e.Progress<100)continue;
                e.Species=(byte)s.Species;
                bool ambiguous=false;
                foreach(var other in tracks)
                {
                    if(other==tr || other.Echo.Number==0 || tick-other.Echo.Seen>700)continue;
                    var match=other.Echo;
                    if(Inlet.Range(match.Fix+match.Drift*match.Age(tick),fix)<12)
                    {ambiguous=true;other.Echo.Conflict=1;other.Echo.Passes=1;other.BaseTick=0;}
                }
                if(ambiguous){e.Conflict=1;e.Passes=1;tr.BaseTick=0;continue;}
                if(tr.BaseTick==0 || tick-tr.BaseTick>2250)
                {
                    e.Passes=1;tr.Observer=boat;tr.BaseTick=tick;tr.BaseFix=fix;
                }
                else if(tick-tr.BaseTick>=450 && Inlet.Range(boat,tr.Observer)>=12)
                {
                    V estimate=(fix-tr.BaseFix)/((tick-tr.BaseTick)*Motor.Dt);
                    bool consistent=estimate.Length()<=1.9f && (e.Passes<2 || Inlet.Range(estimate,e.Drift)<1.1f);
                    e.Conflict=(byte)(consistent?0:1);e.Passes=(byte)(consistent?2:1);
                    e.Drift=consistent?estimate:default;
                    tr.BaseTick=tick;tr.Observer=boat;tr.BaseFix=fix;
                }
            }
            int replacement=-1;
            for(int j=0;j<4;j++)
            {
                var t=tracks[j];
                if(!t.Hit)
                {
                    t.Duration=0;t.Echo.Progress=0;
                    if(t.Echo.Passes==0 || t.Echo.Age(tick)>120)t.Echo=default;
                }
                else if(replacement<0)replacement=j;
            }
            if(!tracks[Display.Selected].Hit && replacement>=0 && (tracks[Display.Selected].Echo.Number==0 ||
                tracks[Display.Selected].Echo.Age(tick)>2))Display.Selected=replacement;
            Copy();
            if(tick%25==0)Display.Record(Water?.Depth(boat)??Soundings.Depth(boat));
        }
        public int MarkedId=>tracks[Display.Selected].Id;
        public bool Edit(Plot action,int index,V p,int version,int lease,int number,Frame hull)
        {
            if(owner==0 || version!=Display.Revision || lease!=Display.Lease ||
                !(Abs(p.X)<3000 && Abs(p.Z)<3000 && p.Y==0))return false;
            ref Course r=ref Display.Route;
            var e=Display.Focus;
            switch(action)
            {
                case Plot.Select:
                    if(index<0||index>=4||Display.At(index).Number!=number||number==0)return false;
                    Display.Selected=index;break;
                case Plot.Mark:
                    if(!Leg(hull.Origin,e.Fix,0) || e.Progress!=100 || e.Number!=number || e.Conflict!=0)return false;
                    Display.Mark=e.Fix;Display.MarkTick=e.Seen;Display.MarkNumber=number;break;
                case Plot.Lead:
                    if(number!=e.Number || !e.PredictOn(Water,Display.Tick,hull.Origin,Fishery.Flat(hull.Velocity).Length(),out var lead,out _))return false;
                    r=new Course{A=lead,Count=1};break;
                case Plot.Clear:r=default;Display.MarkNumber=0;break;
                default:if(!r.Change(action,index,p))return false;break;
            }
            Display.Revision++;
            return true;
        }
    }
    public sealed partial class Watch
    {
        public Navigator Mate{get;private set;}
        public bool PlotRequest(ulong sender,Plot verb,int index,V point,int revision,int lease,int number,Frame hull)
        {
            int i=Find(sender);
            if(i<0 || sender==0 || Mate==null || Readings.Navigator!=i+1 ||
               !DeckDisplay.Free(Crew[i],Fishing,Box.Owner,Line.User) ||
               Deck.Nearby(Crew[i].Pos,Crew[i].Mode,Cargo)!=Fixture.Chart ||
               !Mate.Edit(verb,index,point,revision,lease,number,hull))return false;
            if(verb==Plot.Mark)
            {
                markedSchool=Mate.MarkedId;markedBy=Duties[i];markUntil=Fishing.Hold.Clock+1500;
            }
            return true;
        }
    }
}
