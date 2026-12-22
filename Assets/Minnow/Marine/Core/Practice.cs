using System;
using System.IO;
using V=System.Numerics.Vector3;
using Q=System.Numerics.Quaternion;
using Minnow.Marine.Hauler;
using static System.MathF;

namespace Minnow.Marine
{
    [Flags] public enum Keys {Click=1, Reel=2, Ease=4, Use=8, Grab=16, Gloves=32, Drop=64, Ice=128, Run=256, Pay=512, Turn=1024, Help=2048, Prepare=4096, Bait=8192,Chest=16384}
    public struct Pose
    {
        public StockKind Kind;
        public float Length,Bank,Beat;
        public V P,Forward;
    }
    public sealed class Display
    {
        public int Epoch,Tick=-1,Mode,Count,Holder;
        public Waters Area;
        public Season Season;
        public float Load,Pull,Slack,NetTime,Lift;
        public string Prompt="",Event="";
        public V Tip;
        public readonly Pose[] Fish=new Pose[16];
        // Epochs only order one host's runs. Another PC keeps its own count, so forget them between sessions.
        public void Forget(){Epoch=0;Tick=-1;}
        public byte[] Write(){
            using var stream=new MemoryStream(700);using var w=new BinaryWriter(stream);
            void Vec(V v){w.Write(v.X);w.Write(v.Y);w.Write(v.Z);}
            w.Write(Epoch);w.Write(Tick);w.Write((byte)Mode);w.Write((byte)Holder);w.Write((byte)Area);w.Write((byte)Season);
            w.Write(Load);w.Write(Pull);w.Write(Slack);w.Write(NetTime);w.Write(Lift);Vec(Tip);
            w.Write(Prompt);w.Write(Event);w.Write((byte)Count);
            for(int i=0;i<Count;i++){
                var p=Fish[i];w.Write((byte)p.Kind);w.Write(p.Length);Vec(p.P);Vec(p.Forward);w.Write(p.Bank);w.Write(p.Beat);
            }
            return stream.ToArray();
        }
        public bool Read(byte[] bytes){
            using var r=new BinaryReader(new MemoryStream(bytes));
            V Vec()=>new V(r.ReadSingle(),r.ReadSingle(),r.ReadSingle());
            int e=r.ReadInt32(),t=r.ReadInt32();if(e<Epoch||e==Epoch&&t<=Tick)return false;
            Epoch=e;Tick=t;Mode=r.ReadByte();Holder=r.ReadByte();Area=(Waters)r.ReadByte();Season=(Season)r.ReadByte();
            Load=r.ReadSingle();Pull=r.ReadSingle();Slack=r.ReadSingle();NetTime=r.ReadSingle();Lift=r.ReadSingle();Tip=Vec();
            Prompt=r.ReadString();Event=r.ReadString();Count=r.ReadByte();
            for(int i=0;i<Count;i++)Fish[i]=new Pose{Kind=(StockKind)r.ReadByte(),Length=r.ReadSingle(),P=Vec(),Forward=Vec(),Bank=r.ReadSingle(),Beat=r.ReadSingle()};
            return true;
        }
    }

