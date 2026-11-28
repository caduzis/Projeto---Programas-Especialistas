#!/usr/bin/env bash
# Linux/macOS: cria o ambiente virtual, instala o Streamlit e abre o app.
cd "$(dirname "$0")"
[ -d .venv ] || python3 -m venv .venv
source .venv/bin/activate
python -m pip install -q -r requirements.txt
python -m streamlit run app.py
