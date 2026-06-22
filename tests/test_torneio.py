"""Testes da lógica de torneio (Módulo 2)."""
import pytest

from app.utils.database import conectar
from app.utils.gerenciador_partidas import GerenciadorPartidas
from app.utils.gerenciador_torneio import (
    GerenciadorTorneio,
    gerar_rodadas_round_robin,
    distribuir_em_grupos,
    nome_fase_por_jogadores,
    ordem_seeds,
    pares_por_seed,
)
from app.utils import planos
from app.utils.slugs import slugificar, gerar_slug_unico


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


def test_campeao_com_bye_fica_em_primeiro_no_ranking(db):
    """Regressão: a vitória por bye precisa contar no ranking, senão o
    campeão pode aparecer atrás de quem ele eliminou na classificação."""
    gt, tid = _criar_com_jogadores(["A", "B", "C"], "eliminacao")
    conn = conectar()
    ids = {
        r["nome"]: r["id"]
        for r in conn.execute("SELECT id, nome FROM jogadores WHERE torneio_id = ?", (tid,))
    }
    gp = GerenciadorPartidas(conn)

    # Rodada 1: A recebe bye e avança direto; B vence C.
    bye_id = gt._obter_ou_criar_bye(conn, tid)
    p_bye = gp.criar_partida(tid, ids["A"], bye_id, rodada=1)
    gp.registrar_walkover(p_bye, ids["A"], tid)

    p1 = gp.criar_partida(tid, ids["B"], ids["C"])
    gp.registrar_resultado(p1, vencedor_id=ids["B"], placar1=3, placar2=0)

    # Final: A (que veio de bye) vence B.
    p_final = gp.criar_partida(tid, ids["A"], ids["B"])
    gp.registrar_resultado(p_final, vencedor_id=ids["A"], placar1=1, placar2=0)

    ranking = gp.obter_ranking_torneio(tid)
    conn.close()

    assert ranking[0]["nome"] == "A"
    assert ranking[0]["vitorias"] == 2  # bye + final
    assert ranking[1]["nome"] == "B"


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


# ─────────────────────── Helpers das features novas ───────────────────────

def _partidas_pares(tid):
    """Confrontos atuais como conjunto de frozensets {jogador1, jogador2}."""
    conn = conectar()
    rows = conn.execute(
        "SELECT jogador1_id, jogador2_id FROM partidas WHERE torneio_id = ?", (tid,)
    ).fetchall()
    conn.close()
    return [frozenset((r["jogador1_id"], r["jogador2_id"])) for r in rows]


def _ids_por_nome(tid):
    conn = conectar()
    rows = conn.execute(
        "SELECT id, nome FROM jogadores WHERE torneio_id = ?", (tid,)
    ).fetchall()
    conn.close()
    return {r["nome"]: r["id"] for r in rows}


def _definir_seeds(tid, ordem_nomes):
    conn = conectar()
    for i, nome in enumerate(ordem_nomes, 1):
        conn.execute(
            "UPDATE jogadores SET seed = ? WHERE torneio_id = ? AND nome = ?",
            (i, tid, nome),
        )
    conn.commit()
    conn.close()


def _ligar_flag(tid, **colunas):
    conn = conectar()
    for col, val in colunas.items():
        conn.execute(f"UPDATE torneios SET {col} = ? WHERE id = ?", (val, tid))
    conn.commit()
    conn.close()


def _jogar_dupla_ate_fim(gt, tid, limite=60):
    """Joga todas as pendentes (jogador1 vence) e avança até finalizar."""
    for _ in range(limite):
        conn = conectar()
        gp = GerenciadorPartidas(conn)
        pendentes = gp.obter_partidas_pendentes(tid)
        for p in pendentes:
            gp.registrar_resultado(
                p["id"], vencedor_id=p["jogador1_id"], placar1=2, placar2=1
            )
        conn.close()
        gt.avancar_eliminacao_dupla(tid)
        if _status_torneio(tid) == "finalizado":
            return True
    return False


# ─────────────────────── Seeds / chaveamento ───────────────────────

