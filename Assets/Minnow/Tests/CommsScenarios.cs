using System;
using System.Numerics;
using V=System.Numerics.Vector3;

namespace Minnow
{
    public static partial class Scenarios
    {
        static void VoiceRoutes()
        {
            var a=new Sailor{Id=1,Mode=Mode.Deck};
            var b=new Sailor{Id=2,Mode=Mode.Swim,Pos=Harbor.Berth+V.UnitX*17};
            Check(!Speech.CanHear(a,a,Dock(),true) && Speech.CanHear(a,b,Dock(),false),"Echo or deck frame");
            b.Pos+=V.UnitX*3;
            Check(!Speech.CanHear(a,b,Dock(),false) && Speech.CanHear(a,b,Dock(),true),"Radio range");
            // In port the crew stands ashore, in world positions, and distance works the same.
            var c=new Sailor{Id=3,Mode=Mode.Ashore,Pos=Harbor.Berth};
            var d=new Sailor{Id=4,Mode=Mode.Ashore,Pos=Harbor.Berth+V.UnitZ*17};
            Check(Speech.CanHear(c,d,Dock(),false),"Quay voice");
            d.Pos+=V.UnitZ*3;
            Check(!Speech.CanHear(c,d,Dock(),false),"Quay voice range");
            a.Mode=Mode.Ghost;b.Pos=Harbor.Berth;
            Check(!Speech.CanHear(a,b,Dock(),false) && Speech.CanHear(a,b,Dock(),true),"Ghost voice");
            var frame=new byte[Speech.Samples];
            for(int i=0;i<frame.Length;i++)
            {
                float value=MathF.Sin(i*.2f);
                frame[i]=Speech.Encode(value);
                Check(MathF.Abs(Speech.Decode(frame[i])-value)<.024f,"Voice error");
            }
            var q=new SpeechQueue();
            Check(q.Push(1,frame) && !q.Push(1,frame) && !q.Push(2,new byte[3]),"Voice replay");
            Check(q.Push(3,frame) && !q.Push(2,frame),"Reorder");
            float[] sound=new float[Speech.Samples*3];
            q.Read(sound);Check(Array.TrueForAll(sound,x=>x==0),"Missing jitter reserve");
            q.Read(sound);
            for(int i=0;i<Speech.Samples;i++)
                Check(sound[i]==Speech.Decode(frame[i]) && Math.Abs(sound[i+Speech.Samples]-sound[i])<1e-5f &&
                    sound[i+2*Speech.Samples]==sound[i],"Concealment");
            q.Read(sound);Check(Array.TrueForAll(sound,x=>x==0),"Underflow");
            Check(q.Push(4,new byte[320]) && q.Push(6,frame,true) && q.Push(7,frame) && q.Push(8,frame),"Radio start");
            Check(!q.Push(5,frame,true),"Delayed proximity packet accepted");
            q.Read(sound);q.Read(sound);
            Check(sound[1]==Speech.Decode(frame[1]) && sound[Speech.Samples*2+1]==sound[1],"Wrong route");
        }

        static void VoiceDevices()
        {
            var inputs=new[]{"Headset","Webcam"};
            Check(VoiceInput.Resolve(inputs,"Webcam")=="Webcam","Ignored preferred mic");
            Check(VoiceInput.Resolve(new[]{"Webcam","Headset"},"Headset")=="Headset","Reordered inputs");
            Check(VoiceInput.Resolve(inputs,"")=="" && VoiceInput.Resolve(inputs,null)=="","System default input");
            Check(VoiceInput.Resolve(inputs,"USB")==null && VoiceInput.Resolve(Array.Empty<string>(),"")==null,
                "Unrequested microphone fallback");
            var input=new VoiceInput();
            foreach(int rate in new[]{16000,44100,48000})
            {
                int n=rate/50;
                var stereo=new float[2*n];
                for(int i=0;i<n;i++)stereo[i*2+1]=.2f;
                input.Measure(stereo,2);
                var packet=input.Packet(true,-30,out var onset);
                Check(packet.Length==320 && onset==null && Math.Abs(input.LevelDb+20)<.01 &&
                    Array.TrueForAll(packet,x=>x==Speech.Encode(.1f)),"Wrong channel or rate "+rate);
                Check(VoiceInput.Backlog(rate-2*n,5*n,rate,n)==7*n,"Hitch discarded speech");
                Check(VoiceInput.Backlog(0,24*n,rate,n)==8*n,"Unbounded catchup");
            }
            var samples=new float[Speech.Samples];
            byte[] Feed(float level,out byte[] start)
            {
                Array.Fill(samples,level);
                input.Measure(samples,1);
                return input.Packet(false,VoiceInput.DefaultThreshold,out start);
            }
            Check(Feed(.001f,out _)==null,"Idle mic sent noise");
            Check(Feed(.004f,out var lead)!=null && lead[0]==Speech.Encode(.001f),"Clipped onset");
            for(int i=0;i<18;i++)Check(Feed(0,out _)!=null,"Short gate");
            Check(Feed(0,out _)==null,"Continuous silence traffic");
            input.Reset();
            Check(Feed(.005f,out lead)!=null && lead==null,"Pre-menu audio leaked");
            input.Reset();
            Check(Feed(.001f,out _)==null && input.Packet(true,-30,out lead)!=null && lead==null,"Radio gate");
        }

