using System;
using System.Numerics;
using V=System.Numerics.Vector3;

namespace Minnow
{
    public static partial class Scenarios
    {
        static Watch Pair()
        {
            var w=new Watch();w.Join(1);w.Join(2);
            w.Crew[0].Board(new V(0,0,-2.2f));
            w.Crew[1].Board(new V(0,0,-1.2f));
            return w;
        }

        static bool Do(Watch w,CrewAction action,int from=0,int to=1,int gesture=1)
        {
            var a=w.Crew[from];var b=w.Crew[to];
            return w.Interact(a.Id,action,b.Id,a.Revision,b.Revision,gesture,Level);
        }
        // A chosen look survives saving and sending, and nothing another player sends can pick an item that does not exist.
        static void CrewLooks()
        {
            int[] counts={3,4,6,5,5,6,6,3,7,7},usual={1,0,0,0,0,0,0,0,0,0},worn={2,3,5,4,4,5,5,2,6,6}; // Items per slot, the usual look, and the last item of each.
            var back=CrewLook.Unpack(CrewLook.Pack(worn),counts,usual);
            for(int i=0;i<worn.Length;i++)Check(back[i]==worn[i],"Look slot "+i);
            Check(CrewLook.Unpack(0,counts,usual)[0]==1,"Usual look");
            Check(CrewLook.Pack(new int[10])!=0,"First items are still a choice");
            var wild=CrewLook.Unpack(ulong.MaxValue,counts,usual);
            for(int i=0;i<wild.Length;i++)Check(wild[i]==0,"Unknown item "+i);
        }
        // The crew's arms and legs keep their length wherever the hand or boot is asked to go.
        static void CrewReach()
        {
            const float upper=.27f,lower=.24f;                  // Bone lengths, metres.
            var root=new V(.2f,1.3f,0);
            var bend=new V(.7f,0,-.5f);                         // The way the elbow points.
            foreach(var way in new[]{V.UnitX,-V.UnitY,V.UnitZ,Vector3.Normalize(bend)})
                foreach(float far in new[]{0,.05f,.3f,.51f,2})
                {
                    var hand=root+way*far;
                    var joint=CrewLimb.Joint(root,ref hand,upper,lower,bend);
                    Check(MathF.Abs(V.Distance(root,joint)-upper)<.001f && MathF.Abs(V.Distance(joint,hand)-lower)<.001f,"limb stretched");
                    if(far==.3f)Check(V.Distance(hand,root+way*far)<.001f,"hand missed a point in reach");
                }
        }
        static void Run(Watch w,int ticks,bool grip=true)
        {
            var input=new Command[6];
            for(int i=0;i<6;i++)
                input[i]=new Command{Yaw=w.Crew[i].Yaw,Pitch=w.Crew[i].Pitch,Keys=grip ? Buttons.Grip : 0};
            for(int n=0;n<ticks;n++) w.Tick(input,Level,Level,sea);
        }
        static void GripLifetime()
        {
            var w=Pair();w.Join(3);w.Crew[2].Board(new V(.35f,0,-2.2f));
            Check(Do(w,CrewAction.Grab),"Standing grab");
            Check(!Do(w,CrewAction.Grab,2,1) && !Do(w,CrewAction.Grab,2,0),"Grab chain");
            Check(!Do(w,CrewAction.Throw),"Throw before lift");
            Check(!Do(w,CrewAction.BreakFree,2,0),"Third-party escape");
            Run(w,20);
            Check(w.Crew[1].Mode==Mode.Held && w.Crew[1].Pos.Y>.45f,"Lift");
            Check(Do(w,CrewAction.BreakFree,1,0),"Passenger escape");
            Check(w.Crew[0].Partner==0 && w.Crew[1].Protected==250,"Release immunity");
            Run(w,249);
            Check(!Do(w,CrewAction.Grab) && !Do(w,CrewAction.Shove),"Early re-grab");
            Run(w,1);
            Check(Do(w,CrewAction.Grab,gesture:11),"Second grip after 5s");
            Check(!Do(w,CrewAction.Release,gesture:1),"Stale release");
            Check(Do(w,CrewAction.Release,gesture:11),"Release before acknowledgement");
            Check(!Do(w,CrewAction.Release,gesture:11),"Duplicate release");
        }
        static void SafeCarry()
        {
            var w=Pair();w.SetPranks(false);
            Check(!Do(w,CrewAction.Grab) && !Do(w,CrewAction.Shove),"Pranks disabled");
            w.Crew[1].KnockDown();
            Check(Do(w,CrewAction.Grab),"Assist while protected");
            var inputs=new Command[6];
            inputs[0]=new Command{Z=1,Keys=Buttons.Grip|Buttons.Sprint|Buttons.Jump};
            for(int i=0;i<145;i++)
            {
                w.Tick(inputs,Level,Level,sea);
                var p=w.Crew[1].Pos;p.Y=0;
                Check(w.Crew[0].Mode==Mode.Deck && w.Crew[1].Mode==Mode.Held &&
                    Deck.Supported(p) && !Deck.Blocked(p,1.78f,w.Cargo),"Invalid carry position");
            }
            Check(w.Crew[0].Pos.Z>2.8f,"Carried through door");
            w.SetPranks(true);
            Check(!Do(w,CrewAction.Throw),"Rescue became prank");
            Check(Do(w,CrewAction.Release) && w.Crew[1].Mode==Mode.Deck,"Assisted stand");
        }
        static void ThrowAndRecover()
        {
            var w=Pair();
            w.Crew[0].Board(new V(0,0,-4.3f));w.Crew[1].Board(new V(0,0,-3.3f));
            w.Crew[0].Pitch=18;
            Check(Do(w,CrewAction.Grab),"Take passenger");Run(w,20);
            Check(Do(w,CrewAction.Throw),"Release throw");
            Check(w.Crew[1].Mode==Mode.Air && w.Crew[1].Velocity.Z>5,"Throw trajectory");
            for(int t=0;t<100 && w.Crew[1].Mode==Mode.Air;t++) Run(w,1);
            Check(w.Crew[1].Mode==Mode.Down && w.Crew[1].Protected==250,"Hard landing");
            Run(w,149);
            Check(w.Crew[1].Mode==Mode.Down,"Premature get-up");
            Run(w,1);
            Check(w.Crew[1].Mode==Mode.Deck && w.Crew[1].Protected==100,"Timed recovery");
            w=Pair();w.Crew[0].Yaw=180; w.Crew[1].Board(new V(0,0,-3.2f));
            Check(Do(w,CrewAction.Grab),"Stern grab");Run(w,20);
            Check(Do(w,CrewAction.Throw),"Stern throw");
            Run(w,90);Check(w.Crew[1].Mode==Mode.Swim,"Throw into sea");
        }
        static void ShoveAndCatch()
        {
            Watch w=Pair();w.Crew[0].Yaw=90;
            w.Crew[0].Board(new V(.8f,0,-2));w.Crew[1].Board(new V(1.72f,0,-2));
            Check(Do(w,CrewAction.Shove),"Side shove");Run(w,5);
            Check(w.Crew[1].Mode==Mode.Down && w.Crew[1].Pos.X<1.93f,"Rail blocked shove");
            w=Pair();w.Crew[0].Yaw=180;
            w.Crew[0].Board(new V(0,0,-4.53f));w.Crew[1].Board(new V(0,0,-5.2f));
            Check(Do(w,CrewAction.Shove),"Stern shove");Run(w,6);
            Check(w.Crew[1].Mode==Mode.Air,"Crossed stern");
            w.Join(3);w.Crew[2].Board(new V(.05f,0,-5));
            Check(!Do(w,CrewAction.Grab,0,2),"Ignored falling target");
            w.SetPranks(false);
            Check(Do(w,CrewAction.Grab),"Catch through stern gap");
            Run(w,22);Check(Do(w,CrewAction.Release),"Release after rescue");
            Check(w.Crew[1].Mode==Mode.Deck && Deck.Supported(w.Crew[1].Pos),"Stranded rescue");
        }
        static void GripCleanup()
        {
            foreach(int id in new[]{1,2})
            {
                var w=Pair();Check(Do(w,CrewAction.Grab),"Grab disconnect");
                w.Leave((ulong)id);w.Leave((ulong)id);
                Check(w.Crew[2-id].Mode==Mode.Deck && w.Crew[2-id].Partner==0,"Orphan");
                Check(w.Join(9)==id-1 && w.Crew[id-1].Partner==0,"Slot reuse");
            }
            var v=Pair();Do(v,CrewAction.Grab);Run(v,15,false);
            Check(v.Crew[1].Mode==Mode.Deck && v.Crew[0].Partner==0,"Lost grip input");
            v=Pair();Do(v,CrewAction.Grab);v.SetPranks(false);
            Check(v.Crew[1].Partner==0 && v.Crew[1].Protected==250,"Host cancelled prank");
            v=Pair();Do(v,CrewAction.Grab);v.Act(0,ActionKey.Overboard,Level);
            Check(v.Crew[1].Partner==0 && v.Crew[0].Mode==Mode.Air,"Forced overboard");
            v=Pair();Do(v,CrewAction.Grab);v.Reset();
            Check(v.Crew[0].Partner==0 && v.Crew[1].Partner==0,"Reset grip");
        }
        static void CrewPermissions()
        {
            var w=Pair();w.Crew[1].Braced=1;
            Check(!Do(w,CrewAction.Grab) && !Do(w,CrewAction.Shove),"Brace");
            w.Crew[1].Braced=0;
            w.Crew[0].Board(new V(.94f,0,.34f));w.Crew[1].Board(new V(.94f,0,1.5f));
            Check(!Do(w,CrewAction.Grab) && !Do(w,CrewAction.Shove),"Cabin wall");
            w=Pair();w.Crew[1].Mode=Mode.Helm;w.Pilot=2;
            Check(!Do(w,CrewAction.Grab) && !Do(w,CrewAction.Shove),"Station safety");
            w=Pair();w.Line=new Ring{State=RingMode.Held,User=1};
            Check(!Do(w,CrewAction.Grab) && !Do(w,CrewAction.Shove),"Ring hands occupied");
            w=Pair();w.Box.Owner=1;w.Box.Mode=ToteMode.Held;
            Check(!Do(w,CrewAction.Grab),"Tote hands occupied");
            w=Pair(); w.Crew[0].Board(Deck.Pilot);w.Crew[1].Board(Deck.Pilot-V.UnitZ);
            w.Crew[0].Yaw=180;
            Check(Do(w,CrewAction.Grab),"Near console");
            w.Act(0,ActionKey.Use,Level);
            Check(w.Pilot==0,"Helm with passenger");
            Check(!w.HandleTote(1,ToteAction.Take,w.Box.Revision,Level),"Tote with passenger");
        }
    }
}
