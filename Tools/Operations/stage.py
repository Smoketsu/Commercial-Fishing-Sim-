"""Materialize exactly the portable sources used for these trials. Never switch branches."""
import pathlib,subprocess
root=pathlib.Path(__file__).resolve().parent
out=root/'deps'
out.mkdir(exist_ok=True)
def stage(commit,prefix,names):
    for name in names.split():
        path=prefix+'/'+name+'.cs'
        data=subprocess.check_output(['git','show',commit+':'+path],cwd=root)
        (out/(name+'.cs')).write_bytes(data)
stage('f92b3a8101af65fc29df06ab2d79fb24849f9402','Assets/Minnow/Core',
      'Grounds Navigation Plotter BellWater BellTrip BellChart BellShift BellFinish BellPort BellRocks BellAir')
stage('dca0e3293d78a3b52c9f22cb4306013724afe9c5','Assets/Minnow/Longline/Core','Packet Set Stock Trial Water')
stage('ba8f073e1e0ec24c4cc05e60ac1de7ac3189b0ce','Tools/Underwater','Net')
# Resolve 1.5's regional floor and 1.8's optional habitat transform in one sampler.
p=out/'Grounds.cs'
s=p.read_text().replace('Mackerel=1 }','Mackerel=1, Herring=2, Pollock=3, Cod=4, Halibut=5 }')
s=s.replace('internal Func<V,float> floor;', '''internal Func<V,float> floor;
            public int Size(int i)=>FishMark.Roll(Id,i); // Size number of fish i, which the current nets ask for.
            public Func<School,FishSample,int,FishSample> SampleProfile;''')
s=s.replace('return new FishSample(i,p,Min((floor','var sample=new FishSample(i,p,Min((floor').replace('z+Alarm*6.5f));','''z+Alarm*6.5f));
                return SampleProfile==null ? sample : SampleProfile(this,sample,tick);''')
assert 'return SampleProfile==' in s and 'Halibut=5' in s
p.write_text(s)
