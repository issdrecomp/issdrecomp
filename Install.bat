@echo off
rem ISS Deluxe Recomp installer. Double-click to open it.
rem Choose the original game (.zip, .cue/.bin or the folder with both) and click Install.
start "" powershell.exe -NoProfile -ExecutionPolicy Bypass -STA -WindowStyle Hidden -File "%~dp0installer\installer-windows.ps1"
