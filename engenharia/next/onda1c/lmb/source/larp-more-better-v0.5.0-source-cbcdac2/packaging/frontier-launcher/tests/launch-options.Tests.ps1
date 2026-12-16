using namespace System.Management.Automation.Language

param([string]$LauncherRoot = (Split-Path -Parent $PSScriptRoot))

$ErrorActionPreference = 'Stop'

function Read-ScriptAst([string]$Name) {
    $tokens = $null
    $errors = $null
    $ast = [Parser]::ParseFile((Join-Path (Join-Path $LauncherRoot 'bin') $Name), [ref]$tokens, [ref]$errors)
    if ($errors.Count) { throw ($errors -join [Environment]::NewLine) }
    $ast
}

function Get-TestFunction($Ast, [string]$Name) {
    $definition = $Ast.Find({ param($node) $node -is [FunctionDefinitionAst] -and $node.Name -eq $Name }, $false)
    if (-not $definition) { throw "Missing launcher function $Name" }
    [scriptblock]::Create($definition.Extent.Text)
}

function Assert-Equal($Expected, $Actual) {
    if ($null -eq $Expected -and $Actual -eq '') { return }  # .NET may expose an unset variable as an empty string.
    if ($Expected -cne $Actual) { throw "Expected [$Expected], got [$Actual]" }
}

function Test-Case([string]$Name, [scriptblock]$Body) {
    & $Body
    Write-Host "PASS $Name"
    $script:passed++
}

function Get-TestStatement($Ast, [string]$Pattern) {
    $found = @($Ast.EndBlock.Statements | Where-Object { $_.Extent.Text -cmatch $Pattern })
    if ($found.Count -ne 1) { throw "Expected one statement matching [$Pattern], found $($found.Count)" }
    [scriptblock]::Create($found[0].Extent.Text)
}

$launch = Read-ScriptAst 'launch.ps1'
$launcher = Read-ScriptAst 'launcher.ps1'
$setup = Read-ScriptAst 'setup.ps1'
$Bin = Join-Path $LauncherRoot 'bin'
. (Join-Path $Bin 'gamesettings.ps1')
. (Get-TestFunction $setup 'Get-SystemStatus')
. (Get-TestFunction $setup 'Start-MemoryRead')
. (Get-TestFunction $setup 'Receive-MemoryRead')
. (Get-TestFunction $launch 'Set-ControllerAndMfgEnvironment')
. (Get-TestFunction $launch 'Set-EnvIni')
. (Get-TestFunction $launcher 'Get-EnvLines')
. (Get-TestFunction $launcher 'Test-MfgUnlockerAvailable')

# Evaluate the launcher's option schema and parsing statements without starting the game.
$script:readOptions = [scriptblock]::Create(($launch.Extent.Text -creplace '(?s)^.*?(\$opt = @\{\}.*?)(?=\r?\nfunction Read-PresetSnapshot).*$', '$1'))
$script:schema = $launch.FindAll({
    param($node)
    $node -is [AssignmentStatementAst] -and $node.Left -is [VariableExpressionAst] -and
    $node.Left.VariablePath.UserPath -in 'spec', 'gone'
}, $false) | ForEach-Object { [scriptblock]::Create($_.Extent.Text) }

function Read-TestOptions([string]$ini) {
    foreach ($define in $script:schema) { . $define }
    . $script:readOptions
    @{ Values = $opt; Explicit = $fromIni }
}

$script:passed = 0
$runtimeOn = @('LARP_RT_OWN_COMPACTION', 'LARP_TABLE_MEMO', 'LARP_BUDGET_ZERO_AT_CLOSE',
    'LARP_PLANE_MAIN_HEAP', 'LARP_W4_GUEST_READ_FAST', 'LARP_W4_STAGE_ELIDE', 'LARP_W4_PLACED_SRV_CACHE')
