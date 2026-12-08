<#
  tech-debt-radar installer for Windows (PowerShell 5.1+ or PowerShell 7).

    irm https://raw.githubusercontent.com/ozkurtomer/tech-debt-radar/main/install.ps1 | iex

  Installs (or updates) the skill in %USERPROFILE%\.claude\skills\tech-debt-radar.
  For a project install, download the script and run:  .\install.ps1 -Project
#>
param([switch]$Project)

$ErrorActionPreference = 'Stop'
$RepoUrl = 'https://github.com/ozkurtomer/tech-debt-radar.git'
$ZipUrl  = 'https://github.com/ozkurtomer/tech-debt-radar/archive/refs/heads/main.zip'

if ($Project) {
    $Target = Join-Path (Get-Location) '.claude\skills\tech-debt-radar'
} else {
    $Target = Join-Path $env:USERPROFILE '.claude\skills\tech-debt-radar'
}

function Say($msg)  { Write-Host "==> $msg" -ForegroundColor Green }
function Warn($msg) { Write-Host "!! $msg" -ForegroundColor Yellow }

New-Item -ItemType Directory -Force -Path (Split-Path $Target) | Out-Null
$hasGit = [bool](Get-Command git -ErrorAction SilentlyContinue)

if (-not $Project -and $hasGit -and (Test-Path (Join-Path $Target '.git'))) {
    Say "Updating $Target"
    git -C $Target pull --ff-only --quiet
} elseif (-not $Project -and $hasGit -and -not (Test-Path $Target)) {
    Say "Installing to $Target"
    git clone --depth 1 --quiet $RepoUrl $Target
} else {
    if (Test-Path $Target) {
        Warn "$Target already exists; replacing its files"
        Remove-Item -Recurse -Force $Target
    }
    Say "Downloading to $Target"
    $tmp = Join-Path ([System.IO.Path]::GetTempPath()) ("tdr-" + [guid]::NewGuid())
    New-Item -ItemType Directory -Path $tmp | Out-Null
    try {
        $zip = Join-Path $tmp 'main.zip'
        Invoke-WebRequest -Uri $ZipUrl -OutFile $zip -UseBasicParsing
        Expand-Archive -Path $zip -DestinationPath $tmp
        Move-Item (Join-Path $tmp 'tech-debt-radar-main') $Target
    } finally {
        Remove-Item -Recurse -Force $tmp -ErrorAction SilentlyContinue
    }
}

$py = Get-Command py -ErrorAction SilentlyContinue
if (-not $py) { $py = Get-Command python -ErrorAction SilentlyContinue }
if ($py) { Say "Python found: $(& $py.Source --version 2>&1)" }
else { Warn 'Python not found. The skill still works with a git-only fallback, but install Python 3.8+ for full scoring.' }

Say 'Done. Start a new Claude Code session and ask: "Run the tech debt radar"'
if ($Project) { Say 'Commit it for your team: git add .claude/skills/tech-debt-radar' }
