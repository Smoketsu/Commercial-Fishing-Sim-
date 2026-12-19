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
                var palm=a.Wrist+.125f*a.Forward;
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
            Check(6*(SurfaceContact.Limit(true)+SurfaceContact.Limit(false)+6)*6<12288,"Spray pool exceeded");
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
