# SPDX-License-Identifier: Apache-2.0
# Keep dependencies next to the manifest repository and out of the user's PATH.
$ErrorActionPreference = 'Stop'

function Invoke-LumiSetup {
    param([string]$Program, [string[]]$Options)
    & $Program @Options
    if ($LASTEXITCODE) { throw "$Program exited with status $LASTEXITCODE" }
}

Push-Location (Split-Path $PSScriptRoot -Parent)
try {
    $python = '.deps/env/Scripts/python.exe'
    $west = '.deps/env/Scripts/west.exe'
    if (!(Test-Path $python)) {
        Invoke-LumiSetup python @('-m','venv','.deps/env')
    }
    Invoke-LumiSetup $python @('-m','pip','install','-r','firmware/requirements.txt')
    if (!(Test-Path 'C:/Espressif/tools/cmake/*/bin/cmake.exe') -and !(Get-Command cmake.exe -ErrorAction SilentlyContinue)) {
        Invoke-LumiSetup $python @('-m','pip','install','cmake==4.0.3')
    }
    if (!(Test-Path 'C:/Espressif/tools/ninja/*/ninja.exe') -and !(Get-Command ninja.exe -ErrorAction SilentlyContinue)) {
        Invoke-LumiSetup $python @('-m','pip','install','ninja')
    }
    if (!(Test-Path .west/config)) {
        Invoke-LumiSetup $west @('init','-l','firmware')
    }
    foreach ($project in 'zephyr','lvgl') {
        $pin = & $west list $project -f '{revision}'
        if ($LASTEXITCODE -or $pin -notmatch '^[0-9a-f]{40}$') { throw 'Check the west workspace manifest.' }
        if (!(Test-Path ".deps/$project/.git")) {
            Invoke-LumiSetup $west @('update','--narrow','--fetch-opt=--depth=1',$project)
        }
        $revision = git -C ".deps/$project" rev-parse HEAD
        if ($LASTEXITCODE -or $revision -ne $pin) {
            throw "Expected $project $pin. Review the existing checkout before running west update."
        }
        Write-Host "$project $revision ready."
    }
    if (!(Test-Path '.deps/zephyr/samples/modules/lvgl/demos/src/main.c')) {
        Invoke-LumiSetup git @('-C','.deps/zephyr','sparse-checkout','add','/samples/modules/lvgl/demos/')
    }

    $archive = '.deps/xfel-windows-v1.4.0.7z'
    $hash = 'f00c3ab96149ee63abe3e5f015a1f69aae9fdadf35e999cf110d1d5a36923fbc'
    if (!(Test-Path $archive) -or (Get-FileHash $archive).Hash -ne $hash) {
        $url = 'https://github.com/xboot/xfel/releases/download/v1.4.0/xfel-windows-v1.4.0.7z'
        Invoke-LumiSetup curl.exe @('-fL','--retry','3',$url,'-o',$archive)
    }
    if ((Get-FileHash $archive).Hash -ne $hash) { throw 'xfel SHA256 mismatch' }
    Invoke-LumiSetup tar.exe @('-xf',$archive,'-C','.deps')
    Write-Host "xfel ready. See README.md for the RISC-V compiler."
} finally {
    Pop-Location
}
