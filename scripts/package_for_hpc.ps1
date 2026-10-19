[CmdletBinding()]
param()

$ErrorActionPreference = "Stop"
$ProjectRoot = (Resolve-Path (Join-Path $PSScriptRoot "..")).Path
$PackageDir = Join-Path $ProjectRoot "packages"
New-Item -ItemType Directory -Path $PackageDir -Force | Out-Null

$codeZip = Join-Path $PackageDir "mf_hflp_code.zip"
$jobsZip = Join-Path $PackageDir "mf_hflp_hpc_jobs.zip"
$docsZip = Join-Path $PackageDir "mf_hflp_docs.zip"
$r2HotfixZip = Join-Path $PackageDir "mf_hflp_r2_hotfix.zip"
$r2AnchorZip = Join-Path $PackageDir "mf_hflp_r2_anchor_jobs.zip"
$e2PilotZip = Join-Path $PackageDir "mf_hflp_e2_pilot_jobs.zip"
$e2FullZip = Join-Path $PackageDir "mf_hflp_e2_full_jobs.zip"
$e3R2Zip = Join-Path $PackageDir "mf_hflp_e3_r2_jobs.zip"
$e4R2Zip = Join-Path $PackageDir "mf_hflp_e4_r2_jobs.zip"
$e4bR2Zip = Join-Path $PackageDir "mf_hflp_e4b_r2_jobs.zip"
$e4bRefineZip = Join-Path $PackageDir "mf_hflp_e4b_refine_jobs.zip"
Remove-Item -LiteralPath $codeZip,$jobsZip,$docsZip,$r2HotfixZip,$r2AnchorZip,$e2PilotZip,$e2FullZip,$e3R2Zip,$e4R2Zip,$e4bR2Zip,$e4bRefineZip -Force -ErrorAction SilentlyContinue

$staging = Join-Path ([System.IO.Path]::GetTempPath()) ("mf-hflp-package-" + [guid]::NewGuid().ToString("N"))
New-Item -ItemType Directory -Path $staging -Force | Out-Null
try {
    $folderNames = @("src", "data", "config", "hpc", "scripts", "docs", "tests")
    foreach ($folderName in $folderNames) {
        Copy-Item -LiteralPath (Join-Path $ProjectRoot $folderName) -Destination (Join-Path $staging $folderName) -Recurse -Force
    }
    $fileNames = @("pyproject.toml", "requirements.txt", "requirements-hpc.txt", "README.md")
    foreach ($fileName in $fileNames) {
        Copy-Item -LiteralPath (Join-Path $ProjectRoot $fileName) -Destination (Join-Path $staging $fileName) -Force
    }
    $stagingLogDir = Join-Path $staging "logs\slurm"
    New-Item -ItemType Directory -Path $stagingLogDir -Force | Out-Null
    Copy-Item -LiteralPath (Join-Path $ProjectRoot "logs\slurm\.gitkeep") -Destination (Join-Path $stagingLogDir ".gitkeep") -Force
    Get-ChildItem -LiteralPath $staging -Directory -Recurse -Force | Where-Object Name -eq "__pycache__" | Remove-Item -Recurse -Force
    Get-ChildItem -LiteralPath $staging -File -Recurse -Filter "*.pyc" | Remove-Item -Force
    Compress-Archive -LiteralPath (Get-ChildItem -LiteralPath $staging -Force | Select-Object -ExpandProperty FullName) -DestinationPath $codeZip -CompressionLevel Optimal
}
finally {
    if (Test-Path -LiteralPath $staging) {
        Remove-Item -LiteralPath $staging -Recurse -Force
    }
}
$jobStaging = Join-Path ([System.IO.Path]::GetTempPath()) ("mf-hflp-jobs-" + [guid]::NewGuid().ToString("N"))
New-Item -ItemType Directory -Path $jobStaging -Force | Out-Null
try {
    Copy-Item -LiteralPath (Join-Path $ProjectRoot "hpc") -Destination (Join-Path $jobStaging "hpc") -Recurse -Force
    $jobLogDir = Join-Path $jobStaging "logs\slurm"
    New-Item -ItemType Directory -Path $jobLogDir -Force | Out-Null
    Copy-Item -LiteralPath (Join-Path $ProjectRoot "logs\slurm\.gitkeep") -Destination (Join-Path $jobLogDir ".gitkeep") -Force
    Compress-Archive -LiteralPath (Get-ChildItem -LiteralPath $jobStaging -Force | Select-Object -ExpandProperty FullName) -DestinationPath $jobsZip -CompressionLevel Optimal
}
finally {
    if (Test-Path -LiteralPath $jobStaging) {
        Remove-Item -LiteralPath $jobStaging -Recurse -Force
    }
}
Compress-Archive -LiteralPath (Join-Path $ProjectRoot "docs") -DestinationPath $docsZip -CompressionLevel Optimal

