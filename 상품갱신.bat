@echo off
chcp 65001 >nul
setlocal
cd /d "%~dp0"
set PYTHONUTF8=1
rem 금융감독원 오픈API 로 은행 적금 상품을 다시 받아 tools\products.json 에 저장합니다.
rem 필요: .env 파일에 FINLIFE_API_KEY=인증키
".venv\Scripts\python.exe" -m tools.fetch_products
pause
