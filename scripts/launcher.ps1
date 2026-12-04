$ErrorActionPreference='Stop'
$PSNativeCommandUseErrorActionPreference=$true
Add-Type -AssemblyName System.Drawing
$files=@(Get-ChildItem work/upstream/release -Filter '*.exe' | Where-Object Name -Match '^wox[-_.].*(windows|win).*(amd64|x64).*\.exe$')
if($files.Count -ne 1){throw 'Unable to discover Wox binary'}
$icon=[System.Drawing.Icon]::ExtractAssociatedIcon($files[0].FullName)
if(!$icon){throw 'Missing upstream application icon'}
$work=(Resolve-Path work).Path
$stream=[System.IO.File]::Create("$work/appicon.ico")
try{$icon.Save($stream)}finally{$stream.Dispose()}
foreach($n in 16,32,128){
  $bmp=New-Object System.Drawing.Bitmap($n,$n)
  $g=[System.Drawing.Graphics]::FromImage($bmp)
  try{$g.Clear([System.Drawing.Color]::Transparent); $g.DrawIcon($icon,[System.Drawing.Rectangle]::new(0,0,$n,$n)); $bmp.Save("$work/appicon_$n.png",[System.Drawing.Imaging.ImageFormat]::Png)}finally{$g.Dispose();$bmp.Dispose()}
}
$icon.Dispose()
Copy-Item launcher/main.go work/main.go
Set-Content work/launcher.rc '1 ICON "appicon.ico"' -Encoding ascii
Push-Location work
try{
  windres --input launcher.rc --output launcher.syso --output-format coff
  $env:GOOS='windows'; $env:GOARCH='amd64'; $env:CGO_ENABLED='0'; $env:GO111MODULE='off'
  # File-list builds do not include .syso; use package directory instead.
  go build -trimpath -ldflags '-H windowsgui' -o WoxPortable.exe .
}finally{Pop-Location}
