namespace Minnow
{
    public static partial class Scenarios
    {
        // Sorting what a guest types into a join code, an IPv4 address or neither.
        static void JoinCodeText()
        {
            foreach(string typed in new[]{"JKBC7W"," jkbc7w ","JKB-C7W","jkb c7w\n"})
                Check(JoinCode.Read(typed)=="JKBC7W" && !JoinCode.IsAddress(typed),"code "+typed);
            foreach(string typed in new[]{"127.0.0.1","192.168.100.200"})
                Check(JoinCode.IsAddress(typed) && JoinCode.Read(typed)=="","address "+typed);
            foreach(string typed in new[]{null,"","JKBC7","JKBC7WJKBC7WJ","JKBC7!","ÅKBC7W","ABC123","JKBC0W","192.168.1","300.1.1.1","::1"})
                Check(JoinCode.Read(typed)=="" && !JoinCode.IsAddress(typed),"neither "+typed);
        }
    }
}
