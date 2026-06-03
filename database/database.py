import sqlite3
import os

PASTA_ATUAL = os.path.dirname(os.path.abspath(__file__))
CAMINHO_BANCO = os.path.join(PASTA_ATUAL, "database.db")


def conectar():
    return sqlite3.connect(CAMINHO_BANCO)


def criar_tabelas():
    conn = conectar()
    cursor = conn.cursor()

    cursor.execute("""
        CREATE TABLE IF NOT EXISTS jogadores (
            id         INTEGER PRIMARY KEY AUTOINCREMENT,
            nome       TEXT,
            torneio_id INTEGER
        )
    """)

    cursor.execute("""
        CREATE TABLE IF NOT EXISTS torneios (
            id     INTEGER PRIMARY KEY AUTOINCREMENT,
            nome   TEXT,
            status TEXT
        )
    """)

    cursor.execute("""
        CREATE TABLE IF NOT EXISTS partidas (
            id         INTEGER PRIMARY KEY AUTOINCREMENT,
            torneio_id INTEGER,
            jogador1   TEXT,
            jogador2   TEXT,
            resultado  TEXT
        )
    """)

    cursor.execute("""
        CREATE TABLE IF NOT EXISTS ranking (
            id         INTEGER PRIMARY KEY AUTOINCREMENT,
            torneio_id INTEGER,
            nome       TEXT,
            pontos     INTEGER
        )
    """)

    conn.commit()
    conn.close()


if __name__ == "__main__":
    criar_tabelas()
    print("Banco de dados criado com sucesso!")