    // Disposable practice authority. A peer supplies button intent only. All
    // stage changes, geometry tests, ledger operations and log writes run here.
    public sealed class Practice
    {
        public readonly Voyage Trip;
        public readonly Display View=new Display();
        public readonly RodDrill Rod;
        public readonly SetReplay Ring;
        public readonly Trial Line;
        readonly FishSample[] samples=new FishSample[32];
        readonly Keys[] keys=new Keys[7],once=new Keys[7];
        readonly int[] seq=new int[7],last=new int[7],lowered=new int[7];
        readonly bool[] gloves=new bool[7];
        readonly RecordBook log;
        int sent,assist,angle=90;
        float pitch=10;
        FightGuide guide; // Remembers whether the current pump stroke is going up or down, for the prompt.
        Catch table;
        readonly bool follow;
        bool armed;
        public const string Tracking="Line camera", Standby="Waiting for crew";
        // A separate, named exercise. Blind sessions never send a pre-landing pose.
        void OnLine(Specimen fish,V mouth,V forward,float bank,float effort){
            View.Event=Tracking;
            forward=V.Normalize(forward);
            Show(fish,mouth-forward*(.495f*fish.Length),forward,bank,effort);
        }
        readonly Specimen[] study;
        readonly V studyOrigin;
        float studyTime;
        FishSample StudySample(Population.School school,FishSample sample,int tick){
            if(sample.Index>=study.Length)return Trip.Locate(school,sample,tick);
            var p=Regional.Track(study[sample.Index],studyTime,school.Alarm).P;
            V location=school.Center+new V(p.X,0,p.Z);
            return new FishSample(sample.Index,location,View.Mode<3?-p.Y:Soundings.Depth(location)-p.Y);
        }
        public Practice(int epoch,int mode,int seed,RecordBook book=null,Waters area=Waters.Unspecified,Season season=Season.Summer,bool lineCamera=false)
        {
            if(!Regional.Allows(area,mode))throw new ArgumentException("Unavailable practice mode");
            if(lineCamera&&mode!=5&&mode!=10)throw new ArgumentException("Line camera requires rod or hauler");
            follow=armed=lineCamera;
            View.Area=area;View.Season=season;
            log=book;Trip=new Voyage(epoch,mode==10?1607:27,area,season);View.Mode=mode;View.Epoch=epoch;
            if(mode==3||mode==4||(mode<3&&area!=Waters.Unspecified)){
                var s=Trip.Sea.Groups[mode+1];
                studyOrigin=s.Center;
                study=new Specimen[mode<3?16:mode==3?3:1];
                for(int i=0;i<study.Length;i++)study[i]=Trip.Identify(s.Species,mode+1,i);
                s.SampleProfile=StudySample;
            }
            if(mode==5){
                bool mackerel=Regional.Has(area,StockKind.Mackerel)&&(!Regional.Has(area,StockKind.Pollock)||seed%2==0);
                Rod=new RodDrill(Trip,mackerel?1:3);
            }
            if(mode>=7&&mode<=9)Ring=new SetReplay(Trip,mode-7);
            if(mode==10)Line=new Trial(epoch,Drill.Seven,voyage:Trip);
            for(int i=1;i<=6;i++)lowered[i]=-100;
        }
        public void Join(int seat){
            seq[seat]=0;last[seat]=Trip.Tick;keys[seat]=once[seat]=0;gloves[seat]=false;lowered[seat]=-100;
            if(Line!=null){Line.Gear.Join(seat);Line.Gear.Crew[seat].Pos=Set.Control;}
        }
        public void Leave(int seat){
            keys[seat]=once[seat]=0;Line?.Gear.Leave(seat);
            if(Rod?.Hands?.Holder==seat)Rod.Hands.Release(seat,true);
        }
        public bool Input(int seat,int epoch,int serial,Keys key,float yaw,float lift)
        {
            if(seat<1||seat>6||epoch!=Trip.Epoch||serial<=seq[seat]||!(Abs(yaw)<=160&&yaw>=20&&lift>=0&&lift<=16))return false;
            seq[seat]=serial;last[seat]=Trip.Tick;
            if((keys[seat]&Keys.Grab)!=0&&(key&Keys.Grab)==0)lowered[seat]=Trip.Tick;
            if(seat==1){angle=(int)yaw;pitch=lift;}
            once[seat]|=key&~keys[seat];keys[seat]=key;return true;
        }
        bool Hit(Keys k,int i=1)=>(once[i]&k)!=0;
        bool Down(Keys k,int i=1)=>(keys[i]&k)!=0;
        public void Step()
        {
            View.Count=0;View.Holder=0;
            if(armed){
                // Allow the second seat to join before the timed bite begins.
                armed=!Hit(Keys.Use);
                Array.Clear(once,0,once.Length);
                if(armed){
                    View.Event=Standby;View.Prompt="Host presses E when crew is ready";
                    View.Tick=Trip.Tick;return;
                }
            }
            if(follow)View.Event="";
            for(int i=1;i<=6;i++){
                if(Trip.Tick-last[i]>18)keys[i]=0;
                if(Hit(Keys.Gloves,i))gloves[i]=!gloves[i];
            }
            if(Rod!=null)Fish();
            else if(Ring!=null)SetNet();
            else if(Line!=null)Haul();
            else School();
            View.Tick=Trip.Tick;
            Array.Clear(once,0,once.Length);
        }
        void Show(Specimen fish,V pos,V forward,float bank,float beat){
            if(View.Count<16)View.Fish[View.Count++]=new Pose{Kind=fish.Kind,Length=fish.Length,P=pos,Forward=forward,Bank=bank,Beat=beat};
        }
        void School(){
            Trip.Advance();
            int id=View.Mode==6?1:View.Mode+1;
            var s=Trip.Sea.Groups[id];
            if(Down(Keys.Reel))s.Alarm=Math.Min(1,s.Alarm+.022f);
            if(study!=null){
                // Hold the practice camera patch fixed in the inlet. Otherwise
                // the entire school migrates beneath a stationary bottom pose.
                s.Center=studyOrigin;s.Velocity=default;
                studyTime+=.02f*(1+s.Alarm);
            }
            var observer=s.Center-V.UnitZ*(32-16*Min(1,Trip.Tick/600f));
            Trip.Host.Mate.Scan(Trip.Sea,new Frame(observer,Q.Identity,default,default,observer),1,0,0,0);
            var echo=Trip.Host.Mate.Display.Focus;
            int n=Trip.Sea.Query(id,Trip.Tick,samples,out var group);
            for(int j=0;j<n;j++){
                var f=samples[j];var p=f.Point-group.Center;p.Y=-f.Depth;
                if(study!=null){
                    if(f.Index>=study.Length)continue;
                    var path=Regional.Track(study[f.Index],studyTime,s.Alarm);
                    if(View.Mode>=3)p.Y+=Soundings.Depth(f.Point);
                    Show(study[f.Index],p,path.Forward,path.Bank,path.Beat);
                    continue;
                }
                float roll=id==2?Regional.HerringRoll*Pow(Max(0,Sin(Trip.Tick*.045f+p.X*.67f)),8):7*Sin(j+Trip.Tick*.05f);
                Show(Trip.Identify(group.Species,id,f.Index),p,group.Velocity+V.UnitZ*Sin(j*2.4f)*s.Alarm,roll,.64f+s.Alarm);
            }
            View.Prompt=echo.Progress==0?"Below beam or out of range":$"Echo   {echo.Layer*.1f:0.0} - {echo.Lower*.1f:0.0} m     {echo.Progress}%     {(echo.Passes>=2&&echo.Conflict==0?((StockKind)echo.Species).ToString():"unconfirmed")}";
            View.Event=s.Feeding>0&&s.Alarm<.1f?"Surface feeding":"";
        }
        void Fish(){
            Rod.Step(Hit(Keys.Click),Down(Keys.Reel),Down(Keys.Ease),angle,pitch);
            var r=Rod.Rod;guide.Observe(r,pitch,r.Tension);View.Lift=pitch;View.Load=r.Tension;View.Pull=r.Pull;View.Slack=r.Slack;
            V d=r.Point-Rod.Boat.World(Deck.Socket(3));
            View.Tip=new V(-d.Z,-r.Depth,d.X);
            View.Prompt=r.Phase switch {
                RodPhase.Waiting=>"Watch the line", RodPhase.Dip=>"Bite!   Click to strike",
                RodPhase.Alongside=>"Click to lift",RodPhase.Fighting=>r.Warning?"Brace for a run":
                    // The guide holds each hint until the line has clearly changed, so the words do not flicker.
                    guide.Hint switch {RodHint.Slack=>"Recover slack",RodHint.Ease=>r.Surge?"Run":"Ease off",RodHint.Raise=>"Reel and lift",_=>"Reel and lower"},
                _=>r.Phase.ToString()};
            if(follow&&(r.Phase==RodPhase.Fighting||r.Phase==RodPhase.Alongside)){
                float yaw=r.SwimYaw*PI/128f;
                var facing=r.Phase==RodPhase.Alongside?-V.UnitZ:new V(-Cos(yaw),.08f-r.Depth*.055f,Sin(yaw));
                OnLine(Rod.Row.Fish,View.Tip,facing,r.Pull*24,.42f+r.Tension*.73f+(r.Surge?.48f:0));
            }
            var h=Rod.Hands;if(h==null)return;
            if(Hit(Keys.Use))h.Open=!h.Open;
            int holder=h.Holder;
            if(holder>0&&h.Age>0){
                if(Hit(Keys.Click,holder)||Hit(Keys.Chest,holder)||Hit(Keys.Drop,holder))
                    h.Release(holder,Hit(Keys.Drop,holder),Hit(Keys.Chest,holder));
                else if(Hit(Keys.Ice,holder))h.Deposit();
            }
            h.Step(gloves[h.Holder]);
            if(h.Mode==Grip.Flight||h.Mode==Grip.Loose){
                for(int i=1;i<=2;i++){
                    V hand=h.Mode==Grip.Loose?new V(Math.Clamp(h.Position.X,HandOff.Palm(i).X-.85f,HandOff.Palm(i).X+.85f),.12f,0):HandOff.Palm(i);
                    bool ready=Down(Keys.Grab,i);
                    if(h.Pick(i,hand,ready,Trip.Tick-lowered[i],gloves[i],false)){if(i!=1)assist=i;break;}
                }
            }
            if(h.Mode==Grip.Iced&&Trip.Receiver.FinishOne(h.Row))log?.Record(h.Row,1,(ulong)assist);
            View.Holder=h.Holder;
            View.Prompt=$"{Regional.Name(Trip.Area,h.Row.Fish.Kind)}  {h.Row.Fish.Millimetres} mm    {h.Mode}   Chest {(h.Open?"open":"shut")}   {(gloves[holder]?"Gloved":"Bare")}";
            View.Event="Deck";
            if(h.Mode!=Grip.Gone)Show(h.Row.Fish,h.Position,-V.UnitX,h.Mode==Grip.Loose?85:0,.07f+1.7f*h.Buck);
        }
        void SetNet(){
            if(!Ring.Done)Ring.Step();else Trip.Advance();
            var g=Ring.Curtain;
            View.NetTime=g.Time;
            var rows=Trip.Lot(Ring.Wet);
            if(Ring.Done&&rows!=null&&sent<rows.Count&&Hit(Keys.Use)){
                int n=Math.Min(4,rows.Count-sent);
                for(int j=0;j<n;j++)rows[sent+j].Expose(Trip.Tick);
                int take=Trip.Receiver.Pour(Trip,Ring.Wet,sent,0,1,true);
                for(int j=0;j<take;j++){
                    var c=rows[sent++];Trip.Receiver.FinishOne(c);log?.Record(c,1);
                }
            }
            foreach(var f in Ring.School){
                if(f.Route!=Seine.Route.Inside&&f.P.Length()>25)continue;
                if(Ring.Done&&(rows==null||!rows.Exists(c=>c.Fish.Index==f.Id&&c.State==Fate.Gear)))continue;
                Show(Trip.Identify(StockKind.Herring,2,f.Id),f.P,f.Velocity,40*Sin(g.Time*4+f.P.X),1);
            }
            View.Prompt=Ring.Done?$"Pocket   {rows?.Count??0}     Iced   {sent}     E  brail and ice":g.Gap>0?"Side open":g.Haul==0?"Check the weighted edge":"Drawing bottom";
        }
        void Haul(){
            var s=Line.Gear;
            bool Send(Act a,int seat=1){
                var c=s.Crew[seat];return s.Send(seat,s.Epoch,s.Revision,c.Lease,c.Seq+1,a);}
            if(Down(Keys.Turn))Line.Course=Max(0,Line.Course-.45f);
            if(Hit(Keys.Run))Send(Act.Run);
            if(Hit(Keys.Pay))Send(Act.Ease);
            if(Hit(Keys.Ease))Send(Act.Brake);
            for(int seat=2;seat<=6;seat++)if(Hit(Keys.Help,seat)&&Send(Act.Steady,seat))assist=seat;
            if(Hit(Keys.Use)||Hit(Keys.Bait)||Hit(Keys.Prepare)){
                var h=s.Current;
                if(table!=null){
                    if(Trip.Receiver.FinishOne(table,Hit(Keys.Prepare),Hit(Keys.Bait))){
                        if(table.State==Fate.Bait)s.Loose++;table=null;assist=0;
                    }
                }else if(s.At(Cargo.Table)!=null){
                    var landed=s.At(Cargo.Table);
                    if(Trip.Receive(s,landed)){
                        table=Trip.Lot(landed.Sample.Operation)[0];log?.Record(table,1,(ulong)assist);
                        s.Crew[1].Pos=Set.Control;
                    }
                }else if(s.Carry(1)!=null){s.Crew[1].Pos=Set.Table;Send(Act.Lay);}
                else if(s.At(Cargo.Tray)!=null)Send(Act.LiftTray);
                else if(s.Snagged)Send(Act.Test);
                else if(s.Stage==Stage.Rail&&h.Reserved)Send(Act.Support);
                else if(s.Stage==Stage.Tail)Send(Act.Stow);
                else Send(Act.Unhook);
            }
            Line.Update();
            View.Load=s.Load*.000125f;View.Pull=s.Side;View.Slack=s.Eased;
            V lead=s.Current==null?Set.Guide:s.Hull.Local(s.Current.P);
            View.Tip=lead-Set.Guide;
            var landedHook=s.At(Cargo.Table)??s.Carry(1)??s.At(Cargo.Tray)??s.At(Cargo.Cradle);
            var item=table??(landedHook==null?null:Trip.Lot(landedHook.Sample.Operation)?[0]);
            if(follow&&item==null&&s.Current!=null&&s.Current.Reserved&&s.Stage==Stage.Haul){
                var row=Trip.Lot(s.Current.Sample.Operation)[0];
                var load=Signature.Lead(s.Current.Kind,s.Tick,false,s.Crossed!=0,row.Fish.Atlantic);
                var facing=new V(-1,.12f+load.Newtons/6000f,load.Side);
                OnLine(row.Fish,new V(0,.82f,.55f)+View.Tip,facing,load.Side*23,.34f+load.Newtons*.0008f);
            }
            if(item!=null)Show(item.Fish,new V(table==null?0:.52f,.86f,0),-V.UnitX,0,.22f);
            View.Prompt=$"Hook {s.Current?.Id??0:00}    {s.Load*.001f:0.0} kN    Side {s.Side:P0}    Eased {s.Eased:0.0} m    "+
                (table!=null?"E ice   P prepare   B bait":landedHook!=null?landedHook.Cargo.ToString():s.Snagged?"Brake latched":s.Stage.ToString());
        }
    }
}
