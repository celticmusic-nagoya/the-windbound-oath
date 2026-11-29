# Independent official Windows distribution audit, no install/launch/account access.
$ErrorActionPreference = 'Stop'
if ($env:GITHUB_EVENT_NAME -ne 'pull_request') { throw 'PR only' }
$root = Join-Path $env:RUNNER_TEMP ('vroid217-win-' + [guid]::NewGuid().ToString('N'))
New-Item -ItemType Directory -Path $root | Out-Null
$pattern = 'https://download\.vroid\.com/dist/[A-Za-z0-9_-]+/VRoidStudio-v2\.17\.0-win\.exe'
function Resolve-OfficialLink([string]$html) {
    $decoded = [System.Net.WebUtility]::HtmlDecode($html).Replace('\/','/')
    $hits = @([regex]::Matches($decoded, $pattern + '(?=["''\s<\\])') | ForEach-Object Value | Sort-Object -Unique)
    if ($hits.Count -ne 1) { throw 'WINDOWS_217_LINK_UNRESOLVED_OR_AMBIGUOUS' }
    return $hits[0]
}
$fixture = 'https://download.vroid.com/dist/FIXTURE/VRoidStudio-v2.17.0-win.exe'
if ((Resolve-OfficialLink ('<a href="' + $fixture + '">Windows</a>')) -ne $fixture) { throw 'resolver test' }
foreach ($bad in @($fixture.Replace('2.17.0','2.16.0'),$fixture.Replace('download.vroid.com','example.com'),($fixture+'.evil'),($fixture+'?x'),($fixture+'" '+$fixture.Replace('FIXTURE','SECOND')))) {
    $rejected = $false
    try { $null = Resolve-OfficialLink ('<a href="'+$bad+'">x</a>') } catch { $rejected = $true }
    if (!$rejected) { throw 'unsafe/ambiguous link accepted' }
}
Write-Output 'WINDOWS_217_RESOLVER_6_CASES_PASS'
$page = Join-Path $root 'page.html'
& curl.exe --fail --silent --show-error --proto '=https' --max-time 45 --max-filesize 20000000 'https://vroid.com/en/studio' -o $page
if ($LASTEXITCODE -ne 0) { throw 'official page download failed' }
$url = Resolve-OfficialLink (Get-Content -LiteralPath $page -Raw)
Write-Output "WINDOWS_217_URL $url"
$installer = Join-Path $root 'VRoid217.exe'
& curl.exe --fail --silent --show-error --proto '=https' --max-time 300 --max-filesize 1600000000 $url -o $installer
if ($LASTEXITCODE -ne 0) { throw 'installer download failed' }
$hash = (Get-FileHash -LiteralPath $installer -Algorithm SHA256).Hash.ToLowerInvariant()
Write-Output "WINDOWS_217_SHA256 $hash"
$sig = Get-AuthenticodeSignature -LiteralPath $installer
Write-Output "WINDOWS_217_SIGNATURE $($sig.Status)"
if ($sig.Status -ne 'Valid' -or $null -eq $sig.SignerCertificate) { throw 'Authenticode not valid' }
if ($sig.SignerCertificate.Subject -notmatch '(?i)(?:^|,\s*)(?:CN|O)\s*=\s*"?pixiv inc\.?"?(?:,|$)') { throw 'unexpected publisher' }
Write-Output "WINDOWS_217_PUBLISHER $($sig.SignerCertificate.Subject)"
$info = (Get-Item -LiteralPath $installer).VersionInfo
Write-Output "WINDOWS_217_INSTALLER_VERSION $($info.ProductVersion) $($info.FileVersion)"
# Installer engine version may differ from packaged app version; do not conflate.
$seven = Get-Command 7z.exe -ErrorAction SilentlyContinue
if ($null -eq $seven) { 
    $candidate = Join-Path $env:ProgramFiles '7-Zip\7z.exe'
    if (Test-Path -LiteralPath $candidate) { $seven = Get-Item -LiteralPath $candidate }
}
if ($null -ne $seven) {
    $command = if ($seven.Source) { $seven.Source } else { $seven.FullName }
    $list = & $command l -slt $installer 2>&1
    $rc = $LASTEXITCODE
    Write-Output "WINDOWS_217_READONLY_LIST_EXIT $rc"
    if ($rc -eq 0) {
        $lines = @($list | Where-Object { $_ -match '^Path = .*(?:VRoid Studio\.exe|UnityPlayer\.dll|GameAssembly\.dll|global-metadata\.dat)$' })
        foreach ($line in $lines) { Write-Output "WINDOWS_217_PACKAGED_ENTRY $line" }
        Write-Output "WINDOWS_217_PACKAGE_MATCH_COUNT $($lines.Count)"
    }
} else { Write-Output 'WINDOWS_217_ARCHIVE_LIST_UNAVAILABLE' }
Write-Output 'WINDOWS_217_SIGNED_INSTALLER_PASS_NOT_INSTALLED_OR_LAUNCHED'
