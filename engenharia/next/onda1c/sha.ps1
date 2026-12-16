param([ValidateSet('before','after')][string]$Phase)
$ErrorActionPreference='Stop'
$cache='C:\Sant-VI-dev\Sant-VI-Next\partida\cache'
$manifest=Join-Path $cache 'pipelines\blobs\warm-manifest-v1.bin'
if((Get-FileHash $manifest).Hash -ne '52fc098f568fa8c378d8d1b88eb750d4162c2210a81c0adf84461f9e2f60befa'){throw 'index changed'}
Add-Type -TypeDefinition @"
using System;using System.IO;using System.Linq;using System.Threading;using System.Security.Cryptography;using System.Threading.Tasks;
public class CheckCacheFiles{
 public static void Write(string root,string output) {
 var files = new[]{"pipelines","shaders"}.SelectMany(f=>Directory.EnumerateFiles(Path.Combine(root,f),"*",SearchOption.AllDirectories)).OrderBy(p=>p,StringComparer.Ordinal).ToArray();
 var lines = new string[files.Length];int progress=0;
 Parallel.For(0,files.Length,new ParallelOptions { MaxDegreeOfParallelism=8 }, i=>{
 var path=files[i];
 using(var stream = new FileStream(path,FileMode.Open,FileAccess.Read,FileShare.ReadWrite,65536,FileOptions.SequentialScan)){
 lines[i]=Convert.ToHexString(SHA256.HashData(stream))+"  "+path.Substring(root.Length+1);
 }
 int p=Interlocked.Increment(ref progress);if(p%10000==0)File.WriteAllText(output+".progress",p.ToString());
 });
 File.WriteAllLines(output, lines);
 }
}
"@
$target=Join-Path $PSScriptRoot "sha-$Phase.txt"
if(Test-Path $target){throw 'receipt exists'}
[CheckCacheFiles]::Write($cache,$target)
$hash=(Get-FileHash $target).Hash
if($Phase -eq 'after' -and $hash -ne (Get-FileHash "$PSScriptRoot\sha-before.txt").Hash){throw 'cache differs'}
"$phase $hash"
