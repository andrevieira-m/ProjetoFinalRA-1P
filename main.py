import os
import sys

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, BASE_DIR)

from banco_de_dados.banco_de_dados import criar_tabelas
from gerenciador_torneio import Gerenciador_Torneio
from gerenciador_partidas import GerenciadorPartidas
from banco_de_dados.banco_de_dados import conectar

criar_tabelas()

gt = Gerenciador_Torneio()



def escolher_torneio():
    torneios = gt.listar_torneios()
    if not torneios:
        return None
    try:
        ids_validos = [t['id'] for t in torneios]
        escolha = int(input("Digite o ID do torneio: "))
        if escolha not in ids_validos:
            print("Torneio não encontrado.")
            return None
        return escolha
    except ValueError:
        print("Por favor, digite um número válido.")
        return None



def criar_torneio():
    nome = input("Nome do torneio: ").strip()
    if not nome:
        print("O nome não pode ser vazio.")
        return
    tipo = input("Tipo do torneio (ex: eliminacao): ").strip() or "eliminacao"
    gt.criar_torneio(nome, tipo)


def adicionar_jogador():
    torneio_id = escolher_torneio()
    if torneio_id is None:
        return
    nome = input("Nome do jogador: ").strip()
    if not nome:
        print("O nome não pode ser vazio.")
        return
    gt.adicionar_jogador(torneio_id, nome)


def listar_jogadores():
    torneio_id = escolher_torneio()
    if torneio_id is None:
        return
    gt.listar_jogadores(torneio_id)


def gerar_bracket():
    torneio_id = escolher_torneio()
    if torneio_id is None:
        return
    gt.gerar_bracket(torneio_id)


def registrar_resultado():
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

    cursor.execute("SELECT id, nome FROM jogadores WHERE torneio_id = ?", (torneio_id,))
    jogadores_dict = {j[0]: j[1] for j in cursor.fetchall()}

    print("\n--- PARTIDAS PENDENTES ---")
    for i, p in enumerate(pendentes, 1):
        nome1 = jogadores_dict.get(p['jogador1_id'], "?")
        nome2 = jogadores_dict.get(p['jogador2_id'], "?")
        print(f"  {i}. {nome1} vs {nome2}")

    try:
        escolha = int(input("Digite o número da partida: "))
        if escolha < 1 or escolha > len(pendentes):
            print("Número inválido.")
            conn.close()
            return
    except ValueError:
        print("Por favor, digite um número válido.")
        conn.close()
        return

    partida = pendentes[escolha - 1]
    nome1 = jogadores_dict.get(partida['jogador1_id'], "?")
    nome2 = jogadores_dict.get(partida['jogador2_id'], "?")

    print(f"\nPartida: {nome1} vs {nome2}")
    print(f"  1. {nome1} venceu")
    print(f"  2. {nome2} venceu")
    print(f"  3. Empate")
    opcao = input("Resultado: ").strip()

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


def mostrar_ranking():
    torneio_id = escolher_torneio()
    if torneio_id is None:
        return
    conn = conectar()
    mm = GerenciadorPartidas(conn)
    mm.exibir_ranking_torneio(torneio_id)
    conn.close()


def avancar_fase():
    torneio_id = escolher_torneio()
    if torneio_id is None:
        return
    gt.avancar_fase(torneio_id)


def encerrar_torneio():
    torneio_id = escolher_torneio()
    if torneio_id is None:
        return
    confirmacao = input(f"Tem certeza que deseja encerrar o torneio {torneio_id}? (s/n): ").strip().lower()
    if confirmacao == 's':
        gt.encerrar_torneio(torneio_id)
    else:
        print("Operação cancelada.")



def menu():
    while True:
        print("\n=== OLYMPUS ARENA ===")
        print("  1. Criar torneio")
        print("  2. Adicionar jogador")
        print("  3. Listar jogadores")
        print("  4. Gerar bracket")
        print("  5. Registrar resultado")
        print("  6. Avançar fase")
        print("  7. Ver ranking")
        print("  8. Encerrar torneio")
        print("  0. Sair")

        opcao = input("\nEscolha uma opção: ").strip()

        if opcao == "1":
            criar_torneio()
        elif opcao == "2":
            adicionar_jogador()
        elif opcao == "3":
            listar_jogadores()
        elif opcao == "4":
            gerar_bracket()
        elif opcao == "5":
            registrar_resultado()
        elif opcao == "6":
            avancar_fase()
        elif opcao == "7":
            mostrar_ranking()
        elif opcao == "8":
            encerrar_torneio()
        elif opcao == "0":
            print("Até logo!")
            break
        else:
            print("Opção inválida, tente novamente.")
            continue

        input("\nPressione Enter para voltar ao menu...")


menu()