#if DEVELOPMENT_BUILD
using System.Collections;
using System.IO;
using UnityEngine;
using V=System.Numerics.Vector3;

namespace Minnow
{
    // The harbor case of the scripted two-player test: both close the desk, walk off the boat and look at each
    // other, then the host leaves while both are on the quay. Docs/CrewTests.md explains it.
    public sealed partial class SeaTrial
    {
        V[] testPath=System.Array.Empty<V>(); // Points this window still walks to, in world metres.
        int testLeg;                          // The next one in that list.

        // Holds W towards the next point, or stands still. seq: input number.
        Command TestStroll(int seq)
        {
            var cmd=new Command{Seq=seq,Yaw=yaw};
            if(testLeg>=testPath.Length)return cmd;
            V to=testPath[testLeg]-(net.IsServer?latest.Get(Me):predicted).Pos;to.Y=0;
            if(to.Length()<.15f){testLeg++;return cmd;}
            TestFace(to);
            cmd.Yaw=yaw;cmd.Z=Mathf.Min(1,to.Length()*4);
            return cmd;
        }
        void TestFace(V to){yaw=Mathf.Repeat(Mathf.Atan2(to.X,to.Z)*Mathf.Rad2Deg,360);pitch=5;}
        // Walks through these points, given in metres from the middle of the berth.
        IEnumerator TestWalk(params (float x,float z)[] path)
        {
            testPath=System.Array.ConvertAll(path,p=>Harbor.Berth+new V(p.x,0,p.z));testLeg=0;
            return Until(()=>testLeg>=testPath.Length,"walk blocked between "+string.Join(" ",path),60);
        }
        void TestPicture(string name)=>ScreenCapture.CaptureScreenshot(Path.Combine(testDir,name+".png"));

        IEnumerator TestHarbor()
        {
            yield return Until(()=>latest.At(1).Id!=0,"guest never joined",150);
            yield return new WaitForSecondsRealtime(3); // Let the second window finish loading.
            OpenDesk(Stop.None);
            yield return new WaitForSecondsRealtime(1);
            TestNote("walking",Walking);
            peak=0;                                     // Largest prediction error in metres, from here on.
            V deck=latest.Hull.Origin-Harbor.Berth;     // Tin Minnow's deck middle, from the berth.
            (float,float) Aboard(float z)=>(deck.X,deck.Z+z);
            int mate=testHost?1:0;                      // The other player's seat.
            if(!testHost)yield return Until(()=>latest.At(0).Pos.Z>Harbor.Berth.Z-4 && Quayside.Ashore(latest.At(0).Pos),"host never reached the desk",60);
            yield return TestWalk(Aboard(-1),Aboard(-4.8f),Aboard(-6.4f),(-10.6f,-8.8f),(-12.35f,-8.8f));
            if(testHost)
            {
                yield return TestWalk((-12.35f,-3.4f));
                // Look back at the guest coming over the gangway.
                yield return Until(()=>Quayside.Ashore(latest.At(1).Pos),"guest never came ashore",60);
                TestFace(latest.At(1).Pos-latest.Get(Me).Pos);
                yield return null;yield return new WaitForEndOfFrame();TestPicture("Guest walking");
                yield return Until(()=>Quayside.Near(latest.At(1).Pos)==Stop.Boats,"guest never reached the boats",60);
                yield return new WaitForSecondsRealtime(2);
                yield return TestWalk((-12.35f,-9));    // Towards the guest, who takes the pictures.
                yield return new WaitForSecondsRealtime(3);
            }
            else
            {
                yield return TestWalk((-12.35f,-12.5f),(-14.9f,-13.6f));
                yield return new WaitForSecondsRealtime(.5f);
                yield return TestWalk((-12.35f,-12.5f)); // Open planks, where nothing hides the host's legs.
                TestFace(latest.At(0).Pos-predicted.Pos);
                yield return Until(()=>latest.At(0).Pos.Z<Harbor.Berth.Z-5.5f,"host never walked over",60);
                for(int i=0;i<4;i++){yield return new WaitForSecondsRealtime(.25f);yield return new WaitForEndOfFrame();TestPicture("Host walking "+i);}
                yield return new WaitForSecondsRealtime(1);
            }
            TestNote("ashore",Quayside.Ashore(latest.Get(Me).Pos));
            TestNote("mate-ashore",Quayside.Ashore(latest.At(mate).Pos));
            TestNote("correction",peak.ToString("F3",System.Globalization.CultureInfo.InvariantCulture));
            // The host gets the Blue Heron. Both windows must show her at the berth, with nobody moved off the quay.
            if(testHost)company.TestGear(Installation.Heron,true);
            yield return Until(()=>Deck.Boat==Boat.BlueHeron && V.Distance(Fishery.Flat(latest.Hull.Origin),Quayside.Moored(Boat.BlueHeron))<.05f,"the Blue Heron never took the berth",30);
            yield return new WaitForSecondsRealtime(3);
            TestFace(latest.Hull.Origin-latest.Get(Me).Pos);
            yield return null;yield return new WaitForEndOfFrame();TestPicture("New boat");
            TestNote("new-boat",Quayside.Ashore(latest.At(0).Pos) && Quayside.Ashore(latest.At(1).Pos));
            yield return new WaitForSecondsRealtime(2);     // Both windows look before the host leaves.
            if(testHost)
            {
                TestNote("stragglers",Stragglers().Contains("2"));
                yield return TestOrder(PortAction.Depart,()=>company.Book.Stage==TripStage.Sailing);
            }
            yield return Until(()=>board.Stage==TripStage.Sailing && latest.DayClock>0,"never sailed");
            yield return new WaitForSecondsRealtime(2);
            var self=latest.Get(Me);
            TestNote("aboard",self.Mode==Mode.Deck && self.Local && !Walking);
        }
    }
}
#endif
