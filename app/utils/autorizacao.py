from app.utils.database import conectar


def pode_gerenciar_torneio(usuario, torneio_id, permitir_arbitro=False):
    if not usuario:
        return False

    if usuario["role"] == "admin":
        return True

    if permitir_arbitro and usuario["role"] == "arbitro":
        return True

    if usuario["role"] != "organizador":
        return False

    conn = conectar()
    torneio = conn.execute(
        "SELECT criador_id FROM torneios WHERE id = ?",
        (torneio_id,),
    ).fetchone()
    conn.close()

    return bool(torneio and torneio["criador_id"] == usuario["id"])