def test_ordem_seeds_padrao():
    assert ordem_seeds(2) == [1, 2]
    assert ordem_seeds(4) == [1, 4, 2, 3]
    assert ordem_seeds(8) == [1, 8, 4, 5, 2, 7, 3, 6]


def test_pares_por_seed_com_bye():
    # 3 jogadores em 4 vagas: o seed 1 pega o bye (None)
    pares = pares_por_seed(["a", "b", "c"])
    assert (("a", None) in pares) or (("a", None) == pares[0])
    assert ("b", "c") in pares or ("c", "b") in pares


def test_bracket_com_seeds_respeita_forca(db):
    gt, tid = _criar_com_jogadores(["A", "B", "C", "D"], "eliminacao")
    _definir_seeds(tid, ["A", "B", "C", "D"])  # A=1 (mais forte) ... D=4
    assert gt.gerar_bracket(tid)

    ids = _ids_por_nome(tid)
    pares = _partidas_pares(tid)
    # 1 vs 4 e 2 vs 3: A enfrenta D, B enfrenta C
    assert frozenset((ids["A"], ids["D"])) in pares
    assert frozenset((ids["B"], ids["C"])) in pares


# ─────────────────────── Ida e volta ───────────────────────

def _jogar_leg(gp, leg, alvo, gols_alvo, gols_outro):
    """Registra um jogo na perspectiva do jogador `alvo`."""
    if gols_alvo == gols_outro:
        vencedor = None
        empate = True
    else:
        vencedor = alvo if gols_alvo > gols_outro else _outro(leg, alvo)
        empate = False
    if leg["jogador1_id"] == alvo:
        gp.registrar_resultado(leg["id"], vencedor_id=vencedor, empate=empate,
                               placar1=gols_alvo, placar2=gols_outro)
    else:
        gp.registrar_resultado(leg["id"], vencedor_id=vencedor, empate=empate,
                               placar1=gols_outro, placar2=gols_alvo)


def _outro(leg, jogador):
    return leg["jogador2_id"] if leg["jogador1_id"] == jogador else leg["jogador1_id"]


def test_ida_volta_gera_dois_jogos_e_soma(db):
    gt, tid = _criar_com_jogadores(["A", "B", "C", "D"], "eliminacao")
    _ligar_flag(tid, ida_volta=1)
    _definir_seeds(tid, ["A", "B", "C", "D"])  # A vs D, B vs C
    assert gt.gerar_bracket(tid)

    ids = _ids_por_nome(tid)
    assert len(_partidas_pares(tid)) == 4  # 2 confrontos × 2 jogos

    conn = conectar()
    gp = GerenciadorPartidas(conn)
    legs_ad = conn.execute(
        "SELECT id, jogador1_id, jogador2_id FROM partidas "
        "WHERE torneio_id = ? AND jogador1_id IN (?,?) AND jogador2_id IN (?,?) "
        "ORDER BY id",
        (tid, ids["A"], ids["D"], ids["A"], ids["D"]),
    ).fetchall()

    # A perde o 1º jogo 0x3, mas vence o 2º 5x0 → agregado 5x3 e avança
    _jogar_leg(gp, legs_ad[0], ids["A"], 0, 3)
    _jogar_leg(gp, legs_ad[1], ids["A"], 5, 0)

    for p in gp.obter_partidas_pendentes(tid):  # confronto B x C
        gp.registrar_resultado(p["id"], vencedor_id=p["jogador1_id"], placar1=1, placar2=0)
    conn.close()

    assert gt.avancar_fase(tid)  # gera a final com os agregados
    finais = _partidas_pares(tid)
    assert any(ids["A"] in par for par in finais)  # A (perdeu 1 jogo) está na final


# ─────────────────────── Disputa de 3º lugar ───────────────────────

