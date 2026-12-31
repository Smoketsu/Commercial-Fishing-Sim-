using UnityEngine;

namespace Minnow
{
    public sealed partial class FishView
    {
        [System.Serializable]
        public class Member
        {
            public Transform body,rear,fin;
            [System.NonSerialized] public int look; // Which species it shows now.
        }
        [System.Serializable]
        public class Leader
        {
            public Transform gull,left,right,spray,foam;
        }
        [System.Serializable]
        public class Group
        {
            public Member[] members;
            public Leader[] leaders=new Leader[FeedingMotion.Leaders];
        }
        public Group[] groups=new Group[3];
        float schoolTime;
        // Set by SeaTrial.GatherFish. Middle of the closed net in world metres, and the radius of the ball of fish in it, or 0 without fish. NetCatchView draws those fish.
        [System.NonSerialized] public Vector3 netMiddle;
        [System.NonSerialized] public float netRoom;
        NetSchool caught=new NetSchool();               // The school in that net.
        /// <summary>Forgets the net and its school, when this player leaves a game.</summary>
        public void DropNet(){netRoom=0;caught=new NetSchool();}

        // Salmon jump clear of the water now and then, which is how a crew spots them. j: one of the leaders. point: its nose, from the middle of the
        // school, metres. Moves it along the jump, and returns how far its nose tips up or down.
        Quaternion Leap(int j,ref Vector3 point)
        {
            const float every=6,air=1.1f;                       // Seconds from one jump of a fish to its next, and in the air.
            float u=Mathf.Repeat(schoolTime+j*2.3f,every)/air;  // Share of the jump that is done.
            if(u>=1)return Quaternion.identity;
            point.y=-.25f+4*.95f*u*(1-u);                       // Up to 70 cm above the water.
            return Quaternion.AngleAxis(Mathf.Lerp(-45,45,u),Vector3.right);
        }
        void DrawSchools(Fishery state,Ocean ocean,Vector3 observer)
        {
            float t=state.Hold.Clock*Motor.Dt;
            schoolTime=Mathf.Clamp(schoolTime+Time.deltaTime,t,t+2*Motor.Dt);
            System.Span<System.Numerics.Vector3> real=stackalloc System.Numerics.Vector3[Mathf.Min(state.SchoolCount,schools.Length)]; // Where each school swims, metres.
            for(int i=0;i<real.Length;i++)real[i]=state.Centre(i);
            caught.Step(real,netMiddle.N(),netRoom>0,epoch,Time.deltaTime);
            for(int i=0;i<schools.Length;i++)
            {
                Transform root=schools[i];
                root.gameObject.SetActive(i<state.SchoolCount);
                if(i>=state.SchoolCount) continue;
                var group=groups[i];
                var shoal=state.Group(i);
                var centre=real[i];
                // The school the net has caught is no longer drawn where it swam. Its splashes and gulls stay with the net until that is empty, then the rest swims back.
                float netted=caught.Share(i); // How far it has gone over into the net: 0 swims free, 1 is in it.
                centre=System.Numerics.Vector3.Lerp(centre,new System.Numerics.Vector3(netMiddle.x,centre.Y,netMiddle.z),netted);
                float squeeze=Mathf.Lerp(1,Mathf.Max(netRoom,NetBall.Tight)/NetBall.Wide,netted); // Width of its splashes against a free school's.
                Vector3 sea=centre.U()+Vector3.up*ocean.DisplayHeight(centre);
                root.position=sea;
                float distance=(observer-sea).sqrMagnitude;
                var kind=Banks.Kind(centre);
                int look=kind==SalmonRun.Kind?Salmon:kind==Heron.PoleRig.Skipjack?Skipjack:Look(kind==StockKind.Pollock?MarketFish.Pollock:MarketFish.Mackerel); // What this school is.
                float depth=Soundings.Depth(centre);  // Of the water under it, metres. It decides which other kinds swim along.
                int visible=distance>65*65 ? 0 : distance>36*36 ? FeedingMotion.Leaders:shoal.Count(i);
                visible=Mathf.RoundToInt(visible*(1-netted));
                for(int j=0;j<group.members.Length;j++)
                {
                    var member=group.members[j];
                    member.body.gameObject.SetActive(j<visible);
                    if(j>=visible) continue;
                    int own=look;                        // What this one is. The leaders at the top are always of the school.
                    if(look<Salmon && j>=FeedingMotion.Leaders)
                    {
                        var stray=RodFish.Kind(Region.Now.Id,RodFish.Sort(Region.Now.Id,state.TripSeed,100000+i*FeedingMotion.Members+j,look>0,depth));
                        if(RodFish.Mingles(stray))own=Look(stray);
                    }
                    Wear(light,member.body,member.rear,member.fin,ref member.look,own);
                    var fish=FeedingMotion.Member(schoolTime,i,j,shoal);
                    Vector3 point=fish.Mouth.U();
                    // Most fish stay submerged. Only the three leaders need a local
                    // projection as they approach the surface in steep seas.
                    if(j<FeedingMotion.Leaders && point.y>-.75f)
                    {
                        float offset=ocean.DisplayHeight(centre+fish.Mouth)-sea.y;
                        point.y+=offset*Mathf.Clamp01((point.y+.75f)/.45f);
                    }
                    var way=fish.Body.U();
                    if(look==Salmon && j<FeedingMotion.Leaders)way=way*Leap(j,ref point);
                    member.body.localPosition=point;
                    member.body.localRotation=way;
                    member.rear.localRotation=fish.Rear.U();
                    member.fin.localRotation=fish.Fin.U();
                }
                for(int j=0;j<group.leaders.Length;j++)
                {
                    var b=group.leaders[j];
                    b.gull.gameObject.SetActive(look!=Skipjack);        // BirdView draws a whole flock over skipjack.
                    var p=FeedingMotion.Bird(schoolTime,i,j,shoal);
                    var d=FeedingMotion.Bird(schoolTime+.04f,i,j,shoal)-p;
                    b.gull.localPosition=p.U()+Vector3.up*(4*(1-squeeze)); // Higher as the net comes in, to stay clear of the boat.
                    b.gull.localRotation=FeedingMotion.Facing(d,.42f*Mathf.Sin(schoolTime*2+j)).U();
                    float wing=19.5f*Mathf.Sin(schoolTime*9+j);
                    b.left.localRotation=Quaternion.Euler(0,0,-wing);
                    b.right.localRotation=Quaternion.Euler(0,0,wing);
                    var mark=FeedingMotion.Boil(schoolTime,i,j,shoal);
                    Vector3 at=sea+mark.Centre.U()*squeeze;
                    if(mark.Foam.X>0) at.y=ocean.DisplayHeight(at.N())+.035f;
                    Quaternion spin=Quaternion.Euler(0,-schoolTime*29,0);
                    // Skipjack whip up real white water. It spreads and fades, up to 1.73 m from its middle.
                    if(look==Skipjack && mark.Foam.X>0 && ocean.contact)ocean.contact.Boils.Add(new Vector4(at.x,.9f*(1-mark.Foam.X*mark.Foam.X/3),at.z,.5f+mark.Foam.X));
                    Effect(b.foam,at,spin,look==Skipjack?Vector3.zero:mark.Foam.U());
                    Effect(b.spray,at,spin,mark.Spray.U());
                }
            }
        }
    }
}