$r2Staging = Join-Path ([System.IO.Path]::GetTempPath()) ("mf-hflp-r2-hotfix-" + [guid]::NewGuid().ToString("N"))
New-Item -ItemType Directory -Path $r2Staging -Force | Out-Null
try {
    $r2Files = @(
        "src\mf_hflp\r_instance.py",
        "src\mf_hflp\cli.py",
        "src\mf_hflp\solver.py",
        "src\mf_hflp\evaluator.py",
        "config\defaults.json",
        "tests\test_core_pipeline.py",
        "tests\test_e2_analysis.py",
        "scripts\summarize_solutions.py",
        "scripts\analyze_e2.py",
        "hpc\common.sh",
        "hpc\README.md",
        "hpc\submit_r2_anchor.sh",
        "hpc\submit_e2_r2_pilot.sh",
        "hpc\submit_e2_r2_full.sh",
        "hpc\jobs\00_prepare_inputs.slurm",
        "hpc\jobs\01c_e0_m0_r2.slurm",
        "hpc\jobs\02a_anchor_m1_r2.slurm",
        "hpc\jobs\02b_anchor_m2_r2.slurm",
        "hpc\jobs\03a_e1_cross_evaluation_r2.slurm",
        "hpc\jobs\04a_e2_r2_pilot.slurm",
        "hpc\jobs\04b_e2_r2_pilot_evaluate.slurm",
        "hpc\jobs\04c_e2_r2_full.slurm",
        "hpc\jobs\04d_e2_r2_full_evaluate.slurm",
        "docs\RESEARCH_PLAN.md",
        "docs\HPC_SUBMISSION.md",
        "docs\R2_PILOT_RUNBOOK.md"
    )
    foreach ($relativePath in $r2Files) {
        $destination = Join-Path $r2Staging $relativePath
        New-Item -ItemType Directory -Path (Split-Path $destination -Parent) -Force | Out-Null
        Copy-Item -LiteralPath (Join-Path $ProjectRoot $relativePath) -Destination $destination -Force
    }
    Compress-Archive -LiteralPath (Get-ChildItem -LiteralPath $r2Staging -Force | Select-Object -ExpandProperty FullName) -DestinationPath $r2HotfixZip -CompressionLevel Optimal
}
finally {
    if (Test-Path -LiteralPath $r2Staging) {
        Remove-Item -LiteralPath $r2Staging -Recurse -Force
    }
}

$e2FullStaging = Join-Path ([System.IO.Path]::GetTempPath()) ("mf-hflp-e2-full-" + [guid]::NewGuid().ToString("N"))
New-Item -ItemType Directory -Path $e2FullStaging -Force | Out-Null
try {
    $e2FullFiles = @(
        "src\mf_hflp\cli.py",
        "src\mf_hflp\solver.py",
        "src\mf_hflp\evaluator.py",
        "scripts\summarize_solutions.py",
        "scripts\analyze_e2.py",
        "tests\test_core_pipeline.py",
        "tests\test_e2_analysis.py",
        "hpc\common.sh",
        "hpc\README.md",
        "hpc\submit_e2_r2_full.sh",
        "hpc\jobs\04c_e2_r2_full.slurm",
        "hpc\jobs\04d_e2_r2_full_evaluate.slurm",
        "docs\R2_PILOT_RUNBOOK.md"
    )
    foreach ($relativePath in $e2FullFiles) {
        $destination = Join-Path $e2FullStaging $relativePath
        New-Item -ItemType Directory -Path (Split-Path $destination -Parent) -Force | Out-Null
        Copy-Item -LiteralPath (Join-Path $ProjectRoot $relativePath) -Destination $destination -Force
    }
    Compress-Archive -LiteralPath (Get-ChildItem -LiteralPath $e2FullStaging -Force | Select-Object -ExpandProperty FullName) -DestinationPath $e2FullZip -CompressionLevel Optimal
}

finally {
    if (Test-Path -LiteralPath $e2FullStaging) {
        Remove-Item -LiteralPath $e2FullStaging -Recurse -Force
    }
}

