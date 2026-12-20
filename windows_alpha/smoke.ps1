# Run from the downloaded artifact on a new runner. No checkout, Python action or pip.
$ErrorActionPreference = 'Stop'
$evidence = New-Item -Type Directory -Path "$PWD/evidence" -Force
$package = Get-Item "$PSScriptRoot/BATMAN-Alpha-A03-Windows-x64.zip"
$expected = ((Get-Content "$($package.FullName).sha256" -Raw).Trim() -split '\s+')[0]
if ((Get-FileHash $package.FullName -Algorithm SHA256).Hash -ne $expected) { throw 'ZIP checksum mismatch' }
if (Test-Path "$env:LOCALAPPDATA/Mark-LVIII") { throw 'Expected a host without MARK' }

Add-Type -AssemblyName System.Drawing
Add-Type -TypeDefinition @'
using System;
using System.Runtime.InteropServices;
public static class NativeFrame {
    [StructLayout(LayoutKind.Sequential)]
    public struct Rect { public int Left, Top, Right, Bottom; }
    [DllImport("user32.dll")] public static extern bool GetWindowRect(IntPtr h, out Rect rect);
    [DllImport("user32.dll")] public static extern bool IsWindowVisible(IntPtr h);
    [DllImport("user32.dll")] public static extern bool PrintWindow(IntPtr h, IntPtr dc, uint flags);
}
'@

function Save-BatmanWindow([IntPtr]$Handle, [string]$FileName) {
    $bounds = New-Object NativeFrame+Rect
    if (-not [NativeFrame]::IsWindowVisible($Handle) -or
        -not [NativeFrame]::GetWindowRect($Handle, [ref]$bounds)) { throw 'Window hidden or gone' }
    $w = $bounds.Right - $bounds.Left
    $h = $bounds.Bottom - $bounds.Top
    if ($w -lt 600 -or $h -lt 400) { throw "Unexpected geometry $w x $h" }
    $frame = [Drawing.Bitmap]::new($w, $h, [Drawing.Imaging.PixelFormat]::Format24bppRgb)
    try {
        $graphics = [Drawing.Graphics]::FromImage($frame)
        try {
            $dc = $graphics.GetHdc()
            try { $ok = [NativeFrame]::PrintWindow($Handle, $dc, 2) }
            finally { $graphics.ReleaseHdc($dc) }
        } finally { $graphics.Dispose() }
        if (-not $ok) { throw 'PrintWindow failed' }
        $palette = [Collections.Generic.HashSet[int]]::new()
        for ($x=0; $x -lt $w; $x+=7) {
            for ($y=0; $y -lt $h; $y+=7) { [void]$palette.Add($frame.GetPixel($x,$y).ToArgb()) }
        }
        if ($palette.Count -lt 32) { throw "Blank window ($($palette.Count) sampled colours)" }
        $frame.Save($FileName, [Drawing.Imaging.ImageFormat]::Png)
    } finally { $frame.Dispose() }
}

