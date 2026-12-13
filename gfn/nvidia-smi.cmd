@echo off
rem GeForce NOW refuses to start nvidia-smi.exe ("Access is denied"). jasna-gfn.cmd puts this folder first on PATH, so Jasna
rem runs this file instead; it reads the same values from the driver's nvml.dll with the patch's own Python.
"%~dp0python\python.exe" -I "%~dp0nvidia_cards.py" %*
exit /b %ERRORLEVEL%
