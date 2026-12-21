#if DEVELOPMENT_BUILD || GROUNDS_TEST
using System;
using V=System.Numerics.Vector3;

namespace Minnow
{
    // Decisions use the same public readings as the two players. The only school
    // position used is the initial practice fixture, before the take begins.
    internal sealed class GroundsCrew
    {
        internal const int Seed=83;
        internal const float Heading=6;
        internal static V StartPoint(Population sea)=>sea.Groups[1].Center-Soundings.Unit(Heading)*48;
        readonly bool captain;
        int arrived=-1,nextEdit,routeAt=-1;
        bool used;
        internal bool TakeWheel;
        internal Plot? Edit;
        internal bool Released;
        internal int RouteAt=>routeAt;
        internal GroundsCrew(bool captain){this.captain=captain;}

        internal Command Step(int seq,int tick,Sailor self,Frame hull,float throttle,
            PlotState p,bool open)
        {
            TakeWheel=false;Edit=null;
            var c=new Command{Seq=seq,Pitch=7};
            if(p.Route.Count>0 && routeAt<0)routeAt=tick;
            if(self.Mode==Mode.Helm && captain)
            {
                // Ease up after the fix and use the shared intercept once it arrives.
                float speed=Fishery.Flat(hull.Velocity).Length();
                float target=p.MarkNumber==0 || routeAt>=0 && tick-routeAt>240 ? 0:1.85f;
                float lever=Math.Clamp(.14f*target+.36f*(target-speed),0,.48f);
                c.Z=Math.Clamp((lever-throttle)*12,-1,1);
                float course=Heading;
                if(p.Route.Count>0 && p.Route.Length(hull.Origin,out _,false))
                    course=Soundings.Bearing(p.Route.A-hull.Origin);
                c.X=Math.Clamp(Danger.Delta(course,hull.Heading)*.065f,-.65f,.65f);
                return c;
            }
            if(self.Mode!=Mode.Deck || tick<(captain?25:122))return c;

            // Centre on the narrow doorway before crossing the cabin threshold.
            V v=self.Pos;
            if(v.Z<1.6f)
            {
                c.X=Math.Clamp(-v.X*1.05f,-.49f,.49f);
                if(Math.Abs(v.X)<.19f)c.Z=.58f;
                return c;
            }
            if(captain)
            {
                if(!used && Deck.Nearby(v,self.Mode,0)==Fixture.Helm)TakeWheel=used=true;
                return c;
            }
            c.Pitch=27;
            if(Deck.Nearby(v,self.Mode,0)!=Fixture.Chart)
            {
                c.X=Math.Clamp((-.88f-v.X)*1.05f,-.44f,.44f);
                c.Z=Math.Clamp((2.94f-v.Z)*1.05f,-.44f,.44f);
                arrived=-1;
                return c;
            }
            if(arrived<0)arrived=tick;
            if(tick-arrived<125)return c; // let the physical display and prompt read
            if(routeAt>=0 && tick-routeAt>=240){Released=true;return c;}
            c.Panel=1;
            if(!open || tick<nextEdit || p.Lease==0)return c;
            var e=p.Focus;
            if(e.Progress==100 && e.Conflict==0 && p.MarkNumber==0)Edit=Plot.Mark;
            else if(p.MarkNumber!=0 && p.MarkNumber==e.Number && routeAt<0 &&
                e.Predict(p.Tick,hull.Origin,Fishery.Flat(hull.Velocity).Length(),out _,out _))Edit=Plot.Lead;
            if(Edit.HasValue)nextEdit=tick+30;
            return c;
        }
    }
}
#endif
