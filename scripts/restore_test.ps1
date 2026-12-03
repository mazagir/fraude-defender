<#
.SYNOPSIS
    Prueba la restauracion de un dump en un PostgreSQL local temporal.
.DESCRIPTION
    Levanta un contenedor PostgreSQL 17, restaura el dump excluyendo los
    objetos de Supabase Vault (que no existen en PostgreSQL vanilla) y verifica
    que las tablas de public se hayan restaurado.
.PARAMETER DumpPath
    Ruta del .dump o nombre del archivo dentro de la carpeta de backups.
.PARAMETER BackupDir
    Carpeta donde buscar el dump.
.EXAMPLE
    .\scripts\restore_test.ps1 -DumpPath "agielshield_prod_20261203_013603.dump"
#>
[CmdletBinding()]
param(
    [Parameter(Mandatory = $true)]
    [string]$DumpPath,
    [string]$BackupDir = ""
)

$ErrorActionPreference = "Continue"

if ([string]::IsNullOrWhiteSpace($BackupDir)) {
    if (-not [string]::IsNullOrWhiteSpace($env:AGIELSHIELD_BACKUP_DIR)) {
        $BackupDir = $env:AGIELSHIELD_BACKUP_DIR
    } else {
        $BackupDir = Join-Path $env:USERPROFILE "AgielShieldBackups"
    }
}

if (-not (Test-Path -LiteralPath $DumpPath)) {
    $candidate = Join-Path $BackupDir $DumpPath
    if (Test-Path -LiteralPath $candidate) {
        $DumpPath = $candidate
    } else {
        throw "No se encontro el dump: $DumpPath"
    }
}

$dumpItem = Get-Item -LiteralPath $DumpPath
if ($dumpItem.Length -le 0) {
    throw "El dump esta vacio: $($dumpItem.FullName)"
}

$dumpName = $dumpItem.Name
$dumpDir = $dumpItem.DirectoryName
$suffix = Get-Date -Format "yyyyMMddHHmmss"
$container = "agielshield-restore-test-$suffix"
$network = "agielshield-restore-net-$suffix"

try {
    docker network create $network | Out-Null
    if ($LASTEXITCODE -ne 0) { throw "No se pudo crear la red Docker" }

    docker run -d --name $container --network $network -e POSTGRES_HOST_AUTH_METHOD=trust postgres:17 | Out-Null
    if ($LASTEXITCODE -ne 0) { throw "No se pudo iniciar PostgreSQL de prueba" }

    $ready = $false
    for ($i = 0; $i -lt 60; $i++) {
        $state = docker inspect -f '{{.State.Running}}' $container 2>$null
        if ($LASTEXITCODE -eq 0 -and $state -eq 'true') {
            $logs = docker logs $container 2>&1 | Out-String
            if ($logs -match 'database system is ready to accept connections') {
                $ready = $true
                break
            }
        }
        Start-Sleep -Seconds 1
    }

    if (-not $ready) {
        docker logs $container
        throw "PostgreSQL de prueba no quedo listo"
    }

    $restoreCommand = "pg_restore --list /backup/$dumpName | grep -v -i vault > /tmp/agielshield-restore.list && pg_restore -h $container -U postgres -d postgres --no-owner --no-privileges --exit-on-error -L /tmp/agielshield-restore.list /backup/$dumpName"

    docker run --rm --network $network `
        --mount "type=bind,source=$dumpDir,target=/backup,readonly" `
        postgres:17 sh -c $restoreCommand

    if ($LASTEXITCODE -ne 0) {
        throw "pg_restore fallo con codigo $LASTEXITCODE"
    }

    $countRaw = (docker exec $container psql -U postgres -d postgres -t -A -c "select count(*) from pg_tables where schemaname='public';" | Out-String).Trim()
    if ($LASTEXITCODE -ne 0) { throw "No se pudo consultar las tablas restauradas" }
    if ($countRaw -notmatch '^\d+$') { throw "Respuesta inesperada al contar tablas: $countRaw" }

    $count = [int]$countRaw
    if ($count -lt 1) { throw "No se restauraron tablas en public" }

    $tables = docker exec $container psql -U postgres -d postgres -t -A -c "select tablename from pg_tables where schemaname='public' order by tablename;"

    [pscustomobject]@{
        Archivo      = $dumpItem.FullName
        Bytes        = $dumpItem.Length
        TablasPublic = $count
        Detalle      = (($tables | Where-Object { $_ -ne "" }) -join ", ")
    } | Format-List
}
finally {
    docker rm -f $container 2>$null | Out-Null
    docker network rm $network 2>$null | Out-Null
}