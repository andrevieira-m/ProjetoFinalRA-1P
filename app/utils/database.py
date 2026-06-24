import sqlite3
import os

_UTILS_DIR = os.path.dirname(os.path.abspath(__file__))
_ROOT_DIR = os.path.dirname(os.path.dirname(_UTILS_DIR))
# DATABASE_PATH permite apontar pra um disco persistente (ex: no Render) sem
# trocar o motor do banco. Sem isso definido, comportamento é o mesmo de sempre.
CAMINHO_BANCO = os.environ.get("DATABASE_PATH") or os.path.join(_ROOT_DIR, "database.db")


def conectar():
    conn = sqlite3.connect(CAMINHO_BANCO)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    return conn


def _coluna_existe(cursor, tabela, coluna):
    cursor.execute(f"PRAGMA table_info({tabela})")
    return any(row["name"] == coluna for row in cursor.fetchall())


def criar_tabelas():
    conn = conectar()
    cursor = conn.cursor()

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

    cursor.execute("""
        CREATE TABLE IF NOT EXISTS usuarios (
            id              INTEGER PRIMARY KEY AUTOINCREMENT,
            google_id       TEXT UNIQUE NOT NULL,
            email           TEXT UNIQUE NOT NULL,
            nome            TEXT NOT NULL,
            role            TEXT NOT NULL DEFAULT 'visualizador'
                            CHECK (role IN ('admin', 'organizador', 'arbitro', 'visualizador')),
            ativo           INTEGER NOT NULL DEFAULT 1
                            CHECK (ativo IN (0, 1)),
            data_criacao    TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            ultimo_login    TIMESTAMP
        )
    """)

    if not _coluna_existe(cursor, "torneios", "criador_id"):
        cursor.execute(
            "ALTER TABLE torneios ADD COLUMN criador_id INTEGER REFERENCES usuarios(id)"
        )

    if not _coluna_existe(cursor, "torneios", "classificados_por_grupo"):
        cursor.execute(
            "ALTER TABLE torneios ADD COLUMN classificados_por_grupo INTEGER DEFAULT 2"
        )

    if not _coluna_existe(cursor, "torneios", "campeao_notificado"):
        cursor.execute(
            "ALTER TABLE torneios ADD COLUMN campeao_notificado INTEGER DEFAULT 0"
        )

    # Link público compartilhável (/t/<slug>)
    if not _coluna_existe(cursor, "torneios", "slug"):
        cursor.execute("ALTER TABLE torneios ADD COLUMN slug TEXT")

    # Mata-mata: confronto decidido em dois jogos (ida e volta) somando o placar
    if not _coluna_existe(cursor, "torneios", "ida_volta"):
        cursor.execute("ALTER TABLE torneios ADD COLUMN ida_volta INTEGER DEFAULT 0")

    # Mata-mata: gerar disputa de 3º lugar entre os perdedores da semifinal
    if not _coluna_existe(cursor, "torneios", "terceiro_lugar"):
        cursor.execute("ALTER TABLE torneios ADD COLUMN terceiro_lugar INTEGER DEFAULT 0")

    if not _coluna_existe(cursor, "usuarios", "senha_hash"):
        cursor.execute("ALTER TABLE usuarios ADD COLUMN senha_hash TEXT")

    # Promove contas já cadastradas (antes dessa mudança) pra admin também.
    cursor.execute("UPDATE usuarios SET role = 'admin' WHERE role != 'admin'")

    cursor.execute("""
        CREATE TABLE IF NOT EXISTS jogadores (
            id              INTEGER PRIMARY KEY AUTOINCREMENT,
            nome            TEXT NOT NULL,
            torneio_id      INTEGER NOT NULL,
            email           TEXT,
            telefone        TEXT,
            status          TEXT DEFAULT 'ativo',
            grupo           TEXT,
            data_inscricao  TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (torneio_id) REFERENCES torneios(id)
        )
    """)

    if not _coluna_existe(cursor, "jogadores", "grupo"):
        cursor.execute("ALTER TABLE jogadores ADD COLUMN grupo TEXT")

    # Cabeça-de-chave: ordem de força informada na inscrição (1 = mais forte)
    if not _coluna_existe(cursor, "jogadores", "seed"):
        cursor.execute("ALTER TABLE jogadores ADD COLUMN seed INTEGER")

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

    # Qual chave a fase pertence: principal (vencedores), perdedores (LB da
    # eliminação dupla), grande_final ou terceiro (disputa de 3º lugar).
    if not _coluna_existe(cursor, "fases", "chave"):
        cursor.execute("ALTER TABLE fases ADD COLUMN chave TEXT DEFAULT 'principal'")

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

    cursor.execute("""
        CREATE TABLE IF NOT EXISTS assinaturas (
            id                      INTEGER PRIMARY KEY AUTOINCREMENT,
            usuario_id              INTEGER NOT NULL UNIQUE,
            plano                   TEXT NOT NULL DEFAULT 'free'
                                    CHECK (plano IN ('free', 'pro')),
            status                  TEXT NOT NULL DEFAULT 'ativo'
                                    CHECK (status IN ('ativo', 'cancelado')),
            stripe_customer_id      TEXT,
            stripe_subscription_id  TEXT,
            stripe_session_id       TEXT,
            data_criacao            TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            data_atualizacao        TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (usuario_id) REFERENCES usuarios(id)
        )
    """)

    cursor.execute("CREATE INDEX IF NOT EXISTS idx_jogadores_torneio ON jogadores(torneio_id)")
    cursor.execute("CREATE INDEX IF NOT EXISTS idx_partidas_torneio ON partidas(torneio_id)")
    cursor.execute("CREATE INDEX IF NOT EXISTS idx_partidas_fase ON partidas(fase_id)")
    cursor.execute("CREATE INDEX IF NOT EXISTS idx_ranking_torneio ON ranking(torneio_id)")
    cursor.execute("CREATE INDEX IF NOT EXISTS idx_ranking_jogador ON ranking(jogador_id)")
    cursor.execute("CREATE INDEX IF NOT EXISTS idx_torneios_criador ON torneios(criador_id)")
    cursor.execute("CREATE UNIQUE INDEX IF NOT EXISTS idx_torneios_slug ON torneios(slug) WHERE slug IS NOT NULL")
    cursor.execute("CREATE UNIQUE INDEX IF NOT EXISTS idx_usuarios_email ON usuarios(email)")
    cursor.execute("CREATE UNIQUE INDEX IF NOT EXISTS idx_usuarios_google_id ON usuarios(google_id)")

    conn.commit()
    conn.close()


def limpar_database():
    conn = conectar()
    cursor = conn.cursor()

    cursor.execute("DROP TABLE IF EXISTS ranking")
    cursor.execute("DROP TABLE IF EXISTS partidas")
    cursor.execute("DROP TABLE IF EXISTS fases")
    cursor.execute("DROP TABLE IF EXISTS jogadores")
    cursor.execute("DROP TABLE IF EXISTS torneios")
    cursor.execute("DROP TABLE IF EXISTS usuarios")

    conn.commit()
    conn.close()
