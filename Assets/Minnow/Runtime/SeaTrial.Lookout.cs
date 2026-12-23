using Unity.Netcode;
using UnityEngine;
using UnityEngine.InputSystem;
using V=System.Numerics.Vector3;

namespace Minnow
{
    // The flocks on the chart as the host sends them. Complete every time, so a lost one needs no repair.
    public struct LookoutImage : INetworkSerializeByMemcpy
    {
        public int Tick,Epoch;          // Host tick when it was sent, and the trial it belongs to.
        public FlockMarks State;         // See Lookout in Core.
    }

    // The bird lookout on this screen: the binoculars, the click, what everybody sees of a found flock, and the messages. Core/Lookout.cs
    // holds the rules, LookoutView draws.
    public sealed partial class SeaTrial
    {
        const float GlassFov=12;        // Height of the view through the binoculars, degrees.
        const float GlassRim=.47f;      // Radius of each of its two circles, as a share of the screen's height.
        const float Flight=2.6f;        // Metres above the water where the gulls circle.
        LookoutImage birdsSeen;         // Last state this screen received.
        int birdsShared=-1,birdsEpoch=-1; // Host only. Watch.BirdChange at the last send, and the trial that began with an empty chart.
        bool glass;                     // This player holds the binoculars to their eyes.
        Texture2D glassMask;            // Black with two clear circles. Built at the first look.
        LookoutView lookoutView;        // Ladder and binoculars. Built when first needed.

        // What the crew knows, or nothing when it belongs to an earlier trip.
        FlockMarks BirdsNow=>birdsSeen.Tick!=0 && birdsSeen.Epoch==latest.Epoch?birdsSeen.State:default;
        // Share of the usual mouse speed, so that a flock can be followed in the narrow view.
        float GlassSpeed=>glass?GlassFov/fov*1.6f:1;

        void DropLookoutView(){lookoutView?.Dispose();lookoutView=null;} // The ladder stands elsewhere on another boat.
        void RemoveLookout()
        {
            DropLookoutView();birdsSeen=default;birdsShared=birdsEpoch=-1;glass=false;
            if(glassMask)Destroy(glassMask);
        }

        // Host. id: who clicked. school: the flock on their screen. seen: the trial on their screen.
        public void HandleSpot(ulong id,int school,int seen)
        {
            if(net.IsServer && seen==epoch && Sailing)sim.SpotBirds(id,school,vessel.Pose,tick);
        }
        // Host, once per tick.
        void ShareLookout()
        {
            if(birdsEpoch!=epoch){birdsEpoch=epoch;sim.ResetLookout();}
            if(!Sailing || birdsShared==sim.BirdChange && birdsSeen.Epoch==epoch && tick%50!=23)return; // Once a second is enough in between.
            birdsShared=sim.BirdChange;
            var next=new LookoutImage{Tick=tick,Epoch=epoch,State=sim.Birds};
            ReadLookout(next);
            if(net.ConnectedClientsIds.Count>1)local.LookoutRpc(next);
        }
        public void ReadLookout(LookoutImage next)
        {
            if(next.Tick<=birdsSeen.Tick || next.Epoch<latest.Epoch)return;
            bool first=birdsSeen.Tick==0 || birdsSeen.Epoch!=next.Epoch; // Joined, or a new trip: what is on the chart is not news.
            var was=birdsSeen.State;birdsSeen=next;
            if(first || !presenceActive)return;
            for(int i=0;i<3;i++)
            {
                var s=next.State.At(i);var old=was.At(i);
                if(s.Tick==0 || s.Tick==old.Tick)continue;
                bool news=s.Crew!=old.Crew || s.Found!=old.Found; // Not only the same flock seen again.
                refreshChart=0;
                if(!news)continue;
                var who=latest.At(s.Crew-1);
                Caption(who.Id==Me?$"You spotted birds, {s.Found} so far":NameOf(who.Id)+$" spotted birds, {s.Found} so far",3);
                Spot("Latch",latest.Hull.Local(eyes.transform.position.N()),.5f);
            }
        }

