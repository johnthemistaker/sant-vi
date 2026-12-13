. "$PSScriptRoot/env.ps1"
$a="S:/Sant-VI-dev/analises/20261212-141039-090117-gpu-opt-02"
$env:S31_COST=(Get-ChildItem "$a/s3-cost-*.txt").FullName
$env:S31_PLAN="$a/resident.s3"
$env:S31_CATALOG="$w/evidence/catalog.tsv"
$env:S31_SELECTION="$w/evidence/selection.tsv"
$env:S31_DXIL="$w/dxil"
$env:S31_PROGRAMS="$w/programs.txt"
$env:SANT_S3_FIXTURE="$w/offline-plan"
$env:SANT_S3_COPY_SIZES="$lab/offline-plan/copies.txt"
$env:LARP_S3_COPY_ORDER=$env:LARP_S3_WATCH_SWEEP='1'