$e3R2Staging = Join-Path ([System.IO.Path]::GetTempPath()) ("mf-hflp-e3-r2-" + [guid]::NewGuid().ToString("N"))
New-Item -ItemType Directory -Path $e3R2Staging -Force | Out-Null
try {
    $e3R2Files = @(
        "src\mf_hflp\cli.py",
        "src\mf_hflp\flow_data.py",
        "scripts\analyze_e3.py",
        "scripts\package_for_hpc.ps1",
        "tests\test_e3_analysis.py",
        "hpc\common.sh",
        "hpc\README.md",
        "hpc\submit_e3_r2.sh",
        "hpc\jobs\05_e3_lambda_array.slurm",
        "hpc\jobs\05a_e3_r2_evaluate.slurm",
        "docs\E3_R2_RUNBOOK.md"
    )
    foreach ($relativePath in $e3R2Files) {
        $destination = Join-Path $e3R2Staging $relativePath
        New-Item -ItemType Directory -Path (Split-Path $destination -Parent) -Force | Out-Null
        Copy-Item -LiteralPath (Join-Path $ProjectRoot $relativePath) -Destination $destination -Force
    }
    Compress-Archive -LiteralPath (Get-ChildItem -LiteralPath $e3R2Staging -Force | Select-Object -ExpandProperty FullName) -DestinationPath $e3R2Zip -CompressionLevel Optimal
}
finally {
    if (Test-Path -LiteralPath $e3R2Staging) {
        Remove-Item -LiteralPath $e3R2Staging -Recurse -Force
    }
}

$e4R2Staging = Join-Path ([System.IO.Path]::GetTempPath()) ("mf-hflp-e4-r2-" + [guid]::NewGuid().ToString("N"))
New-Item -ItemType Directory -Path $e4R2Staging -Force | Out-Null
try {
    $e4R2Files = @(
        "src\mf_hflp\solver.py",
        "scripts\analyze_e4.py",
        "scripts\package_for_hpc.ps1",
        "tests\test_e4_analysis.py",
        "tests\test_wls_retry.py",
        "hpc\common.sh",
        "hpc\README.md",
        "hpc\submit_e4_r2.sh",
        "hpc\jobs\06_e4_rho_array.slurm",
        "hpc\jobs\06a_e4_r2_evaluate.slurm",
        "docs\E4_R2_RUNBOOK.md"
    )
    foreach ($relativePath in $e4R2Files) {
        $destination = Join-Path $e4R2Staging $relativePath
        New-Item -ItemType Directory -Path (Split-Path $destination -Parent) -Force | Out-Null
        Copy-Item -LiteralPath (Join-Path $ProjectRoot $relativePath) -Destination $destination -Force
    }
    Compress-Archive -LiteralPath (Get-ChildItem -LiteralPath $e4R2Staging -Force | Select-Object -ExpandProperty FullName) -DestinationPath $e4R2Zip -CompressionLevel Optimal
}
finally {
    if (Test-Path -LiteralPath $e4R2Staging) {
        Remove-Item -LiteralPath $e4R2Staging -Recurse -Force
    }
}

$e4bR2Staging = Join-Path ([System.IO.Path]::GetTempPath()) ("mf-hflp-e4b-r2-" + [guid]::NewGuid().ToString("N"))
New-Item -ItemType Directory -Path $e4bR2Staging -Force | Out-Null
try {
    $e4bR2Files = @(
        "src\mf_hflp\experiments.py",
        "src\mf_hflp\cli.py",
        "src\mf_hflp\solver.py",
        "scripts\analyze_e4.py",
        "scripts\package_for_hpc.ps1",
        "tests\test_e4_analysis.py",
        "tests\test_wls_retry.py",
        "hpc\common.sh",
        "hpc\README.md",
        "hpc\submit_e4b_r2.sh",
        "hpc\jobs\06b_e4b_rho_array.slurm",
        "hpc\jobs\06c_e4b_r2_evaluate.slurm",
        "docs\E4B_R2_RUNBOOK.md"
    )
    foreach ($relativePath in $e4bR2Files) {
        $destination = Join-Path $e4bR2Staging $relativePath
        New-Item -ItemType Directory -Path (Split-Path $destination -Parent) -Force | Out-Null
        Copy-Item -LiteralPath (Join-Path $ProjectRoot $relativePath) -Destination $destination -Force
    }
    Compress-Archive -LiteralPath (Get-ChildItem -LiteralPath $e4bR2Staging -Force | Select-Object -ExpandProperty FullName) -DestinationPath $e4bR2Zip -CompressionLevel Optimal
}
finally {
    if (Test-Path -LiteralPath $e4bR2Staging) {
        Remove-Item -LiteralPath $e4bR2Staging -Recurse -Force
    }
}

