# Copies the wiki/ folder into your GitHub wiki repo and pushes. Author: Arinde Maurice
# 1) On GitHub: repo > Settings > enable Wiki, create the first page once (so the .wiki repo exists).
param([string]$Repo = "https://github.com/arindemaurice/raina.wiki.git")
$tmp = Join-Path $env:TEMP "raina-wiki"
Remove-Item $tmp -Recurse -Force -ErrorAction SilentlyContinue
git clone $Repo $tmp
Copy-Item (Join-Path (Split-Path -Parent $PSScriptRoot) "wiki\*") $tmp -Recurse -Force
Push-Location $tmp
git add -A; git commit -m "Update RAINA wiki"; git push
Pop-Location
