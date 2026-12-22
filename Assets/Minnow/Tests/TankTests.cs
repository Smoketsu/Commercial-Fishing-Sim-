using System.Linq;
using NUnit.Framework;

namespace Minnow
{
    public sealed class TankTests
    {
        static string[] Names => TankChecks.All().Select(c => c.Name).ToArray(); // One test per check.
        [TestCaseSource(nameof(Names))]
        public void Tank(string name) => TankChecks.All().First(c => c.Name == name).Run();
    }
}
