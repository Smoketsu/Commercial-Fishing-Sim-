namespace Minnow
{
    /// <summary>
    /// The game's name as players see it. Change it here and every screen follows, whatever its length.
    /// The window's title and the saves folder come from Unity's own Product Name instead. See "Changing the name" in Docs/Main-Menu.md.
    /// </summary>
    public static class GameName
    {
        /// <summary>The large words on the main menu, one entry a line. The letters shrink until the longest line fits.</summary>
        public static readonly string[] Lines={"COMMERCIAL","FISHING"};
        /// <summary>The small words on the red ribbon below them. Empty for no ribbon.</summary>
        public const string Ribbon="SIMULATOR";
        /// <summary>All of it on one line.</summary>
        public static string Full=>(string.Join(" ",Lines)+" "+Ribbon).Trim();
    }
}
