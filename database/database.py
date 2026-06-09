import sqlite3
import os
from datetime import datetime

PASTA_ATUAL = os.path.dirname(os.path.abspath(__file__))
CAMINHO_BANCO = os.path.join(PASTA_ATUAL, "database.db")


def conectar():
    """Conecta ao banco de dados SQLite"""
    conn = sqlite3.connect(CAMINHO_BANCO)
    conn.row_factory = sqlite3.Row
    return conn


def criar_tabelas():
    """Cria todas as tabelas necessárias"""
    conn = conectar()
    cursor = conn.cursor()

    # Tabela de torneios
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS torneios (
            id              INTEGER PRIMARY KEY AUTOINCREMENT,
            nome            TEXT NOT NULL,
            status          TEXT DEFAULT 'criacao',
            tipo_torneio    TEXT DEFAULT 'eliminacao',
            descricao       TEXT,
            data_criacao    TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            data_inicio     TIMESTAMP,
            data_fim        TIMESTAMP
        )
    """)

    # Tabela de jogadores
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS jogadores (
            id              INTEGER PRIMARY KEY AUTOINCREMENT,
            nome            TEXT NOT NULL,
            torneio_id      INTEGER NOT NULL,
            email           TEXT,
            telefone        TEXT,
            status          TEXT DEFAULT 'ativo',
            data_inscricao  TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (torneio_id) REFERENCES torneios(id)
        )
    """)

    # Tabela de fases do torneio
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS fases (
            id              INTEGER PRIMARY KEY AUTOINCREMENT,
            torneio_id      INTEGER NOT NULL,
            numero_fase     INTEGER NOT NULL,
            nome_fase       TEXT,
            status          TEXT DEFAULT 'nao_iniciada',
            data_criacao    TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (torneio_id) REFERENCES torneios(id)
        )
    """)

    # Tabela de partidas (completamente reformulada)
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS partidas (
            id              INTEGER PRIMARY KEY AUTOINCREMENT,
            torneio_id      INTEGER NOT NULL,
            fase_id         INTEGER,
            rodada          INTEGER NOT NULL,
            jogador1_id     INTEGER NOT NULL,
            jogador2_id     INTEGER NOT NULL,
            status          TEXT DEFAULT 'pendente',
            resultado       TEXT,
            placar1         INTEGER,
            placar2         INTEGER,
            data_agendada   TIMESTAMP,
            data_criacao    TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (torneio_id) REFERENCES torneios(id),
            FOREIGN KEY (fase_id) REFERENCES fases(id),
            FOREIGN KEY (jogador1_id) REFERENCES jogadores(id),
            FOREIGN KEY (jogador2_id) REFERENCES jogadores(id)
        )
    """)

    # Tabela de ranking
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS ranking (
            id              INTEGER PRIMARY KEY AUTOINCREMENT,
            torneio_id      INTEGER NOT NULL,
            jogador_id      INTEGER NOT NULL,
            pontos          INTEGER DEFAULT 0,
            vitorias        INTEGER DEFAULT 0,
            derrotas        INTEGER DEFAULT 0,
            empates         INTEGER DEFAULT 0,
            data_atualizacao TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (torneio_id) REFERENCES torneios(id),
            FOREIGN KEY (jogador_id) REFERENCES jogadores(id)
        )
    """)

    # Índices para melhorar performance
    cursor.execute("CREATE INDEX IF NOT EXISTS idx_jogadores_torneio ON jogadores(torneio_id)")
    cursor.execute("CREATE INDEX IF NOT EXISTS idx_partidas_torneio ON partidas(torneio_id)")
    cursor.execute("CREATE INDEX IF NOT EXISTS idx_partidas_fase ON partidas(fase_id)")
    cursor.execute("CREATE INDEX IF NOT EXISTS idx_ranking_torneio ON ranking(torneio_id)")
    cursor.execute("CREATE INDEX IF NOT EXISTS idx_ranking_jogador ON ranking(jogador_id)")

    conn.commit()
    conn.close()


def limpar_database():
    """Remove todas as tabelas (para reset/desenvolvimento)"""
    conn = conectar()
    cursor = conn.cursor()

    cursor.execute("DROP TABLE IF EXISTS ranking")
    cursor.execute("DROP TABLE IF EXISTS partidas")
    cursor.execute("DROP TABLE IF EXISTS fases")
    cursor.execute("DROP TABLE IF EXISTS jogadores")
    cursor.execute("DROP TABLE IF EXISTS torneios")

    conn.commit()
    conn.close()


if __name__ == "__main__":
    criar_tabelas()
    print("Banco de dados criado com sucesso!")
