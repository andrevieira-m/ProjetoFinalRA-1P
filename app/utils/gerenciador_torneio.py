import random

from app.utils.database import conectar
from app.utils.gerenciador_partidas import GerenciadorPartidas


def nome_fase_por_jogadores(num_jogadores):
    """Nome amigável da fase a partir de quantos jogadores entram nela."""
    nomes = {2: "Final", 4: "Semifinal", 8: "Quartas de final", 16: "Oitavas de final"}
    return nomes.get(num_jogadores, f"Fase de {num_jogadores}")


def distribuir_em_grupos(jogador_ids, num_grupos):
    """Distribui jogadores em N grupos de forma equilibrada (serpentina).

    Retorna um dict {'A': [ids...], 'B': [ids...], ...}.
    """
    letras = [chr(ord("A") + i) for i in range(num_grupos)]
    grupos = {letra: [] for letra in letras}
    for indice, jid in enumerate(jogador_ids):
        grupos[letras[indice % num_grupos]].append(jid)
    return grupos


def gerar_rodadas_round_robin(jogador_ids):
    """Circle algorithm — gera N-1 rodadas, cada com N/2 partidas."""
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


class GerenciadorTorneio:
    def __init__(self):
        pass

    def _obter_ou_criar_bye(self, conn, torneio_id):
        """Retorna o id do jogador-fantasma '(bye)' do torneio, criando-o se preciso."""
        cursor = conn.cursor()
        cursor.execute(
            "SELECT id FROM jogadores WHERE torneio_id = ? AND status = 'bye'",
            (torneio_id,),
        )
        linha = cursor.fetchone()
        if linha:
            return linha[0]

        cursor.execute(
            "INSERT INTO jogadores (torneio_id, nome, status) VALUES (?, ?, 'bye')",
            (torneio_id, "(bye)"),
        )
        conn.commit()
        return cursor.lastrowid

    def _parear_fase(self, conn, gp, torneio_id, fase_id, jogador_ids, rodada):
        """Cria as partidas de uma fase eliminatória, tratando número ímpar com bye."""
        ids = list(jogador_ids)
        bye_id = None
        if len(ids) % 2 == 1:
            bye_id = self._obter_ou_criar_bye(conn, torneio_id)
            ids.append(bye_id)

        for i in range(0, len(ids), 2):
            j1, j2 = ids[i], ids[i + 1]
            if bye_id is not None and (j1 == bye_id or j2 == bye_id):
                real = j1 if j2 == bye_id else j2
                pid = gp.criar_partida(torneio_id, real, bye_id, rodada=rodada, fase_id=fase_id)
                if pid:
                    gp.registrar_walkover(pid, real)  # avança sem pontuar
            else:
                gp.criar_partida(torneio_id, j1, j2, rodada=rodada, fase_id=fase_id)

    def criar_torneio(self, nome, tipo, criador_id=None):
        try:
            if not nome or not nome.strip():
                print("Erro: O nome do torneio não pode ser vazio")
                return None

            if not tipo or not tipo.strip():
                print("Erro: O tipo do torneio não pode ser vazio")
                return None

            conn = conectar()
            cursor = conn.cursor()

            cursor.execute("""
                INSERT INTO torneios (nome, tipo_torneio, status, criador_id)
                VALUES (?, ?, ?, ?)
            """, (nome.strip(), tipo.strip().lower(), "criacao", criador_id))

            conn.commit()
            torneio_id = cursor.lastrowid
            conn.close()

            print(f"Torneio '{nome}' criado com sucesso! (ID: {torneio_id})")
            return torneio_id

        except Exception as e:
            print(f"Erro ao criar torneio: {e}")
            return None

    def listar_torneios(self):
        try:
            conn = conectar()
            cursor = conn.cursor()
            cursor.execute("SELECT id, nome, tipo_torneio, status FROM torneios ORDER BY id")
            rows = cursor.fetchall()
            conn.close()

            torneios = [{'id': r[0], 'nome': r[1], 'tipo_torneio': r[2], 'status': r[3]} for r in rows]

            if not torneios:
                print("Nenhum torneio cadastrado.")
            else:
                print(f"\n{'='*55}")
                print(f"{'ID':<6} {'NOME':<25} {'TIPO':<15} {'STATUS'}")
                print(f"{'='*55}")
                for t in torneios:
                    print(f"{t['id']:<6} {t['nome']:<25} {t['tipo_torneio']:<15} {t['status']}")
                print(f"{'='*55}\n")

            return torneios

        except Exception as e:
            print(f"Erro ao listar torneios: {e}")
            return []

    def adicionar_jogador(self, torneio_id, nome, email=None):
        try:
            if not nome or not nome.strip():
                print("Erro: O nome do jogador não pode ser vazio")
                return None

            conn = conectar()
            cursor = conn.cursor()

            cursor.execute("SELECT id, status FROM torneios WHERE id = ?", (torneio_id,))
            torneio = cursor.fetchone()

            if not torneio:
                print(f"Erro: Torneio {torneio_id} não encontrado")
                conn.close()
                return None

            if torneio[1] == "finalizado":
                print("Erro: Não é possível adicionar jogadores a um torneio finalizado")
                conn.close()
                return None

            email_limpo = email.strip() if email and email.strip() else None
            cursor.execute(
                "INSERT INTO jogadores (torneio_id, nome, email, status) VALUES (?, ?, ?, ?)",
                (torneio_id, nome.strip(), email_limpo, "ativo")
            )

            conn.commit()
            jogador_id = cursor.lastrowid
            conn.close()

            print(f"Jogador '{nome}' adicionado ao torneio {torneio_id}! (ID: {jogador_id})")
            return jogador_id

        except Exception as e:
            print(f"Erro ao adicionar jogador: {e}")
            return None

    def listar_jogadores(self, torneio_id):
        try:
            conn = conectar()
            cursor = conn.cursor()

            cursor.execute("SELECT id, nome FROM torneios WHERE id = ?", (torneio_id,))
            torneio = cursor.fetchone()

            if not torneio:
                print(f"Erro: Torneio {torneio_id} não encontrado")
                conn.close()
                return []

            cursor.execute(
                "SELECT id, nome, status FROM jogadores WHERE torneio_id = ? ORDER BY id",
                (torneio_id,)
            )

            rows = cursor.fetchall()
            conn.close()

            jogadores = [{'id': r[0], 'nome': r[1], 'status': r[2]} for r in rows]

            if not jogadores:
                print(f"Nenhum jogador cadastrado no torneio '{torneio[1]}'.")
            else:
                print(f"\n--- Jogadores do torneio '{torneio[1]}' ---")
                for j in jogadores:
                    print(f"  [{j['id']}] {j['nome']}  ({j['status']})")

            return jogadores

        except Exception as e:
            print(f"Erro ao listar jogadores: {e}")
            return []

    def gerar_bracket(self, torneio_id):
        try:
            conn = conectar()
            cursor = conn.cursor()

            cursor.execute("SELECT id, nome, status FROM torneios WHERE id = ?", (torneio_id,))
            torneio = cursor.fetchone()

            if not torneio:
                print(f"Erro: Torneio {torneio_id} não encontrado")
                conn.close()
                return False

            if torneio[2] == "finalizado":
                print("Erro: Este torneio já foi encerrado")
                conn.close()
                return False

            cursor.execute("SELECT id FROM partidas WHERE torneio_id = ?", (torneio_id,))
            if cursor.fetchone():
                print("Erro: Este torneio já possui um bracket gerado")
                conn.close()
                return False

            cursor.execute(
                "SELECT id, nome FROM jogadores WHERE torneio_id = ? AND status = 'ativo'",
                (torneio_id,)
            )
            jogadores = list(cursor.fetchall())

            if len(jogadores) < 2:
                print("Erro: São necessários ao menos 2 jogadores para gerar o bracket")
                conn.close()
                return False

            nome_fase = nome_fase_por_jogadores(len(jogadores))
            cursor.execute(
                "INSERT INTO fases (torneio_id, numero_fase, nome_fase, status) VALUES (?, ?, ?, ?)",
                (torneio_id, 1, nome_fase, "em_andamento")
            )
            conn.commit()
            fase_id = cursor.lastrowid

            jogador_ids = [j[0] for j in jogadores]
            random.shuffle(jogador_ids)
            gp = GerenciadorPartidas(conn)

            self._parear_fase(conn, gp, torneio_id, fase_id, jogador_ids, rodada=1)

            cursor.execute("UPDATE torneios SET status = 'em_andamento' WHERE id = ?", (torneio_id,))
            conn.commit()
            conn.close()

            print(f"\nBracket gerado com sucesso para o torneio '{torneio[1]}'!")
            return True

        except Exception as e:
            print(f"Erro ao gerar bracket: {e}")
            return False

    def avancar_fase(self, torneio_id):
        try:
            conn = conectar()
            cursor = conn.cursor()

            cursor.execute("SELECT id, nome, status FROM torneios WHERE id = ?", (torneio_id,))
            torneio = cursor.fetchone()

            if not torneio:
                print(f"Erro: Torneio {torneio_id} não encontrado")
                conn.close()
                return False

            if torneio[2] != "em_andamento":
                print(f"Erro: O torneio não está em andamento (status atual: '{torneio[2]}')")
                conn.close()
                return False

            cursor.execute(
                "SELECT id, numero_fase, nome_fase, status FROM fases "
                "WHERE torneio_id = ? ORDER BY numero_fase DESC LIMIT 1",
                (torneio_id,)
            )
            fase_atual = cursor.fetchone()

            if not fase_atual:
                print("Erro: Nenhuma fase encontrada. Gere o bracket primeiro.")
                conn.close()
                return False

            fase_id_atual = fase_atual[0]
            numero_fase_atual = fase_atual[1]

            gp = GerenciadorPartidas(conn)
            if not gp.fase_completa(fase_id_atual):
                print("Erro: Ainda existem partidas pendentes na fase atual.")
                conn.close()
                return False

            vencedores = [int(v) for v in gp.obter_vencedores_fase(fase_id_atual)]

            if not vencedores:
                print("Erro: Nenhum vencedor encontrado na fase atual.")
                conn.close()
                return False

            cursor.execute("UPDATE fases SET status = 'concluida' WHERE id = ?", (fase_id_atual,))
            conn.commit()

            if len(vencedores) == 1:
                cursor.execute("SELECT nome FROM jogadores WHERE id = ?", (vencedores[0],))
                row = cursor.fetchone()
                campeao = row[0] if row else f"Jogador {vencedores[0]}"

                cursor.execute("UPDATE torneios SET status = 'finalizado' WHERE id = ?", (torneio_id,))
                conn.commit()
                conn.close()

                print(f"\nTorneio '{torneio[1]}' encerrado! Campeão: {campeao}")
                return True

            numero_proxima_fase = numero_fase_atual + 1
            nome_proxima_fase = nome_fase_por_jogadores(len(vencedores))

            cursor.execute(
                "INSERT INTO fases (torneio_id, numero_fase, nome_fase, status) VALUES (?, ?, ?, ?)",
                (torneio_id, numero_proxima_fase, nome_proxima_fase, "em_andamento")
            )
            conn.commit()
            fase_id_nova = cursor.lastrowid

            random.shuffle(vencedores)
            self._parear_fase(conn, gp, torneio_id, fase_id_nova, vencedores, rodada=numero_proxima_fase)

            conn.close()
            print(f"\n{nome_proxima_fase} criada com sucesso!")
            return True

        except Exception as e:
            print(f"Erro ao avançar fase: {e}")
            return False

    def encerrar_torneio(self, torneio_id):
        try:
            conn = conectar()
            cursor = conn.cursor()

            cursor.execute("SELECT id, nome, status FROM torneios WHERE id = ?", (torneio_id,))
            torneio = cursor.fetchone()

            if not torneio:
                print(f"Erro: Torneio {torneio_id} não encontrado")
                conn.close()
                return False

            if torneio[2] == "finalizado":
                print(f"O torneio '{torneio[1]}' já está finalizado.")
                conn.close()
                return False

            cursor.execute("UPDATE torneios SET status = 'finalizado' WHERE id = ?", (torneio_id,))
            conn.commit()
            conn.close()

            print(f"Torneio '{torneio[1]}' encerrado com sucesso!")
            return True

        except Exception as e:
            print(f"Erro ao encerrar torneio: {e}")
            return False

    # ─────────────────────── Formato GRUPOS + MATA-MATA ───────────────────────

    def gerar_grupos(self, torneio_id, num_grupos):
        """Distribui os jogadores em grupos e gera o round-robin de cada grupo."""
        try:
            conn = conectar()
            cursor = conn.cursor()

            cursor.execute(
                "SELECT id, nome FROM jogadores WHERE torneio_id = ? AND status = 'ativo' ORDER BY id",
                (torneio_id,),
            )
            jogadores = [row[0] for row in cursor.fetchall()]

            if num_grupos < 2 or len(jogadores) < num_grupos * 2:
                print("Erro: jogadores insuficientes para o número de grupos.")
                conn.close()
                return False

            grupos = distribuir_em_grupos(jogadores, num_grupos)

            cursor.execute(
                "INSERT INTO fases (torneio_id, numero_fase, nome_fase, status) VALUES (?, ?, ?, ?)",
                (torneio_id, 1, "Fase de Grupos", "em_andamento"),
            )
            conn.commit()
            fase_id = cursor.lastrowid

            gp = GerenciadorPartidas(conn)
            for letra, ids in grupos.items():
                for jid in ids:
                    cursor.execute(
                        "UPDATE jogadores SET grupo = ? WHERE id = ?", (letra, jid)
                    )
                conn.commit()

                rodadas = gerar_rodadas_round_robin(ids)
                for num_rodada, partidas in enumerate(rodadas, 1):
                    for j1, j2 in partidas:
                        gp.criar_partida(torneio_id, j1, j2, rodada=num_rodada, fase_id=fase_id)

            cursor.execute(
                "UPDATE torneios SET status = 'em_andamento' WHERE id = ?", (torneio_id,)
            )
            conn.commit()
            conn.close()
            return True

        except Exception as e:
            print(f"Erro ao gerar grupos: {e}")
            return False

    def grupos_completos(self, torneio_id):
        """True se todas as partidas da fase de grupos já foram concluídas."""
        conn = conectar()
        cursor = conn.cursor()
        cursor.execute(
            "SELECT id FROM fases WHERE torneio_id = ? AND nome_fase = 'Fase de Grupos'",
            (torneio_id,),
        )
        fase = cursor.fetchone()
        if not fase:
            conn.close()
            return False
        cursor.execute(
            "SELECT COUNT(*) FROM partidas WHERE fase_id = ? AND status = 'pendente'",
            (fase[0],),
        )
        pendentes = cursor.fetchone()[0]
        conn.close()
        return pendentes == 0

    def eliminatoria_ja_gerada(self, torneio_id):
        conn = conectar()
        cursor = conn.cursor()
        cursor.execute(
            "SELECT COUNT(*) FROM fases WHERE torneio_id = ? AND numero_fase > 1",
            (torneio_id,),
        )
        total = cursor.fetchone()[0]
        conn.close()
        return total > 0

    def gerar_eliminatoria_dos_grupos(self, torneio_id, classificados_por_grupo=2):
        """Cria o mata-mata com os melhores de cada grupo (seeding cruzado)."""
        try:
            if not self.grupos_completos(torneio_id):
                print("Erro: a fase de grupos ainda não terminou.")
                return False
            if self.eliminatoria_ja_gerada(torneio_id):
                print("Erro: a fase eliminatória já foi gerada.")
                return False

            conn = conectar()
            cursor = conn.cursor()
            gp = GerenciadorPartidas(conn)

            cursor.execute(
                "SELECT DISTINCT grupo FROM jogadores "
                "WHERE torneio_id = ? AND grupo IS NOT NULL ORDER BY grupo",
                (torneio_id,),
            )
            letras = [row[0] for row in cursor.fetchall()]

            n = classificados_por_grupo
            tops = {}
            for letra in letras:
                ranking_grupo = gp.obter_ranking_torneio(torneio_id, grupo=letra)
                tops[letra] = [item["jogador_id"] for item in ranking_grupo[:n]]

            # Seeding cruzado: 1º de um grupo enfrenta 2º do grupo seguinte
            qualificados = []
            if n == 2 and len(letras) >= 2:
                for i, letra in enumerate(letras):
                    outro = letras[(i + 1) % len(letras)]
                    if tops[letra]:
                        qualificados.append(tops[letra][0])
                    if len(tops[outro]) > 1:
                        qualificados.append(tops[outro][1])
            else:
                for pos in range(n):
                    for letra in letras:
                        if pos < len(tops[letra]):
                            qualificados.append(tops[letra][pos])

            if len(qualificados) < 2:
                print("Erro: classificados insuficientes.")
                conn.close()
                return False

            cursor.execute(
                "UPDATE fases SET status = 'concluida' "
                "WHERE torneio_id = ? AND nome_fase = 'Fase de Grupos'",
                (torneio_id,),
            )
            conn.commit()

            nome_fase = nome_fase_por_jogadores(len(qualificados))
            cursor.execute(
                "INSERT INTO fases (torneio_id, numero_fase, nome_fase, status) VALUES (?, ?, ?, ?)",
                (torneio_id, 2, nome_fase, "em_andamento"),
            )
            conn.commit()
            fase_id = cursor.lastrowid

            self._parear_fase(conn, gp, torneio_id, fase_id, qualificados, rodada=2)

            conn.close()
            return True

        except Exception as e:
            print(f"Erro ao gerar eliminatória dos grupos: {e}")
            return False