        // Every frame at sea. True while this player is up there, so no other key does anything.
        bool LookoutInput(Sailor self,Keyboard k,Mouse mouse)
        {
            if(self.Mode!=Mode.Lookout)return false;
            if(k.eKey.wasPressedThisFrame){glass=false;local.UseRpc(ActionKey.Use);}
            if(mouse==null || !Lookout.Up(self))return true;
            if(mouse.rightButton.wasPressedThisFrame)glass=!glass;
            if(glass && mouse.leftButton.wasPressedThisFrame)
            {
                if(BirdsAhead() is var flock && flock>=0)local.SpotRpc((byte)flock,latest.Epoch);
                else Caption("No diving birds there",1.2f);
            }
            return true;
        }
        // The flock nearest to the middle of the binoculars, or -1 when none is close to it.
        int BirdsAhead()
        {
            int best=-1;float off=360;  // That flock, and degrees from the middle.
            for(int i=0;i<latest.Fishing.SchoolCount;i++)
            {
                var to=latest.Fishing.Centre(i).U()+Vector3.up*Flight-eyes.transform.position; // From the eyes to the middle of the flock.
                float turn=Vector3.Angle(eyes.transform.forward,to); // Degrees between it and where they look.
                if(turn<off && turn<Mathf.Max(Lookout.Aim,Mathf.Atan2(4,to.magnitude)*Mathf.Rad2Deg)){best=i;off=turn;} // Gulls circle up to 4 m out.
            }
            return best;
        }
        // The camera, after it has been placed. s: this player as drawn.
        void GlassView(Sailor s)
        {
            glass&=Lookout.Up(s) && !menu;
            if(glass)eyes.fieldOfView=GlassFov;
        }
        // hint: the prompt so far.
        string LookoutHint(Sailor self,string hint)
        {
            if(self.Mode==Mode.Lookout)return !Lookout.Up(self)?"":glass?"LMB  Mark diving birds     RMB  Lower":"RMB  Binoculars     E  Climb down";
            if(hint!=Lookout.Prompt)return hint;
            if(Rigged==RailKit.Squid)return ""; // By night there is nothing to see.
            int up=0;                   // Seats taken.
            for(int i=0;i<6;i++)if(latest.At(i).Id!=0 && latest.At(i).Mode==Mode.Lookout)up++;
            return up<2?hint:"";
        }
        // Behind all other readouts: the dark round the two eyepieces. w, h: screen size in readout units.
        void GlassHud(float w,float h)
        {
            if(!glass)return;
            const int tall=360,wide=tall*3/2; // Pixels. It is stretched over the screen's height.
            if(!glassMask)
            {
                glassMask=new Texture2D(wide,tall,TextureFormat.RGBA32,false){name="Binoculars",hideFlags=HideFlags.HideAndDontSave,wrapMode=TextureWrapMode.Clamp};
                var dots=new Color32[wide*tall];
                for(int y=0;y<tall;y++)
                    for(int x=0;x<wide;x++)
                    {
                        float side=Mathf.Abs(x+.5f-wide/2f)-.24f*tall,rise=y+.5f-tall/2f; // From the middle of the nearer circle, pixels.
                        dots[y*wide+x]=new Color32(3,5,6,(byte)(255*Mathf.Clamp01((Mathf.Sqrt(side*side+rise*rise)-GlassRim*tall)/7+.5f)));
                    }
                glassMask.SetPixels32(dots);glassMask.Apply(false,true);
            }
            float span=h*wide/tall,edge=(w-span)/2; // Width of the picture, and what is left at each side.
            GUI.DrawTexture(new Rect(edge,0,span,h),glassMask);
            var dark=new Color32(3,5,6,255);
            if(edge>0){Solid(0,0,edge+1,h,dark);Solid(w-edge-1,0,edge+1,h,dark);}
        }
        // Found flocks in the world, for the whole crew.
        void BirdPins()
        {
            var birds=BirdsNow;
            for(int i=0;i<3;i++)
                if(birds.At(i).Fresh(latest.Tick))
                    PinWorld(birds.At(i).Point.U()+Vector3.up*(Flight+2),$"Birds · {Inlet.Range(latest.Hull.Origin,birds.At(i).Point):F0} m",honey);
        }
        // Every frame at sea, after the crew are posed.
        void ShowLookout()
        {
            lookoutView??=new LookoutView(view);
            lookoutView.Show(display,exterior?0:Me);
        }
    }
}
