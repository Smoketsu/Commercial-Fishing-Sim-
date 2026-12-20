using V=System.Numerics.Vector3;
using static Minnow.BellWater;
namespace Minnow
{
    public sealed partial class Plotter
    {
        bool bankMap;
        public static Plotter Bank(byte[] letters)=>new Plotter(letters){bankMap=true,Center=P(1000,750),Zoom=.307f};
        bool TripLength(Course r,V from,out float m,bool home)
        {
            if(!bankMap)return r.Length(from,out m,home);
            if(!BellTrip.Length(from,r,out m))return false;
            if(!home)return true;
            V end=r.Count>0?r.At(r.Count-1):from;
            if(!Map.Leg(end,Harbor.Berth))return false;
            m+=Inlet.Range(end,Harbor.Berth);return true;
        }
        void BankMarks()
        {
            foreach(var patch in Patches)
            {
                var a=patch[patch.Length-1];
                foreach(var b in patch){Line(East(a),North(a),East(b),North(b),Teal,5,1);a=b;}
            }
            int x=East(Reef),y=North(Reef);
            Arc(x,y,(int)(Zoom*ReefRadius),Hot,5);
            Text("SPLIT TEETH",x,y,12,Ink,76,true);
            Disk(East(Low),North(Low),6,Amber);Diamond(East(Pair),North(Pair),9,Amber);
            Diamond(East(Pair),North(Pair),5,Amber);
            Text("1 LOW",East(Low)+9,North(Low)+14,12,Chalk);
            Text("2 HIGH",East(Pair)+12,North(Pair)+9,12,Chalk);
            Text("INSIDE",East(P(623,975)),North(P(623,975)),13,Teal,80,true);
            Text("OUTER RIB",East(P(1675,1240)),North(P(1675,1240)),13,Teal,102,true);
            Text("KILN IS.",East(P(895,335)),North(P(895,335)),12,Ink,80,true);
        }
        void BankOptions()
        {
            Fill(47,138,656,316,Ink,245);
            Text("ROUND TRIP   /   EMPTY + DOCK   /   PLAN ONLY",66,167,17,Teal);
            for(int i=0;i<4;i++)
            {
                float m=Distance(Routes[i])*2/4.6f;
                int y=215+i*45;
                Text((i+1)+"   "+Names[i],66,y,15,Chalk,176);
                Text($"{(m+15)/60:F1}-{(1.24f*m+15)/60:F1} MIN",262,y,15,Amber);
                Text(i==0?"LEE / MACKEREL":i==1?"REEF / HERRING":"EXPOSED / HERRING",455,y,14,Teal,221);
            }
            Text("4 BOXES + 8 MIN ON OUTER RIB = 26 S LATE",66,397,15,Hot);
            Text("SHORTEN THE JOB. WATCH THE SPARE TIME WHEN LOADED.",66,425,13,Muted);
        }
    }
}
