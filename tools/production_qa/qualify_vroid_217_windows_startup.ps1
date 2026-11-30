param([switch]$InspectSurface, [switch]$WarpProbe)
# Disposable standard public Windows runner; exact signed installer; no user data or GUI input.
$ErrorActionPreference = 'Stop'
if ($env:GITHUB_EVENT_NAME -ne 'pull_request') { throw 'PR only' }
$root = Join-Path $env:RUNNER_TEMP ('vroid217-start-' + [guid]::NewGuid().ToString('N'))
New-Item -ItemType Directory -Path $root | Out-Null
$installer = Join-Path $root 'VRoid217.exe'
$dest = Join-Path $root 'app'
$url = 'https://download.vroid.com/dist/OmXpG14ctq/VRoidStudio-v2.17.0-win.exe'
$expected = 'e1ab4de65d259ebeed90f7f29807d5e12c2723954996d08c3e672bb9cebc78c8'
$disk = Get-PSDrive -Name (Get-Item -LiteralPath $root).PSDrive.Name
if ($disk.Free -lt 6GB) { throw 'DISK_SPACE_HOLD' }
Write-Output "WINDOWS_DISK_FREE $($disk.Free)"
& curl.exe --fail --silent --show-error --proto '=https' --max-time 300 --max-filesize 1600000000 $url -o $installer
if ($LASTEXITCODE -ne 0) { throw 'PINNED_DOWNLOAD_FAILED' }
$hash = (Get-FileHash -LiteralPath $installer -Algorithm SHA256).Hash.ToLowerInvariant()
if ($hash -cne $expected) { throw 'PINNED_SHA_MISMATCH' }
$sig = Get-AuthenticodeSignature -LiteralPath $installer
if ($sig.Status -ne 'Valid' -or $null -eq $sig.SignerCertificate -or $sig.SignerCertificate.Subject -notmatch '(?i)(?:^|,\s*)(?:CN|O)\s*=\s*"?pixiv inc\.?"?(?:,|$)') { throw 'SIGNATURE_OR_PUBLISHER_MISMATCH' }
$info = (Get-Item -LiteralPath $installer).VersionInfo
if ($info.ProductVersion.Trim() -ne '2.17.0') { throw 'INSTALLER_VERSION_MISMATCH' }
Write-Output 'WINDOWS_PINNED_SIGNATURE_VERSION_PASS'
# Detect Inno Setup before using its documented flags. Read only first 4 MiB of signed file.
$buf = New-Object byte[] (4MB)
$stream = [IO.File]::OpenRead($installer)
try { $n = $stream.Read($buf, 0, $buf.Length) } finally { $stream.Dispose() }
$marker = ([Text.Encoding]::ASCII.GetString($buf,0,$n) -match 'Inno Setup') -or ([Text.Encoding]::Unicode.GetString($buf,0,$n - ($n % 2)) -match 'Inno Setup')
if (!$marker) { throw 'INSTALLER_ENGINE_UNCONFIRMED_HOLD' }
Write-Output 'WINDOWS_INNO_MARKER_PASS'
# Do not suppress message boxes, accept app terms, enter credentials, or change graphics mode.
# Inno documented silent deployment parameters; runner is destroyed after job.
$installLog = Join-Path $root 'install.log'
$args = @('/VERYSILENT','/NORESTART',('/DIR="{0}"' -f $dest),('/LOG="{0}"' -f $installLog))
$setup = Start-Process -FilePath $installer -ArgumentList $args -PassThru
try {
    if (!$setup.WaitForExit(180000)) { throw 'INSTALLER_TIMEOUT_HOLD' }
    Write-Output "WINDOWS_INSTALL_EXIT $($setup.ExitCode)"
    if ($setup.ExitCode -ne 0) { throw 'INSTALLER_NONZERO' }
} finally {
    if (!$setup.HasExited) { Stop-Process -Id $setup.Id -ErrorAction SilentlyContinue }
}
if (!(Test-Path -LiteralPath $dest -PathType Container)) { throw 'INSTALL_DEST_ABSENT' }
$apps = @(Get-ChildItem -LiteralPath $dest -Recurse -File -Filter '*.exe' | Where-Object { $_.BaseName -match '^VRoid ?Studio$' -and (Test-Path -LiteralPath (Join-Path $_.DirectoryName 'UnityPlayer.dll') -PathType Leaf) })
if ($apps.Count -ne 1) { throw "APP_PATH_AMBIGUOUS count=$($apps.Count)" }
$app = $apps[0]
$assembly = Test-Path -LiteralPath (Join-Path $app.DirectoryName 'GameAssembly.dll') -PathType Leaf
Write-Output "WINDOWS_INSTALL_LAYOUT_PASS unity=true gameAssembly=$assembly"
Write-Output "WINDOWS_APP_SHA256 $((Get-FileHash -LiteralPath $app.FullName -Algorithm SHA256).Hash.ToLowerInvariant())"
Write-Output "WINDOWS_APP_VERSION $($app.VersionInfo.ProductVersion)"
# Observe only; no keypresses, mouse clicks, screenshots or raw log publication.
# If installer already opened the exact app, do not create a second process.
$existing = @(Get-Process -ErrorAction SilentlyContinue | Where-Object { try { $_.Path -eq $app.FullName } catch { $false } })
if ($existing.Count -gt 1) { throw 'MULTIPLE_APP_PROCESSES_HOLD' }
$playerLog = Join-Path $root 'player.log'
$launchArgs = @('-logFile', ('"{0}"' -f $playerLog))
if ($WarpProbe) {
    if (!$InspectSurface) { throw 'WARP_REQUIRES_SURFACE_INSPECTION' }
    if ($existing.Count -eq 1) {
        if ($existing[0].Path -ne $app.FullName) { throw 'TARGET_PATH_CHANGED_HOLD' }
        Stop-Process -Id $existing[0].Id
        if (!$existing[0].WaitForExit(15000)) { throw 'INSTALLER_APP_STILL_RUNNING_HOLD' }
        $existing = @()
    }
    $launchArgs += @('-force-d3d11','-force-driver-type-warp')
    Write-Output 'WINDOWS_RENDER_PROBE requested=D3D11_WARP'
}
$proc = if ($existing.Count -eq 1) { $existing[0] } else { Start-Process -FilePath $app.FullName -WorkingDirectory $app.DirectoryName -ArgumentList $launchArgs -PassThru }
try {
    $seen = 0
    $samples = if ($WarpProbe) { 12 } else { 6 }
    foreach ($i in 1..$samples) {
        Start-Sleep -Seconds 10
        $proc.Refresh()
        if ($proc.HasExited) { Write-Output "WINDOWS_APP_EXIT $($proc.ExitCode)"; break }
        $hasWindow = $proc.MainWindowHandle -ne [IntPtr]::Zero
        $responding = $proc.Responding
        if ($hasWindow -and $responding) { $seen++ }
        Write-Output "WINDOWS_OBSERVATION $i alive=true window=$hasWindow responding=$responding session=$($proc.SessionId)"
    }
    if (Test-Path -LiteralPath $playerLog -PathType Leaf) {
        $log = Get-Content -LiteralPath $playerLog -Tail 200 | Out-String
        Write-Output "WINDOWS_PLAYER_LOG_FLAGS graphics=$($log -match '(?i)graphics|d3d11|d3d12') error=$($log -match '(?i)fatal|exception|failed|crash')"
        # Whole bounded local log; only fixed classifications, not paths, messages or raw content.
        $file = Get-Item -LiteralPath $playerLog
        if ($file.Length -le 8MB) {
            $lines = @(Get-Content -LiteralPath $playerLog)
            $renderer = @($lines | Where-Object { $_ -match '(?i)^\s*(Renderer|Adapter|Device Name)\s*:\s*' })
            $software = @($renderer | Where-Object { $_ -match '(?i)Microsoft Basic Render Driver|WARP|software' }).Count
            $d3d = @($lines | Where-Object { $_ -match '(?i)^\s*(Direct3D:|Version:\s*Direct3D|GfxDevice:.*Direct3D)' }).Count
            $gfxFail = @($lines | Where-Object { $_ -match '(?i)(failed to (create|initialize).*(graphics|D3D|device)|D3D11.*failed|graphics device.*(failed|error)|DXGI_ERROR|device removed)' }).Count
            $networkFail = @($lines | Where-Object { $_ -match '(?i)(UnityWebRequest.*(error|fail)|SSL.*(error|fail)|Curl error|HTTP.*(403|429|503)|connection.*(timeout|failed))' }).Count
            $shaderFail = @($lines | Where-Object { $_ -match '(?i)(shader.*(unsupported|not supported|error)|failed to compile shader)' }).Count
            $exceptions = @($lines | Where-Object { $_ -match '(?i)^\s*([A-Za-z0-9_.]+Exception:|Fatal error)' }).Count
            Write-Output "WINDOWS_LOG_DIAGNOSTIC bytes=$($file.Length) renderer_lines=$($renderer.Count) software_renderer=$software d3d_lines=$d3d graphics_fail=$gfxFail network_fail=$networkFail shader_fail=$shaderFail exceptions=$exceptions"
        } else { Write-Output 'WINDOWS_LOG_DIAGNOSTIC_OVERSIZE' }
    }
    if ($proc.HasExited -or $seen -lt 2) { throw 'WINDOWS_GUI_STARTUP_HOLD' }
    Write-Output 'WINDOWS_RESPONSIVE_WINDOW_OBSERVED_NOT_EDITOR_QUALIFIED'
    if ($InspectSurface) {
        $appHash = (Get-FileHash -LiteralPath $app.FullName -Algorithm SHA256).Hash.ToLowerInvariant()
        if ($appHash -cne '5761736a817f27e7120a992e6784af42d3b6c23e423e9d45b97a66063bcaf838') { throw 'INSTALLED_APP_SHA_MISMATCH' }
        & powershell.exe -NoProfile -NonInteractive -File (Join-Path $PSScriptRoot 'inspect_vroid_217_windows_surface.ps1') -ProcId $proc.Id -ExpectedPath $app.FullName
        if ($LASTEXITCODE -ne 0) { throw 'WINDOWS_SURFACE_INSPECTION_HOLD' }
    }
} finally {
    if (!$proc.HasExited) { Stop-Process -Id $proc.Id -ErrorAction SilentlyContinue }
}
