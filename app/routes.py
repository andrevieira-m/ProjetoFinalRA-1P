import csv
import io

from flask import (
    Blueprint, abort, flash, g, render_template, request, url_for,
    redirect, jsonify, Response,
)

from app.auth import login_required, roles_required
from app.utils.autorizacao import pode_gerenciar_torneio
from app.utils.database import conectar
from app.utils.gerenciador_torneio import GerenciadorTorneio, gerar_rodadas_round_robin
from app.utils.gerenciador_partidas import GerenciadorPartidas
from app.utils.planos import (
    stripe_configurado, obter_plano, limite_jogadores, dentro_do_limite,
    PRECO_PRO_CENTAVOS,
)
from app.utils.notificacoes import notificar_jogadores_inscricao, notificar_campeao

bp = Blueprint('main', __name__)


@bp.route("/")
def index():
    plano_atual = obter_plano(g.usuario["id"]) if g.usuario else "free"
    return render_template(
        "index.html",
        plano_atual=plano_atual,
        stripe_configurado=stripe_configurado(),
        preco_pro=PRECO_PRO_CENTAVOS / 100,
    )


@bp.route("/painel")
@login_required
def dashboard():
    conn = conectar()
    cursor = conn.cursor()
    cursor.execute(
        "SELECT id, nome, status FROM torneios WHERE criador_id = ? ORDER BY id DESC LIMIT 5",
        (g.usuario["id"],),
    )
    meus_torneios = cursor.fetchall()
    cursor.execute(
        "SELECT COUNT(*) FROM torneios WHERE criador_id = ?",
        (g.usuario["id"],),
    )
    total_torneios = cursor.fetchone()[0]
    conn.close()

    return render_template(
        "dashboard.html",
        meus_torneios=meus_torneios,
        total_torneios=total_torneios,
        plano_atual=obter_plano(g.usuario["id"]),
    )


@bp.route("/cadastro")
@roles_required("admin", "organizador")
def cadastro_jogadores():
    return render_template(
        "cadastro_jogadores.html",
        limite=limite_jogadores(g.usuario["id"]),
        plano_atual=obter_plano(g.usuario["id"]),
    )


