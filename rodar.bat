@echo off
REM Executa o sistema no Windows: cria o ambiente virtual na primeira vez, instala o Streamlit e abre o app.
cd /d "%~dp0"
where python >nul 2>nul
if errorlevel 1 (
  echo Python nao encontrado. Instale o Python 3.9 ou superior em https://www.python.org/downloads/ e marque "Add Python to PATH".
  pause
  exit /b 1
)
if not exist .venv (
  echo Criando ambiente virtual...
  python -m venv .venv
)
call .venv\Scripts\activate.bat
python -m pip install -q -r requirements.txt
echo Abrindo o sistema no navegador...
python -m streamlit run app.py
pause
