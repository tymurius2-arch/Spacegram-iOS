# Разворачивает сервер плагинов. Токен и пароль вводятся только здесь и уходят в секреты Cloudflare.
$ErrorActionPreference = 'Stop'
Set-Location $PSScriptRoot

function Invoke-Wrangler {
    npx.cmd --yes wrangler@4 @args
    if ($LASTEXITCODE -ne 0) { throw "wrangler $args" }
}

$env:WRANGLER_HIDE_BANNER = 'true'

function Test-Login {
    $who = npx.cmd --yes wrangler@4 whoami | Out-String
    return ($who -notmatch 'not authenticated')
}
if (-not (Test-Login)) {
    Invoke-Wrangler login
    if (-not (Test-Login)) { throw 'Вход в Cloudflare не выполнен. Запустите скрипт снова и нажмите Allow в браузере.' }
}

function Find-Namespace {
    $list = npx.cmd --yes wrangler@4 kv namespace list | Out-String
    foreach ($item in [regex]::Matches($list, '\{[^{}]*\}')) {
        if ($item.Value -match '"title":\s*"[^"]*PLUGINS"' -and $item.Value -match '"id":\s*"([0-9a-f]{32})"') {
            return $Matches[1]
        }
    }
}

$config = Get-Content -Raw -Encoding utf8 wrangler.jsonc
if ($config -match 'KV_ID_PLACEHOLDER') {
    $id = Find-Namespace
    if (-not $id) {
        # вывод не перехватывается: если Cloudflare откажет, причина будет видна на экране
        npx.cmd --yes wrangler@4 kv namespace create PLUGINS
        $id = Find-Namespace
    }
    if (-not $id) { throw 'Хранилище не создано. Причина в красных строках выше. Часто это неподтверждённая почта в Cloudflare.' }
    [IO.File]::WriteAllText("$PSScriptRoot\wrangler.jsonc", ($config -replace 'KV_ID_PLACEHOLDER', $id))
}

# Уже сохранённые токен и пароль повторно не спрашиваются.
$saved = npx.cmd --yes wrangler@4 secret list | Out-String
if ($saved -notmatch '"BOT_TOKEN"') {
    Write-Host "`nСейчас попросят токен бота (из @BotFather)"
    Invoke-Wrangler secret put BOT_TOKEN
}
if ($saved -notmatch '"BOT_PASSWORD"') {
    Write-Host "`nТеперь придумайте пароль для бота"
    Invoke-Wrangler secret put BOT_PASSWORD
}

$bytes = New-Object byte[] 32
[Security.Cryptography.RandomNumberGenerator]::Create().GetBytes($bytes)
$secret = -join ($bytes | ForEach-Object { $_.ToString('x2') })
$secret | npx.cmd --yes wrangler@4 secret put WEBHOOK_SECRET

function Publish-Site($folder) {
    Push-Location $folder
    try {
        $out = npx.cmd --yes wrangler@4 deploy | Out-String
        if ($LASTEXITCODE -ne 0) { throw "Сайт не выложен ($folder). Если выше написано про workers.dev subdomain: выберите имя по ссылке из того сообщения и запустите скрипт снова." }
    } finally { Pop-Location }
    Write-Host $out
    if ($out -match 'https://[^\s]+\.workers\.dev') { return $Matches[0] }
    return Read-Host 'Вставьте адрес сайта (https://...workers.dev)'
}
function Set-Link($path, $name, $value) {
    $text = [IO.File]::ReadAllText($path)
    $text = $text -replace "(const LINKS = \{[^}]*?\b$name`: )`"[^`"]*`"", "`${1}`"$value`""
    [IO.File]::WriteAllText($path, $text)
}

$url = Publish-Site $PSScriptRoot
Set-Link "$PSScriptRoot\maker\public\app.js" 'main' $url
$maker = Publish-Site "$PSScriptRoot\maker"
Set-Link "$PSScriptRoot\public\app.js" 'maker' $maker
$url = Publish-Site $PSScriptRoot

$result = Invoke-RestMethod -Method Post -Uri "$url/setup" -Headers @{ 'x-setup-secret' = $secret }
if (-not $result.ok) { throw "Вебхук не подключён: $($result.description)" }
Write-Host "`nГотово. Основной сайт: $url" -ForegroundColor Green
Write-Host "Сайт для авторов плагинов: $maker" -ForegroundColor Green
Write-Host 'Напишите боту: /login ваш_пароль'
