@echo off
rem Double-click to build a timetable from Timetable_Questionnaire.xlsx.
rem You can also drag a filled questionnaire (.xlsx) onto this file.
setlocal
cd /d "%~dp0"
title Timetable Builder

set "Q=%~1"
if "%Q%"=="" set "Q=Timetable_Questionnaire.xlsx"

if exist ".venv\Scripts\python.exe" goto :run

echo First run: setting things up. This happens once and needs internet...
set "PY="
where py >nul 2>nul && set "PY=py -3"
if not defined PY where python >nul 2>nul && set "PY=python"
if not defined PY goto :nopython
%PY% -m venv .venv || goto :nopython
".venv\Scripts\python.exe" -m pip install --quiet --upgrade pip
".venv\Scripts\python.exe" -m pip install --quiet -e . || goto :fail

:run
echo Building your timetable from "%Q%" ...
echo.
".venv\Scripts\python.exe" -m timetable_builder from-questionnaire --input "%Q%" --out output --open
if errorlevel 1 goto :fail
echo.
echo Done. Your timetable is open in the browser.
echo The spreadsheet for Excel or Google Sheets is in the "output" folder.
start "" "output"
pause
exit /b 0

:nopython
echo.
echo Python 3.10 or newer is needed and was not found.
echo Install it from https://www.python.org/downloads/ and tick "Add python.exe to PATH",
echo then double-click Build_Timetable.bat again.
pause
exit /b 1

:fail
echo.
echo The timetable was not built. Read the message above, fix the questionnaire, save it,
echo and double-click Build_Timetable.bat again.
pause
exit /b 1
