using System;
using V=System.Numerics.Vector3;

namespace Minnow
{
    public static partial class Scenarios
    {
        static void PlantedBoots()
        {
            foreach(float speed in new[]{1.95f,3.35f,5.6f})
            {
                var boot=new BootContact();
                var origin=new V(.12f,0,-4);
                float stride=Math.Clamp(.55f+.126f*speed,.72f,1.26f);
                int locked=0;
                for(int i=0;i<=30;i++)
                {
                    float metres=speed*i*Motor.Dt;
                    var p=origin+V.UnitZ*metres;
                    var shift=boot.Sample(p,V.UnitZ,metres/stride, -1,speed,1);
                    Check(shift.Length()<.37f && shift.Y>=0,"Foot reach outside envelope");
                    if(!boot.Planted) continue;
                    locked++;
                    var hull=Pose(i);
                    Check(V.Distance(hull.World(p+shift),hull.World(boot.Anchor))<.00001f,"Sliding boot");
                }
                Check(locked>=4,"Missing support phase");
                Check(boot.Sample(origin,V.Zero,0,1,0,0)==V.Zero && !boot.Planted,"Idle boot");
            }
        }

        static void LadderSightline()
        {
            // Keep swimming into the stern before Use. The motor can stop at
            // the rung itself, so testing only the climb misses the obstruction.
            foreach(float x in new[]{-.64f,0,.64f})
            for(int tick=0;tick<300;tick+=15)
            {
                var frame=Pose(tick);
                V start=default;
                for(int n=0;n<=40;n++)
                {
                    var feet=Motor.OutsideHull(frame.World(new V(x,-2,-7.2f+n*.049f)),frame);
                    var raw=feet+V.UnitY*1.63f;
                    var safe=SeaMotion.SwimEye(frame,raw);
                    var local=frame.Local(safe);
                    Check(local.Z<=Deck.Ladder.Z-.68f,"Swimming camera reaches rung before Use");
                    Check(safe.Y==raw.Y,"Swim clearance changed waterline");
                    if(n>0) Check(V.Distance(start,local)<.051f,"Approach jerk");
                    start=local;
                }
                var previous=start;
                for(int n=0;n<=63;n++)
                {
                    float t=Math.Min(1,n*.016f);
                    var eye=SeaMotion.BoardEye(start,t,.65f,1.63f);
                    Check(V.Distance(previous,eye)<.15f,"Swim to climb jump");
                    if(t<.60f) Check(eye.Z<=Deck.Ladder.Z-.46f,"Rung blocks approach");
                    previous=eye;
                }
                Check(V.Distance(previous,Deck.Landing+V.UnitY*1.63f)<.0001f,"Approach missed deck");
                foreach(var p in new[]{new V(x,0,7),new V(2,0,-5.8f),new V(x,0,-7)})
                {
                    V outside=frame.World(p);
                    Check(SeaMotion.SwimEye(frame,outside)==outside,"Swim offset away from ladder");
                }
            }
            foreach(float amount in new[]{0f,.65f,1f})
            {
                var before=SeaMotion.ClimbFeet(0,amount);
                for(int n=1;n<=125;n++)
                {
                    float t=n/125f;
                    var feet=SeaMotion.ClimbFeet(t,amount);
                    Check(V.Distance(feet,before)<.067f,"Climb camera discontinuity");
                    if(t<.60f) Check(feet.Z<=Deck.Ladder.Z-.46f,"Camera too close to rung");
                    if(feet.Z>=Deck.Ladder.Z && feet.Z< -5.5f) Check(feet.Y>=0,"Eye crosses transom too soon");
                    before=feet;
                }
                Check(V.Distance(before,Deck.Landing)<.00001f,"Eye does not meet the deck");
            }
            foreach(int side in new[]{-1,1})
            {
                var a=SeaMotion.Rail(side,.185f);
                var b=SeaMotion.Rail(side,.23f);
                Check(a.Wrist==b.Wrist && a.Curl>.9f,"Grip slid along rail");
                var palm=a.Wrist+.101f*a.Forward-.065f*a.Up;
                Check(Math.Abs(palm.X-side*.41f)<.025f && Math.Abs(palm.Z-(Deck.Ladder.Z+.06f))<.025f,
                    "Glove missed rail");
            }
            Check(SeaMotion.Dip(0,1)==0 && SeaMotion.Dip(.23f,1)>.95f &&
                SeaMotion.Dip(.72f,1)==0 && SeaMotion.Compression(.4f,1)==0,"Immersion or landing never settles");
        }

