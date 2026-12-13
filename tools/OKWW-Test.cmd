@echo off
setlocal
set "APP=C:\ok-ww\data\apps\ok-ww"
set "PYTHONHOME="
set "PYTHONPATH="
set "PYTHONSTARTUP="
set "PYTHONUSERBASE="
set "PYTHONEXECUTABLE="
set "VIRTUAL_ENV="
set "CONDA_PREFIX="
set "CONDA_DEFAULT_ENV="
set "PYAPPIFY_APP_PROFILE=China"
set "PYAPPIFY_APP_JSON_PATH=%APP%\app.json"
set "PYAPPIFY_UPGRADEABLE=0"
set "PYTHONIOENCODING=utf-8"
set "PYTHONUNBUFFERED=1"
set "PYTHONNOUSERSITE=1"
set "PYTHONDONTWRITEBYTECODE=1"
set "OPENVINO_TELEMETRY_DISABLED=1"
set "QT_OPENGL=software"
set "QSG_RHI_BACKEND=software"
set "QT_QUICK_BACKEND=software"
cd /d "%APP%\working" || exit /b 2
"%APP%\python\python.exe" -X faulthandler -u main.py >> "C:\OKWW-Test\startup.log" 2>&1
exit /b %errorlevel%
