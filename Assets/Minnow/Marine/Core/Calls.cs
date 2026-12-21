using System;
using System.IO;
using Minnow.Marine.Hauler;
namespace Minnow.Marine
{
    // Private matched study, one observer on the practice machine. No labels or gear IDs on wire.
    public sealed class Calls
    {
        public const int Duration=250;
        public readonly int[] Matrix=new int[25];
        public readonly int[] Control=new int[25];
        public readonly string[] Options={"Mackerel","Pollock","Cod","Halibut","Snag"};
        public readonly string[] Actions={"Recover slack","Ease","Haul","Support","Check lead"};
        readonly Random random;
        readonly string file;
        public int Attempts{get;private set;}
        public bool Hauler{get;private set;}
        public bool Swell;
        public int Tick{get;private set;}
        public int Actual{get;private set;}
        public int Guess=-1,Action=-1,Confidence,Experience;
        public bool Revealed{get;private set;}
        bool control;
        RodDrill rod;
        public float Side,Force;
        public readonly bool Atlantic;
        public Calls(int seed,string path,bool atlantic=false){Atlantic=atlantic;random=new Random(seed);file=path;Next();}
        public void Next(){
            Hauler=random.Next(2)==0;Actual=Hauler?random.Next(2,5):random.Next(2);
            control=random.Next(4)==0;
            Guess=Action=-1;Confidence=0;Revealed=false;Tick=0;Force=Side=0;
            if(!Hauler){
                int group=control||Actual==0?1:3;
                var area=Atlantic?Waters.GullInlet:group==1?Waters.PacificCoast:Waters.IceStrait;
                rod=new RodDrill(new Voyage(1,27,area),group);
                for(int i=0;i<66;i++)rod.Step(true,false,false,90,10);
            }
        }
        public void Step(){
            if(Tick>=Duration||Revealed)return;
            Tick++;
            if(Hauler){
                int k=control?2:Actual;
                var p=Signature.Lead(k==2?Species.Cod:k==3?Species.Halibut:Species.None,Tick,k==4,false,Atlantic);
                Side=p.Side;Force=.23f+p.Newtons/2000;
            }else{
                var r=rod.Rod;
                rod.Step(false,r.Tension<.55f&&!r.Surge,r.Tension>=.55f,90,10,Swell?.45f*MathF.Sin(.067f*Tick):0);
                Side=rod.Rod.Pull;Force=rod.Rod.Tension;
            }
        }
        public bool Call(){
            if(Tick<75||Revealed||Guess<(Hauler?2:0)||Guess>(Hauler?4:1)||Action<0||Action>=5||Confidence<1||Confidence>5)return false;
            if(file!=null)File.AppendAllText(file,$"{Actual},{Guess},{Action},{Confidence},{Experience},{Tick},{control},{Swell}\n");
            (control?Control:Matrix)[5*Actual+Guess]++;Attempts++;Revealed=true;return true;
        }
    }
}
