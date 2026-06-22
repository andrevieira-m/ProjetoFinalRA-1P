"""Testes da lógica de torneio (Módulo 2)."""
import pytest

from app.utils.database import conectar
from app.utils.gerenciador_partidas import GerenciadorPartidas
from app.utils.gerenciador_torneio import (
    GerenciadorTorneio,
    gerar_rodadas_round_robin,
    distribuir_em_grupos,
    nome_fase_por_jogadores,
)
from app.utils import planos


# ─────────────────────────── Funções puras ───────────────────────────

def test_round_robin_par():
    rodadas = gerar_rodadas_round_robin([1, 2, 3, 4])
    assert len(rodadas) == 3
    for r in rodadas:
        assert len(r) == 2

    confrontos = {frozenset(p) for r in rodadas for p in r}
    assert len(confrontos) == 6  # C(4,2)


def test_round_robin_impar_usa_bye_interno():
    rodadas = gerar_rodadas_round_robin([1, 2, 3, 4, 5])
    assert len(rodadas) == 5  # N rodadas para N ímpar

    # Nenhum confronto pode conter o placeholder None
    for r in rodadas:
        for j1, j2 in r:
            assert j1 is not None and j2 is not None

    # Cada jogador enfrenta os outros 4
    from collections import Counter
    aparicoes = Counter()
    for r in rodadas:
        for j1, j2 in r:
            aparicoes[j1] += 1
            aparicoes[j2] += 1
    assert all(qtd == 4 for qtd in aparicoes.values())


def test_distribuir_em_grupos_equilibrado():
    grupos = distribuir_em_grupos([1, 2, 3, 4, 5, 6], 2)
    assert set(grupos.keys()) == {"A", "B"}
    assert len(grupos["A"]) == 3
    assert len(grupos["B"]) == 3
    # Todos os jogadores foram distribuídos sem repetição
    todos = grupos["A"] + grupos["B"]
    assert sorted(todos) == [1, 2, 3, 4, 5, 6]


def test_nome_fase_por_jogadores():
    assert nome_fase_por_jogadores(2) == "Final"
    assert nome_fase_por_jogadores(4) == "Semifinal"
    assert nome_fase_por_jogadores(8) == "Quartas de final"
    assert nome_fase_por_jogadores(16) == "Oitavas de final"


# ─────────────────────────── Helpers de DB ───────────────────────────

def _criar_com_jogadores(nomes, tipo):
    gt = GerenciadorTorneio()
    tid = gt.criar_torneio("Torneio Teste", tipo)
    for nome in nomes:
        gt.adicionar_jogador(tid, nome)
    return gt, tid


def _jogar_pendentes(tid, placar1=2, placar2=1):
    conn = conectar()
    gp = GerenciadorPartidas(conn)
    for p in gp.obter_partidas_pendentes(tid):
        gp.registrar_resultado(
            p["id"], vencedor_id=p["jogador1_id"], placar1=placar1, placar2=placar2
        )
    conn.close()


def _status_torneio(tid):
    conn = conectar()
    st = conn.execute("SELECT status FROM torneios WHERE id = ?", (tid,)).fetchone()[0]
    conn.close()
    return st


# ─────────────────────────── Mata-mata ───────────────────────────

def test_mata_mata_4_jogadores_ate_campeao(db):
    gt, tid = _criar_com_jogadores(["A", "B", "C", "D"], "eliminacao")
    assert gt.gerar_bracket(tid)

    conn = conectar()
    gp = GerenciadorPartidas(conn)
    assert len(gp.obter_partidas_pendentes(tid)) == 2  # 2 confrontos na 1ª fase
    conn.close()

    _jogar_pendentes(tid)
    assert gt.avancar_fase(tid)  # gera a final

    conn = conectar()
    gp = GerenciadorPartidas(conn)
    assert len(gp.obter_partidas_pendentes(tid)) == 1  # a final
    conn.close()

    _jogar_pendentes(tid)
    assert gt.avancar_fase(tid)  # declara o campeão
    assert _status_torneio(tid) == "finalizado"


def test_mata_mata_impar_gera_bye(db):
    gt, tid = _criar_com_jogadores(["A", "B", "C"], "eliminacao")
    assert gt.gerar_bracket(tid)

    conn = conectar()
    gp = GerenciadorPartidas(conn)
    # 3 jogadores + bye = 4 slots → 2 partidas, sendo 1 walkover já concluído
    assert len(gp.obter_partidas_pendentes(tid)) == 1
    assert len(gp.obter_partidas_completadas(tid)) == 1

    # O jogador-fantasma existe com status 'bye' e não entra no ranking
    bye = conn.execute(
        "SELECT COUNT(*) FROM jogadores WHERE torneio_id = ? AND status = 'bye'", (tid,)
    ).fetchone()[0]
    assert bye == 1
    conn.close()

    _jogar_pendentes(tid)
    assert gt.avancar_fase(tid)  # final entre o vencedor e quem teve bye

    _jogar_pendentes(tid)
    assert gt.avancar_fase(tid)
    assert _status_torneio(tid) == "finalizado"

    # O '(bye)' nunca aparece na classificação
    conn = conectar()
    gp = GerenciadorPartidas(conn)
    nomes = [r["nome"] for r in gp.obter_ranking_torneio(tid)]
    conn.close()
    assert "(bye)" not in nomes


