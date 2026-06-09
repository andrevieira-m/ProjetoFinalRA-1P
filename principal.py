import os
import sys
import random

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, BASE_DIR)

from banco_de_dados.banco_de_dados import conectar, criar_tabelas
from gerenciador_partidas import GerenciadorPartidas

criar_tabelas()


def escolher_torneio():
    try:
        conn = conectar()
        cursor = conn.cursor()
        cursor.execute("SELECT id, nome, status FROM torneios")
        torneios = cursor.fetchall()
        conn.close()

        if not torneios:
            print("Nenhum torneio encontrado. Crie um primeiro!")
            return None

        print("\n--- TORNEIOS DISPONÍVEIS ---")
        for t in torneios:
            print(f"  {t[0]}. {t[1]}  [{t[2]}]")

        escolha = int(input("Digite o número do torneio: "))
        ids_validos = [t[0] for t in torneios]
        if escolha not in ids_validos:
            print("Torneio não encontrado.")
            return None
        return escolha

    except ValueError:
        print("Por favor, digite um número válido.")
        return None
    except Exception as e:
        print(f"Erro: {e}")
        return None


def criar_torneio():
    try:
        nome = input("Nome do torneio: ").strip()
        if not nome:
            print("O nome não pode ser vazio.")
            return

        conn = conectar()
        cursor = conn.cursor()
        cursor.execute(
            "INSERT INTO torneios (nome, tipo_torneio, status) VALUES (?, ?, ?)",
            (nome, "eliminacao", "criacao")
        )
        conn.commit()
        torneio_id = cursor.lastrowid
        conn.close()
        print(f"\nTorneio '{nome}' criado! (ID: {torneio_id})")

    except Exception as e:
        print(f"Erro ao criar torneio: {e}")


def adicionar_jogador():
    try:
        torneio_id = escolher_torneio()
        if torneio_id is None:
            return

        nome = input("Nome do jogador: ").strip()
        if not nome:
            print("O nome não pode ser vazio.")
            return

        conn = conectar()
        cursor = conn.cursor()
        cursor.execute(
            "INSERT INTO jogadores (torneio_id, nome, status) VALUES (?, ?, ?)",
            (torneio_id, nome, "ativo")
        )
        conn.commit()
        jogador_id = cursor.lastrowid
        conn.close()
        print(f"\nJogador '{nome}' adicionado! (ID: {jogador_id})")

    except Exception as e:
        print(f"Erro ao adicionar jogador: {e}")


