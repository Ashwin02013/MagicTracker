# Creates the MagicTracker shortcut on the Desktop and in the Start menu. Called by install.bat.
param([Parameter(Mandatory = $true)][string]$Desk)
$ErrorActionPreference = 'Stop'
$shell = New-Object -ComObject WScript.Shell
$targets = @([Environment]::GetFolderPath('Desktop'), [Environment]::GetFolderPath('Programs'))
foreach ($dir in $targets) {
    if (-not $dir) { continue }
    $link = $shell.CreateShortcut((Join-Path $dir 'MagicTracker.lnk'))
    $link.TargetPath = Join-Path $Desk '.venv\Scripts\pythonw.exe'
    $link.Arguments = '"' + (Join-Path $Desk 'run_airtrack.pyw') + '"'
    $link.WorkingDirectory = $Desk
    $link.IconLocation = (Join-Path $Desk 'airtrack\assets\airtrack.ico') + ',0'
    $link.Description = 'Use your phone as a wireless trackpad and keyboard'
    $link.Save()
    Write-Host ("  Shortcut created: " + (Join-Path $dir 'MagicTracker.lnk'))
}
