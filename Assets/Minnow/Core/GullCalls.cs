using System;

namespace Minnow
{
    // Local ambience only. IDs 0..6 belong to resident gulls, 7 is the cormorant.
    public sealed class GullCalls
    {
        public const int Birds=7;
        public const float Range=64;
        public enum Take { Quay, Passing, Short, Pair, Chatter, Long, Reply, Colony }
        public int Bird {get;private set;}=-1;
        public Take Clip {get;private set;}
        public float Gain=>Clip==Take.Colony?.095f:Clip==Take.Reply?.22f:.31f;
        readonly Random random=new Random(9817);
        float next;
        bool answer,ready;
        int previous=-1;

        public void Silence()
        {
            ready=answer=false;
            Bird=-1;
        }

        // eligible is a bit per visible, nearby bird. Never catch up missed calls.
        public bool Start(float now,int eligible,bool playing)
        {
            eligible&=(1<<Birds)-1;
            if(eligible==0){Silence();return false;}
            if(!ready)
            {
                ready=true;
                next=now+1.2f+1.6f*(float)random.NextDouble();
                return false;
            }
            if(playing || now<next)return false;
            int choices=Bird<0?eligible:eligible & ~(1<<Bird);
            bool reply=answer && choices!=0;
            if(choices==0)choices=eligible;
            int count=0;
            for(int i=0;i<Birds;i++)
                if((choices & (1<<i))!=0 && random.Next(++count)==0)Bird=i;

            // A different bird can answer a short solo. Save the group for a flock.
            if(reply)Clip=Take.Reply;
            else if(count>=3 && previous!=(int)Take.Colony && random.Next(8)==0)Clip=Take.Colony;
            else
            {
                int solos=(int)Take.Reply;
                int pick=random.Next(previous>=0 && previous<solos?solos-1:solos);
                if(previous>=0 && previous<solos && pick>=previous)pick++;
                Clip=(Take)pick;
            }
            previous=(int)Clip;
            answer=(Clip==Take.Quay || Clip==Take.Short || Clip==Take.Passing) && random.Next(3)==0;
            next=now+(answer?2.2f+.9f*(float)random.NextDouble():6f+6f*(float)random.NextDouble());
            return true;
        }
    }
}
