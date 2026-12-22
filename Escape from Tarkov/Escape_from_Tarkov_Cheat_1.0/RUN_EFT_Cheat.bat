@echo off
rem Re-open inside a console that never closes by itself
if /i not "%~1"=="__inner" (
  start "Escape from Tarkov Cheat" cmd /k ""%~f0" __inner"
  exit /b
)
setlocal EnableExtensions
cd /d "%~dp0"
title Escape from Tarkov Cheat 1.0
set "LOG=%~dp0run_log.txt"
echo ===== %date% %time% =====> "%LOG%"
echo.
echo  ESCAPE FROM TARKOV CHEAT 1.0 - launcher
echo  ---------------------------------------
echo  Folder: %~dp0
echo.

if not exist "%~dp0Escape_from_Tarkov_Cheat.py" (
  echo  [ERROR] Escape_from_Tarkov_Cheat.py was not found next to this file.
  echo  Unzip the whole archive first ^(right click - Extract All^) and run the .bat from that folder.
  echo [ERROR] script not found>> "%LOG%"
  goto :done
)

call :findpy
if not defined PY (
  echo  [ERROR] Python 3 was not found.
  echo  Install Python 3.10+ from https://www.python.org/downloads/
  echo  and tick "Add Python to PATH" during installation, then run this file again.
  echo [ERROR] python not found>> "%LOG%"
  goto :done
)
echo  Python: %PY%
%PY% --version
%PY% --version>> "%LOG%" 2>&1

%PY% -c "import PySide6" 1>nul 2>nul
if errorlevel 1 (
  echo.
  echo  Installing PySide6 - please wait 1-3 minutes...
  %PY% -m pip install --upgrade pip>> "%LOG%" 2>&1
  %PY% -m pip install --upgrade PySide6
  %PY% -c "import PySide6" 1>nul 2>nul
  if errorlevel 1 (
    echo  [ERROR] PySide6 could not be installed. See run_log.txt
    echo [ERROR] PySide6 install failed>> "%LOG%"
    goto :done
  )
)

echo.
echo  Starting the program... keep this window open while the program runs.
%PY% "%~dp0Escape_from_Tarkov_Cheat.py" --no-splash>> "%LOG%" 2>&1
set "CODE=%errorlevel%"
echo exit code %CODE%>> "%LOG%"
if "%CODE%"=="0" (
  echo  Program closed normally.
) else (
  echo.
  echo  [ERROR] The program stopped with code %CODE%. Last lines of run_log.txt:
  echo  ---------------------------------------
  type "%LOG%"
)
goto :done

:findpy
set "PY="
py -3 -c "import sys" 1>nul 2>nul
if not errorlevel 1 (
  set "PY=py -3"
  goto :eof
)
python -c "import sys; sys.exit(0 if sys.version_info[0]==3 else 1)" 1>nul 2>nul
if not errorlevel 1 (
  set "PY=python"
  goto :eof
)
for %%V in (313 312 311 310) do (
  if exist "%LocalAppData%\Programs\Python\Python%%V\python.exe" (
    set "PY="%LocalAppData%\Programs\Python\Python%%V\python.exe""
    goto :eof
  )
)
goto :eof

:done
echo.
echo  Log file: %LOG%
echo  You can close this window now.
