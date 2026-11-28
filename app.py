"""Ponto de entrada da interface.  Execute:  streamlit run app.py"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent / "src"))

from sistema_especialista.apresentacao.ui import executar  # noqa: E402

executar()