def gerar_bracket():
    try:
        torneio_id = escolher_torneio()
        if torneio_id is None:
            return

        conn = conectar()
        cursor = conn.cursor()

        cursor.execute("SELECT id FROM partidas WHERE torneio_id = ?", (torneio_id,))
        if cursor.fetchone():
            print("Este torneio já tem um bracket gerado.")
            conn.close()
            return

        cursor.execute(
            "SELECT id, nome FROM jogadores WHERE torneio_id = ? AND status = 'ativo'",
            (torneio_id,)
        )
        jogadores = list(cursor.fetchall())

        if len(jogadores) < 2:
            print("Precisa de pelo menos 2 jogadores para gerar o bracket!")
            conn.close()
            return

        if len(jogadores) % 2 != 0:
            print(f"Você tem {len(jogadores)} jogadores (número ímpar).")
            print("Adicione mais um jogador para fechar os pares.")
            conn.close()
            return

        cursor.execute(
            "INSERT INTO fases (torneio_id, numero_fase, nome_fase, status) VALUES (?, ?, ?, ?)",
            (torneio_id, 1, "Fase 1", "em_andamento")
        )
        conn.commit()
        fase_id = cursor.lastrowid

        random.shuffle(jogadores)
        mm = GerenciadorPartidas(conn)

        print("\n=== BRACKET ===")
        for i in range(0, len(jogadores), 2):
            j1 = jogadores[i]
            j2 = jogadores[i + 1]
            numero = (i // 2) + 1
            mm.criar_partida(torneio_id, j1[0], j2[0], rodada=1, fase_id=fase_id)
            print(f"  Partida {numero}: {j1[1]} vs {j2[1]}")

        cursor.execute(
            "UPDATE torneios SET status = 'em_andamento' WHERE id = ?",
            (torneio_id,)
        )
        conn.commit()
        conn.close()

    except Exception as e:
        print(f"Erro ao gerar bracket: {e}")


def registrar_resultado():
    try:
        torneio_id = escolher_torneio()
        if torneio_id is None:
            return

        conn = conectar()
        cursor = conn.cursor()
        mm = GerenciadorPartidas(conn)

        pendentes = mm.obter_partidas_pendentes(torneio_id)

        if not pendentes:
            print("Nenhuma partida pendente neste torneio.")
            conn.close()
            return

        cursor.execute(
            "SELECT id, nome FROM jogadores WHERE torneio_id = ?",
            (torneio_id,)
        )
        jogadores_dict = {j[0]: j[1] for j in cursor.fetchall()}

        print("\n--- PARTIDAS PENDENTES ---")
        for i, p in enumerate(pendentes, 1):
            nome1 = jogadores_dict.get(p['jogador1_id'], "?")
            nome2 = jogadores_dict.get(p['jogador2_id'], "?")
            print(f"  {i}. {nome1} vs {nome2}")

        escolha = int(input("Digite o número da partida: "))
        if escolha < 1 or escolha > len(pendentes):
            print("Número inválido.")
            conn.close()
            return

        partida = pendentes[escolha - 1]
        nome1 = jogadores_dict.get(partida['jogador1_id'])
        nome2 = jogadores_dict.get(partida['jogador2_id'])

        print(f"\nPartida: {nome1} vs {nome2}")
        print(f"  1. {nome1} venceu")
        print(f"  2. {nome2} venceu")
        print(f"  3. Empate")
        opcao = input("Resultado: ")

        if opcao == "1":
            mm.registrar_resultado(partida['id'], vencedor_id=partida['jogador1_id'])
            print(f"Vencedor: {nome1} (+3 pontos)")
        elif opcao == "2":
            mm.registrar_resultado(partida['id'], vencedor_id=partida['jogador2_id'])
            print(f"Vencedor: {nome2} (+3 pontos)")
        elif opcao == "3":
            mm.registrar_resultado(partida['id'], empate=True)
            print("Empate registrado! (+1 ponto cada)")
        else:
            print("Opção inválida.")

        conn.close()

    except ValueError:
        print("Por favor, digite um número válido.")
    except Exception as e:
        print(f"Erro ao registrar resultado: {e}")


def mostrar_ranking():
    try:
        torneio_id = escolher_torneio()
        if torneio_id is None:
            return

        conn = conectar()
        mm = GerenciadorPartidas(conn)
        mm.exibir_ranking_torneio(torneio_id)
        conn.close()

    except Exception as e:
        print(f"Erro ao mostrar ranking: {e}")


def menu():
    while True:
        print("\n=== OLYMPUS ARENA ===")
        print("  1. Criar torneio")
        print("  2. Adicionar jogador")
        print("  3. Gerar bracket")
        print("  4. Registrar resultado")
        print("  5. Ver ranking")
        print("  0. Sair")

        opcao = input("\nEscolha uma opção: ")

        if opcao == "1":
            criar_torneio()
        elif opcao == "2":
            adicionar_jogador()
        elif opcao == "3":
            gerar_bracket()
        elif opcao == "4":
            registrar_resultado()
        elif opcao == "5":
            mostrar_ranking()
        elif opcao == "0":
            print("Até logo!")
            break
        else:
            print("Opção inválida, tente novamente.")
            continue

        input("\nPressione Enter para voltar ao menu...")


menu()
