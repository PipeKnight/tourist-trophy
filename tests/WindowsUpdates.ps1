# Use the actual CMake path selection, including the fallback for volumes without short names.
param([string]$Launcher,[string]$Tools,[string]$Scratch)
$ErrorActionPreference = 'Stop'
$assembly = [Reflection.Assembly]::LoadFile($Launcher)
$flags = [Reflection.BindingFlags]::NonPublic -bor [Reflection.BindingFlags]::Static
$method = $assembly.GetType('Launcher',$true).GetMethod('CMakeBin',$flags)
$bin = $method.Invoke($null,@($Tools,$Scratch))
if ($bin.Contains('[') -or !(Test-Path -LiteralPath "$bin\cmake.exe")) { throw "Bad CMake path $bin" }
Write-Output $bin
