#if UNITY_EDITOR || NET8_0_OR_GREATER
namespace Minnow
{
    // Driver commands only. The normal helm, winch and vessel set the response.
    public static class WakeCourse
    {
        public const int Payout=300,Port=100,Starboard=400,Straight=800,Reverse=975,Steps=1600;
        public static Command Mate(int step)=>new Command{Seq=step+1,Yaw=239,Pitch=44,
            Keys=step<Payout ? Buttons.Reel:0};
        public static Command Helm(int step,int sequence,float yaw,float pitch)
        {
            int i=step-Payout;
            return new Command{Seq=sequence,Yaw=yaw,Pitch=pitch,
                X=i<Port ? 0:i<Starboard ? -.9f:i<Straight ? 1:0,Z=i<Reverse ? 0:-1};
        }
    }
}
#endif
