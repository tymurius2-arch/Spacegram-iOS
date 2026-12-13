# Выкладывает IPA на сайт (для кнопки «Скачать IPA»). Запускать после setup.ps1.
param(
    [string]$Ipa,
    [string]$Version,
    [switch]$Yes
)
$ErrorActionPreference = 'Stop'
Set-Location $PSScriptRoot

if (-not $Ipa) {
    $found = Get-ChildItem 'D:\SpacegramBuild\ios' -Recurse -Filter *.ipa -ErrorAction SilentlyContinue |
        Sort-Object LastWriteTime | Select-Object -Last 1
    if (-not $found) { throw 'IPA не найден: укажите путь параметром -Ipa' }
    $Ipa = $found.FullName
}
$file = Get-Item -LiteralPath $Ipa
if (-not $Version) { $Version = Get-Date -Format 'yyyy.MM.dd' }
Write-Host "Файл: $($file.FullName)  версия: $Version"
if (-not $Yes -and (Read-Host 'Он станет доступен всем по ссылке. Выложить? (да/нет)') -ne 'да') { return }

function Invoke-Wrangler {
    npx.cmd --yes wrangler@4 @args
    if ($LASTEXITCODE -ne 0) { throw "wrangler $args" }
}
function Set-Key($key, $path) {
    Invoke-Wrangler kv key put $key --path $path --binding PLUGINS --remote
}

$old = $null
try { $old = npx.cmd --yes wrangler@4 kv key get ipa --binding PLUGINS --remote --text | Out-String | ConvertFrom-Json } catch {}

$id = [guid]::NewGuid().ToString('n').Substring(0, 8)
$tmp = Join-Path $env:TEMP "spacegram-ipa-$id"
New-Item -ItemType Directory -Path $tmp | Out-Null
$parts = 0
$stream = [IO.File]::OpenRead($file.FullName)
try {
    $buffer = New-Object byte[] (24MB)
    while ($true) {
        $filled = 0
        while ($filled -lt $buffer.Length) {
            $read = $stream.Read($buffer, $filled, $buffer.Length - $filled)
            if ($read -eq 0) { break }
            $filled += $read
        }
        if ($filled -eq 0) { break }
        $chunk = Join-Path $tmp "part$parts"
        $out = [IO.File]::Create($chunk)
        try { $out.Write($buffer, 0, $filled) } finally { $out.Close() }
        Set-Key "ipapart:${id}:$parts" $chunk
        $parts++
    }
} finally {
    $stream.Close()
}

# Манифест пишется последним: пока части не загружены, сайт отдаёт прошлую версию.
$manifest = @{
    id = $id; parts = $parts; size = $file.Length; version = $Version
    sha256 = (Get-FileHash -Algorithm SHA256 -LiteralPath $file.FullName).Hash.ToLower()
} | ConvertTo-Json -Compress
[IO.File]::WriteAllText("$tmp\manifest.json", $manifest)
Set-Key 'ipa' "$tmp\manifest.json"
Remove-Item -Recurse -Force -LiteralPath $tmp

if ($old -and $old.id) {
    for ($i = 0; $i -lt $old.parts; $i++) {
        Invoke-Wrangler kv key delete "ipapart:$($old.id):$i" --binding PLUGINS --remote
    }
}
Write-Host 'Готово: кнопка «Скачать IPA» на сайте работает.' -ForegroundColor Green
