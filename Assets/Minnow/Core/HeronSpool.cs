using System;
using System.Collections.Generic;
using V=System.Numerics.Vector3;

namespace Minnow.Heron
{
    // The net on the Blue Heron's net drum. It lies there turn by turn, and every metre that runs off or on is a metre of these coils.
    // Only for the picture, like HeronNets, which owns this and says how much of the net is aboard.
    public sealed class HeronSpool
    {
        public static readonly V Hub=new V(-2.07f,1.15f,1.07f); // Middle of the net drum, model metres.
        public const float Brim=.74f;            // How far from the axle the net reaches when all of it is on, metres. The cheeks reach .77.
        const float bit=.2f;                     // Turn from one ring of cloth to the next, radians.

        // One net, wound up. Everything in it is where it lies while the drum stands at a turn of 0.
        public sealed class Coil
        {
            public readonly HeronNets.Cloth Cloth=new HeronNets.Cloth(); // The gathered netting: one tube, from the inside out.
            public readonly List<HeronNets.Strand> Twine=new List<HeronNets.Strand>(),Rope=new List<HeronNets.Strand>(); // The twine round it, and the two ropes along its edges or ahead of it.
            public readonly List<(float Turn,float Side,float Size)> Corks=new List<(float,float,float)>(); // Floats: the turn they lie at, where across the net, -1 to 1, and their diameter.
            public readonly float Full;          // Metres of it, ropes included.
            public readonly float Lead;          // The first of those metres are only ropes.
            public readonly float Most;          // Turn at which all of it is on, radians.
            readonly bool towed;                 // The trawl, which lies wide, and not the ring net, which goes from side to side.
            readonly List<float> metre=new List<float>(); // Metres that are on at every bit of a turn.
            readonly float first;                // Turn at which the netting starts.
            internal readonly int Bare;          // Rings of the spiral before that.

            // towed: see there. lead, net: metres of rope and of netting.
            public Coil(bool towed,float lead,float net)
            {
                this.towed=towed;Lead=lead;Full=lead+net;
                first=lead/rope;
                metre.Add(0);
                while(metre[metre.Count-1]<Full && metre.Count<2000)metre.Add(metre[metre.Count-1]+bit*Far((metre.Count-.5f)*bit));
                Most=Angle(Full);Bare=(int)MathF.Ceiling(first/bit);
                var line=new List<(V At,float Wide,float Tall,V Flat)>();
                for(int n=Bare;n<metre.Count;n++)line.Add(Ring(n*bit,0));
                HeronNets.Gather(line,metre[Bare],Cloth,Twine);
                for(int n=1;n<metre.Count;n++)for(int side=-1;side<=1;side+=2)
                    Rope.Add(new HeronNets.Strand{A=Edge((n-1)*bit,side*.8f,0),B=Edge(n*bit,side*.8f,0),Radius=.013f});
            }
            const float rope=.45f;               // The ropes lie this far from the axle, on the bare drum.
            // How far the middle of the net is from the axle at a turn.
            float Far(float turn)
            {
                float net=(turn-first)/(2*MathF.PI); // Turns of netting.
                if(net<0)return rope;
                if(towed)return .5f+.055f*net-.05f*MathF.Exp(-net*6); // Every turn lies on the last one.
                float layer=net/across,part=layer-MathF.Floor(layer); // It climbs onto the next layer at the cheek.
                return .5f+.088f*(MathF.Floor(layer)+Math.Clamp((part-.92f)/.08f,0,1));
            }
            const float across=3.9f;             // Turns that the ring net takes from one cheek to the other.
            // Where the middle of the net lies along the axle, metres to starboard of the drum's middle.
            float Along(float turn)
            {
                float net=MathF.Max(0,turn-first);
                if(towed)return .33f*MathF.Sin(net*.75f);
                float way=net/(2*MathF.PI*across)%2;
                return -.58f+1.16f*(way<1?way:2-way)+.025f*MathF.Sin(net*1.7f);
            }
            // Half the width of the net there. Of the ropes, how far each is from the middle.
            public float Wide(float turn)
            {
                float net=turn-first;
                if(net<0)return .9f-.03f*turn/(2*MathF.PI);
                return (towed?.28f+.16f*MathF.Min(1,net*.4f)+.03f*MathF.Sin(net*2.3f):.205f+.025f*MathF.Sin(net*1.3f))*(.2f+.8f*Last(turn))*(.35f+.65f*MathF.Min(1,net*1.2f)); // Its first end is drawn together too.
            }
            float Last(float turn)=>Math.Clamp((Most-turn)*1.5f,0,1); // 0 at the very end of the net, where it is drawn together.
            /// <summary>Half its thickness there.</summary>
            public float Tall(float turn)=>(towed?.055f:.075f)*(.3f+.7f*Last(turn));
            /// <summary>The ring of cloth at a turn. drum: turn of the drum, radians.</summary>
            public (V At,float Wide,float Tall,V Flat) Ring(float turn,float drum)
            {
                float a=drum-turn,far=Far(turn);
                return (Hub+new V(Along(turn),MathF.Cos(a)*far,MathF.Sin(a)*far),Wide(turn),Tall(turn),V.UnitX);
            }
            /// <summary>A place on the outside of the net. side: across it, -1 to 1.</summary>
            public V Edge(float turn,float side,float drum)
            {
                float a=drum-turn,far=Far(turn)+(turn<first?0:Tall(turn)*MathF.Sqrt(1-side*side)+.012f);
                return Hub+new V(Along(turn)+side*Wide(turn),MathF.Cos(a)*far,MathF.Sin(a)*far);
            }
            /// <summary>The turn at which so many metres are on.</summary>
            public float Angle(float on)
            {
                int low=0,high=metre.Count-1;    // The entry is between these two.
                while(high-low>1){int mid=(low+high)/2;if(metre[mid]<=on)low=mid;else high=mid;}
                return bit*(low+Math.Clamp((on-metre[low])/(metre[high]-metre[low]),0,1));
            }
            /// <summary>The metres that are on at a turn.</summary>
            public float Metres(float turn)
            {
                float n=Math.Clamp(turn/bit,0,metre.Count-1.001f);int low=(int)n;
                return metre[low]+(metre[low+1]-metre[low])*(n-low);
            }
        }

