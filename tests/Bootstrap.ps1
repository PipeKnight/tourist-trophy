# Invoke the package's own tool installer in a separate .NET Framework
# process. This tests the stage between disc validation and desktop.py.
param([string]$Launcher,[string]$Support,[string]$Tools,[string]$Mode,[string]$Marker)
$ErrorActionPreference = 'Stop'
$env:PSModulePath = "$PSHOME\Modules"
$assembly = [Reflection.Assembly]::LoadFile($Launcher)
$flags = [Reflection.BindingFlags]::NonPublic -bor [Reflection.BindingFlags]::Static
$method = $assembly.GetType('Launcher',$true).GetMethod('EnsureTools',$flags)
if (!$method) { throw 'Expected EnsureTools on Launcher' }
if ($Mode -eq 'race') {
    [IO.File]::WriteAllText($Marker,'ready')
    $timer = [Diagnostics.Stopwatch]::StartNew()
    while (![IO.File]::Exists("$Marker.go")) {
        if ($timer.Elapsed.TotalSeconds -gt 30) { throw 'Missing start signal' }
        Start-Sleep -Milliseconds 10
    }
}
$begin = [DateTime]::UtcNow.Ticks
try {
    $code = $method.Invoke($null,@("$PSHOME\powershell.exe",$Support,$Tools,($Mode -eq 'direct')))
} catch {
    [Console]::Error.WriteLine($_.Exception.GetBaseException().Message)
    exit 1
}
Write-Output "Installer interval $begin $([DateTime]::UtcNow.Ticks)"
exit $code
