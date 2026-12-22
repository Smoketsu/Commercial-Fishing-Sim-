namespace Minnow
{
    // How long crab lives without moving water. Shared by the live tank practice and the Northbound.
    public static class CrabWater
    {
        public const int Limit=60*50; // Water debt in ticks at which a basket loses half its value.
        // One 50 Hz tick for one basket. wet: water moved through it during this tick. tick: clock now.
        // debt: rises without water, falls as fast with it, never below 0. lostAt: tick of the loss, 0 before it.
        // A lost grade never comes back, so both numbers stop changing after it.
        public static void Step(ref int debt,ref int lostAt,bool wet,int tick)
        {
            if(lostAt!=0)return;
            if(!wet){if(++debt>=Limit)lostAt=tick;}
            else if(debt>0)debt--;
        }
    }
}
