using System;
using Unity.Netcode;
using UnityEngine;
using V=System.Numerics.Vector3;

namespace Minnow
{
    public sealed partial class SeaTrial
    {
        int looseTrip=-1;               // Trip on which the loose things last moved, its Epoch.
        float looseHeard;               // Time from which the next one may be heard, seconds. A whole table of plates may fall at once.
        Action<V,bool> looseLanded;     // Hears them reach the floor. Made once, so that a frame makes no garbage.

        // Lets mugs, plates and the like slide, fall and break. In port, and at the start of a trip, they are all back in their places.
        // frame: the boat as drawn, with her speeds. stalled: no news from the host, so she stands still on this screen.
        void ShowLoose(Frame frame,bool stalled)
        {
            bool tidy=display.DayClock<0 || display.Epoch!=looseTrip;
            looseTrip=display.Epoch;
            looseLanded??=(at,breaks)=>
            {
                if(Time.unscaledTime<looseHeard)return;
                looseHeard=Time.unscaledTime+.15f;
                Spot(breaks?"Smash":"Latch",at,breaks?.5f:.25f);
            };
            view.ShowLoose(frame,stalled && net.IsServer?0:Time.deltaTime,tidy,net.IsServer,looseLanded);
        }
        // Host, once a tick. Ten times a second while something moves, and once a second for late joiners when something is out of its place.
        void ShareLoose()
        {
            var things=view.Loose;
            if(things==null || looseTrip!=epoch || display.DayClock<0 || !(things.Fresh?tick%5==1:tick%50==31))return;
            var data=things.Write(epoch);
            if(data!=null && net.ConnectedClientsIds.Count>1)local.LooseRpc(data);
        }
        // Guest. What comes while she still lies in port here, or for another trip, is dropped. The next one is at most a second away.
        public void ReadLoose(byte[] data)
        {
            if(!net.IsServer && display.DayClock>=0 && looseTrip==display.Epoch && LooseProps.Epoch(data)==looseTrip)view.ReadLoose(data);
        }
    }
}
