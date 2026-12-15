# SPDX-License-Identifier: Apache-2.0
[CmdletBinding()]
param(
    [ValidateSet('heartbeat', 'hello', 'blinky', 'colorbars', 'widgets', 'benchmark', 'all')]
    [string]$Sample = 'heartbeat',
    [switch]$Pristine,
    [switch]$Run,
    [switch]$Twister,
    [string]$PsramHelper
)

$ErrorActionPreference = 'Stop'
if ($Twister -and ($Run -or $Pristine -or $PSBoundParameters.ContainsKey('Sample'))) {
    throw 'Use -Twister by itself for a build-only check of the four base samples.'
}
if ($Run -and $Sample -eq 'all') { throw 'Choose only one sample for -Run.' }
if ($PsramHelper -and !$Run) { throw '-PsramHelper requires -Run.' }
if ($PsramHelper) { $PsramHelper = (Resolve-Path -LiteralPath $PsramHelper).Path }
$workspace = Split-Path $PSScriptRoot -Parent
$deps = Join-Path $workspace '.deps'
$venv = Join-Path $deps 'env'
$saved = @{}
foreach ($key in 'Path','VIRTUAL_ENV','ZEPHYR_BASE','ZEPHYR_TOOLCHAIN_VARIANT','CROSS_COMPILE','PYTHONUTF8') {
    $saved[$key] = [Environment]::GetEnvironmentVariable($key)
}

function Find-LumiTool([string]$Name, [string]$Pattern) {
    $tool = Get-Command "$Name.exe" -CommandType Application -ErrorAction SilentlyContinue |
        Select-Object -First 1
    if ($tool) { return $tool.Source }
    $file = Get-Item -Path $Pattern -ErrorAction SilentlyContinue |
        Sort-Object FullName -Descending | Select-Object -First 1
    if (!$file) { throw "Cannot find $Name. See firmware/README.md." }
    return $file.FullName
}

Push-Location $workspace
try {
    $env:Path = "$venv/Scripts;$env:Path"
    $env:VIRTUAL_ENV = $venv
    $env:PYTHONUTF8 = '1'
    $env:ZEPHYR_BASE = "$deps/zephyr".Replace('\','/')
    if (!(Test-Path "$venv/Scripts/west.exe") -or !(Test-Path "$env:ZEPHYR_BASE/VERSION")) {
        throw 'Missing workspace dependencies. Run firmware/setup.ps1 first.'
    }

    $cmake = Find-LumiTool cmake 'C:/Espressif/tools/cmake/*/bin/cmake.exe'
    $ninja = Find-LumiTool ninja 'C:/Espressif/tools/ninja/*/ninja.exe'
    $env:Path = "$(Split-Path $cmake);$(Split-Path $ninja);$env:Path"
    if (!$env:CROSS_COMPILE) {
        $gcc = Find-LumiTool riscv32-esp-elf-gcc 'C:/Espressif/tools/riscv32-esp-elf/*/riscv32-esp-elf/bin/riscv32-esp-elf-gcc.exe'
        $env:CROSS_COMPILE = $gcc.Substring(0, $gcc.Length - 'gcc.exe'.Length)
    }
    $env:CROSS_COMPILE = $env:CROSS_COMPILE.Replace('\','/')
    $env:ZEPHYR_TOOLCHAIN_VARIANT = 'cross-compile'

    $samples = [ordered]@{
        heartbeat = 'firmware/apps/heartbeat'
        hello = '.deps/zephyr/samples/hello_world'
        blinky = '.deps/zephyr/samples/basic/blinky'
        colorbars = 'firmware/apps/colorbars'
    }
    if ($Twister) {
        $options = @('.deps/zephyr/scripts/twister','-p','luminano_f101','-b',
                     '--short-build-path','-j','3','-O','firmware/build/check')
        foreach ($path in $samples.Values) { $options += @('-T',$path) }
        & "$venv/Scripts/python.exe" @options
        if ($LASTEXITCODE) { throw 'Twister build check failed.' }
        return
    }
    $demos = @('widgets','benchmark')
    foreach ($name in $demos) { $samples[$name] = '.deps/zephyr/samples/modules/lvgl/demos' }
    foreach ($name in $samples.Keys) {
        if ($Sample -ne 'all' -and $Sample -ne $name) { continue }
        $output = "firmware/build/$name"
        $options = @('build','-b','luminano_f101','-d',$output,$samples[$name])
        $isDemo = $name -in $demos
        $screen = $isDemo -or $name -eq 'colorbars'
        if ($screen) {
            $shields = @('kmyc_d101_a1')
            $conf = @()
            if ($isDemo) {
                if (!(Test-Path "$deps/lvgl/zephyr/module.yml") -or !(Test-Path $samples[$name])) {
                    throw 'Run firmware/setup.ps1 to fetch the LVGL module and example.'
                }
                $shields += 'kmyc_t101_gt9271'
                foreach ($part in 'lvgl',$name) {
                    $conf += "$PSScriptRoot/config/$part.conf".Replace('\','/')
                }
            }
            # Passing these west options on every build forces CMake to reconfigure.
            $cache = Join-Path $output 'CMakeCache.txt'
            $cached = if (Test-Path -LiteralPath $cache) { Get-Content -LiteralPath $cache }
            if ($Pristine -or "SHIELD:STRING=$($shields -join ';')" -notin $cached -or
                ($isDemo -and !($cached -match ('^EXTRA_CONF_FILE:[^=]+=' + [regex]::Escape(($conf -join ';')) + '$')))) {
                foreach ($shield in $shields) { $options += @('--shield',$shield) }
                foreach ($file in $conf) { $options += @('--extra-conf',$file) }
            }
        }
        if ($Pristine) { $options += @('-p','always') }
        & "$venv/Scripts/west.exe" @options
        if ($LASTEXITCODE) { throw "Build failed for $name" }
        $verify = @('firmware/tools/ram.py', "$output/zephyr")
        if ($screen) { $verify += @('--shield','kmyc_d101_a1') }
        if ($isDemo) { $verify += @('--demo',$name) }
        if ($Run) {
            $xfel = Join-Path $deps 'xfel-windows-v1.4.0/xfel.exe'
            if (!(Test-Path -LiteralPath $xfel)) { throw 'Run firmware/setup.ps1 to install xfel 1.4.0.' }
            $verify += @('--run','--xfel',$xfel)
            if ($PsramHelper) { $verify += @('--helper',$PsramHelper) }
        }
        & "$venv/Scripts/python.exe" @verify
        if ($LASTEXITCODE) { throw "Image check or FEL operation failed for $name" }
    }
} finally {
    Pop-Location
    foreach ($key in $saved.Keys) {
        if ($null -eq $saved[$key]) {
            Remove-Item -LiteralPath "Env:$key" -ErrorAction SilentlyContinue
        } else {
            [Environment]::SetEnvironmentVariable($key, $saved[$key])
        }
    }
}
