# Разворачивает сервер плагинов. Токен и пароль вводятся только здесь и уходят в секреты Cloudflare.
$ErrorActionPreference = 'Stop'
Set-Location $PSScriptRoot

function Invoke-Wrangler {
    npx --yes wrangler@4 @args
    if ($LASTEXITCODE -ne 0) { throw "wrangler $args" }
}

Invoke-Wrangler login

$config = Get-Content -Raw -Encoding utf8 wrangler.jsonc
if ($config -match 'KV_ID_PLACEHOLDER') {
    $output = npx --yes wrangler@4 kv namespace create PLUGINS | Out-String
    Write-Host $output
    if ($output -notmatch '[0-9a-f]{32}') { throw 'Не удалось получить ID хранилища' }
    $config = $config -replace 'KV_ID_PLACEHOLDER', $Matches[0]
    [IO.File]::WriteAllText("$PSScriptRoot\wrangler.jsonc", $config)
}

Write-Host "`nСейчас попросят токен бота (из @BotFather)"
Invoke-Wrangler secret put BOT_TOKEN
Write-Host "`nТеперь придумайте пароль для бота"
Invoke-Wrangler secret put BOT_PASSWORD

$bytes = New-Object byte[] 32
[Security.Cryptography.RandomNumberGenerator]::Create().GetBytes($bytes)
$secret = -join ($bytes | ForEach-Object { $_.ToString('x2') })
$secret | npx --yes wrangler@4 secret put WEBHOOK_SECRET

$deploy = npx --yes wrangler@4 deploy | Out-String
Write-Host $deploy
if ($deploy -notmatch 'https://[^\s]+\.workers\.dev') {
    $url = Read-Host 'Вставьте адрес сервера (https://...workers.dev)'
} else {
    $url = $Matches[0]
}

$result = Invoke-RestMethod -Method Post -Uri "$url/setup" -Headers @{ 'x-setup-secret' = $secret }
if (-not $result.ok) { throw "Вебхук не подключён: $($result.description)" }
Write-Host "`nГотово. Адрес сервера: $url" -ForegroundColor Green
Write-Host 'Напишите боту: /login ваш_пароль'
