using System;
using System.IO;
using System.Collections.Generic;
using V=System.Numerics.Vector3;
using Q=System.Numerics.Quaternion;
using static System.MathF;

namespace Minnow.Marine
{
    public sealed class RecordBook
    {
        readonly string file;
        readonly Dictionary<string,string> lines=new Dictionary<string,string>();
        public IEnumerable<string> Records=>lines.Values;
        public int Count=>lines.Count;
        public RecordBook(string folder,ulong player){
            Directory.CreateDirectory(folder);
            file=Path.Combine(folder,"trial-"+player+".tsv");Player=player;
            if(File.Exists(file))foreach(var line in File.ReadAllLines(file)){
                var f=line.Split('\t');if(f.Length==9)lines[f[0]]=line;
            }
        }
        public readonly ulong Player;
        public string Best(StockKind k,Waters area=Waters.Unspecified){
            int mm=0;string winner=null;
            foreach(var line in Records){
                var fields=line.Split('\t');
                if(area!=Waters.Unspecified&&!fields[4].StartsWith(Regional.Place(area)+" / ",StringComparison.Ordinal))continue;
                if(fields[1]==k.ToString()&&int.TryParse(fields[2],out int length)&&length>mm){
                    mm=length;winner=line;}
            }
            return winner;
        }
        public bool Record(Catch c,ulong angler,ulong assist=0)
        {
            if(c==null||c.Secured<0||c.State==Fate.Released||c.State==Fate.Reserved||
                Player!=angler||angler==0||lines.ContainsKey(c.Identity))return false;
            var k=c.Fish.Kind;
            string region=k==StockKind.Herring?"Bell Bank":k==StockKind.Halibut||k==StockKind.Cod?"Needle Sound":"Gull Inlet";
            if(c.Fish.Area!=Waters.Unspecified)region=Regional.Place(c.Fish.Area)+" / "+Regional.Name(c.Fish.Area,k)+" / "+c.Fish.Season;
            string entry=string.Join("\t",c.Identity,k,c.Fish.Millimetres,c.Fish.Grams,region,c.Gear,angler,
                    assist==angler?0:assist,c.Fish.Trophy()?"Trophy":"Standard");
            using(var w=new StreamWriter(file+".pending")){
                foreach(var line in Records)w.WriteLine(line);
                w.WriteLine(entry);
            }
            if(File.Exists(file))File.Replace(file+".pending",file,null);
            else File.Move(file+".pending",file);
            lines.Add(c.Identity,entry);return true;
        }
    }

    public sealed class RodDrill
    {
        public readonly Voyage Trip;
        public readonly Catch Row;
        public Rod Rod;
        public FightState State;
        public Frame Boat;
        public readonly Hauler.SoundSea Sea=new Hauler.SoundSea();
        public HandOff Hands;
        public RodDrill(Voyage trip,int group)
        {
            Trip=trip;var op=trip.Claim(Method.Rod,group,uint.MaxValue,trip.Tick);
            if(op==0)throw new InvalidOperationException("No shallow sample");
            Row=trip.Lot(op)[0];
            Boat=new Frame(default,Q.Identity,default,default,default);
            var s=trip.Sea.Groups[group];var f=s.Sample(Row.Fish.Index,trip.Tick);
            V mouth=f.Point-V.UnitY*f.Depth;
            V origin=f.Point-12*V.UnitX-Fishery.Flat(Deck.Socket(3));
            Boat=new Frame(origin,Q.Identity,default,default,origin);
            Rod=new Rod{Owner=1,Fish=17,Point=mouth,Phase=RodPhase.Waiting,DepthMm=(short)(f.Depth*1000),
                Payout=V.Distance(Boat.World(Deck.Socket(3)),mouth),Forgiving=true};
        }
        public void Step(bool click,bool wind,bool ease,float yaw,float pitch,float drift=0)
        {
            Trip.Advance();Sea.Time=Trip.Tick*.02f;
            var o=Boat.Origin+V.UnitX*(drift*.02f);Boat=new Frame(o,Q.Identity,V.UnitX*drift,default,o);
            if(Rod.Phase==RodPhase.Waiting){
                if(++Rod.Timer>=65){Rod.Phase=RodPhase.Dip;Rod.Timer=0;}return;}
            if(Rod.Phase==RodPhase.Dip){
                if(click){Rod.Phase=RodPhase.Fighting;Rod.Timer=0;Rod.Tension=.26f;}
                else if(++Rod.Timer>Rod.BiteTicks){Rod.Phase=RodPhase.Missed;Trip.Resolve(Row.Op,false);}
                return;
            }
            if(Rod.Phase==RodPhase.Fighting){
                var cmd=new Command{Yaw=yaw,Pitch=pitch,Keys=ease?Buttons.Ease:wind?Buttons.Reel:0};
                FishFight.Step(ref Rod,ref State,3,Boat,cmd,Sea,0,Row.Fish.Kind,Row.Fish.Millimetres/(float)Specimen.Typical(Row.Fish.Kind),Row.Fish.Atlantic,demanding:Row.Fish.Kind!=StockKind.Mackerel); // Mackerel is the beginner's fish.
                if(Rod.Phase!=RodPhase.Fighting&&Rod.Phase!=RodPhase.Alongside)Trip.Resolve(Row.Op,false);
            }else if(Rod.Phase==RodPhase.Alongside&&click){
                Rod.Phase=RodPhase.Held;Row.Expose(Trip.Tick);Hands=new HandOff(Trip,Row);
            }
        }
    }

