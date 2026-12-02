param(
    [Parameter(Mandatory = $true, Position = 0)]
    [ValidateSet('link', 'unlink')]
    [string] $Action,
    [Parameter(Mandatory = $true, Position = 1)]
    [string] $Profile
)

$ErrorActionPreference = 'Stop'
$source = (Resolve-Path -LiteralPath (Join-Path $PSScriptRoot '../dhydro_qgis')).ProviderPath
$profileItem = Get-Item -LiteralPath $Profile
if (-not $profileItem.PSIsContainer) {
    throw "Expected an existing QGIS profile directory: $Profile"
}
$plugins = Join-Path $profileItem.FullName 'python/plugins'
$link = Join-Path $plugins 'dhydro_qgis'
$existing = Get-ChildItem -LiteralPath $plugins -Force -ErrorAction SilentlyContinue |
    Where-Object Name -eq 'dhydro_qgis'
if ($existing) {
    if ($existing.LinkType -ne 'Junction' -or
        $existing.FullName -ne $link -or
        [IO.Path]::GetFullPath([string]$existing.Target).TrimEnd('\') -ne $source.TrimEnd('\')) {
        throw "The plugin path is occupied by a directory or link from another installation: $link"
    }
    if ($Action -eq 'unlink') {
        [IO.Directory]::Delete($existing.FullName, $false)
        Write-Output "Unlinked $link"
    }
    else {
        Write-Output "Already linked: $link -> $source"
    }
}
elseif ($Action -eq 'link') {
    [void][IO.Directory]::CreateDirectory($plugins)
    [void](New-Item -Path $plugins -Name 'dhydro_qgis' -ItemType Junction -Target $source)
    Write-Output "Linked $link -> $source"
}
else {
    Write-Output "No editable plugin at $link"
}
