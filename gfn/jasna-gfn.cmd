@echo off
rem Starts the official jasna.exe in this folder with gfn\ first on PATH, so its nvidia-smi.cmd answers in place of the
rem nvidia-smi.exe that GeForce NOW refuses to start.
rem No parenthesised blocks: cmd expands %~dp0 and %* inside a block before running it, so a ")" in the folder name or in an
rem argument (I:\Jasna (1)\, C:\Videos (1)\a.mp4) would end the block early.
setlocal
if not exist "%~dp0jasna.exe" goto no_jasna
if not exist "%~dp0gfn\python\python.exe" goto no_python
set "PATH=%~dp0gfn;%PATH%"
if "%~1"=="" goto gui
"%~dp0jasna.exe" %*
exit /b %ERRORLEVEL%

:gui
start "" "%~dp0jasna.exe"
exit /b 0

:no_jasna
echo jasna.exe is not in "%~dp0"
echo Unpack the GFN patch into the folder that has jasna.exe.
pause
exit /b 1

:no_python
echo "%~dp0gfn\python\python.exe" is missing. Unpack the whole GFN patch again.
pause
exit /b 1
