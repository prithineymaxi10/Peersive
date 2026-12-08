@echo off
rem Builds Peersive for Windows  -  double-click this file on a Windows PC. Needs Python 3.11 or newer (python.org, tick "Add to PATH").
rem Result: dist\Peersive\Peersive.exe (the program folder), and, if Inno Setup 6 is installed, dist\Peersive-Setup-<version>.exe (the installer).
cd /d "%~dp0"
echo.
echo  Building Peersive. This takes a few minutes the first time.
echo.
where py >nul 2>nul
if errorlevel 1 (
  echo  Python was not found. Install it from https://www.python.org/downloads/ and tick "Add python.exe to PATH", then run this again.
  pause & exit /b 1
)
if not exist .venv-build ( py -3 -m venv .venv-build || goto :fail )
call .venv-build\Scripts\activate.bat
python -m pip install --upgrade pip >nul
pip install -r requirements.txt -r requirements-build.txt || goto :fail
set PEERSIVE_ONEDIR=1
pyinstaller --noconfirm --clean peersive.spec || goto :fail
if not exist dist\Peersive\Peersive.exe goto :fail
for /f %%v in ('python -c "from server.config import VERSION; print(VERSION)"') do set VERSION=%%v
set ISCC=
if exist "%ProgramFiles(x86)%\Inno Setup 6\ISCC.exe" set ISCC=%ProgramFiles(x86)%\Inno Setup 6\ISCC.exe
if exist "%ProgramFiles%\Inno Setup 6\ISCC.exe" set ISCC=%ProgramFiles%\Inno Setup 6\ISCC.exe
if exist "%LocalAppData%\Programs\Inno Setup 6\ISCC.exe" set ISCC=%LocalAppData%\Programs\Inno Setup 6\ISCC.exe
echo.
if defined ISCC (
  "%ISCC%" /DAppVersion=%VERSION% installer\peersive.iss || goto :fail
  echo  Installer:  %~dp0dist\Peersive-Setup-%VERSION%.exe   ^(double-click it to install Peersive like any other program^)
) else (
  echo  The program is ready in %~dp0dist\Peersive\  ^(run Peersive.exe^).
  echo  To make a real installer too, install Inno Setup 6 from https://jrsoftware.org/isdl.php and run this file again.
)
echo  Your data is kept in %%APPDATA%%\Peersive and is not inside the program.
echo.
pause
exit /b 0
:fail
echo.
echo  The build did not finish. Scroll up for the first error message.
pause
exit /b 1