$e4bRefineStaging = Join-Path ([System.IO.Path]::GetTempPath()) ("mf-hflp-e4b-refine-" + [guid]::NewGuid().ToString("N"))
New-Item -ItemType Directory -Path $e4bRefineStaging -Force | Out-Null
try {
    $e4bRefineFiles = @(
        "src\mf_hflp\cli.py",
        "src\mf_hflp\solver.py",
        "scripts\analyze_e4.py",
        "scripts\select_e4b_warm_start.py",
        "scripts\package_for_hpc.ps1",
        "tests\test_e4_analysis.py",
        "tests\test_e4b_refinement.py",
        "tests\test_wls_retry.py",
        "hpc\common.sh",
        "hpc\README.md",
        "hpc\submit_e4b_refine.sh",
        "hpc\jobs\06c_e4b_r2_evaluate.slurm",
        "hpc\jobs\06d_e4b_refine_array.slurm",
        "docs\E4B_REFINEMENT_RUNBOOK.md"
    )
    foreach ($relativePath in $e4bRefineFiles) {
        $destination = Join-Path $e4bRefineStaging $relativePath
        New-Item -ItemType Directory -Path (Split-Path $destination -Parent) -Force | Out-Null
        Copy-Item -LiteralPath (Join-Path $ProjectRoot $relativePath) -Destination $destination -Force
    }
    Compress-Archive -LiteralPath (Get-ChildItem -LiteralPath $e4bRefineStaging -Force | Select-Object -ExpandProperty FullName) -DestinationPath $e4bRefineZip -CompressionLevel Optimal
}
finally {
    if (Test-Path -LiteralPath $e4bRefineStaging) {
        Remove-Item -LiteralPath $e4bRefineStaging -Recurse -Force
    }
}

$e2PilotStaging = Join-Path ([System.IO.Path]::GetTempPath()) ("mf-hflp-e2-pilot-" + [guid]::NewGuid().ToString("N"))
New-Item -ItemType Directory -Path $e2PilotStaging -Force | Out-Null
try {
    $e2PilotFiles = @(
        "src\mf_hflp\cli.py",
        "src\mf_hflp\solver.py",
        "src\mf_hflp\evaluator.py",
        "scripts\summarize_solutions.py",
        "scripts\analyze_e2.py",
        "tests\test_core_pipeline.py",
        "tests\test_e2_analysis.py",
        "hpc\common.sh",
        "hpc\README.md",
        "hpc\submit_e2_r2_pilot.sh",
        "hpc\jobs\04a_e2_r2_pilot.slurm",
        "hpc\jobs\04b_e2_r2_pilot_evaluate.slurm",
        "docs\R2_PILOT_RUNBOOK.md"
    )
    foreach ($relativePath in $e2PilotFiles) {
        $destination = Join-Path $e2PilotStaging $relativePath
        New-Item -ItemType Directory -Path (Split-Path $destination -Parent) -Force | Out-Null
        Copy-Item -LiteralPath (Join-Path $ProjectRoot $relativePath) -Destination $destination -Force
    }
    Compress-Archive -LiteralPath (Get-ChildItem -LiteralPath $e2PilotStaging -Force | Select-Object -ExpandProperty FullName) -DestinationPath $e2PilotZip -CompressionLevel Optimal
}
finally {
    if (Test-Path -LiteralPath $e2PilotStaging) {
        Remove-Item -LiteralPath $e2PilotStaging -Recurse -Force
    }
}

$anchorStaging = Join-Path ([System.IO.Path]::GetTempPath()) ("mf-hflp-r2-anchor-" + [guid]::NewGuid().ToString("N"))
New-Item -ItemType Directory -Path $anchorStaging -Force | Out-Null
try {
    $anchorFiles = @(
        "src\mf_hflp\cli.py",
        "src\mf_hflp\solver.py",
        "scripts\summarize_solutions.py",
        "hpc\common.sh",
        "hpc\README.md",
        "hpc\submit_r2_anchor.sh",
        "hpc\jobs\02a_anchor_m1_r2.slurm",
        "hpc\jobs\02b_anchor_m2_r2.slurm",
        "hpc\jobs\03a_e1_cross_evaluation_r2.slurm",
        "docs\R2_PILOT_RUNBOOK.md"
    )
    foreach ($relativePath in $anchorFiles) {
        $destination = Join-Path $anchorStaging $relativePath
        New-Item -ItemType Directory -Path (Split-Path $destination -Parent) -Force | Out-Null
        Copy-Item -LiteralPath (Join-Path $ProjectRoot $relativePath) -Destination $destination -Force
    }
    Compress-Archive -LiteralPath (Get-ChildItem -LiteralPath $anchorStaging -Force | Select-Object -ExpandProperty FullName) -DestinationPath $r2AnchorZip -CompressionLevel Optimal
}
finally {
    if (Test-Path -LiteralPath $anchorStaging) {
        Remove-Item -LiteralPath $anchorStaging -Recurse -Force
    }
}

Get-FileHash -Algorithm SHA256 $codeZip,$jobsZip,$docsZip,$r2HotfixZip,$r2AnchorZip,$e2PilotZip,$e2FullZip,$e3R2Zip,$e4R2Zip,$e4bR2Zip,$e4bRefineZip | Format-Table -AutoSize
Write-Host "Packages exclude .venv, outputs, actual logs, and any Gurobi licence; they retain an empty logs\slurm marker required by Slurm."
