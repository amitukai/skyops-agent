# Quick setup script for local testing before AWS deployment

Write-Host ""
Write-Host "===================================================" -ForegroundColor Cyan
Write-Host "   SkyOps Agent - Local Testing Setup" -ForegroundColor Cyan
Write-Host "===================================================" -ForegroundColor Cyan
Write-Host ""

# Check Python installation
try {
    python --version | Out-Null
} catch {
    Write-Host "ERROR: Python is not installed or not in PATH" -ForegroundColor Red
    Write-Host "Please install Python 3.11+ from https://www.python.org/downloads/" -ForegroundColor Yellow
    Read-Host "Press Enter to exit"
    exit 1
}

Write-Host "[1/4] Creating virtual environment..." -ForegroundColor Yellow
python -m venv venv
if ($LASTEXITCODE -ne 0) {
    Write-Host "ERROR: Failed to create virtual environment" -ForegroundColor Red
    Read-Host "Press Enter to exit"
    exit 1
}

Write-Host "[2/4] Activating virtual environment..." -ForegroundColor Yellow
& ".\venv\Scripts\Activate.ps1"

Write-Host "[3/4] Installing dependencies..." -ForegroundColor Yellow
pip install -r my_agent\requirements.txt
if ($LASTEXITCODE -ne 0) {
    Write-Host "ERROR: Failed to install dependencies" -ForegroundColor Red
    Read-Host "Press Enter to exit"
    exit 1
}

Write-Host ""
Write-Host "===================================================" -ForegroundColor Green
Write-Host "   Setup Complete!" -ForegroundColor Green
Write-Host "===================================================" -ForegroundColor Green
Write-Host ""

Write-Host "Next Steps:" -ForegroundColor Cyan
Write-Host ""
Write-Host "To test the Streamlit UI locally:" -ForegroundColor White
Write-Host "   streamlit run my_agent\SkyOps_Assistant.py" -ForegroundColor Yellow
Write-Host ""
Write-Host "To test the agent directly:" -ForegroundColor White
Write-Host '   python -c "from my_agent.skyops_agent import run_agent; print(run_agent(''List my EC2 instances''))"' -ForegroundColor Yellow
Write-Host ""
Write-Host "To deploy to AWS:" -ForegroundColor White
Write-Host "   1. Push code to GitHub (git push origin main)" -ForegroundColor Yellow
Write-Host "   2. Follow steps in AWS_DEPLOYMENT_GUIDE.md" -ForegroundColor Yellow
Write-Host ""
Write-Host "===================================================" -ForegroundColor Cyan
Write-Host ""
Read-Host "Press Enter to exit"
