@echo off
rem GeForce NOW refuses to start nvidia-smi.exe ("Access is denied"). This file sits next to jasna.exe: the official jasna.exe replaces
rem PATH with its own folders at start (its folder first, then ".", then C:\bin), so a folder added to PATH before it starts is dropped,
rem and Jasna fell back to C:\Windows\System32\nvidia-smi.exe. From its own folder it finds this file first. It reads the same values
rem from the driver's nvml.dll with the patch's own Python.
rem "exit", not "exit /b": with jasna.exe's PATH (no System32) a cmd AutoRun such as "chcp 65001" fails, and then "exit /b" ends with 1
rem even after Python ended with 0; Jasna reads that as nvidia-smi failing. "exit" ends cmd with Python's code. Run by hand in a cmd
rem window, it closes the window: use "cmd /c nvidia-smi.cmd ..." there.
"%~dp0gfn\python\python.exe" -I "%~dp0gfn\nvidia_cards.py" %*
exit %ERRORLEVEL%
