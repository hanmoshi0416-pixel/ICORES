[CmdletBinding()]
param()

$ErrorActionPreference = "Stop"
$ProjectRoot = (Resolve-Path (Join-Path $PSScriptRoot "..")).Path
$PackageDir = Join-Path $ProjectRoot "packages"
$PackagePath = Join-Path $PackageDir "mf_hflp_final_e8_fixed_ports_patch.zip"
$TempRoot = [System.IO.Path]::GetTempPath()
$Staging = Join-Path $TempRoot ("mf-hflp-e8-fixed-ports-" + [guid]::NewGuid().ToString("N"))

New-Item -ItemType Directory -Path $PackageDir -Force | Out-Null
if (Test-Path -LiteralPath $PackagePath) {
    Remove-Item -LiteralPath $PackagePath -Force
}
New-Item -ItemType Directory -Path $Staging -Force | Out-Null

$Files = @(
    "src\mf_hflp\sim\network.py",
    "src\mf_hflp\simulation_adapter.py",
    "src\mf_hflp\validation.py",
    "scripts\audit_final_e8_inputs.py",
    "scripts\analyze_e8.py",
    "tests\test_fixed_external_ports.py",
    "tests\test_e8_analysis.py",
    "hpc\jobs\09d_e8_f_final_fixed_ports_array.slurm",
    "hpc\jobs\09e_e8_f_final_fixed_ports_analyze.slurm",
    "hpc\submit_e8_f_final_fixed_ports.sh",
    "docs\E8_F_FINAL_FIXED_PORTS_RUNBOOK_CN.md"
)

try {
    foreach ($RelativePath in $Files) {
        $Source = Join-Path $ProjectRoot $RelativePath
        if (-not (Test-Path -LiteralPath $Source -PathType Leaf)) {
            throw "Required fixed-port patch file is missing: $Source"
        }
        $Destination = Join-Path $Staging $RelativePath
        New-Item -ItemType Directory -Path (Split-Path $Destination -Parent) -Force | Out-Null
        Copy-Item -LiteralPath $Source -Destination $Destination -Force
    }

    $ArchiveInputs = Get-ChildItem -LiteralPath $Staging -Force | Select-Object -ExpandProperty FullName
    Compress-Archive -LiteralPath $ArchiveInputs -DestinationPath $PackagePath -CompressionLevel Optimal
}
finally {
    $ResolvedTempRoot = [System.IO.Path]::GetFullPath($TempRoot)
    $ResolvedStaging = [System.IO.Path]::GetFullPath($Staging)
    if (
        (Test-Path -LiteralPath $Staging) -and
        $ResolvedStaging.StartsWith($ResolvedTempRoot, [System.StringComparison]::OrdinalIgnoreCase)
    ) {
        Remove-Item -LiteralPath $Staging -Recurse -Force
    }
}

$Package = Get-Item -LiteralPath $PackagePath
$Hash = Get-FileHash -LiteralPath $PackagePath -Algorithm SHA256
$ChecksumPath = "$PackagePath.sha256"
$ChecksumLine = "$($Hash.Hash)  $($Package.Name)"
[System.IO.File]::WriteAllText($ChecksumPath, "$ChecksumLine`n", [System.Text.UTF8Encoding]::new($false))
Write-Host "Package:  $($Package.FullName)"
Write-Host "Bytes:    $($Package.Length)"
Write-Host "SHA256:   $($Hash.Hash)"
Write-Host "Checksum: $ChecksumPath"
