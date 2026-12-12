@echo off
chcp 65001 >nul
cd /d "%~dp0"

rem 依次尝试：安装版布局 -> 开发版布局 -> PATH 里的 pythonw
set "PYW="
if exist "%~dp0runtime\main\Scripts\pythonw.exe" set "PYW=%~dp0runtime\main\Scripts\pythonw.exe"
if not defined PYW if exist "%~dp0..\envs\tsoi\Scripts\pythonw.exe" set "PYW=%~dp0..\envs\tsoi\Scripts\pythonw.exe"
if not defined PYW set "PYW=pythonw"

start "" "%PYW%" -m tsoi_dub.gui
