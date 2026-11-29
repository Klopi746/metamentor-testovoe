#Requires -Version 5.1
$ErrorActionPreference = 'Stop'
if ($env:OS -ne 'Windows_NT') { throw 'Запустите скрипт в Windows.' }

$folder = Join-Path $env:LOCALAPPDATA 'MetaMentor'
$file = Join-Path $folder 'smtp-yandex.clixml'
if (Test-Path -LiteralPath $file) {
    $answer = Read-Host 'Реквизиты уже сохранены. Заменить их? [да/нет]'
    if ($answer.Trim() -notin 'да', 'y') { return }
}
$email = (Read-Host 'Полный адрес почтового ящика Яндекса').Trim()
if ($email -notmatch '^[^@\s<>]+@[^@\s<>]+\.[^@\s<>]+$') {
    throw 'Нужен полный адрес почты, например login@yandex.ru.'
}
$password = Read-Host 'Вставьте пароль приложения и нажмите Enter' -AsSecureString
if (!$password.Length) { throw 'Введён пустой пароль.' }

[IO.Directory]::CreateDirectory($folder) | Out-Null
$temp = Join-Path $folder ([IO.Path]::GetRandomFileName())
try {
    [pscredential]::new($email, $password) | Export-Clixml -LiteralPath $temp
    $saved = Import-Clixml -LiteralPath $temp
    if ($saved.UserName -ne $email -or $saved.Password.Length -ne $password.Length) {
        throw 'Не удалось прочитать сохранённые реквизиты.'
    }
    if ([IO.File]::Exists($file)) {
        $backup = Join-Path $folder ([IO.Path]::GetRandomFileName())
        [IO.File]::Replace($temp, $file, $backup)
        [IO.File]::Delete($backup)
    } else {
        [IO.File]::Move($temp, $file)
    }
    Write-Host "Сохранено для $email"
} finally {
    [IO.File]::Delete($temp)
}
