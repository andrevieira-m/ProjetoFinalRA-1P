import os
import sys

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, BASE_DIR)

from flask import Flask, render_template, request, url_for, redirect, jsonify
from banco_de_dados.banco_de_dados import conectar, criar_tabelas

app = Flask(
    __name__,
    template_folder='olympus_arena_site',
    static_folder='olympus_arena_site',
    static_url_path='/static'
)

# pares de índices (0-7) que definem cada jogo do torneio Olympus
JOGOS_OLYMPUS = [
    ([0, 7], [6, 4]),
    ([3, 1], [2, 5]),
    ([0, 6], [1, 2]),
    ([7, 4], [3, 5]),
    ([0, 2], [7, 5]),
    ([6, 1], [4, 3]),
    ([0, 4], [3, 2]),
    ([7, 6], [1, 5]),
    ([0, 1], [7, 3]),
    ([6, 2], [4, 5]),
    ([0, 3], [6, 5]),
    ([7, 1], [4, 2]),
    ([7, 2], [6, 3]),
    ([0, 5], [4, 1]),
]


@app.route("/")
def index():
    return render_template("index.html")


@app.route("/cadastro")
def cadastro_jogadores():
    return render_template("cadastro_jogadores.html")


@app.route("/olympus", methods=["POST"])
def olympus():
    conn = conectar()
    cursor = conn.cursor()

    cursor.execute(
        "INSERT INTO torneios (nome, tipo_torneio, status) VALUES (?, ?, ?)",
        ("Olympus Arena", "pontos_corridos", "em_andamento")
    )
    conn.commit()
    torneio_id = cursor.lastrowid

    for i in range(1, 9):
        nome = request.form.get(f"jogador{i}", "").strip()
        if nome:
            cursor.execute(
                "INSERT INTO jogadores (torneio_id, nome, status) VALUES (?, ?, ?)",
                (torneio_id, nome, "ativo")
            )
    conn.commit()

    cursor.execute(
        "SELECT nome FROM jogadores WHERE torneio_id = ? ORDER BY id ASC",
        (torneio_id,)
    )
    players = cursor.fetchall()
    conn.close()

    return render_template("torneio.html", player=players, torneio_id=torneio_id)


@app.route("/torneio/<int:torneio_id>")
def ver_torneio(torneio_id):
    conn = conectar()
    cursor = conn.cursor()

    cursor.execute(
        "SELECT nome FROM jogadores WHERE torneio_id = ? ORDER BY id ASC",
        (torneio_id,)
    )
    players = cursor.fetchall()
    conn.close()

    if not players:
        return redirect(url_for("cadastro_jogadores"))

    return render_template("torneio.html", player=players, torneio_id=torneio_id)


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
    cursor = conn.cursor()

    cursor.execute(
        "SELECT id, nome FROM jogadores WHERE torneio_id = ? ORDER BY id ASC",
        (torneio_id,)
    )
    jogadores = cursor.fetchall()

    if len(jogadores) != 8:
        conn.close()
        return redirect(url_for("cadastro_jogadores"))

    cursor.execute("DELETE FROM ranking WHERE torneio_id = ?", (torneio_id,))
    conn.commit()

    pontos   = {j["id"]: 0 for j in jogadores}
    vitorias = {j["id"]: 0 for j in jogadores}
    derrotas = {j["id"]: 0 for j in jogadores}
    empates  = {j["id"]: 0 for j in jogadores}

    for num, (time1_idx, time2_idx) in enumerate(JOGOS_OLYMPUS, 1):
        p1_raw = request.form.get(f"placar1_{num}", "").strip()
        p2_raw = request.form.get(f"placar2_{num}", "").strip()

        if not p1_raw or not p2_raw:
            continue

        try:
            p1 = int(p1_raw)
            p2 = int(p2_raw)
        except ValueError:
            continue

        ids_time1 = [jogadores[idx]["id"] for idx in time1_idx]
        ids_time2 = [jogadores[idx]["id"] for idx in time2_idx]

        if p1 > p2:
            for jid in ids_time1:
                pontos[jid] += 3
                vitorias[jid] += 1
            for jid in ids_time2:
                derrotas[jid] += 1
        elif p2 > p1:
            for jid in ids_time2:
                pontos[jid] += 3
                vitorias[jid] += 1
            for jid in ids_time1:
                derrotas[jid] += 1
        else:
            for jid in ids_time1 + ids_time2:
                pontos[jid]  += 1
                empates[jid] += 1

    for jid in pontos:
        cursor.execute(
            """INSERT INTO ranking (torneio_id, jogador_id, pontos, vitorias, derrotas, empates)
               VALUES (?, ?, ?, ?, ?, ?)""",
            (torneio_id, jid, pontos[jid], vitorias[jid], derrotas[jid], empates[jid])
        )

    conn.commit()
    conn.close()

    return redirect(url_for("ver_torneio", torneio_id=torneio_id))


@app.route("/ranking/<int:torneio_id>")
def ranking(torneio_id):
    conn = conectar()
    cursor = conn.cursor()

    cursor.execute("""
        SELECT j.nome, r.pontos, r.vitorias, r.empates, r.derrotas
        FROM ranking r
        JOIN jogadores j ON r.jogador_id = j.id
        WHERE r.torneio_id = ?
        ORDER BY r.pontos DESC, r.vitorias DESC
    """, (torneio_id,))

    rows = cursor.fetchall()
    conn.close()

    resultado = [
        {
            "posicao":  i + 1,
            "nome":     row["nome"],
            "pontos":   row["pontos"],
            "vitorias": row["vitorias"],
            "empates":  row["empates"],
            "derrotas": row["derrotas"],
        }
        for i, row in enumerate(rows)
    ]

    return jsonify(resultado)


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
