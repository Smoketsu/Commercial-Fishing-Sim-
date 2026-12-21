using Vec=UnityEngine.Vector3;
using UnityEngine;
using UnityEngine.InputSystem;
using System.IO;
namespace Minnow.Marine
{
    public sealed partial class MarineStation
    {
        Calls observer;
        // Local specimen viewer. No Watch, reservations, record events or network traffic.
        StockKind comparison;
        float elapsed;
        bool swimming;
        readonly MarineRig[] pair=new MarineRig[2];
        readonly Specimen[] demo=new Specimen[2];
        void ReturnToGuide(){
            foreach(var r in pool)if(r)r.gameObject.SetActive(false);
            foreach(var r in pair)if(r)Destroy(r.gameObject);
            comparison=0;SetVisible(false,false,false,false);
            chart.gameObject.SetActive(true);poster.gameObject.SetActive(true);
            AimAt(new Vec(5,1.27f,-.65f),poster.position);
        }
        void Compare(StockKind kind){
            ReturnToGuide();comparison=kind;elapsed=0;
            chart.gameObject.SetActive(false);poster.gameObject.SetActive(false);
            for(int side=0;side<2;side++){
                var site=kind switch {
                    StockKind.Mackerel=>side==0?Waters.GullInlet:Waters.PacificCoast,
                    StockKind.Herring=>side==0?Waters.BellBank:Waters.IceStrait,
                    StockKind.Pollock=>side==0?Waters.GullInlet:Waters.IceStrait,
                    _=>side==0?Waters.NeedleSound:Waters.WhiteShelf};
                demo[side]=new Specimen(kind,27,(int)kind,0,site,season);
                pair[side]=Instantiate(Models[(int)kind-1+(side==0?10:0)]).GetComponent<MarineRig>();
            }
            CompareStep();
        }
        void CompareStep(){
            if(Keyboard.current!=null&&Keyboard.current.escapeKey.wasPressedThisFrame){ReturnToGuide();return;}
            if(swimming)elapsed+=Time.deltaTime;
            bool flat=comparison==StockKind.Halibut;
            // Equal magnification in metres. The viewer follows each fish horizontally.
            float unit=Mathf.Max(demo[0].Length,demo[1].Length);
            float distance=unit*1.22f*Mathf.Max(1,1.78f/Eyes.aspect);
            var target=new Vec(0,3,0);
            AimAt(target+(flat?new Vec(0,.78f,-.626f):new Vec(0,.08f,-.997f))*distance,target);
            for(int side=0;side<2;side++){
                var f=demo[side];var r=pair[side];
                var path=Regional.Track(f,elapsed,0);
                r.Effort=swimming?path.Beat:0;r.Steer=0;
                var forward=swimming?Unity(path.Forward):-Vec.right;
                float lift=swimming&&flat?path.P.Y-.055f*f.Length:0;
                r.transform.localScale=Vec.one*f.Length;
                r.transform.position=target+new Vec((side==0?-.74f:.74f)*unit,lift,0);
                r.transform.rotation=Quaternion.LookRotation(forward,Vec.up)*Quaternion.Euler(0,90,0)*Quaternion.Euler(swimming?path.Bank:0,0,0);
            }
        }
        void CompareMenu(GUIStyle style){
            for(int i=0;i<2;i++){
                var f=demo[i];
                GUI.Label(new Rect(35+i*621,59,600,39),Regional.Name(f.Area,f.Kind)+"   /   "+Regional.Place(f.Area)+"   /   "+f.Millimetres+" mm",style);
            }
            GUI.Box(new Rect(16,601,1248,108),"");
            for(int i=1;i<=5;i++)
                if(GUI.Button(new Rect(33+(i-1)*163,619,155,42),((StockKind)i).ToString()))Compare((StockKind)i);
            if(GUI.Button(new Rect(854,619,194,42),swimming?"Profile":"Swim")){swimming=!swimming;elapsed=0;}
            if(GUI.Button(new Rect(1062,619,172,42),"Back"))ReturnToGuide();
            GUI.Label(new Rect(35,669,1200,36),season+"   /   Matched scale    •    First individual in each school    •    Camera tracks each subject",style);
        }
        void Observe(){
            if(observer==null)return;
            sim+=Mathf.Min(.15f,Time.deltaTime);while(sim>=.02f){sim-=.02f;observer.Step();}
            float swell=observer.Swell?.085f*Mathf.Sin(observer.Tick*.067f):0;
            var a=new Vec(0,1.03f,.03f);
            var b=new Vec(.72f*observer.Side,1.59f-.57f*observer.Force+swell,1.45f);
            AimAt(new Vec(0,1.65f,-.48f),new Vec(0,.42f,4));
            Span(rod,a,b,observer.Hauler?.07f:.028f);
            Span(braid,b,new Vec(observer.Side*2.35f,0,3.75f),.013f);
        }
        void Survey(GUIStyle label){
            var c=observer;
            GUI.Label(new Rect(36,59,1190,36),$"{(c.Hauler?"Hauler":"Rod")}     /     Silent drill     •     {c.Attempts} calls    /    Choose a fish, action and confidence.",label);
            GUI.Box(new Rect(16,451,1248,255),"");
            for(int j=c.Hauler?2:0;j<(c.Hauler?5:2);j++)
                if(GUI.Button(new Rect(34+181*(j-(c.Hauler?2:0)),470,175,36),(c.Guess==j?"• ":"")+c.Options[j])&&!c.Revealed)c.Guess=j;
            for(int j=0;j<5;j++){
                if(GUI.Button(new Rect(34+181*j,514,175,36),(c.Action==j?"• ":"")+c.Actions[j])&&!c.Revealed)c.Action=j;
                if(GUI.Button(new Rect(34+60*j,558,54,36),(c.Confidence==j+1?"• ":"")+(j+1))&&!c.Revealed)c.Confidence=j+1;
            }
            GUI.Label(new Rect(350,562,290,38),"Confidence    1–5",label);
            if(GUI.Button(new Rect(34,613,203,46),c.Experience==0?"New crew":"Experienced crew")&&!c.Revealed)c.Experience=1-c.Experience;
            if(GUI.Button(new Rect(252,613,158,46),c.Swell?"Swell":"Calm")){c.Swell=!c.Swell;c.Next();}
            if(GUI.Button(new Rect(427,613,200,46),c.Revealed?"Next":"Record and reveal")){
                if(c.Revealed)c.Next();else c.Call();
            }
            if(c.Revealed)GUI.Label(new Rect(650,620,374,42),"Actual     "+c.Options[c.Actual],label);
            if(GUI.Button(new Rect(1060,615,170,42),"Back")){
                observer=null;SetVisible(false,false,false,false);AimAt(new Vec(5,1.27f,-.65f),poster.position);
            }
            meter.Draw(c.Force,c.Side);
        }
    }
}
