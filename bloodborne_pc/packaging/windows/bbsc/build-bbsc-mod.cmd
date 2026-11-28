@echo off
rem Builds bbsc.dll (BBSC's mod for BBport) from a BBSC source tree with this folder's patches
rem applied (README.md). Needs VS 2022 Build Tools (MSVC libraries and link.exe) and MSYS2 CLANG64's
rem clang, used in cl mode; BBSC's own emulator\mod\build-mod.cmd expects clang-cl from a full Visual
rem Studio install and D:\BBSC.
rem   build-bbsc-mod.cmd <BBSC source> <output folder> <fmt include folder> <xbyak folder>
rem fmt: the folder holding fmt\format.h (BBSC's externals\fmt\include, or MSYS2's clang64\include
rem copied on its own: not the whole clang64\include, whose C headers would shadow MSVC's).
rem xbyak: the folder holding xbyak\xbyak.h (BBSC's externals\xbyak, or gpu\third_party\xbyak here).
setlocal
if "%~4"=="" (
  echo usage: %~nx0 ^<BBSC source^> ^<output folder^> ^<fmt include folder^> ^<xbyak folder^>
  exit /b 2
)
set "SRC=%~f1\emulator\mod\"
set "OUT=%~f2"
set "OBJ=%~f2\obj"
set "FMT=%~f3"
set "XBYAK=%~f4"
if not exist "%SRC%bbsc_mod.cpp" (
  echo no BBSC source at %~f1
  exit /b 2
)
call "C:\Program Files (x86)\Microsoft Visual Studio\2022\BuildTools\VC\Auxiliary\Build\vcvars64.bat" >nul || exit /b 1
if not exist "%OBJ%" mkdir "%OBJ%"
if exist "%OUT%\bbsc.dll" del "%OUT%\bbsc.dll"
rem BBSC's flags; /c because MSYS2's clang has no clang_rt.builtins for the msvc target, so
rem MSVC's link.exe links.
set CC=C:\msys64\clang64\bin\clang.exe --driver-mode=cl --target=x86_64-pc-windows-msvc
set FLAGS=/nologo /std:c++latest /O2 /MT /EHsc /W3 /DNOMINMAX /DWIN32_LEAN_AND_MEAN /D_CRT_SECURE_NO_WARNINGS /DBBSC_MOD /DFMT_HEADER_ONLY /I "%SRC%shim" /I "%SRC%..\src" /I "%FMT%" /I "%XBYAK%"
%CC% %FLAGS% /c "%SRC%bbsc_mod.cpp" "%SRC%bbsc_hooks.cpp" "%SRC%bbsc_relay.cpp" "%SRC%bbsc_channel.cpp" "%SRC%bbsc_http.cpp" "%SRC%bbsc_discord.cpp" "%SRC%..\src\core\bbsc_memscan.cpp" "%SRC%..\src\core\bloodborne_re.cpp" /Fo"%OBJ%\\" || exit /b 1
link /nologo /DLL /OUT:"%OUT%\bbsc.dll" "%OBJ%\*.obj" ws2_32.lib winhttp.lib user32.lib libcmt.lib || exit /b 1
echo built %OUT%\bbsc.dll