        public Coil Net {get;private set;}       // The net that is fitted.
        public float Coiled {get;private set;}   // How far the drum has turned since it was bare, radians.
        public float Face {get;private set;}     // Where the net leaves the drum, as an angle from its top that grows forward.
        public float Turned=>Coiled+Face;        // Turn of the drum, radians. It grows while the top goes forward, which brings a net in.
        public int Rings=>Math.Clamp((int)(Coiled/bit)+1-Net.Bare,0,Net.Cloth.Points.Count/HeronNets.Sides); // Rings of Net.Cloth that are on.
        public int Threads=>Math.Max(0,Rings-1)*2*HeronNets.Twines; // Strands of Net.Twine that are on.
        public int Bits=>(int)(Coiled/bit);      // Pieces of each of its ropes that are on.
        public V End=>Net.Ring(Coiled,Turned).At; // Where the net leaves the drum.
        public float On=>Net.Metres(Coiled);     // Metres that are on.

        /// <summary>Winds the net so far that on metres of it lie on the drum. to: where it comes from. dt: seconds since the last time. Below 0, End faces that place at once.</summary>
        public void Wind(float on,V to,float dt)
        {
            Coiled=Net.Angle(on);
            float way=Meet(to)-Face;
            Face+=dt<0?way:Math.Clamp(way*(1-MathF.Exp(-8*dt)),-4*dt,4*dt);
        }
        /// <summary>Another net is fitted. All of it is on, and its end lies on top.</summary>
        public void Fit(Coil net){Net=net;Coiled=net.Most;Face=0;}
        /// <summary>Puts so many metres on without turning End.</summary>
        public void Hold(float on)=>Coiled=Net.Angle(on);
        /// <summary>Turns the drum that much farther. The end of the net comes on at the top, and then goes round with it.</summary>
        public void Spin(float turn){float on=MathF.Min(Net.Most,Coiled+turn);Face+=Coiled+turn-on;Coiled=on;}
        // The angle at which a net from there meets the drum. Every net goes on over the top and down the front. One that hangs from the crane forward of the drum would come from under the front, through the drum's cheek, so it lies over the top instead.
        float Meet(V to)
        {
            float y=to.Y-Hub.Y,z=to.Z-Hub.Z,far=MathF.Sqrt(y*y+z*z),round=(End-Hub-V.UnitX*(End.X-Hub.X)).Length();
            float lean=MathF.Atan2(z,y);         // How far forward of straight up it is, radians.
            return lean+MathF.Acos(MathF.Min(1,round/MathF.Max(.01f,far)))*(1-Math.Clamp(lean/.3f,0,1))-MathF.Max(0,lean);
        }
        /// <summary>Starts a line of free netting with the last ring that lies on the drum, and leads it round to where it can leave towards a point. Returns that place. from: metres of net up to that ring.</summary>
        public V Leave(List<(V At,float Wide,float Tall,V Flat)> line,V to,out float from)
        {
            line.Clear();
            float ring=Coiled-Bits*bit>.02f?Bits*bit:Coiled;if(ring<Coiled)line.Add(Net.Ring(ring,Turned));from=Net.Metres(ring);
            line.Add(Net.Ring(Coiled,Turned));
            float round=Face-Meet(to);           // It still lies round the front so far.
            int steps=(int)(MathF.Max(0,round)/bit);
            for(int n=1;n<=steps;n++)line.Add(Net.Ring(Coiled,Turned-round*n/steps));
            V last=line[line.Count-1].At;
            if(line.Count>1 && V.Dot(last-line[line.Count-2].At,to-last)<0){var ring_=line[line.Count-1];line.Clear();line.Add(ring_);from=On;} // It folds back over the others, so the cloth starts anew there.
            return last;
        }
    }
}
