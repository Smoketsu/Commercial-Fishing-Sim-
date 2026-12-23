using System;
using System.IO;
using System.Numerics;
using Minnow;
using V=System.Numerics.Vector3;

static class EngineeringCapture
{
    sealed class Flat:ISea{public float Height(V p)=>0;}
    public static void Export(string path)
    {
        var sea=new Flat();var hull=new Frame(V.UnitY,Quaternion.Identity,V.Zero,V.Zero,V.Zero);
        var w=new Watch();var p=new PowerTrial(1);int seq=0;
        var keys=new Command[6];
        bool sealing=false; // Crew slot 3 works at a plate.
        void Reset()
        {
            w=new Watch();w.Reset();w.Risk=new Danger{Enabled=1,Until=-5000};w.HatchOpen=true;
            p=new PowerTrial(1);Array.Clear(keys,0,6);
            for(int j=0;j<4;j++){w.Join((ulong)j+1);EngineeringBench.Stand(w,j,j%3);}
        }
        void Do(int slot,Switch key)
        {
            if(!p.Submit(w,(ulong)slot+1,new SwitchRequest{Actor=w.Crew[slot].Revision,Epoch=1,Station=slot,Lease=p.View.Lease(slot),Sequence=++seq,Key=key}))
                throw new Exception("Cue "+key);
        }
        void Advance(){if(sealing)RepairHand.Seal(ref keys[3],w,3);if(keys[0].Panel>=Weed.Hook && w.Readings.Blocked!=0)RepairHand.Clear(ref keys[0],w);p.Step(w);w.Tick(keys,hull,hull,sea);}
        void Patch(int side)
        {
            w.Crew[3].Board(Deck.Hatch);
            if(!w.Safety(4,SafetyAction.TakePatch,w.Crew[3].Revision,hull))throw new Exception("Locker");
            w.Crew[3].Pos=Danger.Seam(side);sealing=true;
        }
        var rig=new Oilskins();
        using var file=new BinaryWriter(File.Create(path));
        Reset();
        for(int t=0,frame=0;t<2000;t++)
        {
            switch(t)
            {
                case 30:Do(0,Switch.Preview);break;
                case 98:Do(0,Switch.Priority);break;
                case 160:Do(1,Switch.Haul);break;
                case 249:Do(0,Switch.PumpOn);w.Risk.Water=new Bilge{Left=1500,Right=1500,Holes=3};break;
                case 375:Reset();w.PracticeIntake();w.Crew[0].Board(Deck.Hatch);w.Throttle=1;break;
                case 480:keys[0].Panel=Weed.Hook;w.Throttle=0;break;
                case 750:Reset();Do(1,Switch.Haul);for(int n=0;n<125;n++)Advance();break;
                case 825:w.Risk.Water=new Bilge{Left=1500,Right=1500,Holes=3};Do(0,Switch.PumpOn);break;
                case 1085:Do(2,Switch.Divert);break;
                case 1150:Patch(1);break;
                case 1310:while(w.Risk.Water.Open(1))Advance();Patch(2);break; // The film skips ahead to the sealed plate.
                case 1490:
                    while(w.Risk.Water.Open(2))Advance();
                    sealing=false;keys[3]=default;while(w.Risk.Water.Total>0)Advance();break;
                case 1540:Do(0,Switch.PumpOff);break;
                case 1600:Do(0,Switch.TripReset);break;
                case 1685:Do(2,Switch.Inspect);break;
                case 1740:Do(2,Switch.Resume);break;
            }
            Advance();
            if(t*24<frame*50)continue;frame++;
            var s=p.View;var b=w.Risk.Water;var panel=w.Readings;
            int station=t<160?0:t<218?1:t<375?0:t<750?3:t<1040?0:t<1150?2:t<1310?4:t<1490?5:t<1650?0:2;
            V eye=station switch{0=>new V(.09f,.145f,1.22f),1=>new V(-.13f,.22f,1.03f),2=>new V(.25f,.18f,1.16f),
                3=>new V(.045f,.28f,.90f),_=>new V(.13f,.36f,.79f)};
            V target=default;float u=2;
            void Press(int tick,float x,float y,float z=.062f)
            {if(t>=tick-12 && t<tick+23){u=(t-tick+12)/35f;target=new V(x,y,z);}}
            if(station==0)
            {
                Press(30,-.5f,-.372f);Press(98,-.3f,-.372f);Press(249,-.1f,-.372f);
                Press(825,-.1f,-.372f);Press(1540,-.1f,-.372f);Press(1600,.1f,-.372f);
            }
            if(station==1)Press(160,-.33f,-.248f);
            if(station==2){Press(1085,-.5f,-.272f);Press(1685,.1f,-.272f);Press(1740,.3f,-.272f);}
            if(station==3 && panel.Clear>0){target=new V(0,.02f,.054f);u=1;}
            if(station>=4 && w.Crew[3].Repair!=0){target=new V(0,.015f,.1f);u=1;}
            float[] row={station,eye.X,eye.Y,eye.Z,s.Power.Requested,s.Power.Used,(int)s.Power.Granted,(int)s.Power.Trips,s.Power.Warning,s.Cut,s.Turns,b.Points,b.Holes,b.Pump,panel.Heat,panel.Blocked,panel.Clear,s.Ready?1:0,s.Priority?1:0,s.Pump?1:0,s.Bypass,s.Held?1:0,w.Crew[3].Repair,s.CutBoxes};
            foreach(float val in row)file.Write(val);
            if(u<=1)
            {
                var dir=target-eye;dir.Z*=-1;
                EngineeringMotion.Reach(rig,dir,u,station>=4,station==3);
                file.Write(rig.Used);
                for(int j=0;j<rig.Used;j++){var point=rig.Points[j];file.Write(eye.X+point.X);file.Write(eye.Y+point.Y);file.Write(eye.Z-point.Z);}
                for(int j=0;j<5;j++){file.Write(rig.Count[j]);for(int k=0;k<rig.Count[j];k++)file.Write((ushort)rig.Triangles[j][k]);}
            }
            else file.Write(0);
        }
        Console.WriteLine($"Capture finished {p.View.CutBoxes} boxes, {p.View.Cut} residual work and {w.Risk.Water.Total} water");
    }
}
