# Refresh index.html and publish it. Meant for a daily scheduled task.
# Stops without publishing if the repo has other changes, is out of step with
# GitHub, or the page contains a local user path or a link to a private repo.
# Needs PowerShell 7, git, Python 3.10+ and a signed-in gh CLI.
param(
    [string]$LogFile = (Join-Path $env:LOCALAPPDATA 'site-index-update\update.log'),
    [switch]$DryRun
)
$site = Split-Path $PSScriptRoot
$owner = 'christopherwhull'
$env:PYTHONIOENCODING = 'utf-8'
$env:GIT_TERMINAL_PROMPT = '0'
New-Item -ItemType Directory -Force (Split-Path $LogFile) | Out-Null

function Write-Log($text) {
    $line = "[$(Get-Date -Format 'yyyy-MM-dd HH:mm:ss')] $text"
    Add-Content $LogFile $line
    $line
}
function Stop-Run($text) {
    if ($script:edited) { git -C $site restore --staged --worktree index.html }
    Write-Log "STOPPED: $text"
    exit 1
}

$script:edited = $false
if (git -C $site status --porcelain) { Stop-Run 'the site folder has uncommitted changes' }
if ((git -C $site branch --show-current) -ne 'main') { Stop-Run 'the site folder is not on main' }
git -C $site pull -q --ff-only
if ($LASTEXITCODE) { Stop-Run 'could not update from GitHub' }
if ((git -C $site rev-parse HEAD) -ne (git -C $site rev-parse origin/main)) { Stop-Run 'there are unpushed commits' }

$python = Join-Path (Split-Path $site) '.venv\Scripts\python.exe'
if (-not (Test-Path $python)) { $python = 'python' }
$script:edited = $true
$result = & $python (Join-Path $PSScriptRoot 'update_index.py') --write 2>&1
if ($LASTEXITCODE) { Stop-Run "update_index.py failed: $($result -join ' | ')" }

$changed = @(git -C $site status --porcelain)
if (-not $changed) { Write-Log 'No changes'; exit 0 }
if ($changed.Count -ne 1 -or $changed[0] -ne ' M index.html') { Stop-Run 'files other than index.html changed' }

$page = Get-Content (Join-Path $site 'index.html') -Raw
if ($page -match '[A-Za-z]:\\Users\\(?!johnsmith)') { Stop-Run 'the page contains a local user path' }
$private = gh repo list $owner --visibility private --limit 1000 --json name --jq '.[].name'
if ($LASTEXITCODE) { Stop-Run 'could not list private repos' }
foreach ($name in $private) {
    if ($page -match "github\.com/$owner/$([regex]::Escape($name))[`"/#<]") { Stop-Run 'the page links to a private repo' }
}

$summary = ($result | Select-String '^(Changed|Added):') -join '; '
if ($DryRun) {
    git -C $site restore index.html
    Write-Log "Dry run, not published. $summary"
    exit 0
}
git -C $site commit -q -m 'Daily refresh of project dates and commits' -- index.html
if ($LASTEXITCODE) { Stop-Run 'commit failed' }
$script:edited = $false
git -C $site push -q origin main
if ($LASTEXITCODE) { Stop-Run 'push failed; the commit is still local' }
Write-Log "Published $(git -C $site rev-parse --short HEAD). $summary"