@bp.route("/olympus", methods=["POST"])
@roles_required("admin", "organizador")
def olympus():
    try:
        n = int(request.form.get("n_jogadores", "0"))
    except ValueError:
        n = 0

    nome_torneio = request.form.get("nome_torneio", "").strip() or "Torneio"
    formato = request.form.get("formato", "pontos_corridos").strip()
    if formato not in ("pontos_corridos", "mata_mata", "grupos"):
        formato = "pontos_corridos"

    participantes = []
    for i in range(1, n + 1):
        nome = request.form.get(f"jogador{i}", "").strip()
        if not nome:
            continue
        email = request.form.get(f"email{i}", "").strip() or None
        participantes.append((nome, email))

    if len(participantes) < 2:
        return redirect(url_for("main.cadastro_jogadores"))

    if not dentro_do_limite(g.usuario["id"], len(participantes)):
        flash(
            f"Seu plano permite até {limite_jogadores(g.usuario['id'])} jogadores por "
            f"torneio. Faça upgrade para o Pro para liberar mais participantes.",
            "erro",
        )
        return redirect(url_for("main.cadastro_jogadores"))

    tipo = {"pontos_corridos": "pontos_corridos", "mata_mata": "eliminacao", "grupos": "grupos"}[formato]

    gt = GerenciadorTorneio()
    torneio_id = gt.criar_torneio(nome_torneio, tipo, criador_id=g.usuario["id"])
    if not torneio_id:
        return redirect(url_for("main.cadastro_jogadores"))

    jogador_ids = []
    for nome, email in participantes:
        jid = gt.adicionar_jogador(torneio_id, nome, email=email)
        if jid:
            jogador_ids.append(jid)

    if formato == "mata_mata":
        gt.gerar_bracket(torneio_id)
    elif formato == "grupos":
        try:
            num_grupos = int(request.form.get("num_grupos", "2"))
        except ValueError:
            num_grupos = 2
        num_grupos = max(2, min(num_grupos, len(jogador_ids) // 2))
        gt.gerar_grupos(torneio_id, num_grupos)
    else:
        conn = conectar()
        gp = GerenciadorPartidas(conn)
        rodadas = gerar_rodadas_round_robin(jogador_ids)
        for num_rodada, partidas in enumerate(rodadas, 1):
            for j1_id, j2_id in partidas:
                gp.criar_partida(torneio_id, j1_id, j2_id, rodada=num_rodada)
        conn.close()

    notificar_jogadores_inscricao(torneio_id, nome_torneio)

    return redirect(url_for("main.ver_torneio", torneio_id=torneio_id))


def _carregar_partidas(conn, torneio_id):
    """Carrega todas as partidas com nomes, grupo e fase em uma só query."""
    cursor = conn.cursor()
    cursor.execute(
        """
        SELECT p.id, p.rodada, p.fase_id, p.status, p.placar1, p.placar2,
               p.jogador1_id, p.jogador2_id, j1.nome, j2.nome, j1.grupo,
               f.nome_fase, f.numero_fase
        FROM partidas p
        JOIN jogadores j1 ON p.jogador1_id = j1.id
        JOIN jogadores j2 ON p.jogador2_id = j2.id
        LEFT JOIN fases f ON p.fase_id = f.id
        WHERE p.torneio_id = ?
        ORDER BY COALESCE(f.numero_fase, 0), p.rodada, p.id
        """,
        (torneio_id,),
    )
    partidas = []
    for r in cursor.fetchall():
        partidas.append({
            "id": r[0], "rodada": r[1], "fase_id": r[2], "status": r[3],
            "placar1": r[4], "placar2": r[5],
            "jogador1_id": r[6], "jogador2_id": r[7],
            "jogador1_nome": r[8], "jogador2_nome": r[9],
            "grupo": r[10], "fase_nome": r[11], "numero_fase": r[12],
        })
    return partidas


def _montar_secoes(tipo, partidas):
    """Agrupa as partidas em seções ordenadas conforme o formato do torneio."""
    secoes = []
    indice = {}

    def secao(titulo):
        if titulo not in indice:
            indice[titulo] = {"titulo": titulo, "partidas": []}
            secoes.append(indice[titulo])
        return indice[titulo]

    for p in partidas:
        if tipo == "pontos_corridos":
            titulo = f"Rodada {p['rodada']}"
        elif tipo == "eliminacao":
            titulo = p["fase_nome"] or f"Fase {p['numero_fase']}"
        else:  # grupos
            if p["numero_fase"] == 1:
                titulo = f"Grupo {p['grupo']}" if p["grupo"] else "Fase de Grupos"
            else:
                titulo = p["fase_nome"] or f"Fase {p['numero_fase']}"
        secao(titulo)["partidas"].append(p)

    return secoes


@bp.route("/torneio/<int:torneio_id>")
def ver_torneio(torneio_id):
    conn = conectar()
    cursor = conn.cursor()
    cursor.execute(
        "SELECT tipo_torneio, status FROM torneios WHERE id = ?", (torneio_id,)
    )
    torneio = cursor.fetchone()
    if not torneio:
        conn.close()
        return redirect(url_for("main.cadastro_jogadores"))

    tipo = torneio["tipo_torneio"]
    status_torneio = torneio["status"]

    partidas = _carregar_partidas(conn, torneio_id)
    conn.close()

    if not partidas:
        return redirect(url_for("main.cadastro_jogadores"))

    secoes = _montar_secoes(tipo, partidas)

    pode_editar = pode_gerenciar_torneio(g.usuario, torneio_id, permitir_arbitro=True)
    pode_excluir = pode_gerenciar_torneio(g.usuario, torneio_id)
    pode_gerenciar = pode_gerenciar_torneio(g.usuario, torneio_id)

    gt = GerenciadorTorneio()

    # Mata-mata: pode avançar quando a última fase (maior número) está completa
    pode_avancar = False
    if tipo == "eliminacao" and status_torneio != "finalizado" and pode_gerenciar:
        ultima_fase = max(partidas, key=lambda p: p["numero_fase"] or 0)["fase_id"]
        pendentes_ultima = [p for p in partidas if p["fase_id"] == ultima_fase and p["status"] == "pendente"]
        pode_avancar = not pendentes_ultima

    # Grupos: pode gerar eliminatória quando os grupos terminaram e ela ainda não existe
    pode_gerar_eliminatoria = False
    if tipo == "grupos" and pode_gerenciar:
        pode_gerar_eliminatoria = (
            gt.grupos_completos(torneio_id) and not gt.eliminatoria_ja_gerada(torneio_id)
        )

    nome_formato = {
        "pontos_corridos": "Pontos corridos",
        "eliminacao": "Mata-mata",
        "grupos": "Grupos + mata-mata",
    }.get(tipo, "Pontos corridos")

    return render_template(
        "torneio.html",
        secoes=secoes,
        partidas=partidas,
        torneio_id=torneio_id,
        tipo=tipo,
        nome_formato=nome_formato,
        pode_editar=pode_editar,
        pode_excluir=pode_excluir,
        pode_avancar=pode_avancar,
        pode_gerar_eliminatoria=pode_gerar_eliminatoria,
    )


@bp.route("/salvar_resultados", methods=["POST"])
@roles_required("admin", "organizador", "arbitro")
def salvar_resultados():
    torneio_id = request.form.get("torneio_id", "").strip()
    if not torneio_id:
        return redirect(url_for("main.cadastro_jogadores"))

    try:
        torneio_id = int(torneio_id)
    except ValueError:
        return redirect(url_for("main.cadastro_jogadores"))

    if not pode_gerenciar_torneio(g.usuario, torneio_id, permitir_arbitro=True):
        abort(403)

    conn = conectar()
    gp = GerenciadorPartidas(conn)
    pendentes = gp.obter_partidas_pendentes(torneio_id)

    for partida in pendentes:
        pid = partida['id']
        p1_raw = request.form.get(f"placar1_{pid}", "").strip()
        p2_raw = request.form.get(f"placar2_{pid}", "").strip()

        if not p1_raw or not p2_raw:
            continue

        try:
            p1 = int(p1_raw)
            p2 = int(p2_raw)
        except ValueError:
            continue

        if p1 > p2:
            gp.registrar_resultado(pid, vencedor_id=partida['jogador1_id'], placar1=p1, placar2=p2)
        elif p2 > p1:
            gp.registrar_resultado(pid, vencedor_id=partida['jogador2_id'], placar1=p1, placar2=p2)
        else:
            gp.registrar_resultado(pid, empate=True, placar1=p1, placar2=p2)

    conn.close()

    _talvez_notificar_campeao(torneio_id)

    return redirect(url_for("main.ver_torneio", torneio_id=torneio_id) + "#secao-ranking")


def _campeao_eliminatoria(cursor, torneio_id):
    """Campeão do mata-mata = vencedor da partida da fase mais avançada."""
    cursor.execute(
        """
        SELECT p.resultado
        FROM partidas p
        JOIN fases f ON p.fase_id = f.id
        WHERE p.torneio_id = ? AND p.status = 'concluida'
              AND p.resultado IS NOT NULL AND p.resultado != 'empate'
        ORDER BY f.numero_fase DESC, p.id DESC
        LIMIT 1
        """,
        (torneio_id,),
    )
    linha = cursor.fetchone()
    if not linha:
        return None
    cursor.execute("SELECT nome FROM jogadores WHERE id = ?", (linha[0],))
    nome = cursor.fetchone()
    return nome[0] if nome else None


def _talvez_notificar_campeao(torneio_id):
    """Se o torneio acabou de encerrar, avisa os participantes (uma vez só)."""
    conn = conectar()
    cursor = conn.cursor()
    torneio = cursor.execute(
        "SELECT nome, tipo_torneio, COALESCE(campeao_notificado, 0) AS notificado "
        "FROM torneios WHERE id = ?",
        (torneio_id,),
    ).fetchone()

    if not torneio or torneio["notificado"]:
        conn.close()
        return

    pendentes = cursor.execute(
        "SELECT COUNT(*) FROM partidas WHERE torneio_id = ? AND status != 'concluida'",
        (torneio_id,),
    ).fetchone()[0]
    if pendentes > 0:
        conn.close()
        return

    if torneio["tipo_torneio"] in ("eliminacao", "grupos"):
        campeao = _campeao_eliminatoria(cursor, torneio_id)
    else:
        gp = GerenciadorPartidas(conn)
        ranking_data = gp.obter_ranking_torneio(torneio_id)
        campeao = ranking_data[0]["nome"] if ranking_data else None

    if campeao:
        cursor.execute(
            "UPDATE torneios SET campeao_notificado = 1 WHERE id = ?", (torneio_id,)
        )
        conn.commit()
    conn.close()

    if campeao:
        notificar_campeao(torneio_id, torneio["nome"], campeao)


@bp.route("/ranking/<int:torneio_id>")
def ranking(torneio_id):
    grupo = request.args.get("grupo")

    conn = conectar()
    cursor = conn.cursor()
    gp = GerenciadorPartidas(conn)
    ranking_data = gp.obter_ranking_torneio(torneio_id, grupo=grupo)

    cursor.execute("SELECT tipo_torneio FROM torneios WHERE id = ?", (torneio_id,))
    linha_tipo = cursor.fetchone()
    tipo = linha_tipo["tipo_torneio"] if linha_tipo else "pontos_corridos"

    cursor.execute(
        "SELECT COUNT(*) FROM partidas WHERE torneio_id = ? AND status != 'concluida'",
        (torneio_id,),
    )
    pendentes = cursor.fetchone()[0]

    resultado = [
        {
            "posicao":  r["posicao"],
            "nome":     r["nome"],
            "pontos":   r["pontos"],
            "vitorias": r["vitorias"],
            "empates":  r["empates"],
            "derrotas": r["derrotas"],
            "saldo":    r["saldo"],
            "gols_pro": r["gols_pro"],
            "aproveitamento": r["aproveitamento"],
        }
        for r in ranking_data
    ]

    campeao = None
    if pendentes == 0:
        if tipo in ("eliminacao", "grupos"):
            campeao = _campeao_eliminatoria(cursor, torneio_id)
        elif ranking_data:
            campeao = ranking_data[0]["nome"]

    conn.close()
    return jsonify({"ranking": resultado, "campeao": campeao})


@bp.route("/avancar_fase", methods=["POST"])
@roles_required("admin", "organizador")
def avancar_fase():
    try:
        torneio_id = int(request.form.get("torneio_id", "0"))
    except ValueError:
        abort(400)

    if not pode_gerenciar_torneio(g.usuario, torneio_id):
        abort(403)

    gt = GerenciadorTorneio()
    if not gt.avancar_fase(torneio_id):
        flash("Não foi possível avançar a fase. Conclua as partidas pendentes.", "erro")
    else:
        _talvez_notificar_campeao(torneio_id)

    return redirect(url_for("main.ver_torneio", torneio_id=torneio_id))


@bp.route("/gerar_eliminatoria", methods=["POST"])
@roles_required("admin", "organizador")
def gerar_eliminatoria():
    try:
        torneio_id = int(request.form.get("torneio_id", "0"))
    except ValueError:
        abort(400)

    if not pode_gerenciar_torneio(g.usuario, torneio_id):
        abort(403)

    conn = conectar()
    linha = conn.execute(
        "SELECT classificados_por_grupo FROM torneios WHERE id = ?", (torneio_id,)
    ).fetchone()
    conn.close()
    classificados = linha["classificados_por_grupo"] if linha and linha["classificados_por_grupo"] else 2

    gt = GerenciadorTorneio()
    if not gt.gerar_eliminatoria_dos_grupos(torneio_id, classificados_por_grupo=classificados):
        flash("Não foi possível gerar a fase eliminatória.", "erro")

    return redirect(url_for("main.ver_torneio", torneio_id=torneio_id))


@bp.route("/exportar/<int:torneio_id>.csv")
def exportar_csv(torneio_id):
    conn = conectar()
    gp = GerenciadorPartidas(conn)
    cursor = conn.cursor()
    cursor.execute("SELECT nome FROM torneios WHERE id = ?", (torneio_id,))
    torneio = cursor.fetchone()
    if not torneio:
        conn.close()
        abort(404)

    ranking_data = gp.obter_ranking_torneio(torneio_id)
    conn.close()

    buffer = io.StringIO()
    escritor = csv.writer(buffer)
    escritor.writerow(["Posicao", "Jogador", "Pontos", "Vitorias", "Empates",
                       "Derrotas", "Gols Pro", "Gols Contra", "Saldo", "Aproveitamento %"])
    for r in ranking_data:
        escritor.writerow([
            r["posicao"], r["nome"], r["pontos"], r["vitorias"], r["empates"],
            r["derrotas"], r["gols_pro"], r["gols_contra"], r["saldo"], r["aproveitamento"],
        ])

    nome_arquivo = f"ranking_torneio_{torneio_id}.csv"
    return Response(
        buffer.getvalue(),
        mimetype="text/csv",
        headers={"Content-Disposition": f"attachment; filename={nome_arquivo}"},
    )


@bp.route("/obter_id_jogador/<int:torneio_id>/<nome1>/<nome2>")
@roles_required("admin", "organizador", "arbitro")
def obter_id_jogador(torneio_id, nome1, nome2):
    if not pode_gerenciar_torneio(g.usuario, torneio_id, permitir_arbitro=True):
        abort(403)

    conn = conectar()
    cursor = conn.cursor()

    cursor.execute(
        "SELECT id FROM jogadores WHERE torneio_id = ? AND nome = ?",
        (torneio_id, nome1)
    )
    j1 = cursor.fetchone()

    cursor.execute(
        "SELECT id FROM jogadores WHERE torneio_id = ? AND nome = ?",
        (torneio_id, nome2)
    )
    j2 = cursor.fetchone()

    conn.close()

    if not j1 or not j2:
        return jsonify({"erro": "Jogadores não encontrados"}), 404

    return jsonify({"j1": j1["id"], "j2": j2["id"]}), 200


@bp.route("/editar_partida", methods=["POST"])
@roles_required("admin", "organizador", "arbitro")
def editar_partida():
    try:
        partida_id = int(request.form.get("partida_id", "0"))
        jogador1_id = int(request.form.get("jogador1_id", "0"))
        jogador2_id = int(request.form.get("jogador2_id", "0"))
    except ValueError:
        return jsonify({"erro": "IDs inválidos"}), 400

    if jogador1_id == jogador2_id:
        return jsonify({"erro": "Jogadores não podem ser iguais"}), 400

    conn = conectar()
    cursor = conn.cursor()

    cursor.execute(
        "SELECT status, torneio_id FROM partidas WHERE id = ?",
        (partida_id,),
    )
    partida = cursor.fetchone()
    if not partida or partida["status"] != "pendente":
        conn.close()
        return jsonify({"erro": "Partida não encontrada ou já foi realizada"}), 400

    if not pode_gerenciar_torneio(
        g.usuario,
        partida["torneio_id"],
        permitir_arbitro=True,
    ):
        conn.close()
        abort(403)

    cursor.execute(
        "UPDATE partidas SET jogador1_id = ?, jogador2_id = ? WHERE id = ?",
        (jogador1_id, jogador2_id, partida_id)
    )
    conn.commit()
    conn.close()

    return jsonify({"sucesso": True}), 200


@bp.route("/encerrar", methods=["POST"])
@roles_required("admin", "organizador")
def encerrar():
    torneio_id_raw = request.form.get("torneio_id")
    try:
        torneio_id = int(torneio_id_raw)
    except (TypeError, ValueError):
        abort(400)

    if not pode_gerenciar_torneio(g.usuario, torneio_id):
        abort(403)

    conn = conectar()
    cursor = conn.cursor()

    for tabela in ("ranking", "partidas", "fases", "jogadores"):
        cursor.execute(f"DELETE FROM {tabela} WHERE torneio_id = ?", (torneio_id,))
    cursor.execute("DELETE FROM torneios WHERE id = ?", (torneio_id,))

    conn.commit()
    conn.close()
    return redirect(url_for("main.cadastro_jogadores"))