    public enum Grip { Held, Flight, Loose, Iced, Gone }
    public sealed class HandOff
    {
        public readonly Catch Row;
        public readonly Voyage Trip;
        public Grip Mode;
        public V Position,Velocity;
        public int Holder=1,Age,Bounces;
        public float Buck;
        public bool Open;
        public static readonly V Chest=new V(1.32f,.73f,0);
        public static V Palm(int seat)=>new V(seat==1?-.65f:.65f,1.06f,0);
        public HandOff(Voyage v,Catch c){Trip=v;Row=c;Position=Palm(1);}
        public bool Pick(int seat,V hand,bool ready,int sinceLower,bool gloves,bool rescue)
        {
            if(rescue||Row.Fish.Heavy||seat<1||seat>6||Mode==Grip.Held||Mode>=Grip.Iced||
               V.DistanceSquared(hand,Position)>.34f*.34f)return false;
            if(Mode==Grip.Loose&&!ready)return false;
            if(Mode==Grip.Flight&&!ready&&!(gloves&&sinceLower>=0&&sinceLower<Watch.GraceTicks&&V.Dot(hand-Position,Velocity)>0))return false;
            Holder=seat;Age=0;Mode=Grip.Held;Velocity=default;Position=hand;return true;
        }
        public bool Release(int actor,bool drop,bool aimChest=false)
        {
            if(actor!=Holder||Mode!=Grip.Held||Row.Fish.Heavy)return false;
            float flight=.50f+.04f*Row.Fish.Grams/1000f;
            V target=aimChest?Chest:Palm(3-Holder);
            Velocity=drop?V.Zero:(target-Position)/flight+V.UnitY*(4.905f*flight);
            Holder=0;Mode=Grip.Flight;Bounces=0;return true;
        }
        public bool Deposit(){
            if(!Open||Mode>=Grip.Iced||!Trip.Deposit(Row))return false;
            Mode=Grip.Iced;Holder=0;Position=Chest;return true;
        }
        public void Step(bool gloves,bool running=false){
            if(Mode>=Grip.Iced)return;
            if(Mode==Grip.Held){
                Position=Palm(Holder);
                var r=new Rod{Phase=RodPhase.Held,Fish=Row.Fish.Index+1,Timer=(ushort)++Age};
                Buck=FishGrip.Strength(r);
                if(!gloves&&FishGrip.Beat(r)==FishGrip.Peak&&
                   new Random(unchecked(Trip.Sea.Seed*7919+r.Fish*104729+Trip.Tick)).Next(100)<(running?25:15)){
                    Release(Holder,true);Velocity=new V(1.85f,1.75f,.21f);
                }
                return;
            }
            Buck*=.95f;
            if(Mode==Grip.Loose){
                Age++;
                float kick=Max(0,Sin(Age*(Row.Fish.Atlantic?.145f:.18f)))*Exp(-Age*.012f);
                Buck=kick;
                Position.X+=.0015f*kick;
                if(kick>.96f){Velocity=V.UnitY*.54f;Mode=Grip.Flight;}
                return;
            }
            Velocity.Y-=.1962f;Position+=Velocity*.02f;
            if(Position.Y<=Chest.Y&&Velocity.Y<0&&Abs(Position.X-Chest.X)<.29f&&Abs(Position.Z)<.32f&&Deposit())return;
            if(Abs(Position.X)>1.85f||Abs(Position.Z)>1.2f){
                Mode=Grip.Gone;Trip.Resolve(Row.Op,false);return;}
            float h=Row.Fish.Length*.09f;
            if(Position.Y<=h){
                Position.Y=h;Bounces++;
                Velocity=new V(Velocity.X*.57f,-Velocity.Y*(.33f/(1+Row.Fish.Grams*.00014f)),Velocity.Z*.57f);
                if(Bounces>=3||Velocity.Y<.32f){Age=0;Mode=Grip.Loose;Velocity=default;}
            }
        }
    }
}
