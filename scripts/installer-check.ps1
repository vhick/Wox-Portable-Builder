param([Parameter(Mandatory)][string]$Installer,[Parameter(Mandatory)][string]$ExpectedSha,[Parameter(Mandatory)][string]$AppId)
$ErrorActionPreference='Stop'
if($AppId -ne 'WoxPortable.vl'){throw "Installer AppID mismatch: $AppId"}
if(!(Test-Path -LiteralPath $Installer -PathType Leaf) -or $Installer -notlike '*.paf.exe'){throw 'Missing PAF installer'}
if((Get-FileHash -LiteralPath $Installer -Algorithm SHA256).Hash -ne $ExpectedSha){throw 'Installer digest mismatch'}
# Shared package builder already validates embedded payload/provenance; do not pretend this tests installation.
Write-Host 'Shared builder installer checksum and independent identity confirmed. Manual installation/upgrade is still required.'
