param(
    [Parameter(Mandatory = $true)][string]$EpisodeDir,
    [Parameter(Mandatory = $true)][string]$OutPrefix,
    [int]$Concurrency = 4,
    # Native 9:16 chorus slices in seconds, e.g. "40-62,88-110" -> output\<OutPrefix>_Vertical_01.mp4, _02 ...
    [string]$VerticalSlices = "",
    # Skip the 16:9 Final/1080p/Douyin/preview renders (e.g. re-cut vertical slices on a finished episode)
    [switch]$SkipLandscape
)

$ErrorActionPreference = "Stop"
$inv = [System.Globalization.CultureInfo]::InvariantCulture
# Resolve before the script changes directory, so relative -EpisodeDir paths keep working.
$EpisodeDir = (Resolve-Path $EpisodeDir).Path
$engine = $PSScriptRoot
$timelineSrc = Join-Path $EpisodeDir "output\timeline.json"
$musicDir    = Join-Path $EpisodeDir "input\music"
$videosDir   = Join-Path $EpisodeDir "assets\videos"
$outDir      = Join-Path $EpisodeDir "output"

if (-not (Test-Path $timelineSrc)) { throw "Missing timeline.json: $timelineSrc" }
New-Item -ItemType Directory -Force -Path $outDir | Out-Null
$tl = Get-Content $timelineSrc -Raw -Encoding UTF8 | ConvertFrom-Json
$durationSec = [double]$tl.duration_sec

# 0. Parse & validate vertical slices up front (fail fast before any long render)
$slices = @()
if ($VerticalSlices.Trim()) {
    foreach ($part in ($VerticalSlices -split ",")) {
        $m = [regex]::Match($part, '^\s*(\d+(?:\.\d+)?)\s*-\s*(\d+(?:\.\d+)?)\s*$')
        if (-not $m.Success) { throw "Bad -VerticalSlices item '$part' (expected start-end seconds, e.g. 40-62)" }
        $s = [double]::Parse($m.Groups[1].Value, $inv)
        $e = [double]::Parse($m.Groups[2].Value, $inv)
        if ($e -le $s) { throw "Vertical slice '$part': end must be greater than start" }
        if ($e -gt $durationSec + 0.01) { throw "Vertical slice '$part' ends after the song ($durationSec s)" }
        $len = $e - $s
        if ($len -lt 15 -or $len -gt 30) { Write-Warning "Vertical slice '$part' is $([math]::Round($len,2)) s (Douyin chorus slices work best at 15-30 s)" }
        $slices += , @($s, [math]::Min($e, $durationSec))
    }
}

# 1. Sync episode timeline into shared Remotion engine
Copy-Item $timelineSrc (Join-Path $engine "src\timelineData.json") -Force

# 2. Point Junctions inside shared engine public/ to this episode's music & videos
$pubDir = Join-Path $engine "public"
New-Item -ItemType Directory -Force -Path $pubDir | Out-Null
foreach ($pair in @(@("music", $musicDir), @("videos", $videosDir))) {
    $linkPath = Join-Path $pubDir $pair[0]
    if (Test-Path $linkPath) { (Get-Item $linkPath).Delete() }
    New-Item -ItemType Junction -Path $linkPath -Target $pair[1] | Out-Null
}

# Master WAV (used for every final mux)
$wavName = if ($tl.audio_filename) { $tl.audio_filename } else { Split-Path $tl.audio_master -Leaf }
$wavPath = Join-Path $musicDir $wavName
if (-not (Test-Path $wavPath)) {
    $wavPath = (Get-ChildItem $musicDir -Filter "*.wav" | Select-Object -First 1).FullName
}

# Douyin upload limit is 50 MiB: derive the video bitrate from duration (2650k cap = the original ~2 min tuning)
function Get-DouyinRates([double]$sec) {
    $audioK = if ($sec -ge 600) { 128 } else { 192 }
    $budgetK = [math]::Floor(50 * 1024 * 1024 * 8 * 0.9 / $sec / 1000)
    $videoK = [int][math]::Min(2650, $budgetK - $audioK)
    if ($videoK -lt 600) { Write-Warning "Douyin video bitrate only ${videoK}k for $([math]::Round($sec)) s; expect visible softness (consider a shorter cut)" }
    if ($videoK -lt 150) { $videoK = 150 }
    return @{ VideoK = $videoK; AudioK = $audioK }
}

