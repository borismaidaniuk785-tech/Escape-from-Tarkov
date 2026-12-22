@echo off
if /i not "%~1"=="__inner" (
  start "Escape from Tarkov Cheat - EXE build" cmd /k ""%~f0" __inner"
  exit /b
)
setlocal EnableExtensions
cd /d "%~dp0"
title Escape from Tarkov Cheat 1.0 - EXE build
set "LOG=%~dp0build_log.txt"
echo ===== %date% %time% =====> "%LOG%"
echo.
echo  ESCAPE FROM TARKOV CHEAT 1.0 - EXE builder
echo  -------------------------------------------

if not exist "%~dp0Escape_from_Tarkov_Cheat.py" (
  echo  [ERROR] Escape_from_Tarkov_Cheat.py not found. Unzip the whole archive first.
  goto :done
)
call :findpy
if not defined PY (
  echo  [ERROR] Python 3 not found. Install Python 3.10+ and tick "Add Python to PATH".
  goto :done
)
echo  Python: %PY%
echo.
echo  [1/3] Installing PySide6 and PyInstaller...
%PY% -m pip install --upgrade pip>> "%LOG%" 2>&1
%PY% -m pip install --upgrade PySide6 pyinstaller
if errorlevel 1 (
  echo  [ERROR] pip install failed. See build_log.txt
  goto :done
)
echo.
echo  [2/3] Building EXE - this takes 1-5 minutes...
if exist "%~dp0build" rmdir /s /q "%~dp0build"
%PY% -m PyInstaller --noconfirm --clean --onefile --windowed --name "Escape_from_Tarkov_Cheat" --icon "%~dp0eft_cheat.ico" --distpath "%~dp0dist" --workpath "%~dp0build" --specpath "%~dp0build" "%~dp0Escape_from_Tarkov_Cheat.py">> "%LOG%" 2>&1
if errorlevel 1 (
  echo  [ERROR] Build failed. Last lines of build_log.txt:
  powershell -NoProfile -Command "Get-Content -Tail 25 '%LOG%'"
  goto :done
)
echo.
echo  [3/3] Copying assets...
if exist "%~dp0assets" xcopy /E /I /Y "%~dp0assets" "%~dp0dist\assets" >nul
echo.
echo  DONE:  %~dp0dist\Escape_from_Tarkov_Cheat.exe
start "" explorer "%~dp0dist"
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
