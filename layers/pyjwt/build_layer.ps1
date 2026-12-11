# Build Lambda layer pg-pyjwt (PyJWT) on Windows PowerShell.
# Output: layers/pyjwt/pg-pyjwt.zip with top-level folder "python/" as Lambda requires.
# PyJWT is pure Python (HS256 needs no compiled package), so building on Windows is fine.
$ErrorActionPreference = "Stop"

$root  = Split-Path -Parent $MyInvocation.MyCommand.Path
$build = Join-Path $root "python"
$zip   = Join-Path $root "pg-pyjwt.zip"

# Clean old build output
if (Test-Path $build) { Remove-Item $build -Recurse -Force }
if (Test-Path $zip)   { Remove-Item $zip -Force }

# Install PyJWT into ./python
# Use the Windows launcher "py" if available, otherwise "python"
$py = if (Get-Command py -ErrorAction SilentlyContinue) { "py" } else { "python" }
& $py -m pip install -r (Join-Path $root "requirements.txt") -t $build --no-cache-dir

# Zip the "python" folder itself (not only its contents)
Compress-Archive -Path $build -DestinationPath $zip

Write-Host "Created: $zip"
