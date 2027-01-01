@echo off
setlocal EnableExtensions DisableDelayedExpansion
chcp 65001 >nul
title DrNano HPC
cd /d "%~dp0"
if not exist "app.py" goto klasor_yok
if not exist "requirements.txt" goto klasor_yok

set "PYTHONPATH="
set "PYTHONHOME="
set "PYTHONUTF8=1"
set "PYTHONDONTWRITEBYTECODE=1"
set "PYTHON_MANAGER_AUTOMATIC_INSTALL=false"
set "VPY=.venv\Scripts\python.exe"

rem --- Daha once kurulduysa dogrudan baslat ---
if not exist "%VPY%" goto python_bul
"%VPY%" "kurulum\kontrol.py" >nul 2>nul
if not "%errorlevel%"=="0" goto eski_kurulumu_sil
if not exist ".venv\kurulum_tamam.txt" goto yarim_kurulum
fc /b "requirements.txt" ".venv\kurulum_tamam.txt" >nul 2>nul
if not "%errorlevel%"=="0" goto paketler
goto calistir

rem Onceki kurulum yarida kaldiysa pip var mi bak; yoksa bastan kur.
:yarim_kurulum
"%VPY%" -m pip --version >nul 2>nul
if "%errorlevel%"=="0" goto paketler

:eski_kurulumu_sil
rmdir /s /q ".venv"

rem Not: "if errorlevel 1" eksi hata kodlarini yakalamaz; bu yuzden 0 ile karsilastirilir.
:python_bul
set "PY="
py -3.13 "kurulum\kontrol.py" >nul 2>nul
if "%errorlevel%"=="0" set "PY=py -3.13"
if defined PY goto ortam_kur
py -3.14 "kurulum\kontrol.py" >nul 2>nul
if "%errorlevel%"=="0" set "PY=py -3.14"
if defined PY goto ortam_kur
py -3.12 "kurulum\kontrol.py" >nul 2>nul
if "%errorlevel%"=="0" set "PY=py -3.12"
if defined PY goto ortam_kur
py -3.11 "kurulum\kontrol.py" >nul 2>nul
if "%errorlevel%"=="0" set "PY=py -3.11"
if defined PY goto ortam_kur
py -3.10 "kurulum\kontrol.py" >nul 2>nul
if "%errorlevel%"=="0" set "PY=py -3.10"
if defined PY goto ortam_kur
py -3 "kurulum\kontrol.py" >nul 2>nul
if "%errorlevel%"=="0" set "PY=py -3"
if defined PY goto ortam_kur
rem Microsoft Store kisayolu burada hata kodu dondurur ve elenir.
python "kurulum\kontrol.py" >nul 2>nul
if "%errorlevel%"=="0" set "PY=python"
if defined PY goto ortam_kur
rem Yeni Python kurucusu (py install) varsa, izin alip Python 3.13 kurar. Yalnizca bir kez denenir.
if defined PY_DENENDI goto python_yok
set "PY_DENENDI=1"
py help install >nul 2>nul
if not "%errorlevel%"=="0" goto python_yok
type "mesajlar\python_kurulsun.txt"
set "YANIT="
set /p "YANIT=  > "
if /i "%YANIT%"=="E" goto python_kur
if /i "%YANIT%"=="Y" goto python_kur
goto python_yok

:python_kur
py install 3.13
goto python_bul

:python_yok
type "mesajlar\python_yok.txt"
goto bitir_hata

:ortam_kur
type "mesajlar\ilk_kurulum.txt"
%PY% -m venv ".venv"
if not "%errorlevel%"=="0" goto kurulum_hatasi

:paketler
"%VPY%" -m pip install --disable-pip-version-check --only-binary :all: -r "requirements.txt"
if not "%errorlevel%"=="0" goto kurulum_hatasi
"%VPY%" -c "import streamlit, paramiko, pandas"
if not "%errorlevel%"=="0" goto kurulum_hatasi
copy /y "requirements.txt" ".venv\kurulum_tamam.txt" >nul

:calistir
type "mesajlar\basliyor.txt"
"%VPY%" -m streamlit run "app.py" --server.address 127.0.0.1 --browser.gatherUsageStats false
if errorlevel 1 goto calisma_hatasi
exit /b 0

:klasor_yok
echo.
if exist "%~dp0mesajlar\klasor_yok.txt" type "%~dp0mesajlar\klasor_yok.txt"
if not exist "%~dp0mesajlar\klasor_yok.txt" echo ZIP dosyasini once bir klasore cikarin, sonra baslat.bat dosyasini oradan acin.
goto bitir_hata

:kurulum_hatasi
type "mesajlar\kurulum_hatasi.txt"
goto bitir_hata

:calisma_hatasi
type "mesajlar\calisma_hatasi.txt"
goto bitir_hata

:bitir_hata
echo.
pause
exit /b 1
