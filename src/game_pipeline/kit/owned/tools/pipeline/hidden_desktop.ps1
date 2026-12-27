# Lance un programme sur un bureau Windows separe : il dessine vraiment, sans fenetre visible ni vol de focus.
# Utile pour les captures et les videos, que --headless ne sait pas rendre.
#   powershell -NoProfile -ExecutionPolicy Bypass -File tools/pipeline/hidden_desktop.ps1 `
#     -Exe C:\chemin\Godot.exe -Dir C:\chemin\projet -TimeoutMs 90000 `
#     -CmdArgs "--path . --audio-driver Dummy --resolution 1280x720 --write-movie C:/tmp/f.png --quit-after 60"
# Code de sortie : celui du programme, 124 si le delai est depasse, 125 si le lancement echoue.
param([Parameter(Mandatory)][string]$Exe, [string]$CmdArgs = "", [string]$Dir = ".", [int]$TimeoutMs = 90000)
$Dir = (Resolve-Path $Dir).ProviderPath
Add-Type -TypeDefinition @'
using System; using System.Runtime.InteropServices;
public static class HiddenDesktop {
 [StructLayout(LayoutKind.Sequential,CharSet=CharSet.Unicode)] public struct SI { public int cb; public string r; public string desk; public string title; public int x,y,xs,ys,xc,yc,fa,flags; public short show,cb2; public IntPtr r2,i,o,e; }
 [StructLayout(LayoutKind.Sequential)] public struct PI { public IntPtr p,t; public int pid,tid; }
 [DllImport("user32.dll",CharSet=CharSet.Unicode,SetLastError=true)] static extern IntPtr CreateDesktop(string n,IntPtr d,IntPtr m,int f,uint a,IntPtr s);
 [DllImport("user32.dll")] static extern bool CloseDesktop(IntPtr h);
 [DllImport("kernel32.dll",CharSet=CharSet.Unicode,SetLastError=true)] static extern bool CreateProcess(string a,string c,IntPtr pa,IntPtr ta,bool inh,uint fl,IntPtr env,string dir,ref SI si,out PI pi);
 [DllImport("kernel32.dll")] static extern uint WaitForSingleObject(IntPtr h,uint ms);
 [DllImport("kernel32.dll")] static extern bool TerminateProcess(IntPtr h,uint c);
 [DllImport("kernel32.dll")] static extern bool GetExitCodeProcess(IntPtr h,out uint c);
 [DllImport("kernel32.dll")] static extern bool CloseHandle(IntPtr h);
 public static int Run(string exe,string args,string dir,uint ms){
  string name="game_pipeline_"+System.Diagnostics.Process.GetCurrentProcess().Id;
  IntPtr d=CreateDesktop(name,IntPtr.Zero,IntPtr.Zero,0,0x10000000,IntPtr.Zero);
  if(d==IntPtr.Zero){Console.Error.WriteLine("bureau impossible, erreur "+Marshal.GetLastWin32Error());return 125;}
  SI si=new SI(); si.cb=Marshal.SizeOf(typeof(SI)); si.desk=name; PI pi;
  if(!CreateProcess(null,"\""+exe+"\" "+args,IntPtr.Zero,IntPtr.Zero,false,0x08000000,IntPtr.Zero,dir,ref si,out pi)){
   Console.Error.WriteLine("lancement impossible, erreur "+Marshal.GetLastWin32Error());CloseDesktop(d);return 125;}
  uint w=WaitForSingleObject(pi.p,ms); uint code=124;
  if(w!=0) TerminateProcess(pi.p,1); else GetExitCodeProcess(pi.p,out code);
  CloseHandle(pi.t); CloseHandle(pi.p); CloseDesktop(d); return unchecked((int)code); } }
'@
$code = [HiddenDesktop]::Run($Exe, $CmdArgs, $Dir, $TimeoutMs)
Write-Output "code $code"
exit $code
