param(
    [ValidateSet("codechef", "duolingo", "rosetta_stone")]
    [string]$Provider = "codechef",
    [string]$Python = "python",
    [string]$Repo = "",
    [string]$TaskName = "",
    [string]$Time = "23:55",
    [string]$CodeChefUsername = "example-user",
    [string]$DuolingoUsername = "",
    [string]$Url = "",
    [string[]]$RosettaReportUrl = @(),
    [string[]]$RosettaLanguage = @(),
    [string]$EvidenceRegex = "",
    [string]$BrowserChannel = "chrome",
    [switch]$Headless
)

$ErrorActionPreference = "Stop"

if ($Provider -eq "rosetta_stone") {
    throw "Rosetta Stone page scraping is retired. Load browser_extensions\rosetta_focus in Chrome instead."
}

if (-not $Repo) {
    $Repo = (Resolve-Path -LiteralPath (Join-Path $PSScriptRoot "..")).Path
} else {
    $Repo = (Resolve-Path -LiteralPath $Repo).Path
}

$script = Join-Path $Repo "scripts\import_external_progress.py"
if (-not (Test-Path -LiteralPath $script)) {
    throw "External progress importer was not found: $script"
}

if (-not $TaskName) {
    $providerTitle = (Get-Culture).TextInfo.ToTitleCase($Provider.Replace("_", " "))
    $providerTitle = $providerTitle.Replace(" ", "")
    $TaskName = "CodexStudyHub${providerTitle}Import"
}

try {
    $runAt = [datetime]::ParseExact($Time, "HH:mm", [Globalization.CultureInfo]::InvariantCulture)
} catch {
    $runAt = [datetime]::Parse($Time, [Globalization.CultureInfo]::CurrentCulture)
}
$runAt = Get-Date -Hour $runAt.Hour -Minute $runAt.Minute -Second 0

$argumentParts = @(
    "-B",
    ('"{0}"' -f $script),
    $Provider
)

if ($Provider -eq "codechef") {
    $argumentParts += @("--codechef-username", $CodeChefUsername)
}
if (($Provider -eq "duolingo") -and $DuolingoUsername) {
    $argumentParts += @("--duolingo-username", $DuolingoUsername)
}
if ($Url) {
    $argumentParts += @("--url", ('"{0}"' -f $Url))
}
foreach ($reportUrl in $RosettaReportUrl) {
    if ($reportUrl) {
        $argumentParts += @("--rosetta-report-url", ('"{0}"' -f $reportUrl))
    }
}
foreach ($language in $RosettaLanguage) {
    if ($language) {
        $argumentParts += @("--rosetta-language", ('"{0}"' -f $language))
    }
}
if ($EvidenceRegex) {
    $argumentParts += @("--evidence-regex", ('"{0}"' -f $EvidenceRegex))
}
if ($Provider -ne "codechef") {
    $argumentParts += @("--browser-channel", $BrowserChannel)
    if ($Headless) {
        $argumentParts += "--headless"
    }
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
    -Description "Import $Provider progress into Codex Study Hub." `
    -Force | Out-Null

Write-Host "Registered $TaskName to run daily at $Time from $Repo."
Write-Host "Provider: $Provider"
Write-Host "Status file: $(Join-Path $Repo "data\$($Provider)_import_status.json")"
