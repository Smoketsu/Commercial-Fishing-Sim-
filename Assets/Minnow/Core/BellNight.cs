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
        // The night's light. mist: 0 in clear air to 1 in full fog. The lens opens as the fog dims the moon, so fog never hides the boat.
        public static float SkyEV(float mist)=>6.7f-.65f*mist; // Brightness of the sky and of the fog, in stops.
        public static float Moon(float mist)=>1650-680*mist;   // Moonlight in lux.
        public static float Stops(float mist)=>3.3f+.65f*mist; // How far the camera opens past its daylight setting.
        public static float Bearing(float seconds)=>(seconds*30+50)%360;
        // Static, cylindrical light-space depth. Rows span slopes -0.112 to +0.080.
        // Forward is chart north. The centre row follows the optic's 0.92 degree dip.
        public const int Columns=1440,Rows=25;
        public const float Reach=510;
        public static float[] BeamDepth(BellPort harbor)
        {
            var depth=new float[Columns*Rows];
            Array.Fill(depth,Reach);
            var axes=new V[Columns];
            for(int i=0;i<Columns;i++)axes[i]=Soundings.Unit(i*.25f);
            V origin=EN(Lens)+V.UnitY*Lens.Y;
            float Index(V v)=>MathF.Atan2(v.X,v.Z)*(Columns/(2*MathF.PI));
            float Near(float x,float pivot)=>x-Columns*MathF.Round((x-pivot)/Columns);
            foreach(var faces in harbor.Faces.Values)
            for(int k=0;k<faces.Count;k+=3)
            {
                V a=faces[k]-origin,b=faces[k+1]-origin,c=faces[k+2]-origin;
                float span=Math.Max(a.Length(),Math.Max(b.Length(),c.Length()));
                if(Math.Max(a.Y,Math.Max(b.Y,c.Y))<-.112f*span ||
                   Math.Min(a.Y,Math.Min(b.Y,c.Y))>.08f*span)continue;
                float x=Index(a),y=Near(Index(b),x),z=Near(Index(c),x);
                int first=(int)MathF.Ceiling(Math.Min(x,Math.Min(y,z)));
                int last=(int)MathF.Floor(Math.Max(x,Math.Max(y,z)));
                // Only test azimuths covered by this triangle. No per-frame mesh queries.
                V e=b-a,f=c-a,h=V.Cross(e,f),u=V.Cross(a,f),v=V.Cross(e,a);
                float offset=V.Dot(h,a);
                for(int i=first;i<=last;i++)
                {
                    int col=(i+Columns)%Columns;
                    var ray=axes[col];
                    float dz=V.Dot(h,ray),du=V.Dot(u,ray),dv=V.Dot(v,ray);
                    for(int row=0;row<Rows;row++)
                    {
                        float slope=(row-14)*.008f;
                        float d=dz+slope*h.Y;
                        if(Math.Abs(d)<1e-7f)continue;
                        float length=offset/d;
                        int index=row*Columns+col;
                        if(length<=2||length>=depth[index])continue;
                        float s=-(du+slope*u.Y)/d,t=-(dv+slope*v.Y)/d;
                        if(s>=-1e-5f&&t>=-1e-5f&&s+t<=1.00001f)depth[index]=length;
                    }
                }
            }
            return depth;
        }
        // A narrow obstruction in the direct light map cannot stand in for the
        // whole scattering volume. Accumulate angular coverage at each range,
        // once per launch. A fully blocked neighbourhood remains dark.
        public const int FogColumns=Columns/2,FogSlices=65;
        public const float FogStep=8;
        public static byte[] BeamScatter(float[] depth)
        {
            if(depth==null||depth.Length!=Columns*Rows)throw new ArgumentException(nameof(depth));
            var values=new byte[FogColumns*Rows*FogSlices];
            const int taps=48;
            var kernel=new float[2*taps+1];
            float sum=0;
            // Gaussian angular footprint with a four-degree standard deviation.
            for(int i=-taps;i<=taps;i++)
                sum+=kernel[i+taps]=MathF.Exp(-.5f*i*i/(16*16));
            for(int i=0;i<kernel.Length;i++)kernel[i]/=sum;
            var bins=new float[FogSlices+1];
            for(int y=0;y<Rows;y++)
            for(int x=0;x<FogColumns;x++)
            {
                Array.Clear(bins,0,bins.Length);
                for(int i=-taps;i<=taps;i++)
                {
                    float stop=depth[Columns*y+(2*x+i+Columns)%Columns];
                    if(stop>=Reach)continue;
                    float sample=stop/FogStep;
                    int index=(int)sample;
                    float weight=kernel[i+taps],fraction=sample-index;
                    bins[index]+=weight*(1-fraction);
                    bins[index+1]+=weight*fraction;
                }
                float blocked=0;
                for(int z=0;z<FogSlices;z++)
                {
                    blocked=Math.Min(1,blocked+bins[z]);
                    // Softer partial shadows approximate light scattered in from
                    // the rest of the cone. No history or dependence on frame rate.
                    values[(z*Rows+y)*FogColumns+x]=(byte)MathF.Round(255*(1-blocked*blocked));
                }
            }
            return values;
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
