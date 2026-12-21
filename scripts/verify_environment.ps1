# Environment verification: Windows, disk, Python launcher, venv, dependencies, Git, tools.
. "$PSScriptRoot\_common.ps1"
$os = Get-CimInstance Win32_OperatingSystem
Write-Host "Windows      : $($os.Caption) $($os.Version)"
Write-Host "PowerShell   : $($PSVersionTable.PSVersion)"
$drive = (Get-Item $Root).PSDrive
Write-Host ("Free on {0}:   : {1:N1} GB" -f $drive.Name, ((Get-PSDrive $drive.Name).Free / 1GB))
try { Write-Host "Git          : $(git --version)" } catch { Write-Host "Git          : not found (optional)" }
try { Write-Host "py launcher  : $((py -0p) -join '; ')" } catch { Write-Host "py launcher  : not found" }
Assert-Venv
& $Py run.py --check
exit $LASTEXITCODE
