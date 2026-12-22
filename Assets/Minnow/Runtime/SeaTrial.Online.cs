using System;
using System.Threading.Tasks;
using Unity.Networking.Transport.Relay;
using Unity.Services.Authentication;
using Unity.Services.Core;
using Unity.Services.Relay;
using Unity.Services.Relay.Models;
using UnityEngine;

namespace Minnow
{
    // Join codes. Unity Relay passes the traffic between host and guests, so nobody needs an IP address or an open port.
    // Everything after the connection is the same as a direct one. Guide: Docs/Online-Play.md.
    public sealed partial class SeaTrial
    {
        const int Guests=5;     // Players the relay lets in besides the host. Six seats in all.
        bool online=false;      // The host's tick box. Off after every launch, so solo play and scripted tests need no internet.
        bool dialing;           // Waiting for Unity's servers. The start buttons are off meanwhile.
        int dialNumber;         // Goes up with every attempt and cancel, so a late answer to an old attempt is ignored.
        string joinCode="";     // Host only. The code to give friends. Empty on a direct connection.

        static Task signIn;     // The latest sign-in. Shared by the whole program, because Unity refuses a second one while it runs.

        // The start buttons are off while this is true.
        bool Busy=>running || dialing || net.ShutdownInProgress;

        // Gets a route through Unity's servers, then connects.
        // code: the host's code when joining, null when hosting.
        // connect: starts the game over the route.
        async void Dial(string code,Action<RelayServerData> connect)
        {
            if(string.IsNullOrEmpty(Application.cloudProjectId))
            {
                status="Join codes need a build linked to Unity Cloud. Use the host's IPv4 address instead.";return;
            }
            int number=++dialNumber; // This attempt.
            dialing=true;status=code==null ? "Getting a join code..." : "Looking up the join code...";
            bool Stale()=>!this || number!=dialNumber; // Cancelled, or the scene has closed.
            string fault=null;       // What to tell the player if this attempt fails.
            RelayServerData route=default;
            string ticket="";        // The new code when hosting.
            try
            {
                await UnityServices.InitializeAsync();
                // Unity gives each PC an anonymous player ID. No account or password is involved.
                var player=AuthenticationService.Instance; // This PC's sign-in state.
                if(!player.IsSignedIn || player.IsExpired)
                {
                    if(signIn==null || signIn.IsCompleted) signIn=player.SignInAnonymouslyAsync();
                    await signIn;
                }
                if(Stale()) return;
                if(code==null)
                {
                    var space=await RelayService.Instance.CreateAllocationAsync(Guests); // The reserved relay session. Unity drops it if nobody uses it.
                    if(Stale()) return;
                    ticket=await RelayService.Instance.GetJoinCodeAsync(space.AllocationId);
                    route=space.ToRelayServerData("dtls"); // dtls: encrypted UDP.
                }
                else route=(await RelayService.Instance.JoinAllocationAsync(code)).ToRelayServerData("dtls");
            }
            catch(RelayServiceException e) when(code!=null &&
                (e.Reason==RelayExceptionReason.JoinCodeNotFound || e.Reason==RelayExceptionReason.EntityNotFound))
            {
                fault="No crew is using that code. Ask the host for the current one.";
            }
            catch(RelayServiceException e) when(e.Reason!=RelayExceptionReason.NetworkError)
            {
                Debug.LogException(e); // Unity answered, so the internet connection is not the problem.
                fault="Unity Relay could not set up the game ("+e.Reason+"). Wait a minute and try again, or play by IPv4 address.";
            }
            catch(Exception e)
            {
                Debug.LogException(e);
                fault="Could not reach Unity's servers. Check the internet connection, or play by IPv4 address.";
            }
            if(Stale()) return;
            dialing=false;
            if(fault!=null) {status=fault;return;}
            connect(route);
            if(running) joinCode=ticket;
        }
        void CancelStart()
        {
            if(dialing) {dialing=false;dialNumber++;status="Cancelled";}
            else net.Shutdown();
        }
        // The host's code with a copy button, on the port desk and the F1 menu. Draws nothing for guests and direct games.
        void JoinCodeRow()
        {
            if(joinCode=="" || !net.IsHost) return;
            GUILayout.BeginHorizontal();
            GUILayout.Label("<b>JOIN CODE     "+joinCode+"</b>");
            if(GUILayout.Button("Copy",GUILayout.Width(80))) GUIUtility.systemCopyBuffer=joinCode;
            GUILayout.EndHorizontal();
        }
    }
}
