using UnityEngine;
namespace Minnow
{
    [CreateAssetMenu(menuName="Minnow/Hull settings")]
    public sealed class HullSettings : ScriptableObject
    {
        [Min(100)] public float dryKg=6400;
        [Min(0)] public float testLoadKg=750;
        [Min(0)] public float bilgeKgPerPoint=10;
        [Min(0)] public float toteKg=32;
        [Range(.35f,1)] public float draft=.68f;
        [Range(1,10)] public float damping=4.6f;
        [Min(0)] public float thrustNewtons=13900;
        [Min(0)] public float rudderForce=950;
    }
}