# The hosted image may include py.exe in the Windows directory.
# Give the test process an empty search directory and inspect the actual loaded DLLs.
$env:PATH = (New-Item -Type Directory -Path "$env:RUNNER_TEMP/A03-empty-path").FullName
foreach ($name in 'PYTHONPATH','PYTHONHOME','VIRTUAL_ENV','QT_PLUGIN_PATH','QT_QPA_PLATFORM','pythonLocation') {
    Remove-Item "Env:$name" -ErrorAction SilentlyContinue
}
$hostPython = @(Get-Command -Name python.exe,pythonw.exe,py.exe -CommandType Application -ErrorAction SilentlyContinue)
if ($hostPython.Count) { throw "Host Python on PATH $($hostPython.Source)" }
Write-Output 'Isolated PATH verified. Testing the extracted native application.'
foreach ($i in 1..3) {
    $dest = Join-Path $env:RUNNER_TEMP "A03 fresh $i"
    if (Test-Path $dest) { throw "Destination exists $dest" }
    [IO.Compression.ZipFile]::ExtractToDirectory($package.FullName, $dest)
    $root = Join-Path $dest 'BATMAN-Alpha'
    $build = Get-Content "$root/BUILD.json" -Raw | ConvertFrom-Json
    if ($build.revision -cne $env:GITHUB_SHA) { throw 'Revision mismatch' }
    $exe = Join-Path $root 'BATMAN.exe'
    if ((Get-FileHash $exe -Algorithm SHA256).Hash -ne $build.launcher_sha256) { throw 'EXE checksum mismatch' }
    $profiles = Join-Path $root 'app/config/batman_profiles.json'
    if ((Test-Path $profiles) -or (Test-Path "$root/app/config/api_keys.json")) { throw 'Dirty installation' }
    $p = Start-Process -FilePath $exe -WorkingDirectory $dest -PassThru
    try {
        $deadline = (Get-Date).AddSeconds(75)
        do {
            Start-Sleep -Milliseconds 400
            $p.Refresh()
            if ($p.HasExited -or (Test-Path "$root/startup-error.txt")) { throw 'BATMAN failed during startup' }
            if ((Get-Date) -gt $deadline) { throw "No BATMAN 1.0 window. Last title $($p.MainWindowTitle)" }
        } until ($p.MainWindowHandle -ne 0 -and $p.MainWindowTitle -like '*BATMAN 1.0*')
        Start-Sleep -Seconds 3
        $p.Refresh()
        if ($p.HasExited -or -not $p.Responding) { throw 'Unresponsive desktop' }
        $title = $p.MainWindowTitle
        $modules = @($p.Modules | Where-Object { $_.ModuleName -in 'python312.dll','Qt6Core.dll','qwindows.dll' })
        if ($modules.Count -ne 3) { throw "Missing runtime modules $($modules.ModuleName)" }
        foreach ($mod in $modules) {
            if (-not $mod.FileName.StartsWith("$root\runtime\", [StringComparison]::OrdinalIgnoreCase)) {
                throw "Unexpected module location $($mod.FileName)"
            }
        }
        $rows = @(Get-Content $profiles -Raw | ConvertFrom-Json)
        # Registry growth is additive; validate the stable built-in identities, not a fixed row count.
        $profileIds = @($rows | ForEach-Object { [string]$_.id })
        $requiredProfileIds = @('alfred','jarvis','edith','friday','ultron','vision','karen')
        $missingProfileIds = @($requiredProfileIds | Where-Object { $_ -notin $profileIds })
        if ($missingProfileIds.Count -gt 0) {
            throw "Missing built-in profiles: $($missingProfileIds -join ', ')"
        }
        $png = "$($evidence.FullName)/launch-$i.png"
        Save-BatmanWindow $p.MainWindowHandle $png
        if (-not $p.CloseMainWindow() -or -not $p.WaitForExit(20000) -or $p.ExitCode -ne 0) {
            throw 'BATMAN did not close successfully'
        }
        $report = [ordered]@{
            launch=$i; revision=$build.revision; zip_sha256=$expected; exe_sha256=$build.launcher_sha256
            pid=$p.Id; title=$title; visible=$true; responding=$true; exit_code=$p.ExitCode
            runtime=@($modules | ForEach-Object { $_.FileName.Substring($root.Length + 1) })
            profiles=$rows.Count; host_python_on_path=$false; mark_installed=$false
            capture='Win32 PrintWindow'; image_sha256=(Get-FileHash $png -Algorithm SHA256).Hash
            setup_only=$true; audio_model_tested=$false
        } | ConvertTo-Json -Depth 4
        $report | Set-Content "$($evidence.FullName)/launch-$i.json" -Encoding utf8
        Write-Output $report
    } finally {
        if (-not $p.HasExited) { $p.Kill() }
        if (Test-Path "$root/startup-error.txt") { Get-Content "$root/startup-error.txt" }
        $p.Dispose()
    }
}
