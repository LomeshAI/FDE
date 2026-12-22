# Copy the project skills from .claude/skills (the single source of truth) to the
# folders Codex (.agents/skills) and Cursor (.cursor/skills) read.
# Edit skills only under .claude/skills, then run:  .\scripts\sync-agent-skills.ps1
# -Check reports drift without changing anything (exit 1 if out of sync).
param([switch]$Check)

$ErrorActionPreference = "Stop"
$root    = Split-Path $PSScriptRoot -Parent
$source  = Join-Path $root ".claude\skills"
$targets = @(".agents\skills", ".cursor\skills") | ForEach-Object { Join-Path $root $_ }
# Skills that live only in a target and must never be removed by this script.
$targetOnly = @("beads")

$skills = Get-ChildItem $source -Directory |
    Where-Object { $_.Name -notlike "*-workspace" -and (Test-Path (Join-Path $_.FullName "SKILL.md")) }

$drift = 0
foreach ($target in $targets) {
    New-Item -ItemType Directory -Force $target | Out-Null
    foreach ($skill in $skills) {
        $dest = Join-Path $target $skill.Name
        # /MIR mirrors the folder; /L only lists what would change.
        $args = @($skill.FullName, $dest, "/MIR", "/NJH", "/NJS", "/NP", "/NDL", "/XD", "__pycache__")
        if ($Check) { $args += "/L" }
        $out = robocopy @args
        if ($LASTEXITCODE -ge 8) { throw "robocopy failed for $($skill.Name) -> $dest" }
        if ($LASTEXITCODE -gt 0) {
            $drift++
            Write-Host ("{0,-6} {1}" -f ($(if ($Check) { "DRIFT" } else { "synced" })), ($dest.Substring($root.Length + 1)))
        }
    }
    # Remove skills deleted from the source (but keep target-only ones).
    Get-ChildItem $target -Directory |
        Where-Object { $_.Name -notin $skills.Name -and $_.Name -notin $targetOnly } |
        ForEach-Object {
            $drift++
            if ($Check) { Write-Host "EXTRA  $($_.FullName.Substring($root.Length + 1))" }
            else { Remove-Item -Recurse -Force $_.FullName; Write-Host "removed $($_.FullName.Substring($root.Length + 1))" }
        }
}

if ($Check) {
    if ($drift) { Write-Host "$drift skill folder(s) out of sync. Run .\scripts\sync-agent-skills.ps1"; exit 1 }
    Write-Host "all skills in sync ($($skills.Count) skills x $($targets.Count) targets)"
} else {
    Write-Host "done: $($skills.Count) skills -> $($targets.Count) targets"
}
exit 0
