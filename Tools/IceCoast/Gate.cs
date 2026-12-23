// Reads a compiled art file without running it, and refuses it unless everything it calls is on a short list of
// arithmetic, list and map types. Such code has no way to reach files, the network or other programs.
using System;using System.Collections.Generic;using System.IO;using System.Linq;using System.Reflection.Metadata;using System.Reflection.PortableExecutable;
static class Gate
{
    static readonly HashSet<string> Types=new HashSet<string>(("System.Object System.ValueType System.Enum System.Math System.MathF System.String System.Array System.Array.Empty System.Exception System.ArgumentException System.ArgumentOutOfRangeException System.InvalidOperationException "+
        "System.Boolean System.Byte System.SByte System.Int16 System.UInt16 System.Int32 System.UInt32 System.Int64 System.UInt64 System.Single System.Double System.Char System.Void System.RuntimeFieldHandle System.Random System.Comparison`1 System.Func`1 System.Func`2 System.Func`3 System.Func`4 System.Func`5 System.Action System.Action`1 System.Action`2 System.Action`3 System.Action`4 "+
        "System.IDisposable System.IEquatable`1 System.HashCode System.Nullable`1 System.ValueTuple`2 System.ValueTuple`3 System.ValueTuple`4 System.ValueTuple`5 System.ValueTuple`6 System.ParamArrayAttribute System.MulticastDelegate System.StringComparison "+
        "System.Collections.IEnumerator System.Collections.IEnumerable System.Numerics.Vector2 System.Numerics.Vector3 System.Numerics.Vector4 System.Numerics.Quaternion System.Numerics.Matrix4x4 "+
        "Minnow.IceStrait Minnow.ChartedWater Minnow.Stack Minnow.BellWater Minnow.Soundings Minnow.BellFinish Minnow.Maps Minnow.Fishery Minnow.Harbor Minnow.Inlet").Split(' '));
    static int Main(string[] a)
    {
        using var pe=new PEReader(File.OpenRead(a[0]));var m=pe.GetMetadataReader();var bad=new List<string>();
        string Name(TypeReference t)=>t.ResolutionScope.Kind==HandleKind.TypeReference?Name(m.GetTypeReference((TypeReferenceHandle)t.ResolutionScope))+"+"+m.GetString(t.Name):m.GetString(t.Namespace)+"."+m.GetString(t.Name);
        bool Fine(string n)
        {
            if(Types.Contains(n)||n.StartsWith("System.Collections.Generic."))return true;
            int plus=n.IndexOf('+');if(plus>0)return Fine(n.Substring(0,plus));
            return n.StartsWith("System.Runtime.CompilerServices.")&&(n.EndsWith("Attribute")||n.EndsWith(".RuntimeHelpers")||n.EndsWith(".IsReadOnlyAttribute"))||n=="System.Diagnostics.DebuggableAttribute"||n=="System.Diagnostics.DebuggableAttribute+DebuggingModes"||n=="System.Diagnostics.DebuggerBrowsableAttribute"||n=="System.Diagnostics.DebuggerBrowsableState"||n=="System.Reflection.DefaultMemberAttribute"||n=="System.Runtime.CompilerServices.IsVolatile";
        }
        foreach(var h in m.TypeReferences){string n=Name(m.GetTypeReference(h));if(!Fine(n))bad.Add("type "+n);}
        foreach(var h in m.MemberReferences)
        {
            var r=m.GetMemberReference(h);string n=m.GetString(r.Name);
            if(r.Parent.Kind==HandleKind.TypeReference)
            {
                string t=Name(m.GetTypeReference((TypeReferenceHandle)r.Parent));
                if(t.EndsWith(".RuntimeHelpers")&&n!="InitializeArray"&&n!="GetSubArray")bad.Add(t+"."+n);
                if(n=="GetType")bad.Add(t+".GetType");
            }
        }
        foreach(var h in m.MethodDefinitions)if((m.GetMethodDefinition(h).Attributes&System.Reflection.MethodAttributes.PinvokeImpl)!=0)bad.Add("native call");
        foreach(var b in bad.Distinct())Console.WriteLine("NOT ALLOWED "+b);
        Console.WriteLine(bad.Count==0?"GATE OPEN":"GATE SHUT");return bad.Count==0?0:4;
    }
}
