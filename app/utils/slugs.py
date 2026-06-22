"""Geração de slugs amigáveis para os links públicos dos torneios."""
import re
import unicodedata


def slugificar(texto):
    """Converte 'Copa do Bairro 2025!' em 'copa-do-bairro-2025'."""
    texto = unicodedata.normalize("NFKD", texto or "")
    texto = texto.encode("ascii", "ignore").decode("ascii")
    texto = texto.lower().strip()
    texto = re.sub(r"[^a-z0-9]+", "-", texto)
    texto = texto.strip("-")
    return texto or "torneio"


def gerar_slug_unico(conn, nome, ignorar_id=None):
    """Gera um slug único na tabela torneios a partir do nome do torneio.

    Se o slug-base já existir, acrescenta -2, -3, ... até achar um livre.
    `ignorar_id` permite reaproveitar o próprio slug ao reeditar um torneio.
    """
    base = slugificar(nome)
    candidato = base
    sufixo = 2
    while True:
        linha = conn.execute(
            "SELECT id FROM torneios WHERE slug = ?", (candidato,)
        ).fetchone()
        if not linha or (ignorar_id is not None and linha["id"] == ignorar_id):
            return candidato
        candidato = f"{base}-{sufixo}"
        sufixo += 1
