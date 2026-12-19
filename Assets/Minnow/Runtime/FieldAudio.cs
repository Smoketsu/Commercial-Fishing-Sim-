using UnityEngine;

namespace Minnow
{
    // Project assets are shared across scene loads. Never Destroy these clips.
    public static class FieldAudio
    {
        public static readonly string[] Names={
            "Alarm","Bell","FootBreath0","FootBreath1","FootCabin0",
            "FootCabin1","FootDrip0","FootDrip1","FootGrate0","FootGrate1",
            "FootLanding0","FootLanding1","FootPaddle0","FootPaddle1","FootPlate0",
            "FootPlate1","FootRung0","FootRung1","FootSplash0","FootSplash1",
            "Gale","HitGloves","HitIce","HitLid","HitMetal",
            "HitRim","HitSea","InletBlow","InletBreath","InletHalyard",
            "InletShutter","Knock","Leak","ReelClick","ReelDrag",
            "Strain","TowDiesel","TugHorn","WaveStrike"
        };

        public static AudioClip Load(string name)
        {
            var clip=Resources.Load<AudioClip>("FieldAudio/"+name);
            if(!clip || clip.frequency!=24000 || clip.channels!=1)
                throw new System.InvalidOperationException("Missing or invalid recorded effect "+name);
            return clip;
        }
    }
}