# ─────────────────────────── Ranking / desempate ───────────────────────────

def test_ranking_desempata_por_saldo(db):
    gt, tid = _criar_com_jogadores(["A", "B", "C"], "pontos_corridos")
    conn = conectar()
    ids = {
        r["nome"]: r["id"]
        for r in conn.execute(
            "SELECT id, nome FROM jogadores WHERE torneio_id = ?", (tid,)
        )
    }
    gp = GerenciadorPartidas(conn)

    # A e B vencem C; A vs B empata. A e B ficam com 4 pts, mas A tem saldo maior.
    p1 = gp.criar_partida(tid, ids["A"], ids["C"])
    gp.registrar_resultado(p1, vencedor_id=ids["A"], placar1=3, placar2=0)
    p2 = gp.criar_partida(tid, ids["B"], ids["C"])
    gp.registrar_resultado(p2, vencedor_id=ids["B"], placar1=1, placar2=0)
    p3 = gp.criar_partida(tid, ids["A"], ids["B"])
    gp.registrar_resultado(p3, empate=True, placar1=0, placar2=0)

    ranking = gp.obter_ranking_torneio(tid)
    conn.close()

    assert ranking[0]["nome"] == "A"
    assert ranking[0]["pontos"] == ranking[1]["pontos"] == 4
    assert ranking[0]["saldo"] > ranking[1]["saldo"]
    assert ranking[1]["nome"] == "B"


# ─────────────────────────── Grupos + mata-mata ───────────────────────────

def test_grupos_e_eliminatoria(db):
    nomes = [f"J{i}" for i in range(1, 9)]  # 8 jogadores
    gt, tid = _criar_com_jogadores(nomes, "grupos")
    assert gt.gerar_grupos(tid, 2)

    conn = conectar()
    gp = GerenciadorPartidas(conn)
    # 2 grupos de 4 → 6 partidas por grupo → 12 no total
    assert len(gp.obter_partidas_pendentes(tid)) == 12
    conn.close()

    assert not gt.grupos_completos(tid)
    _jogar_pendentes(tid)
    assert gt.grupos_completos(tid)

    assert gt.gerar_eliminatoria_dos_grupos(tid, classificados_por_grupo=2)
    assert gt.eliminatoria_ja_gerada(tid)

    conn = conectar()
    gp = GerenciadorPartidas(conn)
    # 4 classificados → 2 semifinais
    assert len(gp.obter_partidas_pendentes(tid)) == 2
    conn.close()


# ─────────────────────────── Planos / limites ───────────────────────────

def test_limite_plano_free(db):
    # Usuário sem assinatura → plano free (limite 8)
    assert planos.obter_plano(999) == "free"
    assert planos.limite_jogadores(999) == planos.LIMITE_JOGADORES_FREE
    assert planos.dentro_do_limite(999, 8) is True
    assert planos.dentro_do_limite(999, 9) is False


def test_limite_plano_pro(db):
    conn = conectar()
    conn.execute(
        "INSERT INTO usuarios (google_id, email, nome) VALUES ('g1', 'a@b.com', 'Ana')"
    )
    uid = conn.execute("SELECT id FROM usuarios WHERE email = 'a@b.com'").fetchone()[0]
    conn.execute(
        "INSERT INTO assinaturas (usuario_id, plano, status) VALUES (?, 'pro', 'ativo')",
        (uid,),
    )
    conn.commit()
    conn.close()

    assert planos.obter_plano(uid) == "pro"
    assert planos.limite_jogadores(uid) == planos.LIMITE_JOGADORES_PRO
    assert planos.dentro_do_limite(uid, 50) is True


# ─────────────────────────── Notificações ───────────────────────────

def test_adicionar_jogador_com_email(db):
    gt = GerenciadorTorneio()
    tid = gt.criar_torneio("T", "pontos_corridos")
    jid = gt.adicionar_jogador(tid, "Ana", email="ana@exemplo.com")

    conn = conectar()
    email = conn.execute("SELECT email FROM jogadores WHERE id = ?", (jid,)).fetchone()[0]
    conn.close()
    assert email == "ana@exemplo.com"


def test_email_noop_sem_smtp(db):
    from app import create_app
    from app.utils import notificacoes

    app = create_app()
    with app.app_context():
        assert notificacoes.smtp_configurado() is False
        # Sem SMTP configurado, não lança exceção e retorna False
        assert notificacoes.enviar_email("x@y.com", "Assunto", "Corpo") is False
