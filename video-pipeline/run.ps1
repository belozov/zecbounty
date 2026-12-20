# ZecBounty demo video pipeline (Windows PowerShell, from anywhere):
#   powershell -ExecutionPolicy Bypass -File video-pipeline\run.ps1 [-SkipTts] [-SkipRecord]
# 1. ElevenLabs narration  2. Playwright 1920x1080 recording + events.json  3. Remotion render -> final_demo.mp4
param([switch]$SkipTts, [switch]$SkipRecord)
$ErrorActionPreference = "Stop"
$Here = $PSScriptRoot
$Root = Split-Path $Here -Parent
$Py = Join-Path $Root ".venv\Scripts\python.exe"
$Out = Join-Path $Here "out"
$Pub = Join-Path $Here "remotion\public"
function Check($what) { if ($LASTEXITCODE -ne 0) { throw "$what failed (exit $LASTEXITCODE)" } }

& $Py -m pip install -q mutagen httpx; Check "pip install"

if (-not $SkipTts) {
  Write-Host "== 1/4 Narration (ElevenLabs)"
  & $Py (Join-Path $Here "tts.py"); Check "ElevenLabs narration"
}

if (-not $SkipRecord) {
  Write-Host "== 2/4 Site"
  $up = $false
  try { $h = Invoke-RestMethod http://127.0.0.1:3010/api/health -TimeoutSec 3; $up = ($h.mode -eq "fixture" -and $h.worker) } catch {}
  if (-not $up) {
    Start-Process -WindowStyle Minimized -FilePath $Py -ArgumentList "scripts\win.py","dev" -WorkingDirectory $Root `
      -RedirectStandardOutput (Join-Path $Out "dev.log") -RedirectStandardError (Join-Path $Out "dev.err")
    for ($i = 0; $i -lt 90 -and -not $up; $i++) {
      Start-Sleep 2
      try { $h = Invoke-RestMethod http://127.0.0.1:3010/api/health -TimeoutSec 3; $up = ($h.mode -eq "fixture" -and $h.worker) } catch {}
    }
  }
  if (-not $up) { throw "ZecBounty simulation is not reachable on http://127.0.0.1:3010" }

  Write-Host "== 3/4 Recording 1920x1080"
  Push-Location (Join-Path $Root "frontend")
  $env:ZB_PIPE_OUT = $Out
  npx playwright install ffmpeg | Out-Null
  npx playwright test -c pipeline.config.ts; $code = $LASTEXITCODE
  Pop-Location
  if ($code -ne 0) { throw "Playwright recording failed (exit $code)" }
}

Write-Host "== 4/4 Remotion render"
New-Item -ItemType Directory -Force (Join-Path $Pub "audio") | Out-Null
Copy-Item (Join-Path $Out "recording.webm") (Join-Path $Pub "recording.webm") -Force
Copy-Item (Join-Path $Out "events.json") (Join-Path $Pub "events.json") -Force
Copy-Item (Join-Path $Out "audio\*.mp3") (Join-Path $Pub "audio") -Force
Push-Location (Join-Path $Here "remotion")
if (-not (Test-Path node_modules)) { npm ci --no-audit --no-fund; if ($LASTEXITCODE -ne 0) { Pop-Location; throw "npm ci failed" } }
npx remotion render src/index.ts Demo ..\final_demo.mp4 --codec h264 --crf 18; $code = $LASTEXITCODE
Pop-Location
if ($code -ne 0) { throw "Remotion render failed (exit $code)" }
Write-Host "Done: $(Join-Path $Here 'final_demo.mp4')"