        static void ImmersionRig()
        {
            var mesh=new Oilskins();
            int size=0;
            foreach(Mode mode in new[]{Mode.Deck,Mode.Air,Mode.Swim,Mode.Climbing})
            for(int i=0;i<=100;i++)
            {
                float t=i*.01f;
                var eye=SeaMotion.ClimbFeet(t)+V.UnitY*1.63f;
                SeaMotion.Pair(mesh,mode,t*2,1,mode==Mode.Air ? 1:0,0,t*2,1,-.39f,eye,t);
                if(size==0) size=mesh.Used;
                Check(size==mesh.Used && size<2048,"Movement mesh changed topology");
                for(int j=0;j<size;j++)
                    Check(mesh.Points[j].LengthSquared()<3.4f,"Invalid movement vertex");
            }
            var gloved=new Oilskins{Gloved=true};
            SeaMotion.Pair(gloved,Mode.Swim,0,1,0,0,1,1,-.39f,V.UnitY,0);
            Check(gloved.Used<size && gloved.Count[(int)Oilskins.Finish.Rubber]==0 && gloved.Count[(int)Oilskins.Finish.Grip]==0,
                "Hands drawn inside the detailed gloves");
            for(int j=0;j<mesh.Count.Length;j++)
            {
                Check(mesh.Count[j]>0 && mesh.Count[j]%3==0,"Invalid suit material group");
                for(int k=0;k<mesh.Count[j];k++)
                    Check(mesh.Triangles[j][k]>=0 && mesh.Triangles[j][k]<size,"Bad sleeve index");
            }
            var left=SeaMotion.Stroke(-1,0,1,-.39f);
            var right=SeaMotion.Stroke(1,0,1,-.39f);
            Check(left.Wrist.Z>right.Wrist.Z+.35f,"Hands overlap on catch");
            Check(SeaMotion.Stroke(-1,1,1,-.39f).Wrist.Z<.2f,"No pull through");
        }

        static void SwimRecovery()
        {
            const float sea=-.39f;
            foreach(int side in new[]{-1,1})
            {
                var start=SeaMotion.Stroke(side,0,1,sea);
                var last=start;
                for(int i=1;i<=400;i++)
                {
                    float t=i*.005f;
                    var hand=SeaMotion.Stroke(side,t,1,sea);
                    var other=SeaMotion.Stroke(-side,t+1,1,sea);
                    var mirror=new V(-1,1,1);
                    Check(V.Distance(hand.Wrist,other.Wrist*mirror)<.00001f,"Asymmetric catch");
                    Check(V.Distance(last.Wrist,hand.Wrist)<.009f,"Stroke discontinuity");
                    Check(Math.Abs(V.Dot(hand.Up,hand.Forward))<.0001f,"Invalid wrist basis");
                    last=hand;
                }
                Check(V.Distance(start.Wrist,last.Wrist)<.0001f,"Stroke failed to loop");
                float offset=side<0 ? 0:1;
                var reach=SeaMotion.Stroke(side,offset,1,sea);
                var press=SeaMotion.Stroke(side,offset+.5f,1,sea);
                var recovery=SeaMotion.Stroke(side,offset+1.5f,1,sea);
                var elbow=SeaMotion.Bend(side,recovery.Wrist,1,out var shoulder);
                Check(reach.Wrist.Y>sea && (reach.Wrist+.16f*reach.Forward).Y<sea,"Fingertips missed catch");
                Check(press.Wrist.Y<sea-.15f && press.Forward.Y<-.8f,"Palm never loaded");
                Check(recovery.Wrist.Y>sea+.15f && elbow.Y>recovery.Wrist.Y,"No high elbow");
                Check(V.Distance(shoulder,elbow)<.36f && V.Distance(recovery.Wrist,elbow)<.36f,"Sleeve stretched");
            }
        }

