using UnityEngine;
namespace Minnow.Editor
{
    static partial class BoatBuilder
    {
        // Cuffs that show grip gloves are on, the places of the open palms, the ice chest's latches and the marker for a free pad.
        static void PassingKit(FishView v,Transform root)
        {
            for(int i=0;i<2;i++)
            {
                Transform wrist=i==0 ? v.leftSleeve:v.rightSleeve;
                var cuff=v.cuffs[i]=Root(wrist,"Rubber grip cuff",Vector3.zero);
                Part(cuff,"Nitrile","008987",new Vector3(0,0,.058f),new Vector3(.113f,.089f,.113f),PrimitiveType.Cylinder).localRotation=Quaternion.Euler(90,0,0);
                for(int j=0;j<3;j++)
                    Part(cuff,"Grip rib",j==0 ? Yellow:"15494E",new Vector3(0,0,.029f+j*.026f),new Vector3(.119f,.003f,.119f),PrimitiveType.Cylinder).localRotation=Quaternion.Euler(90,0,0);
                v.openPalms[i]=Root(v.hands,"Open palm",Vector3.zero);
                var latch=v.clasps[i]=Root(root,"Over-centre lever",Vector3.zero);
                Box(latch,"Strap",Trim,.006f,-.05f,0,.015f,.102f,.058f);
                Box(latch,"Pull",Yellow,.01f,-.093f,0,.026f,.019f,.067f);
            }
            v.marker=Root(root,"Available pad",Vector3.zero);
            foreach(int side in new[]{-1,1})
            {
                Box(v.marker,"Guide",Yellow,.29f*side,0,0,.026f,.008f,.58f);
                Box(v.marker,"Guide",Yellow,0,0,.29f*side,.58f,.008f,.026f);
            }
        }
    }
}
