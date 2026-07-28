param(
    [string]$Python = "python",
    [string]$Repo = "",
    [string]$TaskName = "CodexStudyHubKhanImport",
    [string]$Time = "23:50",
    [int]$MaxPages = 10,
    [string]$BrowserChannel = "chrome",
    [switch]$Headless
)

$ErrorActionPreference = "Stop"

if (-not $Repo) {
    $Repo = (Resolve-Path -LiteralPath (Join-Path $PSScriptRoot "..")).Path
} else {
    $Repo = (Resolve-Path -LiteralPath $Repo).Path
}

$script = Join-Path $Repo "scripts\import_khan_progress.py"
if (-not (Test-Path -LiteralPath $script)) {
    throw "Khan importer was not found: $script"
}

try {
    $runAt = [datetime]::ParseExact($Time, "HH:mm", [Globalization.CultureInfo]::InvariantCulture)
} catch {
    $runAt = [datetime]::Parse($Time, [Globalization.CultureInfo]::CurrentCulture)
}
$runAt = Get-Date -Hour $runAt.Hour -Minute $runAt.Minute -Second 0

$argumentParts = @(
    ('"{0}"' -f $script),
    "--max-pages",
    $MaxPages,
    "--browser-channel",
    $BrowserChannel
)
if ($Headless) {
    $argumentParts += "--headless"
}
$arguments = $argumentParts -join " "

$action = New-ScheduledTaskAction -Execute $Python -Argument $arguments -WorkingDirectory $Repo
$trigger = New-ScheduledTaskTrigger -Daily -At $runAt
$settings = New-ScheduledTaskSettingsSet `
    -RunOnlyIfNetworkAvailable `
    -MultipleInstances IgnoreNew `
    -ExecutionTimeLimit (New-TimeSpan -Minutes 20)

Register-ScheduledTask `
    -TaskName $TaskName `
    -Action $action `
    -Trigger $trigger `
    -Settings $settings `
    -Description "Import Khan Academy Progress activity into Codex Study Hub." `
    -Force | Out-Null

Write-Host "Registered $TaskName to run daily at $Time from $Repo."
Write-Host "Status file: $(Join-Path $Repo 'data\khan_import_status.json')"
