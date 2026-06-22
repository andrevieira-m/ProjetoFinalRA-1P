from flask import current_app
from werkzeug.security import check_password_hash, generate_password_hash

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


ROLES_VALIDAS = ("admin", "organizador", "arbitro", "visualizador")


def listar_usuarios():
    conn = conectar()
    linhas = conn.execute(
        "SELECT id, email, nome, role, ativo FROM usuarios ORDER BY nome COLLATE NOCASE"
    ).fetchall()
    conn.close()
    return [dict(linha) for linha in linhas]


def atualizar_role(usuario_id, role):
    if role not in ROLES_VALIDAS:
        return False
    conn = conectar()
    conn.execute(
        "UPDATE usuarios SET role = ? WHERE id = ?", (role, usuario_id)
    )
    conn.commit()
    conn.close()
    return True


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


def criar_usuario_senha(nome, email, senha):
    email = email.strip().lower()

    conn = conectar()
    existente = conn.execute(
        "SELECT id FROM usuarios WHERE email = ?", (email,)
    ).fetchone()
    if existente:
        conn.close()
        return None

    cursor = conn.execute(
        """
        INSERT INTO usuarios (google_id, email, nome, role, senha_hash, ultimo_login)
        VALUES (?, ?, ?, ?, ?, CURRENT_TIMESTAMP)
        """,
        (f"local:{email}", email, nome, role_por_email(email), generate_password_hash(senha)),
    )
    usuario_id = cursor.lastrowid
    conn.commit()
    conn.close()
    return buscar_usuario_por_id(usuario_id)


def apagar_conta(usuario_id):
    """Remove a conta. Torneios já criados são mantidos, apenas perdem o vínculo de autor."""
    conn = conectar()
    conn.execute("UPDATE torneios SET criador_id = NULL WHERE criador_id = ?", (usuario_id,))
    conn.execute("DELETE FROM assinaturas WHERE usuario_id = ?", (usuario_id,))
    conn.execute("DELETE FROM usuarios WHERE id = ?", (usuario_id,))
    conn.commit()
    conn.close()


def autenticar_senha(email, senha):
    email = email.strip().lower()

    conn = conectar()
    usuario = conn.execute(
        "SELECT id, senha_hash, ativo FROM usuarios WHERE email = ?", (email,)
    ).fetchone()
    conn.close()

    if not usuario or not usuario["senha_hash"] or not usuario["ativo"]:
        return None
    if not check_password_hash(usuario["senha_hash"], senha):
        return None

    conn = conectar()
    conn.execute(
        "UPDATE usuarios SET ultimo_login = CURRENT_TIMESTAMP WHERE id = ?",
        (usuario["id"],),
    )
    conn.commit()
    conn.close()
    return buscar_usuario_por_id(usuario["id"])
