import random

from banco_de_dados.banco_de_dados import conectar
from gerenciador_partidas import GerenciadorPartidas


class Gerenciador_Torneio:
    def __init__(self):
        pass

    def criar_torneio(self, nome, tipo):
        try:
            if not nome or not nome.strip().lower():
                print("Erro: O nome do torneio não pode ser vazio")
                return None

            if not tipo or not tipo.strip().lower():
                print("Erro: O tipo do torneio não pode ser vazio")
                return None

            conn = conectar()
            cursor = conn.cursor()

            cursor.execute("""
                INSERT INTO torneios (nome, tipo_torneio, status)
                VALUES (?, ?, ?)
            """, (nome.strip().lower(), tipo.strip().lower(), "criacao"))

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

            torneios = []
            for row in rows:
                torneios.append({'id': row[0], 'nome': row[1], 'tipo_torneio': row[2], 'status': row[3]})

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


    def adicionar_jogador(self, torneio_id, nome):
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

            # CORRIGIDO: faltava vírgula entre a string SQL e a tupla de parâmetros
            cursor.execute(
                "INSERT INTO jogadores (torneio_id, nome, status) VALUES (?, ?, ?)",
                (torneio_id, nome.strip(), "ativo")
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

            jogadores = []
            for row in rows:
                jogadores.append({'id': row[0], 'nome': row[1], 'status': row[2]})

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

            if len(jogadores) % 2 != 0:
                print(f"Erro: Número ímpar de jogadores ({len(jogadores)}).")
                print("Adicione mais um jogador para fechar os pares.")
                conn.close()
                return False

            cursor.execute(
                "INSERT INTO fases (torneio_id, numero_fase, nome_fase, status) VALUES (?, ?, ?, ?)",
                (torneio_id, 1, "Fase 1", "em_andamento")
            )
            conn.commit()
            fase_id = cursor.lastrowid

            random.shuffle(jogadores)

            gp = GerenciadorPartidas(conn)

            print(f"\n=== BRACKET — {torneio[1]} ===")
            for i in range(0, len(jogadores), 2):
                j1 = jogadores[i]
                j2 = jogadores[i + 1]
                numero = (i // 2) + 1
                gp.criar_partida(torneio_id, j1[0], j2[0], rodada=1, fase_id=fase_id)
                print(f"  Partida {numero}: {j1[1]}  ×  {j2[1]}")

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
                print("Registre todos os resultados antes de avançar.")
                conn.close()
                return False

            vencedores = gp.obter_vencedores_fase(fase_id_atual)

            if not vencedores:
                print("Erro: Nenhum vencedor encontrado na fase atual.")
                conn.close()
                return False

            vencedores = [int(v) for v in vencedores]

            cursor.execute("UPDATE fases SET status = 'concluida' WHERE id = ?", (fase_id_atual,))
            conn.commit()

            if len(vencedores) == 1:
                cursor.execute("SELECT nome FROM jogadores WHERE id = ?", (vencedores[0],))
                row = cursor.fetchone()
                campeao = row[0] if row else f"Jogador {vencedores[0]}"

                cursor.execute("UPDATE torneios SET status = 'finalizado' WHERE id = ?", (torneio_id,))
                conn.commit()
                conn.close()

                print(f"\nTorneio '{torneio[1]}' encerrado!")
                print(f"   Campeão: {campeao}")
                return True

            if len(vencedores) % 2 != 0:
                print(f"Erro: Número ímpar de vencedores ({len(vencedores)}) — não é possível"
                      " formar confrontos para a próxima fase.")
                conn.close()
                return False

            numero_proxima_fase = numero_fase_atual + 1
            nome_proxima_fase = f"Fase {numero_proxima_fase}"

            cursor.execute(
                "INSERT INTO fases (torneio_id, numero_fase, nome_fase, status) VALUES (?, ?, ?, ?)",
                (torneio_id, numero_proxima_fase, nome_proxima_fase, "em_andamento")
            )
            conn.commit()
            fase_id_nova = cursor.lastrowid

            random.shuffle(vencedores)

            nomes_vencedores = {}
            for v_id in vencedores:
                cursor.execute("SELECT nome FROM jogadores WHERE id = ?", (v_id,))
                row = cursor.fetchone()
                nomes_vencedores[v_id] = row[0] if row else f"Jogador {v_id}"

            print(f"\n=== {nome_proxima_fase.upper()} — {torneio[1]} ===")
            for i in range(0, len(vencedores), 2):
                j1_id = vencedores[i]
                j2_id = vencedores[i + 1]
                numero = (i // 2) + 1
                gp.criar_partida(torneio_id, j1_id, j2_id, rodada=numero_proxima_fase, fase_id=fase_id_nova)
                print(f"  Partida {numero}: {nomes_vencedores[j1_id]}  ×  {nomes_vencedores[j2_id]}")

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


    def _torneio_existe(self, cursor, torneio_id):
        try:
            cursor.execute("SELECT id FROM torneios WHERE id = ?", (torneio_id,))
            return cursor.fetchone() is not None
        except Exception as e:
            print(f"Erro ao verificar torneio: {e}")
            return False