@echo off
rem Doble clic para abrir Last Shelf. Necesita Python 3 (https://www.python.org/downloads/).
cd /d "%~dp0"
title Last Shelf
where py >nul 2>nul
if %errorlevel%==0 (
  py -3 -c "import libtorrent" >nul 2>nul || (echo Instalando libtorrent, solo la primera vez... & py -3 -m pip install --user -q libtorrent)
  py -3 lastshelf.py %*
) else (
  where python >nul 2>nul
  if errorlevel 1 (
    echo.
    echo  No encuentro Python 3.
    echo  Instalalo desde https://www.python.org/downloads/ y marca "Add python.exe to PATH".
    echo.
    pause
    exit /b 1
  )
  python -c "import libtorrent" >nul 2>nul || (echo Instalando libtorrent, solo la primera vez... & python -m pip install --user -q libtorrent)
  python lastshelf.py %*
)
if errorlevel 1 pause