        static void RailTransfer()
        {
            foreach(float motion in new[]{0f,.65f,1f})
            {
                var start=new V(0,-.31f,Deck.Ladder.Z-.69f);
                int contacts=0;
                for(int i=1;i<=1000;i++)
                {
                    float t=i*.001f;
                    var eye=SeaMotion.BoardEye(start,t,motion,1.63f);
                    bool loaded=false;
                    foreach(int side in new[]{-1,1})
                    {
                        var hand=SeaMotion.ClimbHand(side,t,eye);
                        Check(hand.Wrist.Length()<1.01f && hand.Curl>=0 && hand.Curl<=1,"Unreachable grip");
                        var axis=eye+hand.Wrist+.101f*hand.Forward-.065f*hand.Up;
                        float dx=Math.Abs(axis.X-.41f*side);
                        float dz=axis.Z-(Deck.Ladder.Z+.06f);
                        bool post=Math.Abs(dz)<.001f;
                        bool top=Math.Abs(axis.Y-.81f)<.001f && dz>0 && dz<.50f;
                        bool fixedGrip=dx<.001f && (post || top) && hand.Curl>.86f;
                        if(fixedGrip) loaded=true;
                        if(t>.705f && t<.766f && side<0) Check(fixedGrip && top,"Left palm missed top bar");
                        if(t>.82f && t<.829f && side>0) Check(fixedGrip && top,"Right palm missed top bar");
                    }
                    if(t>=.106f && t<.85f) Check(loaded,"Both hands released during pull at "+t+" motion "+motion);
                    if(SeaMotion.ContactCount(t)>contacts)
                    {
                        Check(loaded,"Contact sound before plant");
                        contacts++;
                    }
                }
                Check(contacts==4,"Lost grip cue");
            }
        }

        static void SplashDirection()
        {
            var sailor=new Sailor{Velocity=new V(7,-6,0)};
            V drift=SurfaceContact.Drift(sailor,true,0);
            Check(drift.X>3 && drift.Length()<3.11f && drift.Y==0,"Entry impulse cap");
            Check(SurfaceContact.Drift(sailor,false,0).X<0 && SurfaceContact.Drift(sailor,false,1).X>0,
                "Splash on wrong side");
            var a=SurfaceContact.Sample(3,.12f,.72f,true);
            var b=SurfaceContact.Sample(3,.12f,.72f,true,drift);
            Check(b.Centre.X>a.Centre.X+.1f && b.Centre.Y==a.Centre.Y,"Spray lost momentum");
            var shell=SurfaceContact.Shell;
            var faces=SurfaceContact.Faces;
            for(int i=0;i<faces.Length;i+=3)
            {
                V x=shell[faces[i]],y=shell[faces[i+1]],z=shell[faces[i+2]];
                Check(V.Dot(x,V.Cross(y-x,z-x))>0,"Backwards droplet");
            }
            float variation=0;
            for(int i=0;i<SurfaceContact.Frames;i++)
            for(int x=0;x<32;x++)
            {
                float t=i/(SurfaceContact.Frames-1f);
                var top=SurfaceContact.Wash(x/31f,1,t);
                var edge=SurfaceContact.Wash(x/31f,.5f,t);
                Check(top.alpha<.02f && edge.alpha>=0 && edge.alpha<1,"Wash out of range");
                variation+=Math.Abs(edge.alpha-SurfaceContact.Wash(x/31f,.5f,0).alpha);
            }
            Check(variation>5,"Static waterline");
        }

        static void BoardingPace()
        {
            Check(Motor.ClimbTicks==88,"Unexpected ladder duration");
            var rig=new Oilskins();
            float previous=0;
            for(int i=1;i<=Motor.ClimbTicks;i++)
            {
                float t=SeaMotion.PullPhase(i/(float)Motor.ClimbTicks);
                Check(t>previous && t<=1,"Non-monotonic pull");
                previous=t;
                var eye=SeaMotion.ClimbFeet(t)+V.UnitY*1.63f;
                SeaMotion.Pair(rig,Mode.Climbing,0,0,0,0,0,0,0,eye,t,true);
                for(int j=0;j<rig.Used;j++)
                    Check(rig.Points[j].LengthSquared()<3.4f,"Invalid crew sleeve");
            }
            foreach(float catchTime in new[]{.188f,.407f,.567f,.817f})
            {
                float change=SeaMotion.PullPhase(catchTime+.01f)-SeaMotion.PullPhase(catchTime-.01f);
                Check(change>0 && change<.012f,"No load transfer at catch");
            }
            foreach(int side in new[]{-1,1})
            {
                var start=SeaMotion.BoardingBoot(side,0);
                var finish=SeaMotion.BoardingBoot(side,1);
                Check(start==SeaMotion.BoardingBoot(side,.18f),"Initial boot slid");
                Check(V.Distance(finish,Deck.Landing+new V(.125f*side,.135f,.035f))<.0001f,"Boot missed deck");
                var planted=SeaMotion.BoardingBoot(side,side<0 ? .39f:.55f);
                Check(planted==SeaMotion.BoardingBoot(side,side<0 ? .48f:.61f),"Foot slipped on rung");
                Check(Math.Abs(planted.Y-(start.Y+.612f))<.0001f,"Rung spacing changed");
            }
        }

