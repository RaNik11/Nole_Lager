$ErrorActionPreference = "Stop"

$ProjectRoot = Split-Path -Parent $PSScriptRoot

$Python = Join-Path `
    $ProjectRoot `
    ".venv\Scripts\python.exe"

$ManagePy = Join-Path `
    $ProjectRoot `
    "manage.py"

$BackupDirectory = Join-Path `
    $ProjectRoot `
    "backups"

$LogFile = Join-Path `
    $BackupDirectory `
    "backup.log"


if (-not (Test-Path $Python)) {
    throw "Python der virtuellen Umgebung wurde nicht gefunden: $Python"
}


if (-not (Test-Path $ManagePy)) {
    throw "manage.py wurde nicht gefunden: $ManagePy"
}


New-Item `
    -ItemType Directory `
    -Force `
    -Path $BackupDirectory `
    | Out-Null


Set-Location $ProjectRoot


$StartZeit = Get-Date -Format "yyyy-MM-dd HH:mm:ss"

"[$StartZeit] Backup gestartet." |
    Out-File `
        -FilePath $LogFile `
        -Append `
        -Encoding utf8


& $Python `
    $ManagePy `
    backup_database `
    --keep 30 `
    *>> $LogFile


$ExitCode = $LASTEXITCODE


if ($ExitCode -ne 0) {
    $FehlerZeit = Get-Date -Format "yyyy-MM-dd HH:mm:ss"

    "[$FehlerZeit] Backup FEHLGESCHLAGEN. Exit-Code: $ExitCode" |
        Out-File `
            -FilePath $LogFile `
            -Append `
            -Encoding utf8

    exit $ExitCode
}


$EndZeit = Get-Date -Format "yyyy-MM-dd HH:mm:ss"

"[$EndZeit] Backup erfolgreich beendet." |
    Out-File `
        -FilePath $LogFile `
        -Append `
        -Encoding utf8


exit 0