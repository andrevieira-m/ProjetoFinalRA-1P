import math
import random

from app.utils.database import conectar
from app.utils.gerenciador_partidas import GerenciadorPartidas


def nome_fase_por_jogadores(num_jogadores):
    """Nome amigável da fase a partir de quantos jogadores entram nela."""
    nomes = {2: "Final", 4: "Semifinal", 8: "Quartas de final", 16: "Oitavas de final"}
    return nomes.get(num_jogadores, f"Fase de {num_jogadores}")


def proxima_potencia_de_dois(n):
    """Menor potência de 2 maior ou igual a n (mínimo 2)."""
    tam = 2
    while tam < n:
        tam *= 2
    return tam


def ordem_seeds(tam):
    """Ordem padrão de chaveamento para `tam` posições (potência de 2).

    Devolve a lista dos seeds (1..tam) na ordem em que ocupam as posições do
    bracket, de modo que o seed 1 e o seed 2 só possam se encontrar na final
    (1 vs último, 2 vs penúltimo...), como em Copa do Mundo e tênis.
    """
    ordem = [1, 2]
    while len(ordem) < tam:
        total = len(ordem) * 2 + 1
        nova = []
        for s in ordem:
            nova.append(s)
            nova.append(total - s)
        ordem = nova
    return ordem


