[CmdletBinding()]
param()

$ErrorActionPreference = "Stop"
$ProjectRoot = (Resolve-Path (Join-Path $PSScriptRoot "..")).Path
$PackageDir = Join-Path $ProjectRoot "packages"
$PackagePath = Join-Path $PackageDir "mf_hflp_f_m0_refine_patch.zip"
$TempRoot = [System.IO.Path]::GetTempPath()
$Staging = Join-Path $TempRoot ("mf-hflp-f-m0-refine-" + [guid]::NewGuid().ToString("N"))

New-Item -ItemType Directory -Path $PackageDir -Force | Out-Null
if (Test-Path -LiteralPath $PackagePath) {
    Remove-Item -LiteralPath $PackagePath -Force
}
New-Item -ItemType Directory -Path $Staging -Force | Out-Null

$Files = @(
    "src\hammerfest\model_onestage.py",
    "src\mf_hflp\cli.py",
    "src\mf_hflp\solver.py",
    "scripts\summarize_solutions.py",
    "tests\test_m0_solver_options.py",
    "hpc\jobs\10a_f_m0_refine.slurm",
    "hpc\submit_f_m0_refine.sh",
    "hpc\README.md",
    "docs\F_M0_REFINEMENT_RUNBOOK.md"
)

try {
    foreach ($RelativePath in $Files) {
        $Source = Join-Path $ProjectRoot $RelativePath
        if (-not (Test-Path -LiteralPath $Source -PathType Leaf)) {
            throw "Required patch file is missing: $Source"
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
Write-Host "Package: $($Package.FullName)"
Write-Host "Bytes:   $($Package.Length)"
Write-Host "SHA256:  $($Hash.Hash)"
Write-Host "Checksum: $ChecksumPath"