        static void VoiceContinuity()
        {
            var data=new byte[Speech.Samples];
            Array.Fill(data,Speech.Encode(.15f));
            // Keep a short V press audible even without another packet.
            var single=new SpeechQueue();
            single.Push(1,data);
            var dst=new float[320];
            int heard=0;
            for(int i=0;i<10;i++)
            {
                single.Read(dst);
                foreach(float x in dst)if(x!=0)heard++;
            }
            Check(heard==320,"Short call lost or repeated");
            var burst=new SpeechQueue();
            for(int i=1;i<=11;i++)burst.Push(i,data);
            burst.Read(dst);
            Check(dst[0]>0,"Overflow erased queued speech");
            foreach(int block in new[]{320,512,1024,2048,4096})
            {
                var q=new SpeechQueue();
                var output=new float[block];
                int sent=0;
                for(int t=0;t<Speech.Rate*5;t+=block)
                {
                    while(sent*320<=t)q.Push(++sent,data);
                    q.Read(output);
                    if(t>Speech.Rate)Check(Array.TrueForAll(output,x=>x>0),"Playback starved at "+block);
                }
            }
        }

        static void OperatorBonuses()
        {
            var t=new Trip();
            var skills=new Training();
            skills.Pick[3]=1;skills.Rank[3]=2;
            t.w.Duties[0]=new Duty(skills);
            Check(t.Ask(0,FishAction.Take) && t.Ask(0,FishAction.Cast),"Cast");
            t.Wait(t.w.Fishing.A.Timer);
            var bite=t.w.Fishing.A;
            Check(bite.Phase==RodPhase.Dip && bite.Timer==bite.BiteTicks+20,"Strike bonus");
            Check(t.Ask(1,FishAction.Take) && t.Ask(0,FishAction.Accept),"Hand off");
            Check(t.w.Fishing.A.Timer==bite.Timer && t.Ask(1,FishAction.Strike),"Restarted bite");
            FightState normalState=default;
            var normal=t.w.Fishing.A;
            normal.Tension=1.06f;
            FightState trainedState=default;
            var trained=normal;
            FishFight.Step(ref normal,ref normalState,0,t.hull,default,sea);
            FishFight.Step(ref trained,ref trainedState,0,t.hull,default,sea,2);
            Check(normal.Phase==RodPhase.Broken && trained.Phase==RodPhase.Fighting,"Stress band");
            var w=t.w;
            w.Reset();w.Crew[0].Board(Deck.Pilot);w.Act(0,ActionKey.Use,t.hull);
            skills.Pick[0]=2;skills.Rank[0]=4;w.Duties[0]=new Duty(skills);
            w.Throttle=.54f;t.keys[0].Z=-1;t.Wait(34);
            Check(w.Throttle<.001f,"Reverse delay");
            var full=Tote.Initial;
            full.Velocity=V.UnitZ;
            var controlled=full;
            full.Step(t.hull,t.hull,sea,0);
            controlled.Step(t.hull,t.hull,sea,0,4);
            Check(controlled.Point.Z<full.Point.Z,"Slow-turn cargo");
        }

        static void ChartOrders()
        {
            var w=new Watch();w.Join(1);w.Join(2);w.StartTrip(16);
            var t=new Training();t.Rank[1]=4;
            w.Duties[0]=new Duty(t);
            var input=new Command[6];
            input[0].Panel=1;
            var pos=w.Fishing.Centre(0)-V.UnitZ*15+V.UnitY;
            var f=new Frame(pos,Quaternion.Identity,V.Zero,V.Zero,pos);
            w.Crew[0].Board(new V(-.79f,0,2.8f));
            Check(!w.Call(1,Anchor.School1,Order.Look),"Blind sonar ping");
            for(int i=0;i<90;i++) w.Tick(input,f,f,sea);
            Check(w.Readings.Confidence==100 && w.Readings.Contact==1,"Accelerated sonar");
            Check(w.Call(1,Anchor.School1,Order.Look) && !w.Call(2,Anchor.School1,Order.Look),"Operator mark");
            Check(!w.Call(1,(Anchor)255,Order.Look) && !w.Call(1,Anchor.Ice,(Order)255),"Invalid order");
            w.Crew[1].Mode=Mode.Ghost;
            Check(!w.Call(2,Anchor.Helm,Order.Help),"Ghost station ping");
            V p=Callouts.Point(Anchor.Pump,f,w.Fishing);
            Check(V.Distance(p,f.World(Deck.Hatch))<.001f,"Deck marker");
            w.Crew[0].Board(Deck.Casting(4));input[0].Panel=2;
            var centre=Instruments.FloatPoint-V.UnitX*5+V.UnitY+V.UnitZ*3.43f;
            f=new Frame(centre,Quaternion.Identity,V.Zero,V.Zero,centre);
            w.Tick(input,f,f,sea);Check(w.Readings.Buoy==0,"Short hook");
            t.Rank[3]=2;t.Pick[3]=2;
            w.Tick(input,f,f,sea);
            Check(w.Readings.Buoy==1 && !w.Call(1,Anchor.Buoy,Order.Look),"Hook reach or stale ping");
        }
    }
}
