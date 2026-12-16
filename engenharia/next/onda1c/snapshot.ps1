param([Parameter(Mandatory)][string]$OutputPath)
$ErrorActionPreference="Stop"
$cache='C:\Sant-VI-dev\Sant-VI-Next\partida\cache'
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
if (Test-Path -LiteralPath $OutputPath){throw "already exists"}
[CheckCacheFiles]::Write($cache,$OutputPath)
(Get-FileHash -LiteralPath $OutputPath).Hash
