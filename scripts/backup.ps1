<#
.SYNOPSIS
    Crea un backup de la base de datos de AgielShield usando Docker.
.DESCRIPTION
    Lee la URL desde backend\.env sin imprimirla. Genera un dump en formato
    custom de PostgreSQL y verifica que el archivo se pueda leer con pg_restore.
    Por defecto guarda en %USERPROFILE%\AgielShieldBackups, fuera del repositorio.
.PARAMETER OutDir
    Carpeta destino del dump.
.PARAMETER RetentionDays
    Dias de retencion. 0 desactiva la limpieza.
.EXAMPLE
    .\scripts\backup.ps1
#>
[CmdletBinding()]
param(
    [string]$OutDir = "",
    [int]$RetentionDays = 30
)

$ErrorActionPreference = "Stop"

$root = Split-Path -Parent $PSScriptRoot
$envFile = Join-Path $root "backend\.env"

if (-not (Test-Path -LiteralPath $envFile)) {
    throw "No existe $envFile"
}

if (-not (Get-Command docker -ErrorAction SilentlyContinue)) {
    throw "Docker no esta instalado o no esta en PATH."
}

function Get-EnvValue {
    param(
        [string]$Path,
        [string]$Name
    )

    $pattern = "^\s*" + [regex]::Escape($Name) + "\s*="
    $line = Get-Content -LiteralPath $Path |
        Where-Object { $_ -match $pattern } |
        Select-Object -First 1

    if (-not $line) { return $null }
    return (($line -split "=", 2)[1]).Trim().Trim([char[]]@('"', "'"))
}

$uri = Get-EnvValue -Path $envFile -Name "SUPABASE_DATABASE_URL"
if ([string]::IsNullOrWhiteSpace($uri)) {
    $uri = Get-EnvValue -Path $envFile -Name "DATABASE_URL"
}
if ([string]::IsNullOrWhiteSpace($uri)) {
    throw "No se encontro SUPABASE_DATABASE_URL ni DATABASE_URL en backend\.env"
}

$uri = $uri -replace '^postgresql\+psycopg://', 'postgresql://'
$uri = $uri -replace '^postgres://', 'postgresql://'

if ([string]::IsNullOrWhiteSpace($OutDir)) {
    if (-not [string]::IsNullOrWhiteSpace($env:AGIELSHIELD_BACKUP_DIR)) {
        $OutDir = $env:AGIELSHIELD_BACKUP_DIR
    } else {
        $OutDir = Join-Path $env:USERPROFILE "AgielShieldBackups"
    }
}

New-Item -ItemType Directory -Force -Path $OutDir | Out-Null

$stamp = Get-Date -Format "yyyyMMdd_HHmmss"
$fileName = "agielshield_prod_$stamp.dump"
$containerPath = "/backup/$fileName"
$dumpPath = Join-Path $OutDir $fileName

$dumpCommand = 'pg_dump "$PGDUMP_URI" -Fc -f "' + $containerPath + '"'

docker run --rm `
    -e "PGDUMP_URI=$uri" `
    --mount "type=bind,source=$OutDir,target=/backup" `
    postgres:17 sh -c $dumpCommand

if ($LASTEXITCODE -ne 0) {
    throw "pg_dump fallo con codigo $LASTEXITCODE"
}

if (-not (Test-Path -LiteralPath $dumpPath)) {
    throw "No se creo el archivo $dumpPath"
}

$size = (Get-Item -LiteralPath $dumpPath).Length
if ($size -le 0) {
    throw "El dump quedo vacio: $dumpPath"
}

$toc = docker run --rm `
    --mount "type=bind,source=$OutDir,target=/backup,readonly" `
    postgres:17 pg_restore --list "/backup/$fileName"

if ($LASTEXITCODE -ne 0) {
    throw "El dump no se pudo leer con pg_restore --list"
}

if ($RetentionDays -gt 0) {
    $limit = (Get-Date).AddDays(-$RetentionDays)
    Get-ChildItem -LiteralPath $OutDir -Filter "agielshield_prod_*.dump" -File |
        Where-Object { $_.LastWriteTime -lt $limit } |
        Remove-Item -Force -ErrorAction SilentlyContinue
}

[pscustomobject]@{
    Archivo       = $dumpPath
    Bytes         = $size
    EntradasTOC   = ($toc | Measure-Object -Line).Lines
    RetencionDias = $RetentionDays
} | Format-List