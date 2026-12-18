using UnityEngine;
namespace Minnow.Editor
{
    static partial class BoatBuilder
    {
        static Transform Mackerel(Transform parent,Vector3 point)
        {
            Transform t=Root(parent,"Atlantic mackerel",point);
            Part(t,"Silver flank","B3CFD0",Vector3.zero,new Vector3(.093f,.087f,.386f),PrimitiveType.Sphere);
            Part(t,"Blue back","266384",new Vector3(0,.021f,0),new Vector3(.087f,.054f,.358f),PrimitiveType.Sphere);
            foreach(int side in new[]{-1,1})
            {
                Box(t,"Fork","304F60",0,side*.032f,-.202f,.014f,.035f,.107f).localRotation=Quaternion.Euler(side*36,0,0);
                Part(t,"Eye",Black,new Vector3(side*.031f,.005f,.125f),Vector3.one*.017f,PrimitiveType.Sphere);
            }
            for(int k=-2;k<=2;k++)
                Box(t,"Bar",Trim,0,.038f,k*.039f,.069f,.011f,.01f).localRotation=Quaternion.Euler(0,17,0);
            return t;
        }
        static FishView BuildInlet(Transform root)
        {
            var t=Root(root,"Gull Inlet",Vector3.zero);
            var v=t.gameObject.AddComponent<FishView>();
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
                r.grip=Root(t,"Rod "+(i+1),Vector3.zero);
                Box(r.grip,"Cork","BD8448",0,0,0,.042f,.042f,.54f);
                r.spool=Root(r.grip,"Reel",new Vector3(0,-.069f,-.06f));
                Part(r.spool,"Drum",Trim,Vector3.zero,new Vector3(.117f,.043f,.117f),PrimitiveType.Cylinder)
                    .localRotation=Quaternion.Euler(90,0,0);
                Box(r.spool,"Crank",Yellow,.034f,0,-.056f,.018f,.02f,.055f);
                for(int k=0;k<r.blank.Length;k++)
                {
                    float d=.027f-.004f*k;
                    r.blank[k]=Box(t,"Rod blank",k==4 ? Safety:Trim,0,0,0,d,d,1);
                }
                r.trace=Box(t,"Fishing line","C0E4D8",0,0,0,.007f,.007f,1);
                r.bob=Part(t,"Float",Safety,Vector3.zero,new Vector3(.162f,.274f,.162f),PrimitiveType.Sphere);
                r.fish=Mackerel(t,Vector3.zero);
                v.lids[i]=Box(t,"Latched box "+(i+1),"12716C",0,0,0,.58f,.018f,.58f);
                Box(v.lids[i],"Recess",Yellow,0,.59f,0,.33f,.25f,.088f);
            }
            v.marker=Box(t,"Next hold slot",Yellow,0,0,0,.59f,.009f,.59f);
            v.crate=Root(t,"Shared tub",Vector3.zero);
            Box(v.crate,"Floor","146C72",0,-.051f,0,.56f,.023f,.68f);
            foreach(int s in new[]{-1,1})
            {
                Box(v.crate,"Rim",Trim,.27f*s,0,0,.02f,.092f,.68f);
                Box(v.crate,"Rim",Trim,0,0,.33f*s,.56f,.092f,.02f);
            }
            for(int i=0;i<4;i++) v.batch[i]=Mackerel(v.crate,new Vector3((i-1.5f)*.12f,.003f,0));
            v.ice=Box(v.crate,"Ice","B8D4D7",0,-.024f,0,.516f,.04f,.62f);
            v.contents=Box(v.crate,"Sealed lid","1B9793",0,.048f,0,.551f,.016f,.677f);
            v.Hide();
            return v;
        }
    }
}
