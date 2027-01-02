using System;
using V=System.Numerics.Vector3;

namespace Minnow.Heron
{
    // X starboard, Y up, Z forward from the transom. All dimensions in metres.
    public static class HeronDeck
    {
        public const float Floor=-2.33f, Radius=.28f;
        public static readonly float[] BayZ={7.05f,7.85f,8.65f,9.45f,10.25f,11.05f,6.91f,7.68f,9.75f,10.55f,11.35f,12.15f};
        public static int Side(int bay)=>bay<6?-1:1;
        public static string Name(int bay)=>(bay<6?"P":"S")+(bay%6+1);
        public static float Height(float x,float z,bool lower)
        {
            if(lower)return Floor;
            if(z<10.8f || x<-.6f && z<12.5f)return 0;
            return Math.Clamp((z-10.8f)*.60f,0,1.08f);
        }
        // A cylinder footprint against station rectangles, independent of visual level of detail.
        public static bool Clear(float x,float z,bool lower)
        {
            bool Hits(float l,float r,float a,float b)
            {
                float dx=x-Math.Clamp(x,l,r),dz=z-Math.Clamp(z,a,b);
                return dx*dx+dz*dz<Radius*Radius;
            }
            if(lower)
            {
                if(z<2.29f||z>14.48f||MathF.Abs(x)>2.02f)return false;
                if(z<6.1f)return !Hits(-.57f,.57f,3.01f,5.29f)&&!Hits(-2.4f,-1.51f,2.18f,5.56f)
                    &&!Hits(1.83f,2.4f,4.77f,6.40f)&&!Hits(1.2f,1.97f,3.17f,3.67f);
                if(z<6.72f&&MathF.Abs(x)>.275f)return false;
                return !Hits(-2.4f,-1.01f,6.64f,11.46f)&&!Hits(1.03f,2.4f,6.51f,12.55f)
                    &&!Hits(.87f,2.4f,8.09f,9.22f)&&!Hits(-1.22f,.63f,14.12f,14.91f)
                    &&!Hits(-1.85f,-1.14f,13.15f,13.61f);
            }
            if(x< -2.98f||x>2.98f||z<.39f||z>14.64f)return false;
            // Outboard deck fittings added with the B3.2 model.
            if(Hits(-3.31f,-2.445f,9.195f,10.065f)||Hits(3.07f,3.43f,.98f,1.34f))return false;
            if(z>12.25f)
            {
                if(MathF.Abs(x)>1.79f)return false;
                if(z<12.92f&&(x<-.25f||x>.25f&&x<1.13f||x>1.62f))return false;
            }
            if(Hits(-3.46f,-.91f,.11f,2.35f)||Hits(-.88f,-.07f,.56f,1.73f)
                ||Hits(-1.87f,-1.03f,3.14f,3.97f)||Hits(-.91f,-.735f,4.23f,4.4f)
                ||Hits(-3.41f,-1.72f,4.41f,8.9f)||Hits(1.13f,2f,5.6f,9.26f))return false;
            if(z>10.5f && z<12.63f)
                return MathF.Abs(x)<.25f||x>1.13f&&x<1.62f;
            return true;
        }
        // Leave the companionway, centerline, wheel and actual ladder landings free.
        static readonly V[] Muster={
            new V(-.72f,1.08f,14.22f),new V(1.16f,1.08f,13.3f),
            new V(2.35f,0,4.56f),new V(.96f,0,2.14f),
            new V(-1.24f,0,5.35f),new V(-1.24f,0,8.38f),
            new V(2.55f,0,2.04f),new V(2.57f,0,6.1f),new V(2.57f,0,7.65f),
            new V(2.57f,0,9.45f),new V(-1.26f,0,6.89f),new V(-1.31f,0,9.7f)
        };
        public static V Spawn(int i)=>Muster[i%Muster.Length];
        public static float Range(V p,float x,float z)=>(p.X-x)*(p.X-x)+(p.Z-z)*(p.Z-z);
        // The bench that somebody on deck stands at: 0 sort, 1 gut, 2 ice, or -1. Of those in reach it is the nearest one, so that
        // the prompt and the hand never belong to different benches. p: feet, model metres.
        public static int Bench(V p)
        {
            int best=-1;float least=9;        // The nearest one so far, and how far away it is, metres squared.
            for(int n=0;n<3;n++)
            {
                float reach=n==2?1.21f:1.15f,far=Range(p,-1.77f,5.17f+1.5f*n); // From the middle of the bench, metres. They stand 1.5 m apart.
                if(far<=reach*reach && far<least){best=n;least=far;}
            }
            return best;
        }
    }
}
