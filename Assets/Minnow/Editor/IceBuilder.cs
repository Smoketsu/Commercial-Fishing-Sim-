using System;
using UnityEditor;
using UnityEngine;
using Object=UnityEngine.Object;

namespace Minnow.Editor
{
    internal static class IceBuilder
    {
        // Makes the prefab with the gear on Ice Strait's pier and quay, from the models of Tools/Quay. IceArt draws the piles, boards, houses, snow and icicles there.
        // Nobody walks here and hulls stop at IceStrait.Land, so the models are only for looks. Positions are metres from Harbor.Berth, which is east 225, north 300 on the chart.
        internal static GameObject Pier()
        {
            const float deck=.65f; // Top of IceArt's pier boards above the water. The models stand on them, so the snow lies around their feet.
            const float quay=1.35f; // Top of IceArt's quay above the water.
            const float lower=deck-Quayside.Top; // The tyres and the ladder hang from the deck's edge, which is lower here than on Gull Inlet's quay.
            const float edge=-11.3f; // Seaward face of the pier's edge beam.
            var root=new GameObject("Ice Strait pier gear").transform;
            try
            {
                Transform yard=root; // Group that the next models go into. Each group is hidden on its own at a distance.
                void Yard(string name){yard=new GameObject(name).transform;yard.SetParent(root,false);}
                // name: model. x, y, z: its origin. yaw: degrees.
                void Put(string name,float x,float y,float z,float yaw=0)=>AstraModels.Place(name,yard,new Vector3(x,y,z),yaw);
                // east, north: metres on the chart. y: what it stands on.
                void Stand(string name,float east,float north,float yaw=0,float y=deck)=>Put(name,east-225,y,north-300,yaw);

                Yard("Pier end");
                foreach(float z in new[]{-13.6f,0,6.8f,13.6f})Put("QuayTyre",edge,.1f+lower,z); // Between IceArt's piles, which stand 3.4 m apart.
                Put("QuayLadder",edge,lower,-6.8f);
                for(int i=0;i<3;i++)Stand("QuayBollard",212.56f,287.6f+i*12.4f,i*70); // IceArt's old bollard places.
                Put("QuayCratesFull",-14.9f,deck,-9.2f,90);
                for(int i=0;i<3;i++)Put("QuayCrates",-15.6f,deck,-11.4f-i,i*4-3);
                Put("QuayScale",-14.4f,deck,-5.2f);
                Put("QuayGearStand",-14.6f,deck,10.2f,84);
                for(int i=0;i<5;i++)Put("QuayTrap",-15.7f+i%2*.62f,deck+i/4*.39f,6.6f+i/2%2,i*7%5-2); // Four on the deck and one on top.
                Put("QuayRopeCoil",-13.2f,deck,2.6f);Put("QuayRopeCoil",-13.1f,deck,-10.8f,120);

                Yard("Nets");
                for(int rack=0;rack<2;rack++)
                    for(int i=0;i<5;i++) // Five posts with four bays between them. The nets of the north rack hang on its north side, toward the berth.
                    {
                        float east=(rack==0?193.12f:190.83f)+2.58f*i,north=rack==0?284.81f:288.63f; // Foot of this post.
                        Stand("IceNetPost",east,north,rack*180);
                        if(i<4)Stand((i+rack)%2==0?"IceNetBayA":"IceNetBayB",east+1.29f,north,rack*180);
                    }
                for(int i=0;i<3;i++)Stand(i==1?"IceNetHeapB":"IceNetHeapA",192.4f+3.7f*i,286.6f,i*173-6); // Between the racks.
                for(int i=0;i<3;i++)Stand(i==1?"IceNetHeapA":"IceNetHeapB",192.9f+3.8f*i,290.9f,9-i*8); // In front of the north rack.
                Stand("QuayRopeCoil",204.6f,287.9f,40);Stand("QuayRopeCoil",204.7f,286.4f,200);
                Stand("IceBoxes",190.3f,285.5f,4);Stand("IceBoxesLow",189.5f,285.6f,-7);

                Yard("Pots and boxes");
                for(int i=0;i<5;i++)Stand("IcePots",new[]{193.14f,195.02f,194.09f,196.01f,195.14f}[i],new[]{315.47f,315.4f,313.78f,313.64f,312.03f}[i],i*77);
                var stacks=new[]{"IceBoxes","IceBoxesOrange","IceBoxesLow"}; // Kinds of box stack, taken in turn.
                for(int i=0;i<7;i++)Stand(stacks[i*2%3],197.7f+.74f*i,315.2f-.06f*(i%2),i*5%7-3);
                for(int i=0;i<5;i++)Stand(stacks[(i+1)%3],198.1f+.76f*i,314.2f+.05f*(i%2),180+i*3%5-2);
                Stand("QuayRopeCoil",198.4f,312.7f,75);
                Stand("IceDerrick",188.14f,313.02f,-21.7f);

                Yard("Fuel");
                Stand("IceFuelTank",167.6f,285.74f);Stand("IceFuelTank",167.07f,288.7f);
                Stand("IceFuelPump",170.62f,286.36f,20);
                for(int i=0;i<9;i++)Stand(i%3==1?"IceDrumBlue":"IceDrumRed",170.92f+i%5*.735f,284.41f+i/5*.72f,i*67);
                Stand("IceDrumRack",173.2f,286.9f,90);

                Yard("Boats");
                Stand("IceSkiffOver",166.9f,314.65f,-4);Stand("IceSkiffCradle",175.2f,314.55f,5);Stand("IceSkiffTarred",160.47f,314.49f,186);
                Stand("IceBoxesLow",180.4f,315.1f,8);Stand("QuayRopeCoil",179.5f,313.4f,30);

                Yard("Timber");
                Stand("IceTimber",142.54f,285.54f);Stand("IceSledge",148.07f,285.21f,3);Stand("IceHandcart",152.44f,285.64f,-5);
                Stand("IceBoxesLow",146.5f,286.9f,85);Stand("IceBoxesOrange",147.5f,287.1f,93);

                Yard("Quay");
                Stand("IceBoxesLow",165.04f,332.51f,6,quay);Stand("IceBoxes",166.1f,332.44f,-5,quay);
                Stand("IceBoxes",176.29f,334.72f,3,quay);Stand("IceBoxesLow",177.3f,334.84f,-8,quay);
                for(int i=0;i<4;i++)Stand(i%2==0?"IceBoxesLow":"IceBoxes",167+1.44f*i,336.8f,i*4-5,quay); // In the open shelter.
                Stand("IceDrumRed",185.89f,340.91f,0,quay);Stand("IceDrumBlue",186.17f,341.69f,50,quay);
                Stand("IceDrumBlue",182.11f,339.87f,110,quay);Stand("IceDrumRed",182.86f,339.76f,200,quay);
                Stand("QuayRopeCoil",150.77f,329.1f,0,quay);

                foreach(Transform group in root)
                {
                    var levels=group.gameObject.AddComponent<LODGroup>();
                    levels.SetLODs(new[]{new LOD(.01f,group.GetComponentsInChildren<Renderer>())}); // Hidden below 1% of the screen's height: the fuel yard at about 570 m, or 350 m at the widest view.
                    levels.RecalculateBounds();
                }
                // saved is the finished prefab.
                var saved=PrefabUtility.SaveAsPrefabAsset(root.gameObject,TrialBuilder.Dir+"/IcePier.prefab");
                if(!saved)throw new InvalidOperationException("Ice Strait pier save failed");
                return saved;
            }
            finally{Object.DestroyImmediate(root.gameObject);} // Also after an error, so no half pier stays in the open scene.
        }
    }
}
