#Requires -Version 5.1
$ErrorActionPreference = 'Stop'
if ($env:OS -ne 'Windows_NT') { throw 'Run this script on Windows to protect the password with DPAPI.' }

$directory = Join-Path $env:LOCALAPPDATA 'MetaMentor'
$destination = Join-Path $directory 'hsvds-access.clixml'
if ((Test-Path -LiteralPath $destination) -and (Read-Host 'Replace existing HSVDS access details? [y/N]') -ne 'y') { return }

$server = (Read-Host 'Server IP or hostname').Trim()
if ([Uri]::CheckHostName($server) -eq [UriHostNameType]::Unknown) { throw 'Invalid IP or hostname.' }
$login = (Read-Host 'SSH user [root]').Trim()
if (!$login) { $login = 'root' }
$portText = (Read-Host 'SSH port [22]').Trim()
$port = 22
if ($portText -and (![int]::TryParse($portText, [ref]$port) -or $port -notin 1..65535)) { throw 'Invalid port.' }
$key = (Read-Host 'Private key file path (Enter to skip)').Trim().Trim('"')
if ($key) {
    $keyFile = Get-Item -LiteralPath $key
    if ($keyFile -isnot [IO.FileInfo] -or $keyFile.Extension -eq '.pub') { throw 'Select a private key file.' }
    $key = $keyFile.FullName
}
$password = Read-Host 'SSH password (hidden; Enter to skip if using a key)' -AsSecureString
if (!$key -and !$password.Length) { throw 'Provide a password or a private key file path.' }

$profileData = [pscustomobject]@{ Server = $server; User = $login; Port = $port; KeyPath = $key; Password = $password }
[IO.Directory]::CreateDirectory($directory) | Out-Null
$temp = Join-Path $directory ([IO.Path]::GetRandomFileName())
try {
    $profileData | Export-Clixml -LiteralPath $temp
    if ([IO.File]::Exists($destination)) {
        $backup = Join-Path $directory ([IO.Path]::GetRandomFileName())
        [IO.File]::Replace($temp, $destination, $backup)
        [IO.File]::Delete($backup)
    } else {
        [IO.File]::Move($temp, $destination)
    }
    Write-Host "Saved: $destination"
} finally {
    [IO.File]::Delete($temp)
}
