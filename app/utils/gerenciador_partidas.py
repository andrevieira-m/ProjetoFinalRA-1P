class GerenciadorPartidas:

    def __init__(self, db_connection):
        self.db = db_connection
        self.cursor = db_connection.cursor()

    def fechar(self):
        if self.db:
            self.db.close()

    def criar_partida(self, torneio_id, jogador1_id, jogador2_id,
                      rodada=1, fase_id=None, data_agendada=None):
        try:
            if not self._validar_jogadores_existem(jogador1_id, jogador2_id):
                print("Erro: Um ou ambos os jogadores não existem")
                return None

            if jogador1_id == jogador2_id:
                print("Erro: Um jogador não pode jogar contra si mesmo")
                return None

            if not self._torneio_existe(torneio_id):
                print("Erro: Torneio não existe")
                return None

            self.cursor.execute("""
                INSERT INTO partidas (torneio_id, jogador1_id, jogador2_id,
                                     rodada, fase_id, status, resultado,
                                     data_agendada)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            """, (torneio_id, jogador1_id, jogador2_id,
                  rodada, fase_id, "pendente", None, data_agendada))

            self.db.commit()
            partida_id = self.cursor.lastrowid

            print(f"Partida criada (ID: {partida_id})")
            return partida_id

        except Exception as e:
            print(f"Erro ao criar partida: {e}")
            self.db.rollback()
            return None

    def registrar_resultado(self, partida_id, vencedor_id=None,
                           placar1=None, placar2=None, empate=False):
        try:
            partida = self._obter_partida(partida_id)
            if not partida:
                print(f"Erro: Partida {partida_id} não existe")
                return False

            if partida['status'] == "concluida":
                print("Erro: Esta partida já tem resultado registrado")
                return False

            if empate:
                if vencedor_id is not None:
                    print("Erro: Não pode especificar vencedor em empate")
                    return False
                resultado = "empate"
            else:
                if vencedor_id is None:
                    print("Erro: Especifique quem ganhou")
                    return False

                if vencedor_id not in [partida['jogador1_id'], partida['jogador2_id']]:
                    print("Erro: Vencedor não está nesta partida")
                    return False

                resultado = vencedor_id

            self.cursor.execute("""
                UPDATE partidas
                SET resultado = ?, placar1 = ?, placar2 = ?, status = 'concluida'
                WHERE id = ?
            """, (resultado, placar1, placar2, partida_id))

            self.db.commit()
            self._atualizar_ranking_partida(partida_id, vencedor_id, empate)

            print(f"Resultado registrado na partida {partida_id}")
            return True

        except Exception as e:
            print(f"Erro ao registrar resultado: {e}")
            self.db.rollback()
            return False

    def registrar_walkover(self, partida_id, vencedor_id, torneio_id):
        """Marca a partida como concluída e credita a vitória no ranking.

        Usado para byes em mata-mata: o jogador avança contra o jogador
        fantasma, mas a vitória conta no ranking — sem isso, quem recebe
        um bye pode aparecer atrás de quem ele eliminou (ou até do
        vice-campeão) na classificação, mesmo sendo o campeão.
        """
        try:
            self.cursor.execute("""
                UPDATE partidas
                SET resultado = ?, status = 'concluida'
                WHERE id = ? AND status = 'pendente'
            """, (vencedor_id, partida_id))
            self.db.commit()
            self._adicionar_pontos_ranking(torneio_id, vencedor_id, 3, vitorias=1)
            return True
        except Exception as e:
            print(f"Erro ao registrar walkover: {e}")
            self.db.rollback()
            return False

    def _atualizar_ranking_partida(self, partida_id, vencedor_id, empate):
        try:
            partida = self._obter_partida(partida_id)
            torneio_id = partida['torneio_id']
            jogador1_id = partida['jogador1_id']
            jogador2_id = partida['jogador2_id']

            pts_vitoria = 3
            pts_empate = 1
            pts_derrota = 0

            if empate:
                self._adicionar_pontos_ranking(torneio_id, jogador1_id, pts_empate,
                                              vitorias=0, derrotas=0, empates=1)
                self._adicionar_pontos_ranking(torneio_id, jogador2_id, pts_empate,
                                              vitorias=0, derrotas=0, empates=1)
            else:
                self._adicionar_pontos_ranking(torneio_id, vencedor_id, pts_vitoria,
                                              vitorias=1, derrotas=0, empates=0)

                perdedor_id = jogador2_id if vencedor_id == jogador1_id else jogador1_id
                self._adicionar_pontos_ranking(torneio_id, perdedor_id, pts_derrota,
                                              vitorias=0, derrotas=1, empates=0)

        except Exception as e:
            print(f"Erro ao atualizar ranking: {e}")
            self.db.rollback()

    def _adicionar_pontos_ranking(self, torneio_id, jogador_id, pontos,
                                  vitorias=0, derrotas=0, empates=0):
        try:
            self.cursor.execute("""
                SELECT id, pontos, vitorias, derrotas, empates FROM ranking
                WHERE torneio_id = ? AND jogador_id = ?
            """, (torneio_id, jogador_id))

            resultado = self.cursor.fetchone()

            if resultado:
                novo_pontos = resultado[1] + pontos
                novas_vitorias = resultado[2] + vitorias
                novas_derrotas = resultado[3] + derrotas
                novos_empates = resultado[4] + empates

                self.cursor.execute("""
                    UPDATE ranking
                    SET pontos = ?, vitorias = ?, derrotas = ?, empates = ?,
                        data_atualizacao = CURRENT_TIMESTAMP
                    WHERE id = ?
                """, (novo_pontos, novas_vitorias, novas_derrotas, novos_empates, resultado[0]))
            else:
                self.cursor.execute("""
                    INSERT INTO ranking (torneio_id, jogador_id, pontos,
                                        vitorias, derrotas, empates)
                    VALUES (?, ?, ?, ?, ?, ?)
                """, (torneio_id, jogador_id, pontos, vitorias, derrotas, empates))

            self.db.commit()

        except Exception as e:
            print(f"Erro ao adicionar pontos: {e}")
            self.db.rollback()

    def obter_partidas_pendentes(self, torneio_id, fase_id=None):
        try:
            if fase_id is not None:
                self.cursor.execute("""
                    SELECT id, torneio_id, fase_id, rodada, jogador1_id,
                           jogador2_id, status, resultado, placar1, placar2
                    FROM partidas
                    WHERE torneio_id = ? AND fase_id = ? AND status = 'pendente'
                    ORDER BY rodada ASC
                """, (torneio_id, fase_id))
            else:
                self.cursor.execute("""
                    SELECT id, torneio_id, fase_id, rodada, jogador1_id,
                           jogador2_id, status, resultado, placar1, placar2
                    FROM partidas
                    WHERE torneio_id = ? AND status = 'pendente'
                    ORDER BY rodada ASC
                """, (torneio_id,))

            rows = self.cursor.fetchall()
            return [self._row_to_dict(row) for row in rows]

        except Exception as e:
            print(f"Erro ao buscar partidas pendentes: {e}")
            return []

    def obter_partidas_completadas(self, torneio_id, fase_id=None):
        try:
            if fase_id is not None:
                self.cursor.execute("""
                    SELECT id, torneio_id, fase_id, rodada, jogador1_id,
                           jogador2_id, status, resultado, placar1, placar2
                    FROM partidas
                    WHERE torneio_id = ? AND fase_id = ? AND status = 'concluida'
                    ORDER BY rodada ASC
                """, (torneio_id, fase_id))
            else:
                self.cursor.execute("""
                    SELECT id, torneio_id, fase_id, rodada, jogador1_id,
                           jogador2_id, status, resultado, placar1, placar2
                    FROM partidas
                    WHERE torneio_id = ? AND status = 'concluida'
                    ORDER BY rodada ASC
                """, (torneio_id,))

            rows = self.cursor.fetchall()
            return [self._row_to_dict(row) for row in rows]

        except Exception as e:
            print(f"Erro ao buscar partidas completadas: {e}")
            return []

    def obter_detalhes_partida(self, partida_id):
        try:
            partida = self._obter_partida(partida_id)

            if not partida:
                return None

            self.cursor.execute("SELECT nome FROM jogadores WHERE id = ?", (partida['jogador1_id'],))
            row1 = self.cursor.fetchone()
            nome_j1 = row1[0] if row1 else "Jogador 1"

            self.cursor.execute("SELECT nome FROM jogadores WHERE id = ?", (partida['jogador2_id'],))
            row2 = self.cursor.fetchone()
            nome_j2 = row2[0] if row2 else "Jogador 2"

            return {
                'id': partida['id'],
                'torneio_id': partida['torneio_id'],
                'fase_id': partida['fase_id'],
                'rodada': partida['rodada'],
                'jogador1_id': partida['jogador1_id'],
                'jogador1_nome': nome_j1,
                'jogador2_id': partida['jogador2_id'],
                'jogador2_nome': nome_j2,
                'status': partida['status'],
                'resultado': partida['resultado'],
                'placar1': partida['placar1'],
                'placar2': partida['placar2']
            }

        except Exception as e:
            print(f"Erro ao obter detalhes da partida: {e}")
            return None

    def fase_completa(self, fase_id):
        try:
            self.cursor.execute("""
                SELECT COUNT(*) FROM partidas
                WHERE fase_id = ? AND status = 'pendente'
            """, (fase_id,))

            resultado = self.cursor.fetchone()
            pendentes = resultado[0] if resultado else 0
            return pendentes == 0

        except Exception as e:
            print(f"Erro ao verificar se fase está completa: {e}")
            return False

    def obter_vencedores_fase(self, fase_id):
        try:
            self.cursor.execute("""
                SELECT resultado FROM partidas
                WHERE fase_id = ? AND status = 'concluida'
            """, (fase_id,))

            resultados = self.cursor.fetchall()
            vencedores = []
            for r in resultados:
                if r[0] and r[0] != 'empate':
                    vencedores.append(r[0])

            return vencedores

        except Exception as e:
            print(f"Erro ao obter vencedores: {e}")
            return []

    def obter_ranking_torneio(self, torneio_id, grupo=None):
        try:
            if grupo is not None:
                self.cursor.execute("""
                    SELECT r.jogador_id, j.nome, r.pontos, r.vitorias,
                           r.derrotas, r.empates, j.grupo
                    FROM ranking r
                    JOIN jogadores j ON r.jogador_id = j.id
                    WHERE r.torneio_id = ? AND j.grupo = ?
                """, (torneio_id, grupo))
            else:
                self.cursor.execute("""
                    SELECT r.jogador_id, j.nome, r.pontos, r.vitorias,
                           r.derrotas, r.empates, j.grupo
                    FROM ranking r
                    JOIN jogadores j ON r.jogador_id = j.id
                    WHERE r.torneio_id = ?
                """, (torneio_id,))

            rows = self.cursor.fetchall()

            gols = self._gols_por_jogador(torneio_id)

            ranking = []
            for row in rows:
                jid = row[0]
                gp_, gc_ = gols.get(jid, (0, 0))
                jogos = row[3] + row[4] + row[5]  # V + D + E
                aproveitamento = round(row[2] / (jogos * 3) * 100, 1) if jogos else 0.0
                ranking.append({
                    'jogador_id': jid,
                    'nome': row[1],
                    'pontos': row[2],
                    'vitorias': row[3],
                    'derrotas': row[4],
                    'empates': row[5],
                    'grupo': row[6],
                    'jogos': jogos,
                    'gols_pro': gp_,
                    'gols_contra': gc_,
                    'saldo': gp_ - gc_,
                    'aproveitamento': aproveitamento,
                })

            # Desempate: pontos > saldo de gols > gols pró > vitórias > nome
            ranking.sort(key=lambda r: (
                -r['pontos'], -r['saldo'], -r['gols_pro'],
                -r['vitorias'], r['nome'].lower()
            ))

            for i, item in enumerate(ranking, 1):
                item['posicao'] = i

            return ranking

        except Exception as e:
            print(f"Erro ao obter ranking: {e}")
            return []

    def _gols_por_jogador(self, torneio_id):
        """Soma de gols/pontos marcados e sofridos por jogador (partidas concluídas)."""
        gols = {}
        self.cursor.execute("""
            SELECT jogador1_id, jogador2_id, placar1, placar2
            FROM partidas
            WHERE torneio_id = ? AND status = 'concluida'
              AND placar1 IS NOT NULL AND placar2 IS NOT NULL
        """, (torneio_id,))

        for j1, j2, p1, p2 in self.cursor.fetchall():
            pro1, con1 = gols.get(j1, (0, 0))
            gols[j1] = (pro1 + p1, con1 + p2)
            pro2, con2 = gols.get(j2, (0, 0))
            gols[j2] = (pro2 + p2, con2 + p1)

        return gols

    def exibir_ranking_torneio(self, torneio_id):
        ranking = self.obter_ranking_torneio(torneio_id)

        if not ranking:
            print("Nenhum ranking encontrado para este torneio")
            return

        print("\n" + "=" * 70)
        print(f"{'POS':<5} {'JOGADOR':<25} {'PONTOS':<10} {'V-E-D':<15}")
        print("=" * 70)

        for item in ranking:
            v = item['vitorias']
            e = item['empates']
            d = item['derrotas']
            print(f"{item['posicao']:<5} {item['nome']:<25} {item['pontos']:<10} {v}-{e}-{d}")

        print("=" * 70 + "\n")

    def cancelar_partida(self, partida_id):
        try:
            self.cursor.execute("""
                UPDATE partidas SET status = 'cancelada' WHERE id = ?
            """, (partida_id,))

            self.db.commit()
            print(f"Partida {partida_id} cancelada")
            return True

        except Exception as e:
            print(f"Erro ao cancelar partida: {e}")
            self.db.rollback()
            return False

    def _row_to_dict(self, row):
        return {
            'id': row[0],
            'torneio_id': row[1],
            'fase_id': row[2],
            'rodada': row[3],
            'jogador1_id': row[4],
            'jogador2_id': row[5],
            'status': row[6],
            'resultado': row[7],
            'placar1': row[8],
            'placar2': row[9]
        }

    def _obter_partida(self, partida_id):
        try:
            self.cursor.execute("""
                SELECT id, torneio_id, fase_id, rodada, jogador1_id,
                       jogador2_id, status, resultado, placar1, placar2
                FROM partidas WHERE id = ?
            """, (partida_id,))
            row = self.cursor.fetchone()
            return self._row_to_dict(row) if row else None
        except Exception as e:
            print(f"Erro ao buscar partida: {e}")
            return None

    def _validar_jogadores_existem(self, jogador1_id, jogador2_id):
        try:
            self.cursor.execute("SELECT id FROM jogadores WHERE id = ?", (jogador1_id,))
            if not self.cursor.fetchone():
                return False

            self.cursor.execute("SELECT id FROM jogadores WHERE id = ?", (jogador2_id,))
            if not self.cursor.fetchone():
                return False

            return True
        except Exception as e:
            print(f"Erro ao validar jogadores: {e}")
            return False

    def _torneio_existe(self, torneio_id):
        try:
            self.cursor.execute("SELECT id FROM torneios WHERE id = ?", (torneio_id,))
            return self.cursor.fetchone() is not None
        except Exception as e:
            print(f"Erro ao validar torneio: {e}")
            return False