$runtimeOff = @('LARP_DEEP_BARRIERS', 'LARP_COPY_MEMO', 'LARP_DESC_WAIT_ON_ADDR', 'LARP_SENDPREP')
$runtimeKeys = $runtimeOn + $runtimeOff + @('LARP_DISCARD_ZERO')
$envNames = @(
    'LARP_W6_INPUT', 'LARP_W6_lower', 'LARP_W6_REMOVE', 'LARP_HAPTICS_GAIN_DB',
    'LARP_DS_TRIGGER_STRENGTH', 'LARP_DS_TRIGGERS', 'LARP_DS_HAPTICS',
    'LARP_DS_TRIGGER_RUMBLE', 'LARP_DS_LIGHTBAR', 'LARP_MFG_UNLOCKER',
    'LARP_FLM3', 'LARP_SL_BUFFERS', 'LARP_FG_BACKEND', 'LARP_FRAME_WARP', 'LARP_FRAME_WARP_BACKEND',
    'LARP_DISPLAY_MODE', 'LARP_RESOLUTION',
    'LARP_RR_RT_BLEND', 'LARP_RR_HIT_DISTANCE', 'LARP_AUDIO_DEVICE_MS',
    'LARP_AUDIO_PRIORITY', 'LARP_SUBRENDER_WORKERS', 'LARP_SKIP_PIPELINES',
    'LARP_VIGNETTE', 'LARP_HDR_VIGNETTE'
) + $runtimeKeys
$saved = @{}
$temp = Join-Path ([IO.Path]::GetTempPath()) ('larp-launch-' + [guid]::NewGuid())
$null = New-Item -ItemType Directory -Path $temp
try {
    foreach ($name in $envNames) {
        $saved[$name] = [Environment]::GetEnvironmentVariable($name)
        [Environment]::SetEnvironmentVariable($name, $null)
    }
    $envIni = Join-Path $temp 'env.ini'
    $optsIni = Join-Path $temp 'options.ini'
    $bundled = Join-Path $LauncherRoot 'options.ini'

    Test-Case 'env.ini accepts ASCII I under tr-TR and rejects non-ASCII names' {
        $thread = [Threading.Thread]::CurrentThread
        $culture = $thread.CurrentCulture
        $uiCulture = $thread.CurrentUICulture
        try {
            $thread.CurrentCulture = [Globalization.CultureInfo]::GetCultureInfo('tr-TR')
            $thread.CurrentUICulture = $thread.CurrentCulture
            $env:LARP_W6_REMOVE = 'old'
            $nonAscii = 'LARP_W6_' + [char]0x0131
            [IO.File]::WriteAllLines($envIni, @(
                'LARP_W6_INPUT = on # comment', 'LARP_W6_lower = kept',
                'LARP_W6_REMOVE =', "$nonAscii = rejected"
            ))
            Set-EnvIni $envIni
            Assert-Equal 'on' $env:LARP_W6_INPUT
            Assert-Equal 'kept' $env:LARP_W6_lower
            Assert-Equal $null $env:LARP_W6_REMOVE
            Assert-Equal $null ([Environment]::GetEnvironmentVariable($nonAscii))
            $envBox = @{ Text = 'LARP_W6_INPUT = on # comment' }
            $preview = Get-EnvLines
            Assert-Equal 'LARP_W6_INPUT' $preview[0][0]
            Assert-Equal 'on' $preview[0][1]
        } finally {
            $thread.CurrentCulture = $culture
            $thread.CurrentUICulture = $uiCulture
        }
    }

    Test-Case 'system checks default on, off keeps the logged speed without warnings' {
        Assert-Equal 'on' (Read-TestOptions $bundled).Values.system_checks
        [IO.File]::WriteAllText($optsIni, '')
        Assert-Equal 'on' (Read-TestOptions $optsIni).Values.system_checks
        [IO.File]::WriteAllText($optsIni, 'system_checks = off')
        $checks = (Read-TestOptions $optsIni).Values.system_checks
        Assert-Equal 'off' $checks
        $card = @{ Name = 'NVIDIA GeForce'; DriverVersion = '31.0.15.5186' }
        $dimm = @{ FormFactor = 8; SMBIOSMemoryType = 34; ConfiguredClockSpeed = 4800; Speed = 6000 }
        $result = Get-SystemStatus $card $dimm $checks
        Assert-Equal 0 $result.Warnings.Count
        Assert-Equal 4800 $result.Speed
        Assert-Equal 2 (Get-SystemStatus $card $dimm 'on').Warnings.Count
        Assert-Equal $true ($launcher.Extent.Text.Contains("Add-Choice 'system_checks' 'Driver & XMP/EXPO check'"))
    }

    Test-Case 'NVIDIA driver branch uses the last five WDDM digits' {
        $card = @{ Name = 'NVIDIA GeForce'; DriverDate = [datetime]::Today }
        foreach ($v in '551.86', '31.0.15.5186') {
            $card.DriverVersion = $v
            $result = Get-SystemStatus $card @() 'on'
            Assert-Equal 1 $result.Warnings.Count
            Assert-Equal $true $result.Warnings[0].Contains('551.86')
        }
        foreach ($v in '572.00', '576.52', '621.47', '32.0.15.7216', '32.0.15.7652', '32.0.16.2147') {
            $card.DriverVersion = $v
            Assert-Equal 0 (Get-SystemStatus $card @() 'on').Warnings.Count
        }
    }

    Test-Case 'driver age applies to discrete adapters only after 180 days' {
        foreach ($name in 'NVIDIA GeForce', 'AMD Radeon RX 7900 XT', 'Intel(R) Arc(TM) A770 Graphics') {
            $card = @{ Name = $name; DriverVersion = '621.47'; DriverDate = [datetime]::Today.AddDays(-180) }
            Assert-Equal 0 (Get-SystemStatus $card @() 'on').Warnings.Count
            $card.DriverDate = [datetime]::Today.AddDays(-181)
            Assert-Equal 1 (Get-SystemStatus $card @() 'on').Warnings.Count
            $card.DriverDate = $card.DriverDate.ToString('yyyyMMddHHmmss') + '.000000+000'
            Assert-Equal 1 (Get-SystemStatus $card @() 'on').Warnings.Count
            $card.DriverDate = 'unknown'
            Assert-Equal 0 (Get-SystemStatus $card @() 'on').Warnings.Count
        }
        foreach ($name in 'Intel(R) UHD Graphics', 'Intel(R) Arc(TM) Graphics', 'AMD Radeon 780M Graphics') {
            $card = @{ Name = $name; DriverDate = [datetime]::Today.AddDays(-500) }
            Assert-Equal 0 (Get-SystemStatus $card @() 'on').Warnings.Count
        }
    }

    Test-Case 'desktop DDR thresholds, rated SODIMM and soldered or unknown memory' {
        foreach ($row in @(
            @(8,34,4800,4800,1), @(8,34,6000,6000,0), @(8,26,2400,2400,1), @(8,26,3600,3600,0),
            @(8,0,4800,4800,1), @(8,0,2133,2133,1), @(8,34,5200,6000,1), @(8,34,0,6000,0),
            @(12,34,4800,6000,1), @(12,34,4800,4800,0), @(8,35,4800,6400,0), @(12,30,2133,3200,0),
            @(13,34,4800,6000,0), @(0,0,4800,6000,0)
        )) {
            $dimm = @{ FormFactor = $row[0]; SMBIOSMemoryType = $row[1]; ConfiguredClockSpeed = $row[2]; Speed = $row[3] }
            $result = Get-SystemStatus @() @($dimm, $dimm) 'on'
            Assert-Equal $row[4] $result.Warnings.Count
            if ($row[4]) { Assert-Equal $true $result.Warnings[0].Contains('XMP/EXPO/DOCP') }
        }
    }

    Test-Case 'startup console and system.log warn together, speed logged even with checks off' {
        $logBlock = Get-TestStatement $launch '(?s)^if \(\$onLinux\).*?Receive-MemoryRead'
        $onLinux = $false
        $logs = $temp
        $exe = Join-Path $temp 'larp.exe'
        function Get-Gpus { [pscustomobject]@{ Name = 'NVIDIA GeForce'; DriverVersion = '31.0.15.5186' } }
        function Get-CimInstance($ClassName) {
            if ($ClassName -eq 'Win32_Processor') { return @{ Name = 'CPU' } }
            @{ TotalVisibleMemorySize = 32MB; TotalVirtualMemorySize = 48MB }
        }
        function Receive-MemoryRead { @{ ConfiguredClockSpeed = 4800; Speed = 6000; FormFactor = 8; SMBIOSMemoryType = 34 } }
        foreach ($checks in 'on','off') {
            $opt = @{ system_checks = $checks }
            $console = @(& $logBlock 6>&1 | ForEach-Object { "$_" })
            $lines = Get-Content (Join-Path $temp 'system.log')
            $count = if ($checks -eq 'on') { 2 } else { 0 }
            Assert-Equal $count @($console -match '^WARNING:').Count
            Assert-Equal $count @($lines -match '^WARNING:').Count
            Assert-Equal 1 @($lines -match '^ram:.*GB \(4800 MT/s\)').Count
        }
    }

    Test-Case 'Diagnostics starts disabled without a query, toggles warnings and clears the Setup notice' {
        . (Get-TestFunction $launcher 'Update-SystemNotice')
        function Get-Choice { $selected }
        function Start-MemoryRead { $script:reads++ }
        $script:reads = 0
        $script:setupText = 'Setup'
        $systemAdapters = @(@{ Name = 'NVIDIA GeForce'; DriverVersion = '31.0.15.5186' })
        $systemNotice = @{}
        $setupHint = @{}
        $selected = 'off'
        Update-SystemNotice
        Assert-Equal 0 $script:reads
        Assert-Equal '' $systemNotice.Text
        $selected = 'on'
        Update-SystemNotice
        Assert-Equal 1 $script:reads
        Assert-Equal $true $systemNotice.Text.Contains('551.86')
        Assert-Equal $systemNotice.Text $setupHint.Text
        $selected = 'off'
        Update-SystemNotice
        Assert-Equal '' $systemNotice.Text
        Assert-Equal 'Setup' $setupHint.Text
    }

    Test-Case 'missing memory provider cannot stop launch' {
        $result = Get-SystemStatus @() @() 'on'
        Assert-Equal 0 $result.Warnings.Count
        Assert-Equal $null $result.Speed
        if (-not (Get-Command Get-CimInstance -ErrorAction SilentlyContinue)) {
            $read = Start-MemoryRead
            Assert-Equal $true ([bool]$read)
            Assert-Equal 0 @(Receive-MemoryRead $read 2000).Count
        }
    }

    Test-Case 'haptics defaults and packaged options both launch at +20 dB' {
        foreach ($file in @($optsIni, $bundled)) {
            $options = Read-TestOptions $file
            Set-ControllerAndMfgEnvironment $options.Values $options.Explicit
            Assert-Equal '20' $env:LARP_HAPTICS_GAIN_DB
        }
    }

    Test-Case 'explicit controller options reach the engine' {
        [IO.File]::WriteAllLines($optsIni, @(
            'ds_haptics_gain = 8', 'ds_trigger_strength = WEAK', 'ds_triggers = off',
            'ds_haptics = off', 'ds_lightbar = red', 'ds_trigger_rumble = wall'
        ))
        $options = Read-TestOptions $optsIni
        Set-ControllerAndMfgEnvironment $options.Values $options.Explicit
        Assert-Equal '8' $env:LARP_HAPTICS_GAIN_DB
        Assert-Equal 'weak' $env:LARP_DS_TRIGGER_STRENGTH
        Assert-Equal '0' $env:LARP_DS_TRIGGERS
        Assert-Equal '0' $env:LARP_DS_HAPTICS
        Assert-Equal 'red' $env:LARP_DS_LIGHTBAR
        Assert-Equal 'wall' $env:LARP_DS_TRIGGER_RUMBLE
    }

    Test-Case 'MFG on and explicit off set the child environment' {
        foreach ($setting in @(@('on', '1'), @('off', '0'))) {
            [IO.File]::WriteAllText($optsIni, ('mfg_unlocker = ' + $setting[0]))
            $options = Read-TestOptions $optsIni
            Set-ControllerAndMfgEnvironment $options.Values $options.Explicit
            Assert-Equal $setting[1] $env:LARP_MFG_UNLOCKER
        }
        $env:LARP_MFG_UNLOCKER = '1'
        $options = Read-TestOptions $bundled
        Set-ControllerAndMfgEnvironment $options.Values $options.Explicit
        Assert-Equal '1' $env:LARP_MFG_UNLOCKER
    }

    Test-Case 'env.ini has final precedence over launcher choices' {
        [IO.File]::WriteAllLines($envIni, @('LARP_HAPTICS_GAIN_DB = 12', 'LARP_DS_TRIGGER_STRENGTH =', 'LARP_MFG_UNLOCKER = 0'))
        Set-EnvIni $envIni
        Assert-Equal '12' $env:LARP_HAPTICS_GAIN_DB
        Assert-Equal $null $env:LARP_DS_TRIGGER_STRENGTH
        Assert-Equal '0' $env:LARP_MFG_UNLOCKER
    }

    Test-Case 'depth of field defaults to on and only off skips the two pipelines' {
        $applyDof = Get-TestStatement $launch '^if \(\$opt\[''depth_of_field''\]'
        foreach ($line in @('', 'depth_of_field = on', 'depth_of_field = off')) {
            [IO.File]::WriteAllText($optsIni, $line)
            $opt = (Read-TestOptions $optsIni).Values
            . $applyDof
            if ($line -like '*off') {
                Assert-Equal '456f02b52910aabc,03c01507703d7449' $env:LARP_SKIP_PIPELINES
            } else {
                Assert-Equal 'on' $opt.depth_of_field
                Assert-Equal $null $env:LARP_SKIP_PIPELINES
            }
        }
        Assert-Equal $true ($launch.Extent.Text.IndexOf($applyDof.ToString()) -lt $launch.Extent.Text.IndexOf('Set-EnvIni (Join-Path'))
        [IO.File]::WriteAllText($envIni, 'LARP_SKIP_PIPELINES = 0123456789abcdef')
        Set-EnvIni $envIni
        Assert-Equal '0123456789abcdef' $env:LARP_SKIP_PIPELINES
        [IO.File]::WriteAllText($envIni, 'LARP_SKIP_PIPELINES =')
        Set-EnvIni $envIni
        Assert-Equal $null $env:LARP_SKIP_PIPELINES
    }

    Test-Case 'only depth of field moves out of the hidden Game controls' {
        $text = $launcher.Extent.Text
        $game = $text.IndexOf("New-Page 'Game'")
        $start = $text.IndexOf('Start-Group', $game)
        $stop = $text.IndexOf('Set-GroupVisible (Stop-Group) $false', $start)
        $reset = $text.IndexOf('$script:y = $script:deadY', $stop)
        $effects = $text.IndexOf("Add-Heading 'Effects'", $reset)
        $rt = $text.IndexOf("Add-Heading 'Ray tracing'", $game)
        Assert-Equal $true ($effects -gt $reset -and $effects -lt $rt)
        $hidden = @('lumasharpen','vibrance','aim_vignette','lens_flare','letterbox','dark_edges','screen_overlay')
        foreach ($key in $hidden + @('depth_of_field', 'vignette')) {
            $choice = "Add-Choice '$key'"
            $at = $text.IndexOf($choice)
            Assert-Equal $at $text.LastIndexOf($choice)
            if ($key -in 'depth_of_field', 'vignette') {
                Assert-Equal $true ($at -gt $effects -and $at -lt $rt)
                if ($key -eq 'vignette') {
                    Assert-Equal $true ($at -gt $text.IndexOf("Add-Choice 'depth_of_field'"))
                } else {
                    Assert-Equal $true ($text.Substring($at, $rt - $at).Contains("'on' 'Off skips"))
                }
            } else {
                Assert-Equal $true ($at -gt $start -and $at -lt $stop)
            }
        }
    }

    Test-Case 'screen vignette defaults on and exports both overrides only when off' {
        $apply = Get-TestStatement $launch '(?s)^if \(\$opt\[.vignette.\]'
        try {
            foreach ($line in @('', 'vignette = on', 'vignette = off')) {
                [IO.File]::WriteAllText($optsIni, $line)
                $opt = (Read-TestOptions $optsIni).Values
                . $apply
                $expected = if ($line -eq 'vignette = off') { '0' } else { $null }
                Assert-Equal $expected $env:LARP_VIGNETTE
                Assert-Equal $expected $env:LARP_HDR_VIGNETTE
            }
            $env:LARP_HDR_VIGNETTE = '0.25'
            . $apply
            Assert-Equal '0.25' $env:LARP_HDR_VIGNETTE
        } finally {
            Remove-Item Env:LARP_VIGNETTE, Env:LARP_HDR_VIGNETTE -ErrorAction SilentlyContinue
        }
    }

    Test-Case 'launcher keeps the UTF-8 BOM' {
        $bytes = [IO.File]::ReadAllBytes((Join-Path $Bin 'launcher.ps1'))
        Assert-Equal 'EF-BB-BF' ([BitConverter]::ToString($bytes, 0, 3))
        $strictUtf8 = [Text.UTF8Encoding]::new($true, $true)
        $null = $strictUtf8.GetString($bytes)
    }

    Test-Case 'RTX 40 wizard accepts the built-in MFG unlock without a proxy' {
        Assert-Equal $true (Test-MfgUnlockerAvailable 'NVIDIA GeForce RTX 4070 SUPER' $temp)
        Assert-Equal $false (Test-MfgUnlockerAvailable 'NVIDIA GeForce RTX 3080' $temp)
        $mfg = Join-Path $temp 'mfg'
        $null = New-Item -ItemType Directory -Path $mfg
        $null = New-Item -ItemType File -Path (Join-Path $mfg 'MFGUnlocker.dll')
        Assert-Equal $true (Test-MfgUnlockerAvailable 'NVIDIA GeForce RTX 3080' $temp)
        Assert-Equal $false (Test-MfgUnlockerAvailable 'NVIDIA GeForce RTX 5090' $temp)
    }

    Test-Case 'controller UI exposes trigger strength and omits unavailable speaker controls' {
        $choices = $launcher.FindAll({
            param($node)
            $node -is [CommandAst] -and $node.GetCommandName() -eq 'Add-Choice'
        }, $true) | ForEach-Object { $_.CommandElements[1].Value }
        Assert-Equal $true ($choices -contains 'ds_trigger_strength')
        foreach ($name in @('ds_speaker', 'ds_speaker_gain', 'ds_police_radio')) {
            Assert-Equal $false ($choices -contains $name)
        }
    }

    Test-Case 'every $dsLabels key has a matching Add-Choice control and no dead mod calls remain' {
        $choices = $launcher.FindAll({
            param($node)
            $node -is [CommandAst] -and $node.GetCommandName() -eq 'Add-Choice'
        }, $true) | ForEach-Object { $_.CommandElements[1].Value }
        $dsHash = $launcher.Find({
            param($node)
            $node -is [AssignmentStatementAst] -and $node.Left -is [VariableExpressionAst] -and $node.Left.VariablePath.UserPath -eq 'dsLabels'
        }, $true)
        Assert-Equal $true ($null -ne $dsHash)
        $dsKeys = [regex]::Matches($dsHash.Extent.Text, '(?m)^\s*([a-z0-9_]+)\s*=') | ForEach-Object { $_.Groups[1].Value }
        Assert-Equal $true ($dsKeys.Count -gt 0)
        foreach ($k in $dsKeys) {
            Assert-Equal $true ($choices -contains $k)
        }
        foreach ($dead in @('Sync-BbcBoxes', 'New-BuiltinModCard', 'New-ModCard', 'Get-ViseMods')) {
            Assert-Equal $false ($launcher.Extent.Text.Contains($dead))
        }
    }

    Test-Case 'Default and XSX disable extra sharpening, Experimental RT, and live rt_ultra overrides' {
        . (Get-TestFunction $launch 'Read-PresetSnapshot')
        foreach ($profile in @('Default', 'XSX')) {
            $preset = Read-PresetSnapshot (Join-Path $LauncherRoot "bin/presets/launcher/$profile.ini")
            Assert-Equal $true ($preset.Lines -ccontains 'upscaler_sharpening = off')
            Assert-Equal $true ($preset.Lines -ccontains 'launcher.rt_experimental = off')
            Assert-Equal $true ($preset.Lines -ccontains 'launcher.rt_ultra = off')
            Assert-Equal $true ($preset.Lines -ccontains 'launcher.dlss_preset = k')
            Assert-Equal $true ($preset.Lines -ccontains 'upscaler_mode = quality')
        }
        $seriesS = Read-PresetSnapshot (Join-Path $LauncherRoot 'bin/presets/launcher/Series S.ini')
        Assert-Equal $true ($seriesS.Lines -ccontains 'launcher.rt_ultra = off')
        Assert-Equal $true ($seriesS.Lines -ccontains 'launcher.dlss_preset = k')
        Assert-Equal $true ($seriesS.Lines -ccontains 'upscaler_mode = balanced')
        $highEnd = Read-PresetSnapshot (Join-Path $LauncherRoot 'bin/presets/launcher/High End PC.ini')
        foreach ($expected in @(
            'launcher.rt_ultra = off',
            'launcher.rr_rt_blend = off',
            'rr_preset = default',
            'world_height_shadow_quality = default',
            'taa = default',
            'gamma = default'
        )) {
            Assert-Equal $true ($highEnd.Lines -ccontains $expected)
        }
        $defaults = Read-TestOptions $optsIni
        Assert-Equal 'off' $defaults.Values['rt_ultra']
        $packaged = Read-TestOptions $bundled
        Assert-Equal 'off' $packaged.Values['rt_ultra']
        Assert-Equal 'k' $packaged.Values['dlss_preset']
    }

    Test-Case 'Skodar backend remains selectable separately from the Streamline toggle' {
        $frameGenerator = (Get-TestStatement $launcher "^Add-MakerPick 'frame_generator'.*'skodar'").ToString()
        $streamlineRow = (Get-TestStatement $launcher "^Add-Choice 'streamline'").ToString()
        Assert-Equal $true ($frameGenerator -cmatch "'skodar'")
        Assert-Equal $true ($streamlineRow -cmatch "'on'" -and $streamlineRow -cmatch "'off'")
        . (Get-TestFunction $launcher 'Update-StreamlineRow')
        $choices = [ordered]@{ streamline = @{ Enabled = $true } }
        $gameChoices = [ordered]@{ frame_generator = $null }
        function Get-GameChoice($Name) { $generator }
        $generator = 'skodar'
        Update-StreamlineRow
        Assert-Equal $false $choices.streamline.Enabled
        $generator = 'dlss'
        Update-StreamlineRow
        Assert-Equal $true $choices.streamline.Enabled
    }

    Test-Case 'launcher leaves CPU compatibility to the executable and handles 0x4E4F4350 and Zen 5 SIGILL backstop' {
        Assert-Equal $false ($launch.Extent.Text.Contains('Test-Znver5BuildCompatibility'))
        Assert-Equal $false ($launch.Extent.Text.Contains('LARP_SKIP_CPU_CHECK'))
        $cpuExit = Get-TestStatement $launch 'if \(\$p\.ExitCode -eq 0x4E4F4350'
        $exe = 'C:\larp\bin\larp-znver5.exe'
        $p = @{ ExitCode = 0 }
        Assert-Equal 0 (@(& $cpuExit 6>&1).Count)
        $p.ExitCode = 0x4E4F4350
        $message = (& $cpuExit 6>&1 | Out-String)
        Assert-Equal $true ($message.Contains('x86-64-v3') -and $message.Contains('bin\larp.exe'))
        $p.ExitCode = -1073741795
        $sigillMsg = (& $cpuExit 6>&1 | Out-String)
        Assert-Equal $true ($sigillMsg.Contains('LARP_CPU_VARIANT') -and $sigillMsg.Contains('bin\larp.exe'))
        $exe = 'C:\larp\bin\larp.exe'
        $p.ExitCode = 0x4E4F4350
        $v3Msg = (& $cpuExit 6>&1 | Out-String)
        Assert-Equal $true ($v3Msg.Contains('AVX2') -and -not $v3Msg.Contains('bin\larp.exe'))
        $p.ExitCode = -1073741795
        Assert-Equal 0 (@(& $cpuExit 6>&1).Count)
        $exit = Get-TestStatement $launch '^exit \$p\.ExitCode$'
        Assert-Equal 'exit $p.ExitCode' $exit.ToString()
    }

    Test-Case 'launcher scripts carry a UTF-8 BOM' {
        foreach ($name in 'launcher.ps1', 'launch.ps1', 'gamesettings.ps1', 'setup.ps1') {
            $bytes = [IO.File]::ReadAllBytes((Join-Path $Bin $name))
            Assert-Equal 'EF-BB-BF' ([BitConverter]::ToString($bytes, 0, 3))
        }
    }

    Test-Case 'an upgrade backs up player files and keeps the live versions' {
        . (Get-TestFunction $launcher 'Backup-UpdatedSettings')
        . (Get-TestFunction $launcher 'Merge-NewBindings')
        $root = Join-Path $temp 'upgrade'
        $sourceBin = $Bin
        $Bin = Join-Path $root 'bin'
        New-Item -ItemType Directory -Force $Bin | Out-Null
        Copy-Item (Join-Path $sourceBin 'presets') $Bin -Recurse
        [IO.File]::WriteAllText((Join-Path $Bin 'version.json'), '{"version":"v0.5.0-experimental"}')
        $lastBuildFile = Join-Path $root 'last-build.txt'
        [IO.File]::WriteAllText($lastBuildFile, 'v0.4.1')
        $guideDone = Join-Path $root 'guide.done'
        $ini = Join-Path $root 'options.ini'; $envFile = Join-Path $root 'env.ini'
        $state = Join-Path $root 'launcher.ini'; $bindFile = Join-Path $root 'bindings.ini'
        $gameIni = Get-GameSettingsPath $root
        New-Item -ItemType Directory -Force (Split-Path -Parent $gameIni) | Out-Null
        $live = @($ini, $envFile, $state, $gameIni, (Join-Path $root 'mods.ini'), (Join-Path $root 'hdr-calibration.ini'))
        foreach ($file in $live) { [IO.File]::WriteAllText($file, "user value for $([IO.Path]::GetFileName($file))") }
        Backup-UpdatedSettings
        Backup-UpdatedSettings
        Assert-Equal 'v0.5.0-experimental' (Get-Content -LiteralPath $lastBuildFile)
        $backups = @(Get-ChildItem -Directory (Join-Path $root 'settings-backup'))
        Assert-Equal 1 $backups.Count
        foreach ($file in $live) {
            $name = [IO.Path]::GetFileName($file)
            $backupName = if ($file -eq $gameIni) { 'game-settings.ini' } else { $name }
            Assert-Equal "user value for $name" ([IO.File]::ReadAllText($file))
            Assert-Equal "user value for $name" ([IO.File]::ReadAllText((Join-Path $backups[0].FullName $backupName)))
        }
        Assert-Equal $false ($launcher.Extent.Text.Contains('Invoke-UpdateReset'))
        Assert-Equal $true ($launcher.Extent.Text.Contains("Set-GameChoice 'frame_rate' '60'"))
        Assert-Equal $true ($launcher.Extent.Text.Contains("Set-GameChoice 'desired_fps' '30'"))
    }

    Test-Case 'shortcut profiles apply to the template once per profile and hash' {
        $gameIni = Join-Path $temp 'profile-settings.ini'
        Copy-Item -LiteralPath (Get-GameSettingsTemplate) -Destination $gameIni
        [IO.File]::AppendAllLines($gameIni, [string[]]@('; my note', 'resolution = 1920x1080', 'borderless = off'))
        $settings = [ordered]@{ resolution = '3840x2160'; borderless = 'on'; upscaler = 'dlss-rr'; upscaler_mode = 'quality' }
        Apply-ProfileGameSettings $gameIni $settings 'High End PC hash1'
        $readValues = { (Read-GameSettingsFile $gameIni) | Where-Object Key -in $settings.Keys | Select-Object -Last 4 }
        $actual = & $readValues
        Assert-Equal 'dlss-rr' ($actual | Where-Object Key -eq 'upscaler').Value
        Assert-Equal '1920x1080' ($actual | Where-Object Key -eq 'resolution').Value
        Assert-Equal 'off' ($actual | Where-Object Key -eq 'borderless').Value
        Write-GameSettings $gameIni ([ordered]@{ upscaler_mode = 'balanced'; frame_rate = '240' })
        $edited = [IO.File]::ReadAllText($gameIni)
        Apply-ProfileGameSettings $gameIni $settings 'High End PC hash1'
        Assert-Equal $edited ([IO.File]::ReadAllText($gameIni))
        Apply-ProfileGameSettings $gameIni $settings 'High End PC hash2'
        Assert-Equal 'quality' ((& $readValues) | Where-Object Key -eq 'upscaler_mode').Value
        $settings['upscaler'] = 'dlss'
        Apply-ProfileGameSettings $gameIni $settings 'XSX hash3'
        Assert-Equal 'dlss' ((& $readValues) | Where-Object Key -eq 'upscaler').Value
        Assert-Equal 'XSX hash3' (Get-ProfileMarker $gameIni)
        Assert-Equal $true ([IO.File]::ReadAllLines($gameIni) -ccontains '; my note')
        $profile = Get-TestStatement $launch '^if \(\$Profile\)'
        Assert-Equal $true ($profile.ToString().Contains('Apply-ProfileGameSettings $gameIniPath $profGame'))
    }

    Test-Case 'a plain launch seeds missing keys and preserves explicit defaults' {
        $gameIniPath = Join-Path $temp 'plain-launch.ini'
        [IO.File]::WriteAllLines($gameIniPath, @('[picture]', 'borderless = off'))
        $tool = $false
        $Profile = ''
        $plainLaunch = Get-TestStatement $launch '^if \(-not \$tool -and -not \$Profile\)'
        . $plainLaunch
        $actual = [IO.File]::ReadAllLines($gameIniPath)
        foreach ($line in 'frame_rate = 60', 'desired_fps = 30', 'upscaler_mode = balanced', 'borderless = off') {
            Assert-Equal $true ($actual -ccontains $line)
        }
        [IO.File]::WriteAllLines($gameIniPath, @('[picture]', 'frame_rate = default # comment', 'desired_fps = default', 'upscaler_mode = default'))
        $explicitDefaults = [IO.File]::ReadAllText($gameIniPath)
        . $plainLaunch
        Assert-Equal $explicitDefaults ([IO.File]::ReadAllText($gameIniPath))
        Write-GameSettings $gameIniPath ([ordered]@{ frame_rate = 'unlimited'; desired_fps = '60'; upscaler_mode = 'native' })
        $changed = [IO.File]::ReadAllText($gameIniPath)
        . $plainLaunch
        Assert-Equal $changed ([IO.File]::ReadAllText($gameIniPath))
    }

    Test-Case 'bundled presets cap the game at 60 and High End PC keeps sun shadows and VRS safe' {
        foreach ($name in 'High End PC', 'XSX', 'Series S', 'Default') {
            $rows = [IO.File]::ReadAllLines((Join-Path (Join-Path $Bin 'presets/launcher') "$name.ini"))
            Assert-Equal $true ($rows -ccontains 'frame_rate = 60')
            Assert-Equal $true ($rows -ccontains 'desired_fps = 30')
            if ($name -eq 'High End PC') {
                Assert-Equal $true ($rows -ccontains 'directional_shadow_quality = medium')
                Assert-Equal $true ($rows -ccontains 'vrs_enabled = off')
            }
        }
    }

    Test-Case 'shader heap elevation follows the selected executable' {
        . (Get-TestFunction $setup 'Set-ShaderHeap')
        function Test-Nvidia { $true }
        function Get-WantedShaderHeapMb { 2048 }
        function Get-ShaderHeapMb([string]$ExePath) { 0 }
        function Start-Process($FilePath, $ArgumentList, $Verb, [switch]$Wait, [switch]$PassThru) {
            $script:shaderHeapArgs = $ArgumentList -join ' '
            @{ ExitCode = 0 }
        }
        $SetupBin = Join-Path $temp 'heap-bin'
        New-Item -ItemType Directory -Force $SetupBin | Out-Null
        New-Item -ItemType File (Join-Path $SetupBin 'larp-znver5.exe') | Out-Null
        [void](Set-ShaderHeap -Yes -ExePath (Join-Path $SetupBin 'larp.exe'))
        Assert-Equal 'nv-profile --mb 2048' $script:shaderHeapArgs
        [void](Set-ShaderHeap -Yes -ExePath (Join-Path $SetupBin 'larp-znver5.exe'))
        Assert-Equal 'nv-profile --mb 2048 --exe larp-znver5.exe' $script:shaderHeapArgs
    }

    Test-Case 'monitor resolution is passed to the child without writing settings' {
        $gameIniPath = Join-Path $temp 'monitor-settings.ini'
        [IO.File]::WriteAllText($gameIniPath, 'resolution = 1920x1080')
        $resolution = '3840x2160'
        . (Get-TestStatement $launch '^if \(\$resolution -ne ''default''\)')
        Assert-Equal '3840x2160' $env:LARP_RESOLUTION
        Assert-Equal 'resolution = 1920x1080' ([IO.File]::ReadAllText($gameIniPath))
    }

    Test-Case 'borderless from legacy options or the launcher reaches the child' {
        $gameIniPath = Join-Path $temp 'display-settings.ini'
        [IO.File]::WriteAllLines($gameIniPath, @('[picture]', 'borderless = default', 'frame_rate = 120'))
        [IO.File]::WriteAllLines($optsIni, @('borderless = off', 'borderless = borderless # keep this note', 'frame_rate = 60'))
        Assert-Equal 3 @(Move-OptionsToGame $optsIni $gameIniPath).Count
        Assert-Equal 0 @(Move-OptionsToGame $optsIni $gameIniPath).Count
        $opt = (Read-TestOptions $optsIni).Values
        . (Get-TestStatement $launch '^\$displayMode =')
        . (Get-TestStatement $launch '^if \(\$displayMode\)')
        Assert-Equal 'borderless' $env:LARP_DISPLAY_MODE
        Assert-Equal $true (([IO.File]::ReadAllLines($gameIniPath)) -ccontains 'frame_rate = 120')
        Assert-Equal $true (([IO.File]::ReadAllLines($optsIni)) -ccontains 'borderless = menu # keep this note')
        Write-GameSettings $gameIniPath ([ordered]@{ borderless = 'off' })
        Assert-Equal 'windowed' (Get-LaunchDisplayMode $gameIniPath $opt)
        Assert-Equal 'borderless' (Get-LaunchDisplayMode (Join-Path $temp 'absent-settings.ini') @{ display_mode = 'borderless' })
    }

    Test-Case 'Streamline discovery looks for the packaged runtime and checks the FG plugins' {
        . (Get-TestFunction $setup 'Test-Streamline')
        $SetupBin = Join-Path $temp 'runtime'
        $runtime = Join-Path $SetupBin 'streamline'
        New-Item -ItemType Directory -Force $runtime | Out-Null
        foreach ($file in 'sl.interposer.dll', 'sl.common.dll', 'sl.dlss_g.dll', 'sl.reflex.dll', 'sl.pcl.dll') {
            [IO.File]::WriteAllText((Join-Path $runtime $file), '')
        }
        Assert-Equal $true (Test-Streamline)
        Remove-Item -LiteralPath (Join-Path $runtime 'sl.dlss_g.dll')
        Assert-Equal $false (Test-Streamline)
    }

    Test-Case 'frame warp defaults off and selects native multi frame generation only when enabled' {
        $resolve = Get-TestStatement $launch '^\$warp ='
        $apply = Get-TestStatement $launch '^if \(\$warp -ne'
        $route = Get-TestStatement $launch '^if \(\$env:LARP_FRAME_WARP -in'
        $xess = $false
        $gameFg = 'dlss'
        foreach ($value in 'off', 'on') {
            [IO.File]::WriteAllText($optsIni, "frame_warp = $value")
            $options = Read-TestOptions $optsIni
            $opt = $options.Values; $fromIni = $options.Explicit
            . $resolve; . $apply; . $route
            if ($value -eq 'on') {
                Assert-Equal 'on' $env:LARP_FRAME_WARP
                Assert-Equal 'native' $env:LARP_FRAME_WARP_BACKEND
                Assert-Equal 'native' $env:LARP_FG_BACKEND
            } else {
                Assert-Equal $null $env:LARP_FRAME_WARP
                Assert-Equal 'streamline' $env:LARP_FG_BACKEND
            }
        }
        Remove-Item Env:LARP_FRAME_WARP, Env:LARP_FG_BACKEND
        $gameFg = 'skodar'
        . $route
        Assert-Equal $null $env:LARP_FG_BACKEND
        Assert-Equal 'off' (Read-TestOptions $bundled).Values.frame_warp
        Assert-Equal $true ($launcher.Extent.Text.Contains("Add-Choice 'frame_warp' 'Reflex 2 Frame Warp'"))
    }

    Test-Case 'runtime switches use the shipping defaults and allow shell and env.ini overrides' {
        . (Get-TestStatement $launch '^\$runtimeDefaults =')
        Assert-Equal $runtimeKeys.Count $runtimeDefaults.Count
        $reset = Get-TestStatement $launch '^Get-ChildItem env:LARP_\*'
        $apply = Get-TestStatement $launch '^foreach \(\$key in \$runtimeDefaults\.Keys\)'
        # Limit the reset to the variables saved by this test.
        function Get-ChildItem { $runtimeKeys | ForEach-Object { Get-Item "env:$_" } }
        . $apply
        Assert-Equal 'pooled' $env:LARP_DISCARD_ZERO
        $env:LARP_DISCARD_ZERO = 'off'
        foreach ($name in $runtimeOn) {
            Assert-Equal '1' ([Environment]::GetEnvironmentVariable($name))
            [Environment]::SetEnvironmentVariable($name, '0')
        }
        foreach ($name in $runtimeOff) {
            Assert-Equal '0' ([Environment]::GetEnvironmentVariable($name))
            [Environment]::SetEnvironmentVariable($name, '1')
        }
        . $reset
        . $apply
        Assert-Equal 'off' $env:LARP_DISCARD_ZERO
        foreach ($name in $runtimeOn) { Assert-Equal '0' ([Environment]::GetEnvironmentVariable($name)) }
        foreach ($name in $runtimeOff) { Assert-Equal '1' ([Environment]::GetEnvironmentVariable($name)) }
        [IO.File]::WriteAllText($envIni, 'LARP_W4_STAGE_ELIDE = 1')
        Set-EnvIni $envIni
        Assert-Equal '1' $env:LARP_W4_STAGE_ELIDE
    }

    Test-Case 'updater and both save imports recognize Zen 5 and standard builds' {
        . (Get-TestFunction (Read-ScriptAst 'updater.ps1') 'Get-GameProcesses')
        $saves = Read-ScriptAst 'saves.ps1'
        function Get-CimInstance($ClassName, $Filter) {
            if ($ClassName -eq 'Win32_Process' -and $Filter.Contains("Name='$($process.Name)'")) { $process }
        }
        foreach ($exe in 'larp.exe', 'larp-znver5.exe', 'larp-diag.exe', 'larp-bench.exe') {
            $process = [pscustomobject]@{ Name = $exe; CommandLine = "$exe run" }
            Assert-Equal $exe (Get-GameProcesses).Name
            foreach ($import in 'Import-LarpSaves', 'Import-LarpSaveSlots') {
                # Evaluate just the running-game check, before any save I/O.
                $fn = $saves.Find({ param($n) $n -is [FunctionDefinitionAst] -and $n.Name -eq $import }, $false)
                $guard = [scriptblock]::Create($fn.Body.EndBlock.Statements[0].Extent.Text)
                $process.CommandLine = "$exe run"
                $message = try { & $guard } catch { $_.Exception.Message }
                Assert-Equal 'the game is running: close it, then import' $message
                $process.CommandLine = "$exe hdr-view"
                & $guard
            }
        }
    }

    Test-Case 'all 12 packaged launcher scripts parse cleanly' {
        $scripts = @(Get-ChildItem (Join-Path $LauncherRoot 'bin') -Filter '*.ps1' -File)
        Assert-Equal 12 $scripts.Count
        foreach ($file in $scripts) { $null = Read-ScriptAst $file.Name }
    }

    Test-Case 'Resolve-SubrenderWorkers protects 6-core CPUs and keeps 8 workers on 16T+' {
        . (Get-TestFunction $launch 'Resolve-SubrenderWorkers')
        foreach ($pair in @(@(0, '5'), @(6, '5'), @(8, '5'), @(12, '5'), @(13, '6'), @(15, '6'), @(16, '8'), @(24, '8'), @(32, '8'))) {
            Assert-Equal $pair[1] (Resolve-SubrenderWorkers $pair[0] 'on')
        }
        Assert-Equal '8' (Resolve-SubrenderWorkers 12 'off')
    }

    Test-Case 'Resolve-AudioDeviceMs parses aliases, numeric values, and clamps at 200 ms' {
        . (Get-TestFunction $launch 'Resolve-AudioDeviceMs')
        foreach ($pair in @(@('default', ''), @('off', ''), @('0', ''), @('low', '40'), @('medium', '80'), @('high', '120'), @('40', '40'), @('80', '80'), @('120', '120'), @('500', '200'))) {
            Assert-Equal $pair[1] (Resolve-AudioDeviceMs $pair[0])
        }
        [IO.File]::WriteAllLines($optsIni, @('audio_buffer = medium'))
        $o = Read-TestOptions $optsIni
        Assert-Equal 'medium' $o.Values['audio_buffer']
    }

    Test-Case 'rr_rt_blend = auto defaults to filtered denoiser (does not export LARP_RR_RT_BLEND=0)' {
        $rrBlock = Get-TestStatement $launch 'if \(\$curUpscaler -eq ''dlss-rr''\)'
        $curUpscaler = 'dlss-rr'
        foreach ($val in @('auto', 'off')) {
            [Environment]::SetEnvironmentVariable('LARP_RR_RT_BLEND', $null)
            [Environment]::SetEnvironmentVariable('LARP_RR_HIT_DISTANCE', $null)
            $opt = @{ rr_rt_blend = $val }
            . $rrBlock
            Assert-Equal '1' $env:LARP_RR_HIT_DISTANCE
            Assert-Equal $null $env:LARP_RR_RT_BLEND
        }
        foreach ($val in @('0', '0.5')) {
            [Environment]::SetEnvironmentVariable('LARP_RR_RT_BLEND', $null)
            $opt = @{ rr_rt_blend = $val }
            . $rrBlock
            Assert-Equal $val $env:LARP_RR_RT_BLEND
        }
    }

    Test-Case 'Experimental shader cache is isolated to cache-w5-experimental in launch.ps1 and tracks.ps1' {
        $cacheStmt = Get-TestStatement $launch '^\$env:LARP_CACHE_DIR = Join-Path \$here'
        Assert-Equal $true ($cacheStmt.ToString().Contains('cache-w5-experimental'))
        $tracks = Read-ScriptAst 'tracks.ps1'
        . (Get-TestFunction $tracks 'Get-SharedCache')
        $dir, $why = Get-SharedCache $temp
        Assert-Equal (Join-Path $temp 'cache-w5-experimental') $dir
        Assert-Equal $true ($why.Contains('cache-w5-experimental'))
    }
} finally {
    foreach ($name in $saved.Keys) { [Environment]::SetEnvironmentVariable($name, $saved[$name]) }
    Remove-Item -LiteralPath $temp -Recurse -Force
}

Write-Host "$passed launcher tests passed"
