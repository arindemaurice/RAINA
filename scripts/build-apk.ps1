<#
.SYNOPSIS  Builds the RAINA Mobile Companion APK fully offline: aapt2 + javac + d8 + zipalign + apksigner.
.NOTES     Author: Arinde Maurice
#>
$ErrorActionPreference = "Stop"
$root = Split-Path -Parent $PSScriptRoot
$app  = Join-Path $root "apps\android_companion"
$sdk  = "$env:LOCALAPPDATA\Android\Sdk"
$bt   = Get-ChildItem "$sdk\build-tools" | Sort-Object Name -Descending | Select-Object -First 1
$plat = Get-ChildItem "$sdk\platforms" | Sort-Object Name -Descending | Select-Object -First 1
$jar  = Join-Path $plat.FullName "android.jar"
$jbr  = "C:\Program Files\Android\Android Studio\jbr\bin"
$out  = Join-Path $root "build\apk"
$dist = Join-Path $root "dist\android"
Remove-Item $out -Recurse -Force -ErrorAction SilentlyContinue
New-Item -ItemType Directory -Force "$out\res", "$out\classes", "$out\dex", "$app\assets", $dist | Out-Null

# Refresh all 9 crisp robot PNGs (Original RYNA poses + 3 surgical RAINA 3D cutouts) into APK assets/
$env:RAINA_ROOT = $root
python -c "
import os, pathlib
from PIL import Image
root = pathlib.Path(os.environ['RAINA_ROOT'])
ad = root / 'apps' / 'android_companion' / 'assets'
for n in ['photo_hover_pod', 'photo_bipedal', 'photo_analyst']:
    im = Image.open(root / 'robot' / 'appearance' / 'photo' / f'{n}.png').convert('RGBA')
    im.thumbnail((520, 520), Image.Resampling.LANCZOS)
    im.save(ad / f'{n}.png', optimize=True)
for n in ['raina_stand', 'raina_walk_a', 'raina_walk_b', 'raina_think', 'raina_sit', 'raina_sleep']:
    im = Image.open(root / 'robot' / 'appearance' / 'assets' / f'{n}.png').convert('RGBA')
    im.thumbnail((520, 520), Image.Resampling.LANCZOS)
    im.save(ad / f'{n}.png', optimize=True)
"

# App launcher icon
Copy-Item (Join-Path $app "res") $out -Recurse -Force
$env:AGY_ICON_SRC = Join-Path $root "robot\appearance\assets\raina_head.png"
python -c "import os, pathlib; from PIL import Image; im=Image.open(os.environ['AGY_ICON_SRC']).convert('RGBA'); im.thumbnail((192,192)); c=Image.new('RGBA',(192,192),(6,13,25,255)); c.paste(im,((192-im.width)//2,(192-im.height)//2),im); d=pathlib.Path(r'$out\res\mipmap-xxhdpi'); d.mkdir(parents=True,exist_ok=True); c.save(d/'ic_launcher.png')"

& "$($bt.FullName)\aapt2.exe" compile --dir "$out\res" -o "$out\res.zip"; if ($LASTEXITCODE) { throw "aapt2 compile" }
& "$($bt.FullName)\aapt2.exe" link -I $jar --manifest "$app\AndroidManifest.xml" -o "$out\base.apk" "$out\res.zip" `
   -A "$app\assets" --min-sdk-version 26 --target-sdk-version 34 --version-code 8 --version-name 1.1.0; if ($LASTEXITCODE) { throw "aapt2 link" }

$srcs = Get-ChildItem "$app\src" -Recurse -Filter *.java | ForEach-Object FullName
& "$jbr\javac.exe" --release 11 -encoding UTF-8 -classpath $jar -d "$out\classes" $srcs; if ($LASTEXITCODE) { throw "javac" }

$cls = Get-ChildItem "$out\classes" -Recurse -Filter *.class | ForEach-Object FullName
$env:JAVA_HOME = "C:\Program Files\Android\Android Studio\jbr"
& "$($bt.FullName)\d8.bat" --lib $jar --min-api 26 --output "$out\dex" $cls; if ($LASTEXITCODE) { throw "d8" }

python -c "import zipfile; z=zipfile.ZipFile(r'$out\base.apk','a',zipfile.ZIP_DEFLATED); z.write(r'$out\dex\classes.dex','classes.dex'); z.close()"
& "$($bt.FullName)\zipalign.exe" -f -p 4 "$out\base.apk" "$out\aligned.apk"; if ($LASTEXITCODE) { throw "zipalign" }

$ksDir = Join-Path $root "security\android"; New-Item -ItemType Directory -Force $ksDir | Out-Null
$ks = Join-Path $ksDir "raina-release.jks"
if (-not (Test-Path $ks)) {
  & "$jbr\keytool.exe" -genkeypair -keystore $ks -alias raina -keyalg RSA -keysize 2048 -validity 10000 `
    -storepass rainarelease -keypass rainarelease -dname "CN=Arinde Maurice, O=Arinde Maurice, OU=RAINA" | Out-Null
}
$apk100 = Join-Path $dist "RAINA-Mobile-1.0.0.apk"
$apk110 = Join-Path $dist "RAINA-Mobile-1.1.0.apk"
$apk050 = Join-Path $dist "RAINA-Mobile-0.5.0.apk"
& "$($bt.FullName)\apksigner.bat" sign --v1-signing-enabled true --v2-signing-enabled true --v3-signing-enabled true `
   --ks $ks --ks-key-alias raina --ks-pass pass:rainarelease --key-pass pass:rainarelease --out $apk110 "$out\aligned.apk"; if ($LASTEXITCODE) { throw "apksigner" }
& "$($bt.FullName)\apksigner.bat" verify --verbose $apk110
Copy-Item $apk110 $apk100 -Force
Copy-Item $apk110 $apk050 -Force
$h = (Get-FileHash $apk110 -Algorithm SHA256).Hash.ToLower()
@("$h  RAINA-Mobile-1.1.0.apk", "$h  RAINA-Mobile-1.0.0.apk", "$h  RAINA-Mobile-0.5.0.apk") | Set-Content (Join-Path $dist "SHA256SUMS.txt")
Get-Item $apk110, $apk100, $apk050 | Select-Object Name, @{n="MB";e={[math]::Round($_.Length/1MB,2)}}
