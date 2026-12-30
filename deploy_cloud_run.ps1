<#
.SYNOPSIS
    Deploy StorieRebusAI Web App to Google Cloud Run.
.DESCRIPTION
    Builds and deploys the container from source using Dockerfile.
    Reads GEMINI_API_KEY from the local gitignored .env file (or environment)
    so secrets are never committed to the repository.
.EXAMPLE
    .\deploy_cloud_run.ps1 -ProjectId "my-gcp-project"
.EXAMPLE
    .\deploy_cloud_run.ps1 -ProjectId "my-gcp-project" -Region "europe-west8" -ServiceName "storierebus-ai"
#>
param(
    [Parameter(Mandatory = $true)]
    [string]$ProjectId,

    [string]$Region = "europe-west8",

    [string]$ServiceName = "storierebus-ai",

    [switch]$WithoutServerApiKey
)

$ErrorActionPreference = "Stop"

$gcloudCmd = Get-Command gcloud -ErrorAction SilentlyContinue | Select-Object -ExpandProperty Source -ErrorAction SilentlyContinue
if (-not $gcloudCmd) {
    $candidates = @(
        (Join-Path $env:LOCALAPPDATA "Google\Cloud SDK\google-cloud-sdk\bin\gcloud.cmd"),
        "C:\Program Files (x86)\Google\Cloud SDK\google-cloud-sdk\bin\gcloud.cmd",
        "C:\Program Files\Google\Cloud SDK\google-cloud-sdk\bin\gcloud.cmd"
    )
    $gcloudCmd = $candidates | Where-Object { Test-Path $_ } | Select-Object -First 1
}
if (-not $gcloudCmd) {
    Write-Error "Google Cloud CLI ('gcloud') is not installed or not in PATH. Install it from https://cloud.google.com/sdk/docs/install and run 'gcloud auth login'."
}

function Get-DotEnvValue {
    param([string]$Key, [string]$Path = ".env")
    if (-not (Test-Path $Path)) { return "" }
    foreach ($line in Get-Content $Path) {
        $trimmed = $line.Trim()
        if (-not $trimmed -or $trimmed.StartsWith("#")) { continue }
        $parts = $trimmed -split "=", 2
        if ($parts.Length -eq 2 -and $parts[0].Trim() -eq $Key) {
            return $parts[1].Trim().Trim('"').Trim("'")
        }
    }
    return ""
}

$envVars = @()
if (-not $WithoutServerApiKey) {
    $apiKey = if ($env:GEMINI_API_KEY) { $env:GEMINI_API_KEY } else { Get-DotEnvValue -Key "GEMINI_API_KEY" }
    if (-not $apiKey -or $apiKey -eq "inserisci_qui_la_tua_chiave_api") {
        Write-Warning "No valid GEMINI_API_KEY found in environment or .env. Deploying in Demo-first mode (users can still provide a temporary key in the UI)."
    } else {
        $envVars += "GEMINI_API_KEY=$apiKey"
    }
}

$geminiModel = Get-DotEnvValue -Key "GEMINI_MODEL"
if ($geminiModel) { $envVars += "GEMINI_MODEL=$geminiModel" }

$imageModel = Get-DotEnvValue -Key "GEMINI_IMAGE_MODEL"
if ($imageModel) { $envVars += "GEMINI_IMAGE_MODEL=$imageModel" }

Write-Host "Deploying '$ServiceName' to Google Cloud Run (project: $ProjectId, region: $Region)..." -ForegroundColor Cyan

$deployArgs = @(
    "run", "deploy", $ServiceName,
    "--source", ".",
    "--project", $ProjectId,
    "--region", $Region,
    "--allow-unauthenticated",
    "--max-instances", "1",
    "--timeout", "600",
    "--memory", "1Gi",
    "--quiet"
)

if ($envVars.Count -gt 0) {
    # --set-env-vars replaces all existing env vars on the Cloud Run service
    $deployArgs += "--set-env-vars"
    $deployArgs += ($envVars -join ",")
} else {
    $deployArgs += "--remove-env-vars"
    $deployArgs += "GEMINI_API_KEY"
}

& $gcloudCmd @deployArgs
if ($LASTEXITCODE -ne 0) {
    exit $LASTEXITCODE
}
