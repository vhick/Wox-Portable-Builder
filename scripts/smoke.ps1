param([switch]$PreflightOnly)
$ErrorActionPreference='Stop'
# Execute the package in isolated runner directories; never test on a real host profile.
# This is a startup/storage/relocation test, NOT a graceful-exit or functional UI test.
$r=Get-Content work/record.json -Raw | ConvertFrom-Json
$root=(Resolve-Path work).Path
$fake=Join-Path $root $(if($PreflightOnly){'smoke-preflight-host'}else{'smoke-host'}); New-Item -ItemType Directory -Path $fake | Out-Null
$smokeProfile=Join-Path $fake 'profile'; New-Item -ItemType Directory -Path "$smokeProfile/.wox" -Force | Out-Null
Set-Content "$smokeProfile/.wox/vl-host-sentinel.txt" 'unrelated host data' -NoNewline
$env:USERPROFILE=$smokeProfile
$env:HOME=$smokeProfile
$env:APPDATA=Join-Path $fake 'Roaming'; $env:LOCALAPPDATA=Join-Path $fake 'Local'
$env:TEMP=Join-Path $fake 'Temp'; $env:TMP=$env:TEMP
foreach($d in @($env:APPDATA,$env:LOCALAPPDATA,$env:TEMP)){New-Item -ItemType Directory -Path $d -Force | Out-Null}
Remove-Item Env:WOX_TEST_DATA_DIR,Env:WOX_TEST_USER_DIR -ErrorAction SilentlyContinue
function Stop-Owned([string]$exe){
  # Bootstrap and supervisor may share the exact executable path. Never kill by name alone.
  for($i=0;$i -lt 6;$i++){
    $owned=@(Get-CimInstance Win32_Process | Where-Object { $_.ExecutablePath -eq $exe })
    if(!$owned.Count){break}
    foreach($p in $owned){Stop-Process -Id $p.ProcessId -Force -ErrorAction SilentlyContinue}
    Start-Sleep -Seconds 1
  }
  if(@(Get-CimInstance Win32_Process | Where-Object ExecutablePath -eq $exe).Count){throw 'Wox process still running'}
}
# The shared resolver contract has two early control files (v2.5.2 onward).
# Select by the checked-out source, not the release number. Older builds retain their test.
$locationSource=Join-Path $root 'upstream/wox.core/util/location.go'
$requireControlFiles=(Test-Path -LiteralPath $locationSource) -and [bool](Select-String -LiteralPath $locationSource -SimpleMatch 'func ResolveAppControlTokenPath()' -Quiet)
function Start-And-Check([string]$entry,[string]$binary,[string]$user){
  $binary=[IO.Path]::GetFullPath($binary)
  try{
    if($requireControlFiles){
      # Remove only stale control files in the isolated smoke copy, never in the staged package or real profile.
      foreach($name in @('wox.lock','wox.control.token')){
        $control=Join-Path $user "machine/$name"
        if(Test-Path -LiteralPath $control -PathType Leaf){Remove-Item -LiteralPath $control -Force}
      }
    }
    $p=Start-Process -FilePath $entry -WorkingDirectory (Split-Path $entry) -PassThru
    $ok=$false
    for($i=0;$i -lt 45;$i++){
      Start-Sleep -Seconds 2
      $db=@(Get-ChildItem "$user/profile" -Recurse -File -Filter '*.db' -ErrorAction SilentlyContinue)
      $controlReady=$true
      if($requireControlFiles){
        foreach($name in @('wox.lock','wox.control.token')){
          $control=Get-Item -LiteralPath (Join-Path $user "machine/$name") -ErrorAction SilentlyContinue
          if(!$control -or $control.PSIsContainer -or $control.Length -le 0){$controlReady=$false}
        }
      }
      if($controlReady -and (@(Get-ChildItem "$user/machine/log" -File -Filter "*.log" -ErrorAction SilentlyContinue).Count -gt 0) -and $db.Count -and @(Get-CimInstance Win32_Process | Where-Object ExecutablePath -eq $binary).Count){$ok=$true;break}
    }
    if(!$ok){
      $logCount=@(Get-ChildItem "$user/machine/log" -File -Filter '*.log' -ErrorAction SilentlyContinue).Count
      $processCount=@(Get-CimInstance Win32_Process | Where-Object ExecutablePath -eq $binary).Count
      Write-Host "Runtime smoke: logs=$logCount databases=$($db.Count) liveProcesses=$processCount controlReady=$controlReady path=$user"
      throw 'Runtime smoke failed: missing log/database or no live process; inspect diagnostic logs'
    }
    if(@(Get-ChildItem "$smokeProfile/.wox" -Force).Count -ne 1 -or (Get-Content "$smokeProfile/.wox/vl-host-sentinel.txt" -Raw) -ne 'unrelated host data'){throw 'Unexpected host .wox changes'}
  }finally{Stop-Owned $binary}
}
function Registry-Snapshot {
  $result=@()
  foreach($key in @('HKCU\Software\Classes\wox','HKCU\Software\Classes\.wox')){
    # Missing keys are normal; do not leave a spurious native exit code of 1.
    $providerPath=$key -replace '^HKCU\\','HKCU:\'
    if(Test-Path -LiteralPath $providerPath){
      $lines=@(& reg.exe query $key /s)
      if($LASTEXITCODE -ne 0){throw "Registry snapshot failed for $key (exit $LASTEXITCODE)"}
      $result+=$lines
    }else{$result+="ABSENT: $key"}
  }
  return ($result -join "`n")
}
$registryBefore=Registry-Snapshot
if($PreflightOnly){
  if($env:USERPROFILE -ne $smokeProfile -or $env:HOME -ne $smokeProfile -or
      (Get-Content "$smokeProfile/.wox/vl-host-sentinel.txt" -Raw) -ne 'unrelated host data'){
    throw 'Smoke preflight failed: isolated profile setup mismatch'
  }
  Write-Host 'PowerShell smoke preflight passed (isolated profile and registry snapshot; no application execution).'
  return
}
$roots=@(Get-ChildItem work/stage -Directory)
if(!$roots.Count){throw 'No staged packages to validate'}
foreach($pkg in $roots){
  $target=Join-Path $root ('smoke '+$pkg.Name); Copy-Item $pkg.FullName $target -Recurse
  $isPaf=$pkg.Name -eq 'WoxPortable.vl'
  $entryRel=if($isPaf){'WoxPortable.exe'}else{'Wox.exe'}
  $binRel=if($isPaf){'App/Wox/Wox.exe'}else{'Wox.exe'}
  $userRel=if($isPaf){'Data/User'}else{'User'}
  Start-And-Check (Join-Path $target $entryRel) (Join-Path $target $binRel) (Join-Path $target $userRel)
  $sentinel=Join-Path $target "$userRel/profile/vl-test/nested/empty"
  New-Item -ItemType Directory -Path $sentinel -Force | Out-Null
  Set-Content (Join-Path $target "$userRel/profile/vl-test/sentinel.txt") 'keep me'
  $new=Join-Path $root ('relocated '+$pkg.Name); Move-Item $target $new
  Start-And-Check (Join-Path $new $entryRel) (Join-Path $new $binRel) (Join-Path $new $userRel)
  if(!(Test-Path (Join-Path $new "$userRel/profile/vl-test/nested/empty")) -or !(Test-Path (Join-Path $new "$userRel/profile/vl-test/sentinel.txt"))){throw 'Data loss after relocation'}
}
if((Registry-Snapshot) -cne $registryBefore){throw 'Unexpected protocol registry change'}
Write-Host 'Startup, database presence, path relocation, sentinel file and empty directories passed. Forced stop only; no UI/installer claims.'
