param([int]$ProcId, [string]$ExpectedPath, [switch]$FixtureOnly)
# Windows PowerShell 5.1 only. Local read-only UIA, fallback Windows OCR. Never emit raw text/images.
$ErrorActionPreference = 'Stop'
function Get-State([string]$raw) {
    $homeHits = @('Sample Models','Recently Edited Models','Your Models','Create a New Model','Import a Model') | Where-Object { $raw -match [regex]::Escape($_) }
    $editHits = @('Face','Hairstyle','Body','Outfit','Accessories','Look') | Where-Object { $raw -match ('\b'+[regex]::Escape($_)+'\b') }
    $terms = $raw -match '(?i)terms of (use|service)|privacy policy|user agreement|agree to'
    $login = $raw -match '(?i)log in|sign in|pixiv account'
    $base = ($raw -match '(?i)select (a |your )?(model|base)|choose (a |your )?base') -and ($raw -match '(?i)masculine|feminine|male|female')
    $errorFlag = $raw -match '(?i)fatal error|failed to initialize|graphics device error'
    $state = if ($errorFlag) {'ERROR'} elseif ($terms) {'TERMS_OR_PRIVACY_REVIEW'} elseif ($login -and @($homeHits).Count -lt 2) {'LOGIN_REVIEW'} elseif (@($editHits).Count -ge 4) {'EDITOR_CANDIDATE'} elseif (@($homeHits).Count -ge 2) {'HOME_CANDIDATE'} elseif ($base) {'BASE_SELECTION_CANDIDATE'} else {'UNKNOWN'}
    [pscustomobject]@{State=$state;Home=@($homeHits).Count;Edit=@($editHits).Count;Terms=$terms;Login=$login;Error=$errorFlag;Base=$base}
}
if ((Get-State 'Sample Models Recently Edited Models').State -ne 'HOME_CANDIDATE' -or (Get-State 'Terms of Use Sample Models Recently Edited Models').State -ne 'TERMS_OR_PRIVACY_REVIEW' -or (Get-State 'Face Hairstyle Body Outfit').State -ne 'EDITOR_CANDIDATE' -or (Get-State '').State -ne 'UNKNOWN' -or (Get-State 'Sign in pixiv account').State -ne 'LOGIN_REVIEW') { throw 'STATE_FIXTURE_FAIL' }
Write-Output 'WINDOWS_SURFACE_CLASSIFIER_5_CASES_PASS'
if ((Get-State 'Create a New Model').State -ne 'UNKNOWN' -or (Get-State 'Fatal error Face Hairstyle Body Outfit').State -ne 'ERROR') { throw 'STATE_NEGATIVE_FIXTURE_FAIL' }
Write-Output 'WINDOWS_SURFACE_NEGATIVE_2_CASES_PASS'
function Test-ClientBounds([int]$x,[int]$y,[int]$w,[int]$h,[int]$sx,[int]$sy,[int]$sw,[int]$sh,[int]$limit) {
    return ($w -ge 320 -and $h -ge 200 -and $w -le $limit -and $h -le $limit -and $sw -ge 320 -and $sh -ge 200 -and $x -ge $sx -and $y -ge $sy -and ($x+$w) -le ($sx+$sw) -and ($y+$h) -le ($sy+$sh))
}
if (!(Test-ClientBounds 0 0 1024 768 0 0 1024 768 4096) -or !(Test-ClientBounds -800 0 800 600 -800 0 800 600 4096) -or (Test-ClientBounds -1 0 1024 768 0 0 1024 768 4096) -or (Test-ClientBounds 0 0 1920 1080 0 0 1024 768 4096) -or (Test-ClientBounds 0 0 319 200 0 0 1024 768 4096) -or (Test-ClientBounds 0 0 5000 1000 0 0 6000 1200 4096)) { throw 'BOUNDS_FIXTURE_FAIL' }
Write-Output 'WINDOWS_BOUNDS_6_CASES_PASS'
if ($FixtureOnly) { return }
if ($ProcId -le 0 -or [string]::IsNullOrWhiteSpace($ExpectedPath)) { throw 'TARGET_ARGUMENTS_REQUIRED' }
$proc = Get-Process -Id $ProcId
if ($proc.Path -ne $ExpectedPath -or $proc.MainWindowHandle -eq [IntPtr]::Zero -or !$proc.Responding) { throw 'TARGET_IDENTITY_HOLD' }
function Report-State($s,[string]$method) {
    Write-Output "WINDOWS_SURFACE method=$method state=$($s.State) home=$($s.Home) edit=$($s.Edit) terms=$($s.Terms) login=$($s.Login) error=$($s.Error) base=$($s.Base)"
}
try {
    Add-Type -AssemblyName UIAutomationClient,UIAutomationTypes
    $root = [Windows.Automation.AutomationElement]::FromHandle($proc.MainWindowHandle)
    $nodes = $root.FindAll([Windows.Automation.TreeScope]::Descendants,[Windows.Automation.Condition]::TrueCondition)
    $names = @($root.Current.Name)
    for ($i=0; $i -lt [Math]::Min(300,$nodes.Count); $i++) {
        if ($nodes.Item($i).Current.ProcessId -eq $ProcId) { $names += $nodes.Item($i).Current.Name }
    }
    $s = Get-State ($names -join ' ')
    Report-State $s 'UIA'
    if ($s.State -ne 'UNKNOWN') { return }
} catch { Write-Output 'WINDOWS_UIA_UNAVAILABLE' }
# Unity may expose only a root window. Capture only foreground target client bounds, no input.
Add-Type -AssemblyName System.Drawing,System.Windows.Forms,System.Runtime.WindowsRuntime
Add-Type -TypeDefinition @'
using System;
using System.Runtime.InteropServices;
public static class TwoSurface {
 [StructLayout(LayoutKind.Sequential)] public struct RECT { public int Left,Top,Right,Bottom; }
 [StructLayout(LayoutKind.Sequential)] public struct POINT { public int X,Y; }
 [DllImport("user32.dll")] public static extern IntPtr GetForegroundWindow();
 [DllImport("user32.dll")] public static extern uint GetWindowThreadProcessId(IntPtr h,out uint p);
 [DllImport("user32.dll")] public static extern bool GetClientRect(IntPtr h,out RECT r);
 [DllImport("user32.dll")] public static extern bool ClientToScreen(IntPtr h,ref POINT p);
 [DllImport("user32.dll")] public static extern bool SetProcessDPIAware();
 [DllImport("user32.dll")] public static extern IntPtr SetThreadDpiAwarenessContext(IntPtr value);
 [DllImport("user32.dll")] public static extern int GetSystemMetrics(int nIndex);
 [DllImport("user32.dll")] public static extern uint GetDpiForWindow(IntPtr h);
 [DllImport("user32.dll")] public static extern bool IsIconic(IntPtr h);
 [DllImport("user32.dll")] public static extern bool ShowWindowAsync(IntPtr h,int command);
}
'@
$null = [TwoSurface]::SetProcessDPIAware()
$null = [Windows.Storage.StorageFile,Windows.Storage,ContentType=WindowsRuntime]
$null = [Windows.Storage.FileAccessMode,Windows.Storage,ContentType=WindowsRuntime]
$null = [Windows.Storage.Streams.IRandomAccessStream,Windows.Storage.Streams,ContentType=WindowsRuntime]
$null = [Windows.Graphics.Imaging.BitmapDecoder,Windows.Graphics.Imaging,ContentType=WindowsRuntime]
$null = [Windows.Graphics.Imaging.SoftwareBitmap,Windows.Graphics.Imaging,ContentType=WindowsRuntime]
$null = [Windows.Media.Ocr.OcrEngine,Windows.Foundation,ContentType=WindowsRuntime]
$null = [Windows.Media.Ocr.OcrResult,Windows.Foundation,ContentType=WindowsRuntime]
$methods = @([System.WindowsRuntimeSystemExtensions].GetMethods() | Where-Object { $_.Name -eq 'AsTask' -and $_.IsGenericMethodDefinition -and $_.GetGenericArguments().Count -eq 1 -and $_.GetParameters().Count -eq 1 -and $_.GetParameters()[0].ParameterType.Name -eq ('IAsyncOperation' + [char]96 + '1') })
if ($methods.Count -ne 1) { throw 'WINRT_TASK_BRIDGE_HOLD' }
function Await-Result($op,[type]$type) {
    $task = $methods[0].MakeGenericMethod($type).Invoke($null,@($op))
    if (!$task.Wait(15000)) { throw 'OCR_TIMEOUT' }
    return $task.Result
}
$engine = [Windows.Media.Ocr.OcrEngine]::TryCreateFromUserProfileLanguages()
if ($null -eq $engine) { throw 'OCR_LANGUAGE_UNAVAILABLE' }
function Read-LocalBitmap([string]$filePath) {
    $file = Await-Result ([Windows.Storage.StorageFile]::GetFileFromPathAsync($filePath)) ([Windows.Storage.StorageFile])
    $stream = Await-Result ($file.OpenAsync([Windows.Storage.FileAccessMode]::Read)) ([Windows.Storage.Streams.IRandomAccessStream])
    try {
        $decoder = Await-Result ([Windows.Graphics.Imaging.BitmapDecoder]::CreateAsync($stream)) ([Windows.Graphics.Imaging.BitmapDecoder])
        $bitmap = Await-Result ($decoder.GetSoftwareBitmapAsync()) ([Windows.Graphics.Imaging.SoftwareBitmap])
        try { return (Await-Result ($engine.RecognizeAsync($bitmap)) ([Windows.Media.Ocr.OcrResult])).Text } finally { $bitmap.Dispose() }
    } finally { $stream.Dispose() }
}
$tmp = Join-Path $env:RUNNER_TEMP ('two-surface-' + [guid]::NewGuid().ToString('N') + '.png')
try {
    $fixture = New-Object System.Drawing.Bitmap 800,180
    $g = [Drawing.Graphics]::FromImage($fixture)
    $font = New-Object Drawing.Font 'Arial',28
    try {
        $g.Clear([Drawing.Color]::White)
        $g.DrawString('Sample Models Recently Edited Models',$font,[Drawing.Brushes]::Black,10,20)
        $fixture.Save($tmp,[Drawing.Imaging.ImageFormat]::Png)
    } finally { $font.Dispose(); $g.Dispose(); $fixture.Dispose() }
    if ((Get-State (Read-LocalBitmap $tmp)).State -ne 'HOME_CANDIDATE') { throw 'OCR_SYNTHETIC_FIXTURE_FAIL' }
    Write-Output 'WINDOWS_OCR_SYNTHETIC_PASS'
    Remove-Item -LiteralPath $tmp -Force
    # Same thread and native coordinate space for client and screen; never crop a partial window.
    $priorDpiContext = [TwoSurface]::SetThreadDpiAwarenessContext([IntPtr](-4))
    if ($priorDpiContext -eq [IntPtr]::Zero) { throw 'PER_MONITOR_DPI_CONTEXT_HOLD' }
    function Measure-Target {
        $proc.Refresh()
        $hwnd = $proc.MainWindowHandle
        [uint32]$owner = 0
        $null = [TwoSurface]::GetWindowThreadProcessId($hwnd,[ref]$owner)
        if ($proc.HasExited -or $proc.Path -ne $ExpectedPath -or $hwnd -eq [IntPtr]::Zero -or $owner -ne $ProcId -or [TwoSurface]::GetForegroundWindow() -ne $hwnd -or [TwoSurface]::IsIconic($hwnd)) { throw 'TARGET_NOT_FOREGROUND_HOLD' }
        $rect = New-Object TwoSurface+RECT
        $origin = New-Object TwoSurface+POINT
        if (![TwoSurface]::GetClientRect($hwnd,[ref]$rect) -or ![TwoSurface]::ClientToScreen($hwnd,[ref]$origin)) { throw 'CLIENT_BOUNDS_HOLD' }
        $width = $rect.Right-$rect.Left; $height = $rect.Bottom-$rect.Top
        $sx = [TwoSurface]::GetSystemMetrics(76); $sy = [TwoSurface]::GetSystemMetrics(77)
        $sw = [TwoSurface]::GetSystemMetrics(78); $sh = [TwoSurface]::GetSystemMetrics(79)
        $monitors = [TwoSurface]::GetSystemMetrics(80)
        $dpi = [TwoSurface]::GetDpiForWindow($hwnd)
        $maxDim = [Windows.Media.Ocr.OcrEngine]::MaxImageDimension
        Write-Host "WINDOWS_BOUNDS client=$($origin.X),$($origin.Y),$width,$height screen=$sx,$sy,$sw,$sh dpi=$dpi monitors=$monitors ocr_limit=$maxDim"
        if ($monitors -ne 1 -or $sw -lt 320 -or $sh -lt 200 -or $dpi -eq 0) { throw 'DISPLAY_ENVIRONMENT_HOLD' }
        $fits = Test-ClientBounds $origin.X $origin.Y $width $height $sx $sy $sw $sh $maxDim
        return [pscustomobject]@{Handle=$hwnd;X=$origin.X;Y=$origin.Y;Width=$width;Height=$height;Fits=$fits}
    }
    $measured = Measure-Target
    if (!$measured.Fits) {
        # Resize only the already verified foreground target; no clicks, modal acceptance or display changes.
        if (![TwoSurface]::ShowWindowAsync($measured.Handle,3)) { throw 'TARGET_MAXIMIZE_REQUEST_FAILED' }
        Start-Sleep -Seconds 3
        $after = Measure-Target
        if ($after.Handle -ne $measured.Handle) { throw 'TARGET_WINDOW_CHANGED_HOLD' }
        $measured = $after
        Write-Output "WINDOWS_MAXIMIZE_REMEASURE fits=$($measured.Fits)"
    }
    if (!$measured.Fits) { throw 'CLIENT_BOUNDS_UNSAFE_HOLD' }
    $hwnd = $measured.Handle
    $width = $measured.Width; $height = $measured.Height
    $capture = New-Object Drawing.Bitmap $width,$height
    $g = [Drawing.Graphics]::FromImage($capture)
    try {
        $g.CopyFromScreen($measured.X,$measured.Y,0,0,$capture.Size)
        $post = Measure-Target
        if (!$post.Fits -or $post.Handle -ne $hwnd -or $post.X -ne $measured.X -or $post.Y -ne $measured.Y -or $post.Width -ne $width -or $post.Height -ne $height) { throw 'CAPTURE_GEOMETRY_CHANGED_HOLD' }
        $colors = @{}
        for ($y=0;$y -lt $height;$y += [Math]::Max(1,[int]($height/16))) { for ($x=0;$x -lt $width;$x += [Math]::Max(1,[int]($width/16))) { $colors[$capture.GetPixel($x,$y).ToArgb()] = $true } }
        Write-Output "WINDOWS_CLIENT_CAPTURE width=$width height=$height sampled_colors=$($colors.Count)"
        if ($colors.Count -lt 4) { throw 'CLIENT_SURFACE_LOW_VARIANCE_HOLD' }
        $capture.Save($tmp,[Drawing.Imaging.ImageFormat]::Png)
    } finally { $g.Dispose(); $capture.Dispose() }
    $recognized = Read-LocalBitmap $tmp
    $wordCount = @([regex]::Matches([string]$recognized,'\S+')).Count
    Write-Output "WINDOWS_OCR_COUNTS chars=$(([string]$recognized).Length) words=$wordCount"
    $s = Get-State $recognized
    Report-State $s 'LOCAL_OCR'
    if ($s.State -eq 'UNKNOWN') { throw 'UNRECOGNIZED_SURFACE_HOLD' }
} finally {
    if ($null -ne $priorDpiContext -and $priorDpiContext -ne [IntPtr]::Zero) { $null = [TwoSurface]::SetThreadDpiAwarenessContext($priorDpiContext) }
    if (Test-Path -LiteralPath $tmp) { Remove-Item -LiteralPath $tmp -Force }
}
