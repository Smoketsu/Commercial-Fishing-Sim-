Add-Type @'
using System;using System.Runtime.InteropServices;
public static class Idle{[StructLayout(LayoutKind.Sequential)]struct L{public uint s,t;}[DllImport("user32.dll")]static extern bool GetLastInputInfo(ref L l);
public static double Min(){var l=new L();l.s=8;GetLastInputInfo(ref l);return unchecked((uint)Environment.TickCount-l.t)/60000.0;}}
'@
$m=[Idle]::Min(); $f=(Get-CimInstance Win32_OperatingSystem).FreePhysicalMemory/1MB; $p=@(Get-NetUDPEndpoint -LocalPort 7777 -ea 0).Count+@(Get-NetTCPConnection -LocalPort 7777 -ea 0).Count
$g=[int]((nvidia-smi --query-gpu=utilization.gpu --format=csv,noheader,nounits) | select -First 1)
$u=@(Get-CimInstance Win32_Process -Filter "Name='Unity.exe'" | ? {$_.CommandLine -match '-projectPath|Editor\\Unity.exe'}).Count # not the Hub's helper
$w=if($u -eq 0 -and $m -ge 8 -and $f -ge 8 -and $p -eq 0 -and $g -lt 40){'READY'}else{'WAIT'}
"{0} {1} idle {2:N1} min, free {3:N1} GB, port {4}, gpu {5}%, editors {6}" -f $w,(Get-Date -f HH:mm:ss),$m,$f,$p,$g,$u
