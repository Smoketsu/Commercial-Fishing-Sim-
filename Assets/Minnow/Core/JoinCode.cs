namespace Minnow
{
    // What a guest types to reach a host: Unity's join code or the host's IPv4 address.
    public static class JoinCode
    {
        // typed: the guest's text. Returns the code in capitals without spaces or dashes, or "" if it cannot be a code.
        // Only the shape is checked here (6 to 12 letters and digits). Unity's servers decide whether the code exists.
        public static string Read(string typed)
        {
            string code=(typed??"").Replace(" ","").Replace("-","").Trim().ToUpperInvariant();
            if(code.Length<6 || code.Length>12) return "";
            foreach(char c in code) if(!(c>='A' && c<='Z' || c>='0' && c<='9')) return "";
            return code;
        }
        // typed: the guest's text. True for a full IPv4 address with four numbers, such as 192.168.1.20.
        public static bool IsAddress(string typed)=>typed!=null && typed.Split('.').Length==4 &&
            System.Net.IPAddress.TryParse(typed,out var ip) && ip.AddressFamily==System.Net.Sockets.AddressFamily.InterNetwork;
    }
}
