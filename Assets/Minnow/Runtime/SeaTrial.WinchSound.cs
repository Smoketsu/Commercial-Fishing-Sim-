using UnityEngine;

namespace Minnow
{
    public sealed partial class SeaTrial
    {
        AudioSource winchPump,winchStrain;
        int soundEpoch=-1;
        float nextDrumCue;
        NetDrive heardDrive;
        bool heardSlip;

        void StopWinchAudio()
        {
            if(winchPump)winchPump.Stop();
            if(winchStrain)winchStrain.Stop();
            soundEpoch=-1;
        }
        void ReleaseWinchAudio()
        {
            StopWinchAudio();
            if(winchPump)Destroy(winchPump.gameObject);
            if(winchStrain)Destroy(winchStrain.gameObject);
            winchPump=winchStrain=null;
        }
        static void WinchLoop(AudioSource source,float level,float pitch)
        {
            if(level<.001f){if(source.isPlaying)source.Stop();return;}
            source.volume=Mathf.Clamp01(level);
            source.pitch=pitch;
            if(!source.isPlaying)source.Play();
        }
        void WinchSound()
        {
            float now=Time.unscaledTime;
            if(netRigView==null || netNow.Epoch!=display.Epoch || netNow.Tick==0 ||
                (!net.IsServer && now-netReceived>.45f))
            {
                StopWinchAudio();
                return;
            }
            if(!winchPump)
            {
                winchPump=Emitter("Net hydraulics",view.hull,NetGear.Drum.Centre);
                winchPump.clip=library["Bilge"];
                winchPump.loop=true;
                winchStrain=Emitter("Wet headline",view.hull,NetGear.Roller);
                winchStrain.clip=FieldAudio.Load("Strain");
                winchStrain.loop=true;
            }
            var m=netRigView.Motion;
            float gain=Level(Bus.Gear)*mix.RadioGain*mix.Outside*(1-.8f*mix.Under);
            bool running=netNow.Drive==NetDrive.Paying || netNow.Drive==NetDrive.Recovering;
            bool slipping=netNow.Relief!=0;
            float strain=netNow.Count==0 ? 0:Mathf.InverseLerp(.17f,.81f,m.Strain);
            WinchLoop(winchPump,running ? gain*m.Motor*(.32f+.28f*strain):0,
                .87f+.42f*m.Motor-.18f*strain);
            WinchLoop(winchStrain,netNow.Count>0 ? gain*(.38f*strain+.21f*m.Slip):0,.75f+.34f*strain);
            // Suppress old engagement sounds on join, baseline or reset.
            if(soundEpoch==netNow.Epoch)
            {
                if(heardDrive!=netNow.Drive)
                {
                    if(running)Spot("Shift",NetGear.Lever,.30f);
                    else if(netNow.Drive==NetDrive.Brake || netNow.Drive==NetDrive.Stopped)
                        Spot("Latch",NetGear.Lever,.46f);
                }
                if(slipping && !heardSlip)Caption("Winch clutch slipping");
                if((running || slipping) && now>=nextDrumCue)
                {
                    Spot("Winch",NetGear.Drum.Centre,slipping ? .46f:.24f);
                    nextDrumCue=now+Mathf.Max(library["Winch"].length,.75f)+.6f*(1-m.Motor);
                }
            }
            else nextDrumCue=now+.2f;
            soundEpoch=netNow.Epoch;
            heardDrive=netNow.Drive;heardSlip=slipping;
        }
    }
}
