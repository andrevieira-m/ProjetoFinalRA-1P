from flask import current_app

from app.utils.database import conectar


def role_por_email(email):
    email = email.strip().lower()

    if email in current_app.config["ADMIN_EMAILS"]:
        return "admin"
    if email in current_app.config["ORGANIZADOR_EMAILS"]:
        return "organizador"
    if email in current_app.config["ARBITRO_EMAILS"]:
        return "arbitro"
    return "visualizador"


def buscar_usuario_por_id(usuario_id):
    conn = conectar()
    usuario = conn.execute(
        """
        SELECT id, google_id, email, nome, role, ativo
        FROM usuarios
        WHERE id = ?
        """,
        (usuario_id,),
    ).fetchone()
    conn.close()
    return dict(usuario) if usuario else None


def criar_ou_atualizar_usuario(google_id, email, nome):
    email = email.strip().lower()
    role_configurada = role_por_email(email)

    conn = conectar()
    usuario = conn.execute(
        "SELECT id, role FROM usuarios WHERE google_id = ? OR email = ?",
        (google_id, email),
    ).fetchone()

    if usuario:
        conn.execute(
            """
            UPDATE usuarios
            SET google_id = ?, email = ?, nome = ?, role = ?,
                ultimo_login = CURRENT_TIMESTAMP
            WHERE id = ?
            """,
            (google_id, email, nome, role_configurada, usuario["id"]),
        )
        usuario_id = usuario["id"]
    else:
        cursor = conn.execute(
            """
            INSERT INTO usuarios (google_id, email, nome, role, ultimo_login)
            VALUES (?, ?, ?, ?, CURRENT_TIMESTAMP)
            """,
            (google_id, email, nome, role_configurada),
        )
        usuario_id = cursor.lastrowid

    conn.commit()
    conn.close()
    return buscar_usuario_por_id(usuario_id)
