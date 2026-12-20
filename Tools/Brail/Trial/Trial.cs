using System;
using System.Collections.Generic;
using System.IO;
using System.Linq;
using System.Numerics;

// Single-host film rehearsal. Use the live game's existing authority, lot IDs,
// receiver reservations and durable ledger before adapting any production behavior.
namespace MinnowHaulTrial
{
    sealed class Transfer
    {
        readonly Queue<int> wet;
        readonly List<int> bag=new List<int>(4);
        readonly HashSet<int> receiver=new HashSet<int>();
        public int Aboard=>receiver.Count;
        public int Wet=>wet.Count;
        public int Loaded=>bag.Count;
        public int Lift {get;private set;}
        public int Revision {get;private set;}
        public bool Secured {get;private set;}
        public bool Braked {get;private set;}=true;
        public Transfer(int[] ids)
        {
            if(ids.Length>12 || ids.Distinct().Count()!=ids.Length)throw new ArgumentException();
            wet=new Queue<int>(ids);
        }
        public void Stop(){Revision++;Braked=true;}
        public bool Rearm(int observed,bool present,bool power)
        {
            if(observed!=Revision || !present || !power)return false;
            Braked=false;return true;
        }
        public bool Secure(int revision,float takeup)
        {
            if(revision!=Revision || Braked || takeup!=1 || Loaded!=0)return false;
            Secured=true;return true;
        }
        public bool Scoop(int revision,bool underCatch=false)
        {
            if(revision!=Revision || Braked || !Secured || !underCatch || Loaded!=0 || Wet==0)return false;
            Lift++;
            while(Wet>0 && Loaded<4)bag.Add(wet.Dequeue());
            return true;
        }
        public int Trip(int request,int revision,float dx,float dz,float speed,bool ready,int space,float pull)
        {
            if(Braked || request!=Lift || revision!=Revision || Loaded==0 ||
               !ready || !float.IsFinite(pull) || pull<.32f || space<Loaded || !float.IsFinite(dx+dz+speed) || speed<0 || speed>=.30f ||
               MathF.Abs(dx)+.28f>.34f || MathF.Abs(dz)+.28f>.35f)return 0;
            int accepted=Loaded;
            foreach(int tag in bag)if(!receiver.Add(tag))throw new InvalidOperationException();
            bag.Clear();return accepted;
        }
    }

    static class Trial
    {
        static void Check(bool pass,string label)
        {
            if(!pass)throw new Exception(label);
        }
        static void Main()
        {
            var ids=File.ReadLines(Path.Combine(AppContext.BaseDirectory,"Underwater-set.csv")).Skip(1).Select(r=>r.Split(','))
                .Where(c=>c[0]=="29.50" && c[6]=="Inside").Select(c=>int.Parse(c[1])).ToArray();
            var trial=new Transfer(ids);
            Check(ids.Length==9 && !trial.Scoop(0),"initial state");
            var rows=File.ReadLines(Path.Combine(AppContext.BaseDirectory,"crew-path.csv")).Skip(1).Select(r=>r.Split(',')).ToList();
            float Read(int tick,int col)=>float.Parse(rows[tick][col],System.Globalization.CultureInfo.InvariantCulture);
            Check(trial.Rearm(0,true,true),"arm");
            Check(!trial.Secure(0,Read(300,2)) && !trial.Scoop(0,true),"no loose scoop");
            Check(trial.Secure(0,Read(455,2)) && !trial.Scoop(0,false),"missed sweep");
            Check(trial.Scoop(0,true) && trial.Loaded==4 && trial.Wet==5,"load");
            Check(!trial.Scoop(0,true),"duplicate scoop");
            int Try(int tick,int rev,int room=4)=>trial.Trip(1,rev,Read(tick,3)+1.78f,Read(tick,5)+3.49f,
                  Read(tick,6),Read(tick,7)==1,room,Read(tick,12));
            Check(Try(1700,0)==0 && Try(2058,0)==0 && Try(2080,0)==0,"premature or incomplete pull");
            Check(Try(2110,0,3)==0,"blocked intake");
            Check(trial.Trip(1,0,0,0,0,false,4,.35f)==0,"absent signal");
            Check(trial.Trip(1,0,0,0,.30f,true,4,.35f)==0,"too fast");
            Check(trial.Trip(1,0,.07f,0,0,true,4,.35f)==0,"off center");
            Check(trial.Trip(0,0,0,0,0,true,4,.35f)==0,"stale lift");
            Check(trial.Trip(1,0,0,0,0,true,4,float.NaN)==0,"invalid pull");
            trial.Stop();
            Check(Try(2110,1)==0 && !trial.Rearm(0,true,true) && !trial.Rearm(1,true,false),"brake, stale or no power");
            Check(!trial.Rearm(1,false,true) && trial.Rearm(1,true,true),"unattended");
            Check(Try(2110,0)==0 && trial.Loaded==4 && trial.Aboard==0,"stale command, retain load");
            Check(Try(2110,1)==4,"valid release");
            Check(Try(2110,1)==0,"duplicate release");
            Check(trial.Aboard+trial.Wet+trial.Loaded==ids.Length && trial.Aboard==4,"conservation");
            Console.WriteLine($"One transfer. Wet {trial.Wet}. Aboard {trial.Aboard}. In scoop {trial.Loaded}.");
            Console.WriteLine("PASS. Local receiver accepts once at release. No persistent stock or network transactions.");
        }
    }
}