def pares_por_seed(jogadores_ordenados):
    """Monta os confrontos da 1ª fase a partir de jogadores em ordem de seed.

    `jogadores_ordenados[0]` é o seed 1 (mais forte). Posições que sobram até a
    potência de 2 viram bye (representado por None). Retorna uma lista de pares.
    """
    n = len(jogadores_ordenados)
    tam = proxima_potencia_de_dois(n)
    ordem = ordem_seeds(tam)
    slots = [
        jogadores_ordenados[s - 1] if s - 1 < n else None
        for s in ordem
    ]
    return [(slots[i], slots[i + 1]) for i in range(0, tam, 2)]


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

    def _criar_confrontos(self, conn, gp, torneio_id, fase_id, pares, rodada, ida_volta=False):
        """Cria as partidas de uma fase a partir de uma lista de pares.

        Um lado `None` no par representa um bye: o jogador real avança por
        walkover. Confrontos reais viram dois jogos (ida e volta) quando
        `ida_volta` está ligado.
        """
        for a, b in pares:
            if a is None and b is None:
                continue
            if a is None or b is None:
                real = a if b is None else b
                bye_id = self._obter_ou_criar_bye(conn, torneio_id)
                pid = gp.criar_partida(torneio_id, real, bye_id, rodada=rodada, fase_id=fase_id)
                if pid:
                    gp.registrar_walkover(pid, real, torneio_id)
            else:
                gp.criar_partida(torneio_id, a, b, rodada=rodada, fase_id=fase_id)
                if ida_volta:
                    # Jogo de volta com o mando invertido; o placar é somado.
                    gp.criar_partida(torneio_id, b, a, rodada=rodada, fase_id=fase_id)

    def _parear_fase(self, conn, gp, torneio_id, fase_id, jogador_ids, rodada, ida_volta=False):
        """Pareia uma lista de jogadores em confrontos adjacentes (com bye se ímpar)."""
        ids = list(jogador_ids)
        if len(ids) % 2 == 1:
            ids.append(None)
        pares = [(ids[i], ids[i + 1]) for i in range(0, len(ids), 2)]
        self._criar_confrontos(conn, gp, torneio_id, fase_id, pares, rodada, ida_volta)

    def _melhor_seed(self, conn, a, b):
        """Desempate por campanha: menor número de seed vence; sem seed, menor id."""
        linhas = {
            r["id"]: r["seed"]
            for r in conn.execute(
                "SELECT id, seed FROM jogadores WHERE id IN (?, ?)", (a, b)
            )
        }
        sa = linhas.get(a)
        sb = linhas.get(b)
        if sa is None and sb is None:
            return min(a, b)
        if sa is None:
            return b
        if sb is None:
            return a
        if sa != sb:
            return a if sa < sb else b
        return min(a, b)

    def _vencedores_e_perdedores(self, conn, fase_id, ida_volta=False):
        """Resolve uma fase eliminatória concluída.

        Devolve (vencedores, perdedores) como listas de ids na ordem dos
        confrontos (preservando a estrutura do bracket). Agrega ida-e-volta
        somando o placar dos dois jogos; byes avançam sem gerar perdedor.
        """
        linhas = conn.execute(
            """
            SELECT p.id, p.jogador1_id, p.jogador2_id, p.placar1, p.placar2,
                   p.resultado, j1.status AS s1, j2.status AS s2
            FROM partidas p
            JOIN jogadores j1 ON p.jogador1_id = j1.id
            JOIN jogadores j2 ON p.jogador2_id = j2.id
            WHERE p.fase_id = ? AND p.status = 'concluida'
            ORDER BY p.id
            """,
            (fase_id,),
        ).fetchall()

        confrontos = {}  # frozenset(par) -> dados agregados, em ordem de criação
        for r in linhas:
            j1, j2 = r["jogador1_id"], r["jogador2_id"]
            if r["s1"] == "bye" or r["s2"] == "bye":
                real = j1 if r["s2"] == "bye" else j2
                confrontos[frozenset((j1, j2))] = {"bye": True, "venc": real}
                continue
            par = frozenset((j1, j2))
            c = confrontos.setdefault(
                par, {"bye": False, "ordem": (j1, j2), "gols": {j1: 0, j2: 0}, "ultimo": None}
            )
            if r["placar1"] is not None and r["placar2"] is not None:
                c["gols"][j1] += r["placar1"]
                c["gols"][j2] += r["placar2"]
            if r["resultado"] not in (None, "empate"):
                c["ultimo"] = r["resultado"]

        vencedores, perdedores = [], []
        for c in confrontos.values():
            if c["bye"]:
                vencedores.append(c["venc"])
                continue
            a, b = c["ordem"]
            ga, gb = c["gols"][a], c["gols"][b]
            if ga > gb:
                w, l = a, b
            elif gb > ga:
                w, l = b, a
            elif c["ultimo"] is not None:
                # Sem diferença no placar agregado: decide o último jogo
                # decisivo (cobre W.O. e jogos sem placar registrado).
                w = c["ultimo"]
                l = b if w == a else a
            else:
                w = self._melhor_seed(conn, a, b)
                l = b if w == a else a
            vencedores.append(w)
            perdedores.append(l)
        return vencedores, perdedores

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

            cursor.execute(
                "SELECT id, nome, status, COALESCE(ida_volta, 0) AS ida_volta "
                "FROM torneios WHERE id = ?",
                (torneio_id,),
            )
            torneio = cursor.fetchone()

            if not torneio:
                print(f"Erro: Torneio {torneio_id} não encontrado")
                conn.close()
                return False

            if torneio["status"] == "finalizado":
                print("Erro: Este torneio já foi encerrado")
                conn.close()
                return False

            cursor.execute("SELECT id FROM partidas WHERE torneio_id = ?", (torneio_id,))
            if cursor.fetchone():
                print("Erro: Este torneio já possui um bracket gerado")
                conn.close()
                return False

            ida_volta = bool(torneio["ida_volta"])

            cursor.execute(
                "SELECT id, nome, seed FROM jogadores WHERE torneio_id = ? AND status = 'ativo'",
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

            gp = GerenciadorPartidas(conn)

            tem_seeds = any(j["seed"] is not None for j in jogadores)
            if tem_seeds:
                # Cabeças-de-chave: ordena por seed (1 = mais forte) e monta o
                # bracket clássico (1 vs último, 2 vs penúltimo...).
                ordenados = sorted(
                    jogadores,
                    key=lambda j: (j["seed"] is None, j["seed"] if j["seed"] is not None else 0, j["id"]),
                )
                pares = pares_por_seed([j["id"] for j in ordenados])
                self._criar_confrontos(conn, gp, torneio_id, fase_id, pares, rodada=1, ida_volta=ida_volta)
            else:
                jogador_ids = [j["id"] for j in jogadores]
                random.shuffle(jogador_ids)
                self._parear_fase(conn, gp, torneio_id, fase_id, jogador_ids, rodada=1, ida_volta=ida_volta)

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

            cursor.execute(
                "SELECT id, nome, status, COALESCE(ida_volta, 0) AS ida_volta, "
                "COALESCE(terceiro_lugar, 0) AS terceiro_lugar FROM torneios WHERE id = ?",
                (torneio_id,),
            )
            torneio = cursor.fetchone()

            if not torneio:
                print(f"Erro: Torneio {torneio_id} não encontrado")
                conn.close()
                return False

            if torneio["status"] != "em_andamento":
                print(f"Erro: O torneio não está em andamento (status atual: '{torneio['status']}')")
                conn.close()
                return False

            ida_volta = bool(torneio["ida_volta"])

            # Considera apenas a chave principal (a disputa de 3º lugar é à parte).
            cursor.execute(
                "SELECT id, numero_fase, nome_fase, status FROM fases "
                "WHERE torneio_id = ? AND COALESCE(chave, 'principal') = 'principal' "
                "ORDER BY numero_fase DESC LIMIT 1",
                (torneio_id,),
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

            vencedores, perdedores = self._vencedores_e_perdedores(conn, fase_id_atual, ida_volta)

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

                print(f"\nTorneio '{torneio['nome']}' encerrado! Campeão: {campeao}")
                return True

            numero_proxima_fase = numero_fase_atual + 1
            nome_proxima_fase = nome_fase_por_jogadores(len(vencedores))

            cursor.execute(
                "INSERT INTO fases (torneio_id, numero_fase, nome_fase, status, chave) "
                "VALUES (?, ?, ?, ?, 'principal')",
                (torneio_id, numero_proxima_fase, nome_proxima_fase, "em_andamento"),
            )
            conn.commit()
            fase_id_nova = cursor.lastrowid

            self._parear_fase(
                conn, gp, torneio_id, fase_id_nova, vencedores,
                rodada=numero_proxima_fase, ida_volta=ida_volta,
            )

            # Disputa de 3º lugar: ao formar a final (2 vencedores), os dois
            # perdedores da semifinal jogam entre si por um único jogo.
            if torneio["terceiro_lugar"] and len(vencedores) == 2 and len(perdedores) == 2:
                cursor.execute(
                    "INSERT INTO fases (torneio_id, numero_fase, nome_fase, status, chave) "
                    "VALUES (?, ?, ?, ?, 'terceiro')",
                    (torneio_id, numero_proxima_fase, "Disputa de 3º lugar", "em_andamento"),
                )
                conn.commit()
                fase_terceiro = cursor.lastrowid
                gp.criar_partida(
                    torneio_id, perdedores[0], perdedores[1],
                    rodada=numero_proxima_fase, fase_id=fase_terceiro,
                )

            conn.close()
            print(f"\n{nome_proxima_fase} criada com sucesso!")
            return True

        except Exception as e:
            print(f"Erro ao avançar fase: {e}")
            return False

    def obter_campeao(self, torneio_id):
        """Nome do campeão, ou None se o torneio ainda não terminou.

        Cobre os formatos eliminatórios: mata-mata simples (com ou sem ida e
        volta), grupos + mata-mata e eliminação dupla (vencedor da grande final).
        """
        conn = conectar()
        try:
            t = conn.execute(
                "SELECT tipo_torneio, COALESCE(ida_volta, 0) AS ida_volta "
                "FROM torneios WHERE id = ?",
                (torneio_id,),
            ).fetchone()
            if not t:
                return None

            tipo = t["tipo_torneio"]
            if tipo == "eliminacao_dupla":
                fase = conn.execute(
                    "SELECT id FROM fases WHERE torneio_id = ? AND chave = 'grande_final' "
                    "ORDER BY numero_fase DESC LIMIT 1",
                    (torneio_id,),
                ).fetchone()
                ida_volta = False
            else:
                fase = conn.execute(
                    "SELECT id FROM fases WHERE torneio_id = ? "
                    "AND COALESCE(chave, 'principal') = 'principal' "
                    "ORDER BY numero_fase DESC LIMIT 1",
                    (torneio_id,),
                ).fetchone()
                ida_volta = bool(t["ida_volta"]) and tipo == "eliminacao"

            if not fase:
                return None

            pendentes = conn.execute(
                "SELECT COUNT(*) FROM partidas WHERE fase_id = ? AND status = 'pendente'",
                (fase["id"],),
            ).fetchone()[0]
            if pendentes > 0:
                return None

            vencedores, _ = self._vencedores_e_perdedores(conn, fase["id"], ida_volta)
            if len(vencedores) != 1:
                return None

            row = conn.execute(
                "SELECT nome FROM jogadores WHERE id = ?", (vencedores[0],)
            ).fetchone()
            return row["nome"] if row else None
        finally:
            conn.close()

    # ─────────────────────── Formato ELIMINAÇÃO DUPLA ───────────────────────

    def _buscar_fase(self, conn, torneio_id, chave, numero):
        return conn.execute(
            "SELECT id FROM fases WHERE torneio_id = ? AND chave = ? AND numero_fase = ?",
            (torneio_id, chave, numero),
        ).fetchone()

    def _fase_sem_pendentes(self, conn, fase_row):
        if not fase_row:
            return False
        pend = conn.execute(
            "SELECT COUNT(*) FROM partidas WHERE fase_id = ? AND status = 'pendente'",
            (fase_row["id"],),
        ).fetchone()[0]
        return pend == 0

    def gerar_eliminacao_dupla(self, torneio_id):
        """Gera a 1ª rodada da chave de vencedores. Requer potência de 2 (4, 8, 16...).

        As rodadas seguintes (chave de perdedores e grande final) são criadas
        automaticamente por `avancar_eliminacao_dupla` conforme os resultados
        vão saindo.
        """
        try:
            conn = conectar()
            cursor = conn.cursor()

            torneio = cursor.execute(
                "SELECT id, nome, status FROM torneios WHERE id = ?", (torneio_id,)
            ).fetchone()
            if not torneio or torneio["status"] == "finalizado":
                conn.close()
                return False

            if cursor.execute(
                "SELECT id FROM partidas WHERE torneio_id = ?", (torneio_id,)
            ).fetchone():
                print("Erro: Este torneio já possui chave gerada")
                conn.close()
                return False

            jogadores = cursor.execute(
                "SELECT id, seed FROM jogadores WHERE torneio_id = ? AND status = 'ativo'",
                (torneio_id,),
            ).fetchall()
            n = len(jogadores)
            if n < 4 or (n & (n - 1)) != 0:
                print("Erro: eliminação dupla exige um número de jogadores potência de 2 (4, 8, 16...)")
                conn.close()
                return False

            if any(j["seed"] is not None for j in jogadores):
                ordenados = sorted(
                    jogadores,
                    key=lambda j: (j["seed"] is None, j["seed"] if j["seed"] is not None else 0, j["id"]),
                )
                ids = [j["id"] for j in ordenados]
            else:
                ids = [j["id"] for j in jogadores]
                random.shuffle(ids)

            pares = pares_por_seed(ids)  # potência de 2 → sem byes
            nome_fase = nome_fase_por_jogadores(n)
            fase_id = cursor.execute(
                "INSERT INTO fases (torneio_id, numero_fase, nome_fase, status, chave) "
                "VALUES (?, ?, ?, ?, 'principal')",
                (torneio_id, 1, nome_fase, "em_andamento"),
            ).lastrowid
            conn.commit()

            gp = GerenciadorPartidas(conn)
            self._criar_confrontos(conn, gp, torneio_id, fase_id, pares, rodada=1, ida_volta=False)

            cursor.execute("UPDATE torneios SET status = 'em_andamento' WHERE id = ?", (torneio_id,))
            conn.commit()
            conn.close()
            return True

        except Exception as e:
            print(f"Erro ao gerar eliminação dupla: {e}")
            return False

    def avancar_eliminacao_dupla(self, torneio_id):
        """Destrava o que for possível nas duas chaves a partir dos resultados.

        Pode ser chamado várias vezes (após cada rodada). Gera as próximas
        rodadas da chave de vencedores (WB), da chave de perdedores (LB) e a
        grande final, e finaliza o torneio quando ela termina.
        """
        try:
            conn = conectar()
            t = conn.execute(
                "SELECT status FROM torneios WHERE id = ?", (torneio_id,)
            ).fetchone()
            if not t or t["status"] != "em_andamento":
                conn.close()
                return False

            n = conn.execute(
                "SELECT COUNT(*) FROM jogadores WHERE torneio_id = ? AND status = 'ativo'",
                (torneio_id,),
            ).fetchone()[0]
            if n < 4:
                conn.close()
                return False

            k = int(round(math.log2(n)))      # rodadas da chave de vencedores
            total_lb = 2 * (k - 1)            # rodadas da chave de perdedores
            gp = GerenciadorPartidas(conn)
            progrediu = False

            while True:
                algo = False

                # (1) Avança a chave de vencedores (WB)
                for r in range(1, k):
                    atual = self._buscar_fase(conn, torneio_id, "principal", r)
                    prox = self._buscar_fase(conn, torneio_id, "principal", r + 1)
                    if atual and prox is None and self._fase_sem_pendentes(conn, atual):
                        venc, _ = self._vencedores_e_perdedores(conn, atual["id"], False)
                        conn.execute("UPDATE fases SET status = 'concluida' WHERE id = ?", (atual["id"],))
                        conn.commit()
                        fid = conn.execute(
                            "INSERT INTO fases (torneio_id, numero_fase, nome_fase, status, chave) "
                            "VALUES (?, ?, ?, ?, 'principal')",
                            (torneio_id, r + 1, nome_fase_por_jogadores(len(venc)), "em_andamento"),
                        ).lastrowid
                        conn.commit()
                        self._parear_fase(conn, gp, torneio_id, fid, venc, rodada=r + 1)
                        algo = True

                # (2) Chave dos perdedores (LB)
                for s in range(1, total_lb + 1):
                    if self._buscar_fase(conn, torneio_id, "perdedores", s):
                        continue

                    participantes = None
                    if s == 1:
                        wb1 = self._buscar_fase(conn, torneio_id, "principal", 1)
                        if wb1 and self._fase_sem_pendentes(conn, wb1):
                            _, perd = self._vencedores_e_perdedores(conn, wb1["id"], False)
                            participantes = perd
                    elif s % 2 == 1:
                        # Rodada "menor": só os sobreviventes da repescagem se enfrentam.
                        prev = self._buscar_fase(conn, torneio_id, "perdedores", s - 1)
                        if prev and self._fase_sem_pendentes(conn, prev):
                            venc, _ = self._vencedores_e_perdedores(conn, prev["id"], False)
                            participantes = venc
                    else:
                        # Rodada "maior": sobreviventes da LB x perdedores recém-caídos da WB.
                        m = s // 2
                        prev = self._buscar_fase(conn, torneio_id, "perdedores", s - 1)
                        wbr = self._buscar_fase(conn, torneio_id, "principal", m + 1)
                        if (prev and wbr and self._fase_sem_pendentes(conn, prev)
                                and self._fase_sem_pendentes(conn, wbr)):
                            lbw, _ = self._vencedores_e_perdedores(conn, prev["id"], False)
                            _, wbl = self._vencedores_e_perdedores(conn, wbr["id"], False)
                            wbl = list(reversed(wbl))  # cruza para adiar revanches
                            participantes = []
                            for a, b in zip(lbw, wbl):
                                participantes.append(a)
                                participantes.append(b)

                    if participantes and len(participantes) >= 2:
                        if s > 1:
                            prev = self._buscar_fase(conn, torneio_id, "perdedores", s - 1)
                            if prev:
                                conn.execute(
                                    "UPDATE fases SET status = 'concluida' WHERE id = ?", (prev["id"],)
                                )
                                conn.commit()
                        nome = "Final da repescagem" if s == total_lb else f"Repescagem {s}"
                        fid = conn.execute(
                            "INSERT INTO fases (torneio_id, numero_fase, nome_fase, status, chave) "
                            "VALUES (?, ?, ?, ?, 'perdedores')",
                            (torneio_id, s, nome, "em_andamento"),
                        ).lastrowid
                        conn.commit()
                        self._parear_fase(conn, gp, torneio_id, fid, participantes, rodada=s)
                        algo = True

                # (3) Grande final: campeão da WB x campeão da LB
                wbk = self._buscar_fase(conn, torneio_id, "principal", k)
                lbf = self._buscar_fase(conn, torneio_id, "perdedores", total_lb)
                gf = self._buscar_fase(conn, torneio_id, "grande_final", 1)
                if (gf is None and wbk and lbf and self._fase_sem_pendentes(conn, wbk)
                        and self._fase_sem_pendentes(conn, lbf)):
                    wbc, _ = self._vencedores_e_perdedores(conn, wbk["id"], False)
                    lbc, _ = self._vencedores_e_perdedores(conn, lbf["id"], False)
                    if wbc and lbc:
                        conn.execute(
                            "UPDATE fases SET status = 'concluida' WHERE id IN (?, ?)",
                            (wbk["id"], lbf["id"]),
                        )
                        conn.commit()
                        fid = conn.execute(
                            "INSERT INTO fases (torneio_id, numero_fase, nome_fase, status, chave) "
                            "VALUES (?, ?, ?, ?, 'grande_final')",
                            (torneio_id, 1, "Grande Final", "em_andamento"),
                        ).lastrowid
                        conn.commit()
                        gp.criar_partida(torneio_id, wbc[0], lbc[0], rodada=1, fase_id=fid)
                        algo = True

                # (4) Finaliza quando a grande final termina
                gf = self._buscar_fase(conn, torneio_id, "grande_final", 1)
                if gf and self._fase_sem_pendentes(conn, gf):
                    conn.execute("UPDATE fases SET status = 'concluida' WHERE id = ?", (gf["id"],))
                    conn.execute("UPDATE torneios SET status = 'finalizado' WHERE id = ?", (torneio_id,))
                    conn.commit()

                if algo:
                    progrediu = True
                else:
                    break

            conn.close()
            return progrediu

        except Exception as e:
            print(f"Erro ao avançar eliminação dupla: {e}")
            return False

    def desistir_jogador(self, torneio_id, jogador_id):
        """Marca um jogador como desistente e dá W.O. nos jogos pendentes dele.

        Cada partida pendente do jogador é encerrada com vitória do adversário
        (walkover). Retorna a quantidade de jogos resolvidos, ou None em erro.
        """
        try:
            conn = conectar()
            jog = conn.execute(
                "SELECT status FROM jogadores WHERE id = ? AND torneio_id = ?",
                (jogador_id, torneio_id),
            ).fetchone()
            if not jog or jog["status"] in ("bye", "desistente"):
                conn.close()
                return None

            gp = GerenciadorPartidas(conn)
            pendentes = conn.execute(
                "SELECT id, jogador1_id, jogador2_id FROM partidas "
                "WHERE torneio_id = ? AND status = 'pendente' "
                "AND (jogador1_id = ? OR jogador2_id = ?)",
                (torneio_id, jogador_id, jogador_id),
            ).fetchall()

            resolvidos = 0
            for p in pendentes:
                oponente = p["jogador2_id"] if p["jogador1_id"] == jogador_id else p["jogador1_id"]
                op_status = conn.execute(
                    "SELECT status FROM jogadores WHERE id = ?", (oponente,)
                ).fetchone()
                if op_status and op_status["status"] in ("bye", "desistente"):
                    continue
                gp.registrar_walkover(p["id"], oponente, torneio_id)
                resolvidos += 1

            conn.execute(
                "UPDATE jogadores SET status = 'desistente' WHERE id = ?", (jogador_id,)
            )
            conn.commit()
            conn.close()
            return resolvidos

        except Exception as e:
            print(f"Erro ao registrar desistência: {e}")
            return None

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
