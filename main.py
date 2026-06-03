import os
import random
import importlib.util

PASTA_ATUAL = os.path.dirname(os.path.abspath(__file__))

_spec = importlib.util.spec_from_file_location(
    "database",
    os.path.join(PASTA_ATUAL, "BANCO DE DADOS", "database.py")
)
database = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(database)

database.criar_tabelas()


def escolher_torneio():
    try:
        conn = database.conectar()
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
        print(f"Erro ao buscar torneios: {e}")
        return None


def criar_torneio():
    try:
        nome = input("Nome do torneio: ").strip()

        if not nome:
            print("O nome não pode ser vazio.")
            return

        conn = database.conectar()
        cursor = conn.cursor()
        cursor.execute("INSERT INTO torneios (nome, status) VALUES (?, ?)", (nome, "criacao"))
        conn.commit()
        conn.close()
        print(f"\nTorneio '{nome}' criado!")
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

        conn = database.conectar()
        cursor = conn.cursor()
        cursor.execute("INSERT INTO jogadores (nome, torneio_id) VALUES (?, ?)", (nome, torneio_id))
        conn.commit()
        conn.close()
        print(f"\nJogador '{nome}' adicionado!")
    except Exception as e:
        print(f"Erro ao adicionar jogador: {e}")


def gerar_bracket():
    try:
        torneio_id = escolher_torneio()
        if torneio_id is None:
            return

        conn = database.conectar()
        cursor = conn.cursor()

        cursor.execute("SELECT id FROM partidas WHERE torneio_id = ?", (torneio_id,))
        if cursor.fetchone():
            print("Este torneio já tem um bracket gerado.")
            conn.close()
            return

        cursor.execute("SELECT nome FROM jogadores WHERE torneio_id = ?", (torneio_id,))
        jogadores = [linha[0] for linha in cursor.fetchall()]

        if len(jogadores) < 2:
            print("Precisa de pelo menos 2 jogadores para gerar o bracket!")
            conn.close()
            return

        if len(jogadores) % 2 != 0:
            print(f"Você tem {len(jogadores)} jogadores (número ímpar).")
            print("Adicione mais um jogador para fechar os pares.")
            conn.close()
            return

        random.shuffle(jogadores)

        print("\n=== BRACKET ===")
        for i in range(0, len(jogadores), 2):
            jogador1 = jogadores[i]
            jogador2 = jogadores[i + 1]
            numero_partida = (i // 2) + 1
            cursor.execute(
                "INSERT INTO partidas (torneio_id, jogador1, jogador2, resultado) VALUES (?, ?, ?, ?)",
                (torneio_id, jogador1, jogador2, "pendente")
            )
            print(f"  Partida {numero_partida}: {jogador1} vs {jogador2}")

        cursor.execute("UPDATE torneios SET status = ? WHERE id = ?", ("em_andamento", torneio_id))
        conn.commit()
        conn.close()
    except Exception as e:
        print(f"Erro ao gerar bracket: {e}")


def registrar_resultado():
    try:
        torneio_id = escolher_torneio()
        if torneio_id is None:
            return

        conn = database.conectar()
        cursor = conn.cursor()
        cursor.execute(
            "SELECT id, jogador1, jogador2 FROM partidas WHERE torneio_id = ? AND resultado = 'pendente'",
            (torneio_id,)
        )
        partidas = cursor.fetchall()

        if not partidas:
            print("Nenhuma partida pendente neste torneio.")
            conn.close()
            return

        print("\n--- PARTIDAS PENDENTES ---")
        for i, p in enumerate(partidas, start=1):
            print(f"  {i}. {p[1]} vs {p[2]}")

        escolha = int(input("Digite o número da partida: "))

        if escolha < 1 or escolha > len(partidas):
            print("Número inválido.")
            conn.close()
            return

        partida_escolhida = partidas[escolha - 1]
        partida_db_id = partida_escolhida[0]

        print(f"\nPartida: {partida_escolhida[1]} vs {partida_escolhida[2]}")
        vencedor = input("Quem ganhou? Digite o nome exato: ").strip()

        nomes_partida = [partida_escolhida[1].strip(), partida_escolhida[2].strip()]
        if vencedor not in nomes_partida:
            print("Nome inválido. Digite exatamente o nome de um dos jogadores.")
            conn.close()
            return

        cursor.execute("UPDATE partidas SET resultado = ? WHERE id = ?", (vencedor, partida_db_id))

        cursor.execute(
            "SELECT id, pontos FROM ranking WHERE torneio_id = ? AND nome = ?",
            (torneio_id, vencedor)
        )
        existente = cursor.fetchone()

        if existente:
            cursor.execute("UPDATE ranking SET pontos = ? WHERE id = ?", (existente[1] + 3, existente[0]))
        else:
            cursor.execute(
                "INSERT INTO ranking (torneio_id, nome, pontos) VALUES (?, ?, ?)",
                (torneio_id, vencedor, 3)
            )

        conn.commit()
        conn.close()
        print(f"\nVencedor: {vencedor} (+3 pontos)")

    except ValueError:
        print("Por favor, digite um número válido para a partida.")
    except Exception as e:
        print(f"Erro ao registrar resultado: {e}")


def mostrar_ranking():
    try:
        torneio_id = escolher_torneio()
        if torneio_id is None:
            return

        conn = database.conectar()
        cursor = conn.cursor()

        cursor.execute("SELECT nome FROM jogadores WHERE torneio_id = ?", (torneio_id,))
        todos_jogadores = [linha[0] for linha in cursor.fetchall()]

        cursor.execute(
            "SELECT nome, pontos FROM ranking WHERE torneio_id = ? ORDER BY pontos DESC",
            (torneio_id,)
        )
        ranking = list(cursor.fetchall())
        conn.close()

        nomes_no_ranking = [r[0] for r in ranking]
        for jogador in todos_jogadores:
            if jogador not in nomes_no_ranking:
                ranking.append((jogador, 0))

        ranking.sort(key=lambda x: x[1], reverse=True)

        print("\n=== RANKING ===")
        for posicao, (nome, pontos) in enumerate(ranking, start=1):
            print(f"  {posicao}. {nome:<15} — {pontos} pontos")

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
