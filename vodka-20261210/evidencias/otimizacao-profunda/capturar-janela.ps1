param([Parameter(Mandatory)][Diagnostics.Process]$Process,[Parameter(Mandatory)][string]$Path,[switch]$ComposicaoDesktop)
$ErrorActionPreference='Stop'
Add-Type -AssemblyName System.Drawing.Common
if(!('VodkaShot' -as [type])){
Add-Type @'
using System;
using System.Runtime.InteropServices;
public static class VodkaShot {
 [StructLayout(LayoutKind.Sequential)] public struct Rect {public int left,top,right,bottom;}
 [StructLayout(LayoutKind.Sequential)] public struct Point {public int x,y;}
 [DllImport("user32")] public static extern bool GetClientRect(IntPtr window, out Rect r);
 [DllImport("user32")] public static extern bool ClientToScreen(IntPtr window, ref Point p);
 [DllImport("user32")] public static extern bool PrintWindow(IntPtr window, IntPtr dc, uint flag);
}
'@
}
$Process.Refresh()
$window=$Process.MainWindowHandle
if(![RodadaReproduzida]::IsForegroundWindow($window,$Process.Id)){throw 'Captura exige a janela privada em foco'}
$r=[VodkaShot+Rect]::new()
if(![VodkaShot]::GetClientRect($window,[ref]$r) -or $r.right -lt 256 -or $r.bottom -lt 144){throw 'Dimensões inesperadas'}
$bmp=[Drawing.Bitmap]::new($r.right,$r.bottom)
try{
    $g=[Drawing.Graphics]::FromImage($bmp)
    try{
        if($ComposicaoDesktop){
            $origin=[VodkaShot+Point]::new()
            if(![VodkaShot]::ClientToScreen($window,[ref]$origin)){throw 'Área da janela indisponível'}
            $g.CopyFromScreen($origin.x,$origin.y,0,0,$bmp.Size,[Drawing.CopyPixelOperation]::SourceCopy)
            if(![RodadaReproduzida]::IsForegroundWindow($window,$Process.Id)){throw 'Foco mudou durante a captura'}
        }else{
            $dc=$g.GetHdc()
            try{ if(![VodkaShot]::PrintWindow($window,$dc,3)){throw 'PrintWindow falhou para a janela privada'} }
            finally{$g.ReleaseHdc($dc)}
        }
    } finally{$g.Dispose()}
    $bmp.Save($Path,[Drawing.Imaging.ImageFormat]::Png)
} finally {$bmp.Dispose()}
