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
            v.coast=Root(t,"Distant headlands",Vector3.zero);
            for(int i=0;i<17;i++)
            {
                float a=(i+1)*Mathf.PI/9;
                float h=26+14*Mathf.Sin(i*3.71f)+8*Mathf.Cos(i*2);
                var rock=Part(v.coast,"Far ridge",i%2==0 ? "425858":"425368",
                    new Vector3(Mathf.Sin(a)*225,-9,Mathf.Cos(a)*225),new Vector3(134,h*2,79),PrimitiveType.Sphere);
                rock.localRotation=Quaternion.Euler(0,a*Mathf.Rad2Deg,13*Mathf.Cos(3*i));
            }
            for(int i=0;i<3;i++)
            {
                var school=v.schools[i]=Root(t,"Feeding school "+(i+1),Vector3.zero);
                for(int b=0;b<3;b++)
                {
                    var gull=v.birds[i*3+b]=Root(school,"Gull",Vector3.zero);
                    foreach(int s in new[]{-1,1})
                        Box(gull,"Wing",White,s*.216f,0,0,.47f,.041f,.105f).localRotation=Quaternion.Euler(0,0,16*s);
                    Box(gull,"Breast",White,0,0,0,.104f,.094f,.27f);
                }
                for(int k=0;k<4;k++)
                    v.ripples[i*4+k]=Part(school,"Feeding splash",White,Vector3.zero,Vector3.one,PrimitiveType.Sphere);
            }
            for(int i=0;i<6;i++)
            {
                var r=v.rods[i]=new FishView.Rig();
                r.grip=kit.Copy("Seat",t);
                r.spool=kit.Copy("Rotor",r.grip,RodMotion.Drum.U());
                r.crank=kit.Copy("Crank",r.grip,RodMotion.Axle.U());
                var parent=r.grip;
                for(int k=0;k<r.blank.Length;k++)
                {
                    float z=k==0 ? RodMotion.Fore:RodMotion.Section;
                    parent=r.blank[k]=kit.Copy("Blank"+k,parent,Vector3.forward*z);
                }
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
                r.foam=kit.Copy("Foam",t);
                r.wash=kit.Copy("Foam",t);
                r.wake=kit.Copy("Foam",t);
                r.spray=kit.Copy("Spray",t);
                r.fish=kit.Fish(t,Vector3.zero,out r.rear,out r.fork);
                v.lids[i]=Box(t,"Latched box "+(i+1),"12716C",0,0,0,.58f,.018f,.58f);
                Box(v.lids[i],"Recess",Yellow,0,.59f,0,.33f,.25f,.088f);
            }
            v.hands=Root(t,"Local fishing hands",Vector3.zero);
            v.right=kit.Copy("Right",v.hands);
            v.left=kit.Copy("Left",v.hands);
            v.rightSleeve=kit.Copy("Sleeve",v.hands);
            v.leftSleeve=kit.Copy("Sleeve",v.hands);
            v.marker=Box(t,"Next hold slot",Yellow,0,0,0,.59f,.009f,.59f);
            v.crate=Root(t,"Shared tub",Vector3.zero);
            Box(v.crate,"Floor","146C72",0,-.051f,0,.56f,.023f,.68f);
            foreach(int s in new[]{-1,1})
            {
                Box(v.crate,"Rim",Trim,.27f*s,0,0,.02f,.092f,.68f);
                Box(v.crate,"Rim",Trim,0,0,.33f*s,.56f,.092f,.02f);
            }
            for(int i=0;i<4;i++)
            {
                var fish=v.batch[i]=kit.Fish(v.crate,new Vector3((i-1.5f)*.123f,-.008f,.203f),out _,out _);
                fish.localRotation=Quaternion.Euler(0,0,i%2==0 ? 90:-90);
            }
            kit.Finish();
            v.ice=Box(v.crate,"Ice","B8D4D7",0,-.024f,0,.516f,.04f,.62f);
            v.contents=Box(v.crate,"Sealed lid","1B9793",0,.048f,0,.551f,.016f,.677f);
            v.Hide();
            return v;
        }
    }
}
