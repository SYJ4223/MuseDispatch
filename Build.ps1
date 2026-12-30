$csc='C:\Windows\Microsoft.NET\Framework64\v4.0.30319\csc.exe'
& $csc /nologo /target:winexe /platform:x64 /codepage:65001 /reference:System.IO.Compression.dll /reference:System.IO.Compression.FileSystem.dll /resource:..\Release\MuseDispatch-6.1.0-source.zip,source /out:..\Release\MuseDispatch-6.1.0-Setup.exe Setup.cs
if($LASTEXITCODE){throw 'build'}