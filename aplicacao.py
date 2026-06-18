import os
import sys

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, BASE_DIR)

from flask import Flask, render_template, request, url_for, redirect, jsonify
from banco_de_dados.banco_de_dados import conectar, criar_tabelas
from gerenciador_torneio import GerenciadorTorneio
from gerenciador_partidas import GerenciadorPartidas


def gerar_rodadas_round_robin(jogador_ids):
    """Gera rodadas de round-robin usando circle algorithm."""
    n = len(jogador_ids)
    jogadores = list(jogador_ids)
    rodadas = []

    if n < 2:
        return rodadas

    if n % 2 == 1:
        jogadores.append(None)

    num_rodadas = len(jogadores) - 1

    for rodada_num in range(num_rodadas):
        partidas_rodada = []
        for i in range(len(jogadores) // 2):
            j1 = jogadores[i]
            j2 = jogadores[len(jogadores) - 1 - i]
            if j1 is not None and j2 is not None:
                partidas_rodada.append((j1, j2))

        if partidas_rodada:
            rodadas.append(partidas_rodada)

        jogadores = [jogadores[0]] + jogadores[-1:] + jogadores[1:-1]

    return rodadas


app = Flask(
    __name__,
    template_folder='olympus_arena_site',
    static_folder='olympus_arena_site',
    static_url_path='/static'
)


@app.route("/")
def index():
    return render_template("index.html")


@app.route("/login")
def login():
    return render_template("login.html")


@app.route("/cadastro")
def cadastro_jogadores():
    return render_template("cadastro_jogadores.html")


@app.route("/olympus", methods=["POST"])
def olympus():
    try:
        n = int(request.form.get("n_jogadores", "0"))
    except ValueError:
        n = 0

    nome_torneio = request.form.get("nome_torneio", "").strip() or "Torneio"
    nomes = [request.form.get(f"jogador{i}", "").strip() for i in range(1, n + 1)]
    nomes = [nome for nome in nomes if nome]

    if len(nomes) < 2:
        return redirect(url_for("cadastro_jogadores"))

    gt = GerenciadorTorneio()
    torneio_id = gt.criar_torneio(nome_torneio, "pontos_corridos")
    if not torneio_id:
        return redirect(url_for("cadastro_jogadores"))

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

    return redirect(url_for("ver_torneio", torneio_id=torneio_id))


@app.route("/torneio/<int:torneio_id>")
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
        return redirect(url_for("cadastro_jogadores"))

    partidas.sort(key=lambda p: (0 if p['status'] == 'pendente' else 1, p['id']))

    return render_template("torneio.html", partidas=partidas, torneio_id=torneio_id)


@app.route("/salvar_resultados", methods=["POST"])
def salvar_resultados():
    torneio_id = request.form.get("torneio_id", "").strip()
    if not torneio_id:
        return redirect(url_for("cadastro_jogadores"))

    try:
        torneio_id = int(torneio_id)
    except ValueError:
        return redirect(url_for("cadastro_jogadores"))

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
    return redirect(url_for("ver_torneio", torneio_id=torneio_id) + "#secao-ranking")


@app.route("/ranking/<int:torneio_id>")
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


@app.route("/obter_id_jogador/<int:torneio_id>/<nome1>/<nome2>")
def obter_id_jogador(torneio_id, nome1, nome2):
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


@app.route("/editar_partida", methods=["POST"])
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

    cursor.execute("SELECT status FROM partidas WHERE id = ?", (partida_id,))
    partida = cursor.fetchone()
    if not partida or partida["status"] != "pendente":
        conn.close()
        return jsonify({"erro": "Partida não encontrada ou já foi realizada"}), 400

    cursor.execute(
        "UPDATE partidas SET jogador1_id = ?, jogador2_id = ? WHERE id = ?",
        (jogador1_id, jogador2_id, partida_id)
    )
    conn.commit()
    conn.close()

    return jsonify({"sucesso": True}), 200


@app.route("/encerrar", methods=["GET"])
def encerrar():
    torneio_id_raw = request.args.get("torneio_id")
    try:
        torneio_id = int(torneio_id_raw) if torneio_id_raw else None
    except ValueError:
        torneio_id = None

    conn = conectar()
    cursor = conn.cursor()

    if torneio_id:
        for tabela in ("ranking", "partidas", "fases", "jogadores"):
            cursor.execute(f"DELETE FROM {tabela} WHERE torneio_id = ?", (torneio_id,))
        cursor.execute("DELETE FROM torneios WHERE id = ?", (torneio_id,))
    else:
        for tabela in ("ranking", "partidas", "fases", "jogadores", "torneios"):
            cursor.execute(f"DELETE FROM {tabela}")

    conn.commit()
    conn.close()
    return redirect(url_for("cadastro_jogadores"))


if __name__ == "__main__":
    criar_tabelas()
    app.run(debug=True)
