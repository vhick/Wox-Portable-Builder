$ErrorActionPreference='Stop'
# Execute the package in isolated runner directories; never test on a real host profile.
# This is a startup/storage/relocation test, NOT a graceful-exit or functional UI test.
$r=Get-Content work/record.json -Raw | ConvertFrom-Json
$root=(Resolve-Path work).Path
$fake=Join-Path $root 'smoke-host'; New-Item -ItemType Directory -Path $fake | Out-Null
$home=Join-Path $fake 'profile'; New-Item -ItemType Directory -Path "$home/.wox" -Force | Out-Null
Set-Content "$home/.wox/vl-host-sentinel.txt" 'unrelated host data' -NoNewline
$env:USERPROFILE=$home
$env:HOME=$home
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
function Start-And-Check([string]$entry,[string]$binary,[string]$user){
  $binary=[IO.Path]::GetFullPath($binary)
  try{
    $p=Start-Process -FilePath $entry -WorkingDirectory (Split-Path $entry) -PassThru
    $ok=$false
    for($i=0;$i -lt 45;$i++){
      Start-Sleep -Seconds 2
      $db=@(Get-ChildItem "$user/profile" -Recurse -File -Filter '*.db' -ErrorAction SilentlyContinue)
      if((@(Get-ChildItem "$user/machine/log" -File -Filter "*.log" -ErrorAction SilentlyContinue).Count -gt 0) -and $db.Count -and @(Get-CimInstance Win32_Process | Where-Object ExecutablePath -eq $binary).Count){$ok=$true;break}
    }
    if(!$ok){throw 'Runtime smoke failed: missing log/database or no live process; inspect diagnostic logs'}
    if(@(Get-ChildItem "$home/.wox" -Force).Count -ne 1 -or (Get-Content "$home/.wox/vl-host-sentinel.txt" -Raw) -ne 'unrelated host data'){throw 'Unexpected host .wox changes'}
  }finally{Stop-Owned $binary}
}
function Registry-Snapshot {
  $result=@()
  foreach($key in @('HKCU\Software\Classes\wox','HKCU\Software\Classes\.wox')){
    $result+=@(& reg.exe query $key /s 2>$null)
  }
  return ($result -join "`n")
}
$registryBefore=Registry-Snapshot
$roots=@(Get-ChildItem work/stage -Directory)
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
