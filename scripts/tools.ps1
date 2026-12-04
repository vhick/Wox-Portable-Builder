$ErrorActionPreference='Stop'
$PSNativeCommandUseErrorActionPreference=$true
# Mirror upstream Windows CI. Do not run upstream release/signing jobs.
$r=Get-Content work/record.json -Raw | ConvertFrom-Json
if (!(Get-Command make -ErrorAction SilentlyContinue)) { choco install -y make --no-progress }
$msys='C:\msys64'
if (!(Test-Path "$msys\usr\bin\pacman.exe")) { throw 'MSYS2 runner contract changed' }
if (!(Test-Path "$msys\mingw32\bin\i686-w64-mingw32-gcc.exe")) {
  & "$msys\usr\bin\pacman.exe" -Sy --noconfirm --needed --disable-download-timeout mingw-w64-i686-gcc
}
if (!(Get-Command gcc -ErrorAction SilentlyContinue)) {
  if (!(Test-Path "$msys\mingw64\bin\gcc.exe")) { & "$msys\usr\bin\pacman.exe" -Sy --noconfirm --needed --disable-download-timeout mingw-w64-x86_64-gcc }
  "$msys\mingw64\bin" | Out-File $env:GITHUB_PATH -Append -Encoding utf8
  $env:PATH="$msys\mingw64\bin;$env:PATH"
}
$gcc=(Get-Command gcc).Source
if ((& gcc -dumpmachine) -notmatch '^x86_64.*mingw') { throw "Unexpected CGO compiler: $gcc" }
# setup-uv action's version is not the uv binary version. Use a reviewed uv binary pin.
$uvVersion='0.9.30'
python -m pip install --disable-pip-version-check "uv==$uvVersion"
$tools=[ordered]@{go=(& go version | Out-String).Trim(); node=(& node --version | Out-String).Trim(); pnpm=(& pnpm --version | Out-String).Trim(); python=(& python --version | Out-String).Trim(); uv=(& uv --version | Out-String).Trim(); dotnet=(& dotnet --version | Out-String).Trim(); gcc=(& gcc --version | Select-Object -First 1); gcc32=(& "$msys\mingw32\bin\i686-w64-mingw32-gcc.exe" --version | Select-Object -First 1); make=(& make --version | Select-Object -First 1); runner=$env:ImageVersion; gccSha256=(Get-FileHash $gcc -Algorithm SHA256).Hash}
$tools | ConvertTo-Json | Set-Content work/tools.json -Encoding utf8NoBOM
