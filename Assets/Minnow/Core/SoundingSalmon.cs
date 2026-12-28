using System;
using V=System.Numerics.Vector3;

namespace Minnow
{
    /// <summary>
    /// Sockeye salmon in The Sounding. They come in waves from the open sea, up the bay to the stream at its head. Nets are not allowed
    /// near the stream, so a wave that gets there is gone for the day. Guide: Docs/Fish-Places.md.
    /// </summary>
    public static class SalmonRun
    {
        public const StockKind Kind=(StockKind)(byte)MarketFish.Salmon; // Both enums number fish alike.
        public const float Closed=457;       // Metres round the stream that are closed to nets. Alaska's rule is 500 yards.
        public const float Swim=100,Rest=100;// Seconds a school swims on, and then mills about in one place. The rests are made up, so that a net fits round it.
        public const float Pace=1.1f;        // Metres a second while it swims. With the rests that makes the .55 of real sockeye.
        public const int Stock=28;           // Fish in each school.
        public const float Near=300,Apart=150,Loose=20; // Metres from the closed water to the first school at the start of a day, from one to the next, and how much each may differ.
        public const int Waves=6;            // Schools in a day.
        internal const float Aside=20;       // Farthest that nets may draw a school off the lane, metres. Less than Wide, or guests would see another fish.
        const float Wide=30;                 // A school this close to the lane is salmon. Every other school near the top keeps farther away.
        public static readonly V Stream=ChartedWater.P(450,1230); // Where it runs out over the mud flats.
        // Way the schools take, from the sea to the stream.
        static readonly V[] lane={ChartedWater.P(1975,900),ChartedWater.P(1400,900),ChartedWater.P(1050,1000),Stream};
        static readonly float line=Line();   // Metres along the last leg from the turn before it to the closed water.
        static float Line()=>V.Distance(lane[^2],Stream)-Closed;

        /// <summary>The place on the lane that is left metres before the closed water. Negative inside it.</summary>
        public static V At(float left)
        {
            float d=left-line;               // Metres still to go back from the start of the current leg.
            if(d<=0)return Toward(lane[^2],Stream,-d);
            for(int i=lane.Length-2;i>0;i--)
            {
                float leg=V.Distance(lane[i],lane[i-1]);
                if(d<=leg || i==1)return Toward(lane[i],lane[i-1],Math.Min(d,leg));
                d-=leg;
            }
            return lane[0];
        }
        static V Toward(V a,V b,float metres)=>a+V.Normalize(b-a)*metres;

        /// <summary>Whether a school at p is salmon. Guests get no species with a school, so they ask Banks.Kind, which asks here.</summary>
        public static bool On(V p)
        {
            p=Fishery.Flat(p);
            for(int i=1;i<lane.Length;i++)
            {
                V a=lane[i-1],leg=lane[i]-a;
                float along=Math.Clamp(V.Dot(p-a,leg)/leg.LengthSquared(),0,1); // Share of the leg before the closest point.
                if(V.Distance(p,a+leg*along)<Wide)return true;
            }
            return false;
        }
        // Places a job names: where three of the schools start the day.
        public static readonly JobSpot[] Spots={Spot("Flats run",1),Spot("Middle run",2),Spot("Outer run",3)};
        static JobSpot Spot(string name,int wave)=>new JobSpot(name,At(Near+wave*Apart),Stock);

        // The day's schools, to go after the others. first: number of the first one. dice: the day's.
        internal static Population.School[] Open(int first,Random dice)
        {
            var schools=new Population.School[Waves];
            for(int k=0;k<Waves;k++)
            {
                float left=Near+k*Apart+Loose*(2*(float)dice.NextDouble()-1);
                var s=schools[k]=new Population.School{Id=first+k,Species=Kind,phase=(float)dice.NextDouble()*6.28f,Radius=7,CoreDepth=8,
                    left=left,clocked=(float)dice.NextDouble()*(Swim+Rest),netOnly=true,Center=At(left)};
                s.Start(Stock,Stock);
            }
            return schools;
        }
        // Where a school is one tick later. A net that is closing round it only lets it go where the netting drives it, see NetHaul.Draw, and one that is hauling it keeps it where it is.
        internal static V Move(Population.School s,int tick)
        {
            if(s.held!=0 || s.penned>=tick-1)return s.Center;
            s.clocked=(s.clocked+Motor.Dt)%(Swim+Rest);
            if(s.clocked<Swim)s.left-=Pace*Motor.Dt;
            V at=At(s.left)+s.den;           // den: how far nets have drawn it off the lane.
            if(Inlet.Range(at,Stream)<=Closed)s.alive=0; // Up the stream.
            return at;
        }
    }

    public sealed partial class NetHaul
    {
        static partial void Pen(Population day,int group)
        {
            var school=day.Groups[group];
            school.penned=day.Tick;
            school.Alarm=0; // The net is all it minds now. Scared by the engine it would dive out under the net, while the skipper has to get back to the marker.
        }
        const float Astray=50; // Farthest that nets may drive a school in one day, metres. Bell Bank's mackerel pass the reef at 62. In Gull Inlet, how far outside its own water.
        const int Around=16;   // Places on a school's circuit that are looked at before the circuit moves.
        // Makes a school follow the step that Draw has just given its middle, or takes back what would lead it into closed water, onto land or
        // to where guests see another fish. step: metres.
        static partial void Shift(Population day,int group,V step)
        {
            var school=day.Groups[group];
            V before=school.Center-step;    // Where Draw found it.
            if(day.Roams)                   // It swims home by itself, so its den stays.
            {
                bool lost=Inlet.Range(school.Center,school.den)>school.range+Astray ||
                    Banks.Kind(before)==school.Species && Banks.Kind(school.Center)!=school.Species;
                if(lost)school.Center=before;
                return;
            }
            float most=school.Species==SalmonRun.Kind?SalmonRun.Aside:Astray; // Its limit, metres.
            V sum=school.driven+step;       // All that nets have moved it today, with this step.
            float far=sum.Length();
            if(far>most)sum*=most/far;
            V move=sum-school.driven;       // The part of the step that it takes.
            school.Center=before;           // Clear counts from here.
            if(!Clear(school,move))move=V.Zero;
            school.driven+=move;school.den+=move;school.Center+=move;
        }
        // The rest of the school's day stays in fit water when its den moves by move, metres.
        static bool Clear(Population.School school,V move)
        {
            V at=school.Center+move,den=school.den+move; // Its middle and its den after that.
            if(school.Species==SalmonRun.Kind)return Inlet.Range(at,SalmonRun.Stream)>SalmonRun.Closed; // SalmonRun.Move lets a school in a net be, so it would not end there.
            if(school.range==0)return true; // Astray is small enough for the courses of Bell Bank.
            var kind=Banks.Kind(school.den-school.driven); // What guests see at its ground. They go by the place.
            for(int n=0;n<Around;n++)
            {
                float a=2*MathF.PI*n/Around; // Angle round the den, radians.
                V round=new V(MathF.Cos(a),0,.8f*MathF.Sin(a)); // The widest circuit of any region, see BellWater.Position. Length up to 1.
                if(!Soundings.Suitable(den+round*school.range,school.Radius) || Banks.Kind(den+round*(school.range+1))!=kind)return false; // 1: a metre to spare for rounding.
            }
            return true;
        }
    }
}
