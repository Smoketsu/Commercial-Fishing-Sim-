using System;
using System.Numerics;
using static Minnow.BellWater;
using V=System.Numerics.Vector3;
namespace Minnow
{
    // A practice checkpoint. Only the local BellTrip ever owns these sample catches.
    public static class BellNight
    {
        public const int Seconds=410;
        public static readonly V Lens=P(154,365)+28*V.UnitY;
        public static readonly V[] Home={Routes[1][3],Routes[1][2],Routes[1][1],P(285,300),Harbor.Berth};
        public static float Bearing(float seconds)=>(seconds*30+50)%360;
        // A fixed screen on the landward side of the lantern. The rotating optic
        // clears the north bluff, then disappears before the inner pier.
        public const float OpenAt=18,FullAt=33,DimAt=94,ShutAt=109;
        public static float Transmission(float bearing)
        {
            float a=(bearing%360+360)%360;
            float u=Math.Clamp(Math.Min((a-OpenAt)/(FullAt-OpenAt),(ShutAt-a)/(ShutAt-DimAt)),0,1);
            return u*u*(3-2*u);
        }
        public static BellTrip Prepare()
        {
            var trip=new BellTrip(83);
            Frame Idle(V p)=>new Frame(p,Quaternion.Identity,V.Zero,V.Zero,p);
            for(int i=0;i<2;i++)
            {
                var f=Idle(trip.Sea.Groups[i==0?2:4].Center-V.UnitZ*18);
                if(!trip.Cast(f,false))throw new InvalidOperationException("Night practice set failed");
                for(int j=0;j<500;j++)trip.Step(f,0,false,true);
                while(trip.Pack()){}
            }
            if(trip.Boxes!=6||trip.Fish!=24)throw new InvalidOperationException($"Practice load {trip.Fish}");
            var start=Idle(Home[0]);
            while(trip.Left>Seconds*50)trip.Step(start,0);
            // Retracing (Y) must include the square approach even after a chart edit.
            trip.ReturnTrack=(V[])Home.Clone();
            Array.Reverse(trip.ReturnTrack);
            Course route=default;
            for(int j=1;j<Home.Length;j++)route.Insert(route.Count,Home[j]);
            if(!BellTrip.Length(Home[0],route,out _))throw new InvalidOperationException("Blocked return");
            trip.Nav.Display.Route=route;trip.Nav.Display.Revision++;
            return trip;
        }
    }
    public sealed partial class BellPort
    {
        public static BellPort Lighthouse()=>new BellPort(false);
        void Tower()
        {
            var loc=BellWater.EN(BellNight.Lens);float e=loc.X,n=loc.Z;
            Round("454A49",e,1.7f,n,5,1.8f,4.2f);
            Round(Lime,e,3.5f,n,3.6f,10.5f,2.91f);
            Round(Red,e,14,n,2.91f,5.1f,2.56f);
            Round(Lime,e,19.1f,n,2.56f,5.6f,2.15f);
            Round(Tar,e,24.7f,n,2.16f,.85f,3.24f);
            Round(Red,e,25.55f,n,3.28f,.3f);
            Round(Tar,e,25.85f,n,1.95f,1.1f);
            Round(Lamp,e,26.95f,n,1.9f,2.1f);
            Round(Red,e,29.05f,n,2.43f,1.37f,.32f);
            Round(Tar,e,30.42f,n,.13f,2.5f);
            V Rim(int i,float h,float r)=>At(e,h,n)+Soundings.Unit(i*22.5f)*r;
            for(int i=0;i<16;i++)
            {
                Bar(Tar,Rim(i,25.85f,3.1f),Rim(i,27,3.1f),.08f);
                Bar(Tar,Rim(i,27,3.1f),Rim(i+1,27,3.1f),.08f);
                Bar(Tar,Rim(i,26,1.94f),Rim(i,29.1f,1.94f),.14f);
            }
            for(int j=0;j<4;j++)Box(Lamp,e+3.54f-.33f*j,6+j*5,n,.28f,1.28f,.69f);
        }
    }
}
