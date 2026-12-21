using Minnow.Pots;
using static System.Math;
using System.Globalization;
CultureInfo.CurrentCulture=CultureInfo.InvariantCulture;
if(args.Length==2 && args[0]=="--guest"){PairChecks.Guest(int.Parse(args[1]));return;}
if(args.Length==1 && args[0]=="--loopback"){PairChecks.Loopback();return;}
Pickup Haul(int n){
 var p=new Pickup();
 for(int i=0;i<950;i++)for(int j=0;j<n;j++)p.Step(Pickup.Demo(i*.02),.02/n);
 return p;
}
var pre=Haul(20);
Landing Run(Pickup p,double phase,double stop,double down,double traverse,double start,double end,int n=20,bool record=false){
 var a=new Landing(p,phase,99,99,traverse);
 int brakeAt=PotInputs.Edge(stop), releaseAt=PotInputs.Edge(down);
 using var wr=record?File.CreateText("Voyage.csv"):null;
 wr?.WriteLine("tick,t,x,z,a,roll,heave,sea,hook,length,rate,tension,rail,table,wet,force,grip,tag,paid,reach,eyeX,eyeZ,ready,locked,vx,vz,arm,ex,ez,held");
 for(int i=0;i<850;i++){
  if(i==brakeAt)a.brake=a.t;
  if(i==releaseAt)a.down=a.t;
  double pull=i>=PotInputs.Edge(start)&&i<PotInputs.Edge(end)?1:0;
  for(int j=0;j<n;j++)a.Step(.02/n,pull,i>=755);
  if(!double.IsFinite(a.z)||a.z< -6||a.z>6)break;
  wr?.WriteLine(string.Join(",",new[]{(double)i,a.t,a.x,a.z,a.a,a.roll,a.heave,a.Surface(a.x),a.hook,a.length,a.rate,a.tension,a.rail,a.table,a.wet,0,pull,a.tag,a.tagPaid,a.reach,a.lugX,a.lugZ,a.ready?1:0,a.locked?1:0,a.vx,a.vz,a.arm,a.ex,a.ez,a.held?1:0}.Select(j=>j.ToString("0.#######"))));
 }
 return a;
}
if(args.Length==6){
 double[] b=args.Select(double.Parse).ToArray();
 var a=Run(pre,b[0],b[1],b[2],b[3],b[4],b[5],20,true);
 Console.WriteLine($"{a.readyAt} {a.peakRail} {a.peakTable} {a.peakT}");
}
else if(args.Length==1){
 var rng=new Random(87);
 for(int i=0;i<1700;i++){
  double w=Round(5*rng.NextDouble(),2),br=Round(6.18+.73*rng.NextDouble(),2),dn=Round(10.6+1.95*rng.NextDouble(),2),pa=Round(3.9+1.8*rng.NextDouble(),2),g=Round(7.1+3.55*rng.NextDouble(),2),stop=Round(g+.41+1.2*rng.NextDouble(),2);
  var a=Run(pre,w,br,dn,pa,g,stop);
  if(a.locked&&a.peakRail==0&&a.peakTable<19500&&a.touch>dn&&a.peakT<11000)
    Console.WriteLine($"{w} {br} {dn} {pa} {g} {stop} {a.peakTable:F0} {a.peakT:F0} {a.touch:F2} {a.readyAt:F2} {a.x:F3}");
 }
}
else {
 string report="";
 HostChecks.Run(); PairChecks.Run(); SetChecks.Run();
 void Check(bool pass,string msg){if(!pass)throw new Exception(msg);}
 foreach(int n in new[]{20,40}){
  var p=Haul(n);var s=new Landing(p,1.66,6.24,11.58,4.32);
  Check(Abs(s.x-p.px-1.4)<1e-8&&Abs(s.z-p.pz+11.5)<1e-8&&s.a==p.angle&&s.vx==p.vx&&s.vz==p.vz&&s.w==p.w&&s.tension==p.tension&&s.length==p.paid&&s.evx==p.ex&&s.evz==p.ez,"discontinuity");
  foreach(var test in new[]{("Coordinated",6.24,9.02),("No guide",6.24,99),("Later brake",7.20,9.02)}){
   var a=Run(p,1.66,test.Item2,11.58,4.32,test.Item3,10.06,n,n==20&&test.Item1=="Coordinated");
   if(test.Item1=="Coordinated")Check(a.locked&&a.peakRail==0&&a.peakTable<11000&&a.readyAt>a.touch&&a.touch>11.58,"landing");
   report+=$"{test.Item1} | {50*n} Hz | lock {a.locked} | first table {a.touch:F4} s | ready {a.readyAt:F4} s | lock {a.lockedAt:F4} s | peak rail {a.peakRail:F0} N | peak table {a.peakTable:F0} N | peak line {a.peakT:F0} N | final offset {a.x:F3} m\n";
  }
 }
 File.WriteAllText("Checks.txt",report);Console.Write(report);
 using var f=File.CreateText("Lead.csv");
 var q=new Pickup();
 for(int i=0;i<950;i++){
  for(int j=0;j<20;j++)q.Step(Pickup.Demo(i*.02));
  if(i<799)continue;
  var b=new Landing(q);
  f.WriteLine(string.Join(",",new[]{(double)i-949,(i-949)*.02,b.x,b.z,b.a,0,0,-1.06,b.hook,b.length,b.rate,b.tension,0,0,1,0,0,0,0,0,b.lugX,b.lugZ,0,0,b.vx,b.vz,b.arm,b.ex,b.ez,0}.Select(j=>j.ToString("0.#######"))));
 }
}
