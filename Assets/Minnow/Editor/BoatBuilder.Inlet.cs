using System.Linq;
using UnityEngine;
namespace Minnow.Editor
{
    static partial class BoatBuilder
    {
        static FishView BuildInlet(Transform root)
        {
            var t=Root(root,"Gull Inlet",Vector3.zero);
            var v=t.gameObject.AddComponent<FishView>();
            var kit=new TackleBake(t);
            for(int i=0;i<3;i++)
            {
                var school=v.schools[i]=Root(t,"Feeding school "+(i+1),Vector3.zero);
                var group=v.groups[i]=new FishView.Group();
                group.members=new FishView.Member[FeedingMotion.Members];
                for(int j=0;j<group.members.Length;j++)
                {
                    var m=group.members[j]=new FishView.Member();
                    m.body=kit.Fish(school,Vector3.zero,true,out m.rear,out m.fin);
                    // Three moving parts a fish, drawn again for each of the sun's four shadow cascades. Nobody sees a shadow under water.
                    foreach(var part in m.body.GetComponentsInChildren<Renderer>())part.shadowCastingMode=UnityEngine.Rendering.ShadowCastingMode.Off;
                }
                for(int j=0;j<group.leaders.Length;j++)
                {
                    var b=group.leaders[j]=new FishView.Leader();
                    b.gull=kit.Copy("Gull",school);
                    b.left=kit.Copy("WingL",b.gull);
                    b.right=kit.Copy("WingR",b.gull);
                    b.spray=kit.Copy("Spray",school);
                    b.foam=kit.Copy("Foam",school);
                }
            }
            for(int i=0;i<6;i++)
            {
                var r=v.rods[i]=new FishView.Rig();
                kit.Rod(t,r);
                r.trace=Root(t,"Fishing line",Vector3.zero).gameObject.AddComponent<LineRenderer>();
                r.trace.sharedMaterial=Paint("D5EAAF");
                r.trace.useWorldSpace=true;
                r.trace.positionCount=LineArc.Steps+1;
                r.trace.startWidth=.0048f;
                r.trace.endWidth=.0075f;
                r.trace.numCornerVertices=2;
                r.trace.generateLightingData=true;
                r.trace.shadowCastingMode=UnityEngine.Rendering.ShadowCastingMode.Off;
                r.bob=kit.Copy("Float",t);
                r.strip=kit.Copy("Strip",t);
                r.jig=kit.Copy("Jig",t);
                r.leader=Object.Instantiate(r.trace,t,false);
                r.leader.name="Bait leader";
                r.leader.positionCount=2;
                r.leader.startWidth=r.leader.endWidth=.0025f;
                r.foam=kit.Copy("Foam",t);
                r.wash=kit.Copy("Foam",t);
                r.wake=kit.Copy("Foam",t);
                r.spray=kit.Copy("Spray",t);
                r.fish=kit.Fish(t,Vector3.zero,false,out r.rear,out r.fork);
                v.lids[i]=kit.Copy("Hold "+(i+1),t);
                v.lids[i].name="Latched box "+(i+1);
            }
            v.hands=Root(root,"Local fishing hands",Vector3.zero);
            v.right=Root(v.hands,"Right grip",Vector3.zero);
            v.left=Root(v.hands,"Left grip",Vector3.zero);
            for(int i=0;i<2;i++)v.gloves[i]=AstraModels.Place("WorkGlove",v.hands,Vector3.zero);
            v.rightSleeve=kit.Copy("Sleeve",v.hands);
            v.leftSleeve=kit.Copy("Sleeve",v.hands);
            PassingKit(v,t);
            // The own hands cast no shadow, like the own empty arms. A sleeve lies so close on the glove that its shadow there breaks into saw teeth.
            foreach(var part in v.hands.GetComponentsInChildren<Renderer>(true))part.shadowCastingMode=UnityEngine.Rendering.ShadowCastingMode.Off;
            v.crate=kit.Copy("Tray",t);
            v.ice=kit.Copy("Flakes",v.crate);
            v.contents=kit.Copy("TrayCap",v.crate);
            for(int i=0;i<4;i++)
            {
                var fish=v.batch[i]=kit.Fish(v.crate,IceStation.Fish(i,FishView.Mackerel,FishView.Mackerel,FishView.Mackerel,FishView.Mackerel).U(),false,out _,out _);
                fish.localRotation=Quaternion.Euler(0,0,-90);
            }
            // The species a fish can be drawn as, in the order of FishView.Look.
            var rod=v.rods[0];var one=v.groups[0].members[0]; // A close fish and a school fish, at rest.
            var more=System.Enum.GetValues(typeof(MarketFish)).Cast<MarketFish>().Where(kind=>kind>MarketFish.Scallop).Select(kind=>kind.ToString()); // Their files in Marine/Art, from Tools/Fish.
            v.near=new[]{FishBake.Worn(rod.fish,rod.rear,rod.fork),FishBake.Live("AtlanticPollock",false,rod.fish,rod.rear,rod.fork),FishBake.Live("AlaskaPollock",false,rod.fish,rod.rear,rod.fork),
                FishBake.Live("Sockeye",false,rod.fish,rod.rear,rod.fork),FishBake.Live("Skipjack",false,rod.fish,rod.rear,rod.fork)}.Concat(more.Select(name=>FishBake.Live(name,false,rod.fish,rod.rear,rod.fork))).ToArray();
            v.light=new[]{FishBake.Worn(one.body,one.rear,one.fin),FishBake.Live("AtlanticPollock",true,one.body,one.rear,one.fin),FishBake.Live("AlaskaPollock",true,one.body,one.rear,one.fin),
                FishBake.Live("Sockeye",true,one.body,one.rear,one.fin),FishBake.Live("Skipjack",true,one.body,one.rear,one.fin)}.Concat(more.Select(name=>FishBake.Live(name,true,one.body,one.rear,one.fin))).ToArray();
            kit.Finish();
            v.Hide();
            return v;
        }
    }
}