def test_terceiro_lugar_cria_fase(db):
    gt, tid = _criar_com_jogadores(["A", "B", "C", "D"], "eliminacao")
    _ligar_flag(tid, terceiro_lugar=1)
    _definir_seeds(tid, ["A", "B", "C", "D"])
    assert gt.gerar_bracket(tid)
    _jogar_pendentes(tid)  # semifinais
    assert gt.avancar_fase(tid)  # cria final + disputa de 3º lugar

    conn = conectar()
    terceiro = conn.execute(
        "SELECT COUNT(*) FROM fases WHERE torneio_id = ? AND chave = 'terceiro'", (tid,)
    ).fetchone()[0]
    conn.close()
    assert terceiro == 1


# ─────────────────────── Eliminação dupla ───────────────────────

def test_eliminacao_dupla_exige_potencia_de_dois(db):
    gt, tid = _criar_com_jogadores(["A", "B", "C"], "eliminacao_dupla")
    assert gt.gerar_eliminacao_dupla(tid) is False  # 3 não é potência de 2


def test_eliminacao_dupla_4_ate_campeao(db):
    gt, tid = _criar_com_jogadores(["A", "B", "C", "D"], "eliminacao_dupla")
    _definir_seeds(tid, ["A", "B", "C", "D"])
    assert gt.gerar_eliminacao_dupla(tid)
    assert _jogar_dupla_ate_fim(gt, tid)
    assert _status_torneio(tid) == "finalizado"
    assert gt.obter_campeao(tid) is not None


def test_eliminacao_dupla_8_ate_campeao(db):
    nomes = [f"J{i}" for i in range(1, 9)]
    gt, tid = _criar_com_jogadores(nomes, "eliminacao_dupla")
    _definir_seeds(tid, nomes)
    assert gt.gerar_eliminacao_dupla(tid)
    assert _jogar_dupla_ate_fim(gt, tid)
    assert _status_torneio(tid) == "finalizado"

    # Estrutura: chave de perdedores existe com 4 rodadas e há grande final
    conn = conectar()
    lb = conn.execute(
        "SELECT COUNT(*) FROM fases WHERE torneio_id = ? AND chave = 'perdedores'", (tid,)
    ).fetchone()[0]
    gf = conn.execute(
        "SELECT COUNT(*) FROM fases WHERE torneio_id = ? AND chave = 'grande_final'", (tid,)
    ).fetchone()[0]
    conn.close()
    assert lb == 4
    assert gf == 1


# ─────────────────────── Desistência / W.O. ───────────────────────

def test_desistencia_da_wo_ao_oponente(db):
    gt, tid = _criar_com_jogadores(["A", "B", "C"], "pontos_corridos")
    conn = conectar()
    gp = GerenciadorPartidas(conn)
    rodadas = gerar_rodadas_round_robin(
        [r["id"] for r in conn.execute(
            "SELECT id FROM jogadores WHERE torneio_id = ? ORDER BY id", (tid,))]
    )
    for n, parts in enumerate(rodadas, 1):
        for j1, j2 in parts:
            gp.criar_partida(tid, j1, j2, rodada=n)
    conn.close()

    ids = _ids_por_nome(tid)
    resolvidos = gt.desistir_jogador(tid, ids["A"])
    assert resolvidos == 2  # A tinha 2 jogos pendentes

    conn = conectar()
    status_a = conn.execute(
        "SELECT status FROM jogadores WHERE id = ?", (ids["A"],)
    ).fetchone()[0]
    pendentes_a = conn.execute(
        "SELECT COUNT(*) FROM partidas WHERE status = 'pendente' "
        "AND (jogador1_id = ? OR jogador2_id = ?)",
        (ids["A"], ids["A"]),
    ).fetchone()[0]
    conn.close()
    assert status_a == "desistente"
    assert pendentes_a == 0


# ─────────────────────── Slug do link público ───────────────────────

def test_slugificar():
    assert slugificar("Copa do Bairro 2025!") == "copa-do-bairro-2025"
    assert slugificar("Ação & Força") == "acao-forca"
    assert slugificar("") == "torneio"


def test_slug_unico_incrementa(db):
    conn = conectar()
    conn.execute("INSERT INTO torneios (nome, slug) VALUES ('Copa', 'copa')")
    conn.commit()
    s = gerar_slug_unico(conn, "Copa")
    conn.close()
    assert s == "copa-2"