        static void EntryCrown()
        {
            Check(SurfaceContact.EntryAge(.4f,.65f)>.05f && SurfaceContact.EntryAge(1.2f,.3f)<=.085f,
                "Entry phase outside initial contact");
            float Peak(float force)
            {
                float peak=0;
                for(int frame=0;frame<61;frame++)
                {
                    float age=.02f*frame;
                    var wind=V.UnitX*1.4f;
                    for(int i=0;i<SurfaceContact.Strips;i++)
                    {
                        if(!SurfaceContact.EntryStrip(i,age,force,wind,out var fan)) continue;
                        Check(age>0 && age<SurfaceContact.Lifetime(true),"Expired crest");
                        for(int n=0;n<SurfaceContact.Rows;n++)
                        {
                            var p=fan.Point(n,1);
                            Check(p.LengthSquared()<16 && p.Y>-.001f,"Invalid crest point");
                            peak=Math.Max(p.Y,peak);
                        }
                    }
                    for(int i=0;i<SurfaceContact.FrothCount;i++)
                    {
                        var q=SurfaceContact.Froth(i,age,force,wind);
                        Check(q.Radius>=0 && q.Radius<.03f && q.Long.Length()<.073f,"Froth size");
                        if(age>=.81f) Check(q.Radius==0,"Expired droplet");
                    }
                }
                return peak;
            }
            Check(Peak(.95f)>Peak(.35f)+.15f,"Entry sheets ignore impact speed");
            int perCrew=SurfaceContact.Strips*SurfaceContact.Rows*2+
                (SurfaceContact.FrothCount+SurfaceContact.Limit(true)+SurfaceContact.Limit(false))*12+6*6;
            Check(6*perCrew<=SurfaceContact.SprayCapacity && SurfaceContact.SprayCapacity<65536,
                "Six simultaneous entries overflow mesh");
        }

        static void SprayBudget()
        {
            float Highest(float force)
            {
                float top=0;
                for(int j=0;j<SurfaceContact.Limit(true);j++)
                for(int t=0;t<=60;t++)
                {
                    var bead=SurfaceContact.Sample(j,t*.02f,force,true);
                    Check(bead.Radius<=.029f && bead.Long.Length()<.08f,"Oversized water particle");
                    top=Math.Max(top,bead.Centre.Y);
                    if(t==60) Check(bead.Radius==0,"Expired spray");
                }
                return top;
            }
            Check(Highest(.9f)>Highest(.4f)+.3f,"Entry strength lost");
            Check(6*(SurfaceContact.Limit(true)+SurfaceContact.Limit(false)+6)*SurfaceContact.Shell.Length<=SurfaceContact.SprayCapacity,"Spray pool exceeded");
            for(int i=0;i<48;i++)
            {
                var p=SurfaceContact.Lens(i,.35f,0);
                Check((p.x<.16f || p.x>.84f) && p.trail==0,"Lens covers center or ignores motion setting");
                Check(SurfaceContact.Lens(i,5.6f,1).size==0,"Lens never dries");
            }
            foreach(FootCue cue in Enum.GetValues(typeof(FootCue)))
            {
                var a=ContactAudio.Bake(cue);
                var b=ContactAudio.Bake(cue,1);
                Check(a[0]==0 && b[b.Length-1]==0 && a.Length==b.Length && a[251]!=b[251],"Audio take or envelope");
            }
        }
    }
}
