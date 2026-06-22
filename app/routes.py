from flask import Blueprint, abort, g, render_template, request, url_for, redirect, jsonify

from app.auth import login_required, roles_required
from app.utils.autorizacao import pode_gerenciar_torneio
from app.utils.database import conectar
from app.utils.gerenciador_torneio import GerenciadorTorneio, gerar_rodadas_round_robin
from app.utils.gerenciador_partidas import GerenciadorPartidas

bp = Blueprint('main', __name__)


@bp.route("/")
def index():
<<<<<<< HEAD
    return render_template("index.html")
=======
    plano_atual = "pro" if g.usuario else "free"
    return render_template(
        "index.html",
        plano_atual=plano_atual,
        stripe_configurado=stripe_configurado(),
        preco_pro=PRECO_PRO_CENTAVOS / 100,
    )
>>>>>>> 6e30b9d (Add user dashboard, simplify access to Pro features, remove unused files)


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
<<<<<<< HEAD
    return render_template("cadastro_jogadores.html")
=======
    return render_template(
        "cadastro_jogadores.html",
        limite=limite_jogadores(g.usuario["id"]),
        plano_atual="pro",
    )
>>>>>>> 6e30b9d (Add user dashboard, simplify access to Pro features, remove unused files)


@bp.route("/olympus", methods=["POST"])
@roles_required("admin", "organizador")
def olympus():
    try:
        n = int(request.form.get("n_jogadores", "0"))
    except ValueError:
        n = 0

    nome_torneio = request.form.get("nome_torneio", "").strip() or "Torneio"
    nomes = [request.form.get(f"jogador{i}", "").strip() for i in range(1, n + 1)]
    nomes = [nome for nome in nomes if nome]

    if len(nomes) < 2:
        return redirect(url_for("main.cadastro_jogadores"))

    gt = GerenciadorTorneio()
    torneio_id = gt.criar_torneio(
        nome_torneio,
        "pontos_corridos",
        criador_id=g.usuario["id"],
    )
    if not torneio_id:
        return redirect(url_for("main.cadastro_jogadores"))

    jogador_ids = []
    for nome in nomes:
        jid = gt.adicionar_jogador(torneio_id, nome)
        if jid:
            jogador_ids.append(jid)

    conn = conectar()
    gp = GerenciadorPartidas(conn)
    rodadas = gerar_rodadas_round_robin(jogador_ids)
    for num_rodada, partidas in enumerate(rodadas, 1):
        for j1_id, j2_id in partidas:
            gp.criar_partida(torneio_id, j1_id, j2_id, rodada=num_rodada)
    conn.close()

    return redirect(url_for("main.ver_torneio", torneio_id=torneio_id))


@bp.route("/torneio/<int:torneio_id>")
def ver_torneio(torneio_id):
    conn = conectar()
    gp = GerenciadorPartidas(conn)

    pendentes = gp.obter_partidas_pendentes(torneio_id)
    concluidas = gp.obter_partidas_completadas(torneio_id)

    partidas = []
    for p in pendentes + concluidas:
        det = gp.obter_detalhes_partida(p['id'])
        if det:
            partidas.append(det)

    conn.close()

    if not partidas:
        return redirect(url_for("main.cadastro_jogadores"))

    partidas.sort(key=lambda p: (0 if p['status'] == 'pendente' else 1, p['id']))

    pode_editar = pode_gerenciar_torneio(
        g.usuario,
        torneio_id,
        permitir_arbitro=True,
    )
    pode_excluir = pode_gerenciar_torneio(g.usuario, torneio_id)

    return render_template(
        "torneio.html",
        partidas=partidas,
        torneio_id=torneio_id,
        pode_editar=pode_editar,
        pode_excluir=pode_excluir,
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
    return redirect(url_for("main.ver_torneio", torneio_id=torneio_id) + "#secao-ranking")


@bp.route("/ranking/<int:torneio_id>")
def ranking(torneio_id):
    conn = conectar()
    cursor = conn.cursor()
    gp = GerenciadorPartidas(conn)
    ranking_data = gp.obter_ranking_torneio(torneio_id)

    cursor.execute(
        "SELECT COUNT(*) FROM partidas WHERE torneio_id = ? AND status != 'concluida'",
        (torneio_id,)
    )
    pendentes = cursor.fetchone()[0]
    conn.close()

    resultado = [
        {
            "posicao":  r["posicao"],
            "nome":     r["nome"],
            "pontos":   r["pontos"],
            "vitorias": r["vitorias"],
            "empates":  r["empates"],
            "derrotas": r["derrotas"],
        }
        for r in ranking_data
    ]

    campeao = None
    if pendentes == 0 and ranking_data:
        campeao = ranking_data[0]["nome"]

    return jsonify({"ranking": resultado, "campeao": campeao})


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