# 3. Verify TypeScript via shared node_modules (zero npm install!)
Push-Location $engine
try {
npx tsc --noEmit
if ($LASTEXITCODE -ne 0) { throw "TypeScript check failed!" }

if (-not $SkipLandscape) {
    $finalMp4  = Join-Path $outDir "${OutPrefix}_Final.mp4"
    $web1080   = Join-Path $outDir "${OutPrefix}_1080p.mp4"
    $douyinMp4 = Join-Path $outDir "${OutPrefix}_Douyin_1080p.mp4"
    $preview   = Join-Path $outDir "preview.mp4"

    npx remotion render src/index.ts Episode $finalMp4 --codec=h264 --crf=16 --pixel-format=yuv420p --audio-codec=aac --audio-bitrate=256k --concurrency=$Concurrency
    if ($LASTEXITCODE -ne 0) { throw "Remotion render failed!" }

    # 4. Master WAV mux -> 1080p archive + <50MiB Douyin 1080p + 720p preview
    $rates = Get-DouyinRates $durationSec
    Write-Output ("=== Encoding 1080p release, <50MiB Douyin 1080p (video {0}k / audio {1}k for {2:N1} s), and 720p preview ===" -f $rates.VideoK, $rates.AudioK, $durationSec)
    ffmpeg -y -i $finalMp4 -i $wavPath -map 0:v:0 -map 1:a:0 -c:v libx264 -preset medium -crf 19 -pix_fmt yuv420p -r 30 -c:a aac -b:a 256k -ar 48000 -movflags +faststart -shortest $web1080 2>$null

    $limitBytes = 50MB
    for ($attempt = 1; $attempt -le 3; $attempt++) {
        $v = $rates.VideoK
        ffmpeg -y -v error -i $finalMp4 -i $wavPath -map 0:v:0 -map 1:a:0 -c:v libx264 -preset medium -b:v "${v}k" -maxrate "$([int][math]::Round($v * 3200 / 2650))k" -bufsize "$([int][math]::Round($v * 6400 / 2650))k" -pix_fmt yuv420p -r 30 -c:a aac -b:a "$($rates.AudioK)k" -ar 48000 -movflags +faststart -shortest $douyinMp4
        if ($LASTEXITCODE -ne 0) { throw "Douyin encode failed!" }
        $size = (Get-Item $douyinMp4).Length
        if ($size -le $limitBytes) { break }
        $rates.VideoK = [int][math]::Floor($v * 0.92 * $limitBytes / $size)
        Write-Warning ("Douyin file {0:N2} MiB > 50 MiB, re-encoding at {1}k" -f ($size / 1MB), $rates.VideoK)
    }
    if ((Get-Item $douyinMp4).Length -gt $limitBytes) { throw "Douyin file still over 50 MiB after 3 attempts" }

    ffmpeg -y -i $finalMp4 -i $wavPath -map 0:v:0 -map 1:a:0 -vf "scale=1280:720:flags=lanczos" -c:v libx264 -preset fast -crf 24 -pix_fmt yuv420p -r 30 -c:a aac -b:a 160k -ar 48000 -movflags +faststart -shortest $preview 2>$null
}

# 5. Native 9:16 vertical slices (VerticalEpisode, 1080x1920) + sample-accurate WAV mux
$idx = 0
foreach ($sl in $slices) {
    $idx++
    $s = $sl[0]; $e = $sl[1]; $len = $e - $s
    $tag = "{0:D2}" -f $idx
    $propsFile = Join-Path $env:TEMP "flowreel_vertical_props_$tag.json"
    $json = '{"sliceStartSec":' + $s.ToString("R", $inv) + ',"sliceEndSec":' + $e.ToString("R", $inv) + '}'
    [System.IO.File]::WriteAllText($propsFile, $json)   # no BOM (Node JSON.parse rejects BOM)

    $rawMp4 = Join-Path $outDir "${OutPrefix}_Vertical_${tag}_raw.mp4"
    $outMp4 = Join-Path $outDir "${OutPrefix}_Vertical_${tag}.mp4"
    Write-Output ("=== Vertical slice {0}: {1:N2}s - {2:N2}s ({3:N2}s) -> {4} ===" -f $tag, $s, $e, $len, (Split-Path $outMp4 -Leaf))

    # Portrait decodes each clip twice (blurred backdrop + crop window); Remotion's compositor can hit an
    # intermittent "No frame found at position" race, so retry once before giving up.
    for ($try = 1; $try -le 2; $try++) {
        npx remotion render src/index.ts VerticalEpisode $rawMp4 "--props=$propsFile" --codec=h264 --crf=16 --pixel-format=yuv420p --audio-codec=aac --concurrency=$Concurrency
        if ($LASTEXITCODE -eq 0) { break }
        if ($try -eq 2) { throw "Vertical render failed for slice $tag!" }
        Write-Warning "Vertical render failed for slice $tag (attempt $try), retrying once..."
    }

    $ss = $s.ToString("0.000", $inv); $tt = $len.ToString("0.000", $inv)
    $fadeSt = [math]::Max(0, $len - 0.4).ToString("0.000", $inv)
    ffmpeg -y -v error -i $rawMp4 -ss $ss -t $tt -i $wavPath -map 0:v:0 -map 1:a:0 -af "afade=t=in:st=0:d=0.05,afade=t=out:st=${fadeSt}:d=0.4" -c:v libx264 -preset medium -crf 18 -maxrate 10M -bufsize 20M -pix_fmt yuv420p -r 30 -c:a aac -b:a 192k -ar 48000 -movflags +faststart -shortest $outMp4
    if ($LASTEXITCODE -ne 0) { throw "Vertical mux failed for slice $tag!" }
    Remove-Item $rawMp4, $propsFile -Force
}

Get-ChildItem $outDir -Filter "*.mp4" | Select-Object Name, @{N='MiB';E={[math]::Round($_.Length/1MB,2)}} | Format-Table -AutoSize
}
finally {
    Pop-Location
}
