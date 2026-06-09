import os
import sys

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, BASE_DIR)

from flask import Flask, render_template, request, url_for, redirect
from banco_de_dados.banco_de_dados import conectar, criar_tabelas

app = Flask(__name__)


@app.route("/")
def cadastro_jogadores():
    return render_template("cadastro_jogadores.html")


@app.route("/sup8", methods=["POST"])
def super8():
    conn = conectar()
    cursor = conn.cursor()

    cursor.execute(
        "INSERT INTO torneios (nome, tipo_torneio, status) VALUES (?, ?, ?)",
        ("Super 8", "pontos_corridos", "em_andamento")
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
    player = cursor.fetchall()
    conn.close()

    return render_template("torneio.html", player=player, torneio_id=torneio_id)


@app.route("/encerrar", methods=["GET"])
def encerrar():
    torneio_id = request.args.get("torneio_id")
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
