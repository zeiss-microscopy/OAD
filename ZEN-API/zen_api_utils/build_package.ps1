<#
.SYNOPSIS
Build and validate the zen_api_utils wheel and source distribution.

.DESCRIPTION
Uses Python from the active environment, which must have build, twine and packaging installed.
Even when run locally in the omezarr environment, python -m build creates an
isolated build environment and downloads Hatchling into it.

Without BuildIndexUrl, pip uses its configured package sources. HTTP 401 from a
private feed is an authentication failure, not evidence that Hatchling is missing
or that the wrong Python environment is active. Repair the feed authentication
or explicitly select PyPI where your package-source policy permits it.

.PARAMETER IncludeExperimental
Also build zen_api_utils_experimental. Disabled by default; its version remains
independent and both dependency directions are validated before building.

.PARAMETER BuildIndexUrl
Optional HTTPS package index URL without embedded credentials. Temporarily
bypasses pip configuration files and extra indexes during build and validation.
The original environment settings are restored on success or failure; pip
configuration files and installed project packages are not changed.

.EXAMPLE
.\zen_api_utils\build_package.ps1
Build from OAD's ZEN-API directory using the active environment and configured feed.

.EXAMPLE
.\zen_api_utils\build_package.ps1 -IncludeExperimental
Explicitly include the unsupported experimental XML editor; use at your own risk.

.EXAMPLE
.\zen_api_utils\build_package.ps1 -BuildIndexUrl https://pypi.org/simple
Build using public PyPI instead of a private feed that returns HTTP 401.
This override is opt-in; omitting it continues to use the configured feed.
#>
[CmdletBinding()]
param(
    [uri]$BuildIndexUrl,
    [switch]$IncludeExperimental = $false
)

$ErrorActionPreference = "Stop"
$PSNativeCommandUseErrorActionPreference = $false

$packageRoot = $PSScriptRoot
$distPath = Join-Path $packageRoot "dist"

if ($BuildIndexUrl -and (-not $BuildIndexUrl.IsAbsoluteUri -or
    $BuildIndexUrl.Scheme -ne 'https' -or $BuildIndexUrl.UserInfo)) {
    throw "BuildIndexUrl must be an absolute HTTPS URL without embedded credentials."
}

function Invoke-Python {
    param(
        [Parameter(Mandatory = $true)]
        [string[]]$Arguments
    )

    & python @Arguments | Out-Host
    if ($LASTEXITCODE -ne 0) {
        throw "Python command failed with exit code ${LASTEXITCODE}: python $($Arguments -join ' ')"
    }
}

Invoke-Python @("-c", "import build, twine, packaging")

$originalPipSettings = @{}
Push-Location $packageRoot
try {
    if ($BuildIndexUrl) {
        foreach ($name in @('PIP_CONFIG_FILE', 'PIP_INDEX_URL', 'PIP_EXTRA_INDEX_URL')) {
            $originalPipSettings[$name] = [Environment]::GetEnvironmentVariable($name, 'Process')
        }
        $env:PIP_CONFIG_FILE = if ([IO.Path]::DirectorySeparatorChar -eq '\') { 'nul' } else { '/dev/null' }
        $env:PIP_INDEX_URL = $BuildIndexUrl.AbsoluteUri
        $env:PIP_EXTRA_INDEX_URL = $null
    }
    $builder = Join-Path (Split-Path $packageRoot -Parent) "packaging/build_utils_packages.py"
    $buildArguments = @($builder, "--utils-path", $packageRoot)
    if ($IncludeExperimental) {
        $buildArguments += "--include-experimental"
    }
    Invoke-Python $buildArguments
}
finally {
    foreach ($name in $originalPipSettings.Keys) {
        if ($null -eq $originalPipSettings[$name]) {
            [Environment]::SetEnvironmentVariable($name, [NullString]::Value, 'Process')
        }
        else {
            [Environment]::SetEnvironmentVariable($name, $originalPipSettings[$name], 'Process')
        }
    }
    Pop-Location
}

Write-Host "Distributions created in $distPath"
if ($IncludeExperimental) {
    Write-Host "Experimental distributions created in zen_api_utils_experimental/dist"
}
Get-ChildItem -Path $distPath -File | Select-Object -ExpandProperty Name