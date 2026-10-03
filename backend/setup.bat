@echo off
echo -----------------------------------------
echo  RequirementGenie-BI Backend Setup Script
echo -----------------------------------------

REM Navigate to script directory
cd /d %~dp0

REM Path to venv
set VENV_DIR=%cd%\.venv

echo.
echo Checking for existing virtual environment...

REM Delete old venv if present
IF EXIST "%VENV_DIR%" (
    echo Found existing .venv — removing...
    rmdir /s /q "%VENV_DIR%"
)

echo.
echo Creating new virtual environment...
python -m venv .venv

echo.
echo Activating virtual environment...
call .venv\Scripts\activate

echo.
echo Installing requirements from requirements.txt...
python.exe -m pip install --upgrade pip
pip install -r app\requirements.txt

echo.
echo -----------------------------------------
echo Setup complete!
echo Virtual environment created at: %VENV_DIR%
echo To activate manually, run:
echo     .venv\Scripts\activate
echo -----------------------------------------

pause
