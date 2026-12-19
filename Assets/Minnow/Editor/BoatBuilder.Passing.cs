using UnityEngine;
namespace Minnow.Editor
{
    static partial class BoatBuilder
    {
        // The open pose replaces the curled grip mesh on the existing pair of sleeves.
        static void PassingKit(FishView v,Transform root)
        {
            for(int i=0;i<2;i++)
            {
                int sign=2*i-1;
                Transform wrist=i==0 ? v.leftSleeve:v.rightSleeve;
                var cuff=v.cuffs[i]=Root(wrist,"Rubber grip cuff",Vector3.zero);
                Part(cuff,"Nitrile","008987",new Vector3(0,0,.058f),new Vector3(.113f,.089f,.113f),PrimitiveType.Cylinder).localRotation=Quaternion.Euler(90,0,0);
                for(int j=0;j<3;j++)
                    Part(cuff,"Grip rib",j==0 ? Yellow:"15494E",new Vector3(0,0,.029f+j*.026f),new Vector3(.119f,.003f,.119f),PrimitiveType.Cylinder).localRotation=Quaternion.Euler(90,0,0);
                var palm=v.openPalms[i]=Root(v.hands,"Open palm",Vector3.zero);
                Part(palm,"Palm",Safety,new Vector3(0,0,0),new Vector3(.114f,.057f,.142f),PrimitiveType.Sphere);
                for(int j=0;j<4;j++)
                {
                    var pivot=v.digits[4*i+j]=Root(palm,"Finger",new Vector3((j-1.5f)*.024f,0,.036f));
                    float length=.048f-.005f*Mathf.Abs(j-1);
                    Part(pivot,"Rubber",Safety,new Vector3(0,0,length*.65f),new Vector3(.025f,length,.026f),PrimitiveType.Capsule).localRotation=Quaternion.Euler(90,0,0);
                    Part(pivot,"Grip","382F29",new Vector3(0,.012f,length*1.31f),new Vector3(.019f,.008f,.025f),PrimitiveType.Sphere);
                }
                Part(palm,"Thumb",Safety,new Vector3(-sign*.054f,.016f,0),new Vector3(.034f,.047f,.033f),PrimitiveType.Capsule).localRotation=Quaternion.Euler(55,0,sign*39);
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
