"""
Match Manager - Gerencia todas as operações com partidas
Responsável por: criar, registrar resultados, atualizar ranking
"""

from datetime import datetime


class MatchManager:
    """Gerencia partidas de um torneio"""

    def __init__(self, db_connection):
        """
        Inicializa o gerenciador de partidas

        Args:
            db_connection: conexão SQLite com o banco de dados
        """
        self.db = db_connection
        self.cursor = db_connection.cursor()

    def fechar(self):
        """Fecha a conexão com o banco"""
        if self.db:
            self.db.close()


    # ==================== CRIAR PARTIDA ====================

    def criar_partida(self, torneio_id, jogador1_id, jogador2_id,
                      rodada=1, fase_id=None, data_agendada=None):
        """
        Cria uma nova partida no torneio

        Args:
            torneio_id: ID do torneio
            jogador1_id: ID do primeiro jogador
            jogador2_id: ID do segundo jogador
            rodada: número da rodada (padrão: 1)
            fase_id: ID da fase (opcional)
            data_agendada: data/hora da partida (opcional)

        Returns:
            int: ID da partida criada, ou None se erro
        """
        try:
            # Validações
            if not self._validar_jogadores_existem(jogador1_id, jogador2_id):
                print("❌ Erro: Um ou ambos os jogadores não existem")
                return None

            if jogador1_id == jogador2_id:
                print("❌ Erro: Um jogador não pode jogar contra si mesmo")
                return None

            if not self._torneio_existe(torneio_id):
                print("❌ Erro: Torneio não existe")
                return None

            # Insere a partida
            self.cursor.execute("""
                INSERT INTO partidas (torneio_id, jogador1_id, jogador2_id,
                                     rodada, fase_id, status, resultado,
                                     data_agendada)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            """, (torneio_id, jogador1_id, jogador2_id,
                  rodada, fase_id, "pendente", None, data_agendada))

            self.db.commit()
            partida_id = self.cursor.lastrowid

            print(f"✅ Partida criada (ID: {partida_id})")
            return partida_id

        except Exception as e:
            print(f"❌ Erro ao criar partida: {e}")
            self.db.rollback()
            return None


    # ==================== REGISTRAR RESULTADO ====================

    def registrar_resultado(self, partida_id, vencedor_id=None,
                           placar1=None, placar2=None, empate=False):
        """
        Registra o resultado de uma partida

        Args:
            partida_id: ID da partida
            vencedor_id: ID do vencedor (None se empate)
            placar1: pontos do jogador 1
            placar2: pontos do jogador 2
            empate: True se foi empate, False se teve vencedor

        Returns:
            bool: True se sucesso, False se erro
        """
        try:
            # Validações
            partida = self._obter_partida(partida_id)
            if not partida:
                print(f"❌ Erro: Partida {partida_id} não existe")
                return False

            if partida['status'] == "concluida":
                print("❌ Erro: Esta partida já tem resultado registrado")
                return False

            # Se é empate
            if empate:
                if vencedor_id is not None:
                    print("❌ Erro: Não pode especificar vencedor em empate")
                    return False
                resultado = "empate"
            else:
                # Se não é empate, precisa de vencedor
                if vencedor_id is None:
                    print("❌ Erro: Especifique quem ganhou")
                    return False

                # Verifica se vencedor é um dos jogadores da partida
                if vencedor_id not in [partida['jogador1_id'], partida['jogador2_id']]:
                    print("❌ Erro: Vencedor não está nesta partida")
                    return False

                resultado = vencedor_id

            # Atualiza a partida
            self.cursor.execute("""
                UPDATE partidas
                SET resultado = ?, placar1 = ?, placar2 = ?, status = 'concluida'
                WHERE id = ?
            """, (resultado, placar1, placar2, partida_id))

            self.db.commit()

            # Atualiza o ranking
            self._atualizar_ranking_partida(partida_id, vencedor_id, empate)

            print(f"✅ Resultado registrado na partida {partida_id}")
            return True

        except Exception as e:
            print(f"❌ Erro ao registrar resultado: {e}")
            self.db.rollback()
            return False


    # ==================== ATUALIZAR RANKING ====================

    def _atualizar_ranking_partida(self, partida_id, vencedor_id, empate):
        """
        Atualiza o ranking após registrar um resultado

        Args:
            partida_id: ID da partida
            vencedor_id: ID do vencedor (None se empate)
            empate: True se foi empate
        """
        try:
            partida = self._obter_partida(partida_id)
            torneio_id = partida['torneio_id']
            jogador1_id = partida['jogador1_id']
            jogador2_id = partida['jogador2_id']

            # Configuração de pontos (padrão)
            pts_vitoria = 3
            pts_empate = 1
            pts_derrota = 0

            if empate:
                # Ambos ganham 1 ponto e 1 empate
                self._adicionar_pontos_ranking(torneio_id, jogador1_id, pts_empate,
                                              vitorias=0, derrotas=0, empates=1)
                self._adicionar_pontos_ranking(torneio_id, jogador2_id, pts_empate,
                                              vitorias=0, derrotas=0, empates=1)
            else:
                # Vencedor ganha 3, perdedor ganha 0
                self._adicionar_pontos_ranking(torneio_id, vencedor_id, pts_vitoria,
                                              vitorias=1, derrotas=0, empates=0)

                # Descobre quem é o perdedor
                perdedor_id = jogador2_id if vencedor_id == jogador1_id else jogador1_id
                self._adicionar_pontos_ranking(torneio_id, perdedor_id, pts_derrota,
                                              vitorias=0, derrotas=1, empates=0)

        except Exception as e:
            print(f"❌ Erro ao atualizar ranking: {e}")
            self.db.rollback()


    def _adicionar_pontos_ranking(self, torneio_id, jogador_id, pontos,
                                  vitorias=0, derrotas=0, empates=0):
        """
        Adiciona pontos e estatísticas ao ranking de um jogador

        Args:
            torneio_id: ID do torneio
            jogador_id: ID do jogador
            pontos: quantidade de pontos a adicionar
            vitorias: quantidade de vitórias a adicionar
            derrotas: quantidade de derrotas a adicionar
            empates: quantidade de empates a adicionar
        """
        try:
            # Verifica se já existe ranking para este jogador
            self.cursor.execute("""
                SELECT id, pontos, vitorias, derrotas, empates FROM ranking
                WHERE torneio_id = ? AND jogador_id = ?
            """, (torneio_id, jogador_id))

            resultado = self.cursor.fetchone()

            if resultado:
                # Atualiza pontos e estatísticas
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
                # Cria novo registro de ranking
                self.cursor.execute("""
                    INSERT INTO ranking (torneio_id, jogador_id, pontos,
                                        vitorias, derrotas, empates)
                    VALUES (?, ?, ?, ?, ?, ?)
                """, (torneio_id, jogador_id, pontos, vitorias, derrotas, empates))

            self.db.commit()

        except Exception as e:
            print(f"❌ Erro ao adicionar pontos: {e}")
            self.db.rollback()


    # ==================== OBTER PARTIDAS ====================

    def obter_partidas_pendentes(self, torneio_id, fase_id=None):
        """
        Retorna todas as partidas sem resultado

        Args:
            torneio_id: ID do torneio
            fase_id: (opcional) filtrar por fase

        Returns:
            list: lista de dicionários com dados das partidas
        """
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
            partidas = []
            for row in rows:
                partidas.append({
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
                })
            return partidas

        except Exception as e:
            print(f"❌ Erro ao buscar partidas pendentes: {e}")
            return []


    def obter_partidas_completadas(self, torneio_id, fase_id=None):
        """
        Retorna todas as partidas com resultado

        Args:
            torneio_id: ID do torneio
            fase_id: (opcional) filtrar por fase

        Returns:
            list: lista de dicionários com dados das partidas
        """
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
            partidas = []
            for row in rows:
                partidas.append({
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
                })
            return partidas

        except Exception as e:
            print(f"❌ Erro ao buscar partidas completadas: {e}")
            return []


    def obter_proximas_partidas(self, torneio_id, limite=5):
        """
        Retorna as próximas partidas que ainda não começaram

        Args:
            torneio_id: ID do torneio
            limite: quantas partidas retornar (padrão: 5)

        Returns:
            list: lista das próximas partidas
        """
        try:
            self.cursor.execute("""
                SELECT id, torneio_id, fase_id, rodada, jogador1_id,
                       jogador2_id, status, resultado, placar1, placar2
                FROM partidas
                WHERE torneio_id = ? AND status = 'pendente'
                ORDER BY rodada ASC, fase_id ASC
                LIMIT ?
            """, (torneio_id, limite))

            rows = self.cursor.fetchall()
            partidas = []
            for row in rows:
                partidas.append({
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
                })
            return partidas

        except Exception as e:
            print(f"❌ Erro ao buscar próximas partidas: {e}")
            return []


    def obter_detalhes_partida(self, partida_id):
        """
        Retorna todos os detalhes de uma partida com nomes dos jogadores

        Args:
            partida_id: ID da partida

        Returns:
            dict: dicionário com informações completas da partida
        """
        try:
            partida = self._obter_partida(partida_id)

            if not partida:
                return None

            # Busca os nomes dos jogadores
            self.cursor.execute("""
                SELECT nome FROM jogadores WHERE id = ?
            """, (partida['jogador1_id'],))
            nome_j1 = self.cursor.fetchone()[0] if self.cursor.fetchone() else "Jogador 1"

            self.cursor.execute("""
                SELECT nome FROM jogadores WHERE id = ?
            """, (partida['jogador2_id'],))
            nome_j2 = self.cursor.fetchone()[0] if self.cursor.fetchone() else "Jogador 2"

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
            print(f"❌ Erro ao obter detalhes da partida: {e}")
            return None


    # ==================== VERIFICAÇÕES ====================

    def fase_completa(self, fase_id):
        """
        Verifica se todas as partidas de uma fase foram completadas

        Args:
            fase_id: ID da fase

        Returns:
            bool: True se todas as partidas foram jogadas
        """
        try:
            self.cursor.execute("""
                SELECT COUNT(*) FROM partidas
                WHERE fase_id = ? AND status = 'pendente'
            """, (fase_id,))

            resultado = self.cursor.fetchone()
            pendentes = resultado[0] if resultado else 0
            return pendentes == 0

        except Exception as e:
            print(f"❌ Erro ao verificar se fase está completa: {e}")
            return False


    def obter_vencedores_fase(self, fase_id):
        """
        Retorna os vencedores de cada partida de uma fase

        Args:
            fase_id: ID da fase

        Returns:
            list: lista com IDs dos vencedores
        """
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
            print(f"❌ Erro ao obter vencedores: {e}")
            return []


    # ==================== FUNÇÕES AUXILIARES PRIVADAS ====================

    def _obter_partida(self, partida_id):
        """
        Busca uma partida pelo ID

        Returns:
            dict: dicionário com dados da partida ou None
        """
        try:
            self.cursor.execute("""
                SELECT id, torneio_id, fase_id, rodada, jogador1_id,
                       jogador2_id, status, resultado, placar1, placar2
                FROM partidas WHERE id = ?
            """, (partida_id,))
            row = self.cursor.fetchone()

            if row:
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
            return None
        except Exception as e:
            print(f"❌ Erro ao buscar partida: {e}")
            return None


    def _validar_jogadores_existem(self, jogador1_id, jogador2_id):
        """Verifica se ambos os jogadores existem no BD"""
        try:
            self.cursor.execute("SELECT id FROM jogadores WHERE id = ?", (jogador1_id,))
            if not self.cursor.fetchone():
                return False

            self.cursor.execute("SELECT id FROM jogadores WHERE id = ?", (jogador2_id,))
            if not self.cursor.fetchone():
                return False

            return True
        except Exception as e:
            print(f"❌ Erro ao validar jogadores: {e}")
            return False


    def _torneio_existe(self, torneio_id):
        """Verifica se um torneio existe"""
        try:
            self.cursor.execute("SELECT id FROM torneios WHERE id = ?", (torneio_id,))
            return self.cursor.fetchone() is not None
        except Exception as e:
            print(f"❌ Erro ao validar torneio: {e}")
            return False


    def obter_ranking_torneio(self, torneio_id):
        """
        Retorna o ranking completo de um torneio

        Args:
            torneio_id: ID do torneio

        Returns:
            list: lista ordenada de jogadores com suas estatísticas
        """
        try:
            self.cursor.execute("""
                SELECT r.jogador_id, j.nome, r.pontos, r.vitorias,
                       r.derrotas, r.empates
                FROM ranking r
                JOIN jogadores j ON r.jogador_id = j.id
                WHERE r.torneio_id = ?
                ORDER BY r.pontos DESC, r.vitorias DESC
            """, (torneio_id,))

            rows = self.cursor.fetchall()
            ranking = []
            for i, row in enumerate(rows, 1):
                ranking.append({
                    'posicao': i,
                    'jogador_id': row[0],
                    'nome': row[1],
                    'pontos': row[2],
                    'vitorias': row[3],
                    'derrotas': row[4],
                    'empates': row[5]
                })
            return ranking

        except Exception as e:
            print(f"❌ Erro ao obter ranking: {e}")
            return []


    def exibir_ranking_torneio(self, torneio_id):
        """
        Exibe o ranking de um torneio de forma formatada

        Args:
            torneio_id: ID do torneio
        """
        ranking = self.obter_ranking_torneio(torneio_id)

        if not ranking:
            print("❌ Nenhum ranking encontrado para este torneio")
            return

        print("\n" + "="*70)
        print(f"{'POS':<5} {'JOGADOR':<25} {'PONTOS':<10} {'V-E-D':<15}")
        print("="*70)

        for item in ranking:
            v = item['vitorias']
            e = item['empates']
            d = item['derrotas']
            print(f"{item['posicao']:<5} {item['nome']:<25} {item['pontos']:<10} {v}-{e}-{d}")

        print("="*70 + "\n")


    def cancelar_partida(self, partida_id):
        """
        Cancela uma partida

        Args:
            partida_id: ID da partida

        Returns:
            bool: True se sucesso
        """
        try:
            self.cursor.execute("""
                UPDATE partidas SET status = 'cancelada' WHERE id = ?
            """, (partida_id,))

            self.db.commit()
            print(f"✅ Partida {partida_id} cancelada")
            return True

        except Exception as e:
            print(f"❌ Erro ao cancelar partida: {e}")
            self.db.rollback()
            return False
