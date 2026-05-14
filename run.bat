@echo off
echo ========================================
echo  DataOrca Terminal — Streamlit Launch
echo ========================================
echo.
cd /d "%~dp0"
echo Installing dependencies...
pip install streamlit yfinance plotly pandas numpy tigeropen ib_insync --break-system-packages >nul 2>&1
echo.
del dataorca.db 2>nul
echo Starting DataOrca Terminal...
echo Open http://localhost:8510 in your browser
echo.
streamlit run app.py --server.port 8510
pause
