@echo off
REM Quick setup script for local testing before AWS deployment

echo.
echo ===================================================
echo   SkyOps Agent - Local Testing Setup
echo ===================================================
echo.

REM Check Python installation
python --version >nul 2>&1
if errorlevel 1 (
    echo ERROR: Python is not installed or not in PATH
    echo Please install Python 3.11+ from https://www.python.org/downloads/
    pause
    exit /b 1
)

echo [1/4] Creating virtual environment...
python -m venv venv
if errorlevel 1 (
    echo ERROR: Failed to create virtual environment
    pause
    exit /b 1
)

echo [2/4] Activating virtual environment...
call venv\Scripts\activate.bat

echo [3/4] Installing dependencies...
pip install -r my_agent\requirements.txt
if errorlevel 1 (
    echo ERROR: Failed to install dependencies
    pause
    exit /b 1
)

echo [4/4] Setup complete!
echo.
echo ===================================================
echo   Next Steps:
echo ===================================================
echo.
echo To test the Streamlit UI locally:
echo   streamlit run my_agent\SkyOps_Assistant.py
echo.
echo To test the agent directly:
echo   python -c "from my_agent.skyops_agent import run_agent; print(run_agent('List my EC2 instances'))"
echo.
echo To deploy to AWS:
echo   1. Push code to GitHub (git push origin main)
echo   2. Follow steps in AWS_DEPLOYMENT_GUIDE.md
echo.
echo ===================================================
echo.
pause
