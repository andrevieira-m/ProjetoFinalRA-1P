"""Configuração compartilhada dos testes.

Cada teste roda contra um banco SQLite temporário e isolado, apontando o
caminho global do módulo de banco para um arquivo descartável.
"""
import os
import sys

import pytest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from app.utils import database


@pytest.fixture
def db(tmp_path, monkeypatch):
    caminho = tmp_path / "teste.db"
    monkeypatch.setattr(database, "CAMINHO_BANCO", str(caminho))
    database.criar_tabelas()
    yield str(caminho)
