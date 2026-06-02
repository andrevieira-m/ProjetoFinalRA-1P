import pickle

jogadores = []


def salvar():
    with open("dados.pkl", "wb") as arquivo:
        pickle.dump(jogadores, arquivo)
    print("Jogadores salvos com sucesso!")


def carregar():
    global jogadores
    try:
        with open("dados.pkl", "rb") as arquivo:
            jogadores = pickle.load(arquivo)
        print("Jogadores carregados com sucesso!")
    except FileNotFoundError:
        print("Nenhum dado salvo encontrado. Iniciando com uma lista vazia.")


def adicionar_jogador():
    nome = input("Nome do jogador: ")
    nivel = input("Nível do jogador (iniciante, intermediário, avançado): ")
    jogador = {"nome": nome, "nivel": nivel}
    jogadores.append(jogador)
    print(f"Jogador {nome} adicionado com sucesso!")


def listar_jogadores():
    if len(jogadores) == 0:
        print("Nenhum jogador cadastrado.")
    else:
        for i, jogador in enumerate(jogadores):
            print(f"{i + 1}. {jogador['nome']} - Nível: {jogador['nivel']}")


carregar()

while True:
    print("\n=== Olympus Arena ===")
    print("1. Adicionar jogador")
    print("2. Listar jogadores")
    print("3. Salvar jogadores")
    print("4. Carregar jogadores")
    print("5. Sair")

    opcao = input("Escolha uma opção: ")

    if opcao == "1":
        adicionar_jogador()
    elif opcao == "2":
        listar_jogadores()
    elif opcao == "3":
        salvar()
    elif opcao == "4":
        carregar()
    elif opcao == "5":
        print("Até mais!")
        break
    else:
        print("Opção inválida.")
