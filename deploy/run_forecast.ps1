param(
    [string]$InputPath = "data/sample_daily_demand.csv",
    [string]$CapacityPath = "data/sample_capacity.csv",
    [string]$OutputDirectory = "artifacts",
    [ValidateRange(1, 365)]
    [int]$Horizon = 14,
    [ValidateSet("auto", "naive", "moving_average", "linear_trend", "seasonal_naive")]
    [string]$Method = "auto"
)

Set-StrictMode -Version Latest
$ErrorActionPreference = "Stop"

if (-not (Get-Command heart-forecast -ErrorAction SilentlyContinue)) {
    throw "heart-forecast was not found on PATH. Activate the HEART virtual environment first."
}
if (-not (Test-Path -LiteralPath $InputPath -PathType Leaf)) {
    throw "Demand input file not found: $InputPath"
}
if ($CapacityPath -and -not (Test-Path -LiteralPath $CapacityPath -PathType Leaf)) {
    throw "Capacity input file not found: $CapacityPath"
}

New-Item -ItemType Directory -Path $OutputDirectory -Force | Out-Null
$Stamp = (Get-Date).ToUniversalTime().ToString("yyyyMMddTHHmmssZ")
$ValidationPath = Join-Path $OutputDirectory "validation-$Stamp.json"
$ForecastPath = Join-Path $OutputDirectory "forecast-$Stamp.json"

$ValidateArgs = @("validate", "--input", $InputPath)
$ForecastArgs = @("forecast", "--input", $InputPath, "--horizon", "$Horizon", "--method", $Method)
if ($CapacityPath) {
    $ValidateArgs += @("--capacity-file", $CapacityPath, "--strict-capacity")
    $ForecastArgs += @("--capacity-file", $CapacityPath)
}

$ValidateArgs += @("--output", $ValidationPath)
& heart-forecast @ValidateArgs
if ($LASTEXITCODE -ne 0) {
    throw "HEART validation failed with exit code $LASTEXITCODE. See $ValidationPath for the validation report."
}

$ForecastArgs += @("--output", $ForecastPath)
& heart-forecast @ForecastArgs
if ($LASTEXITCODE -ne 0) {
    throw "HEART forecast failed with exit code $LASTEXITCODE."
}

Write-Output "Validation: $ValidationPath"
Write-Output "Forecast:   $ForecastPath"
