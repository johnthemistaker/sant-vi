$ErrorActionPreference='Stop'
$run="$PSScriptRoot/baseline-jogo.ps1"
$names=@(
    @{ arm='profunda-opt'; tag='r11-b-warm' },
    @{ arm='profunda-ref'; tag='r11-a1' },
    @{ arm='profunda-opt'; tag='r11-b1' },
    @{ arm='profunda-opt'; tag='r11-b2' },
    @{ arm='profunda-ref'; tag='r11-a2' }
)
foreach($row in $names){
    try {
        & $run -Executar -Modelo70 -SemFG -Braco $row.arm -Tag $row.tag
    } catch {
        Write-Warning "$($row.tag) invalidada: $($_.Exception.Message)"
    }
}
exit 0
