from hashlib import sha512

def gerar_senha(senha):
    hash_senha = sha512(senha.encode())
    senha_armazenada = hash_senha.hexdigest()
    return senha_armazenada

senha_usuario = input("Digite uma senha para cadastrar: ")
senha_salva = gerar_senha(senha_usuario)

print(f"Senha original: {senha_usuario}")
print(f"Hash que será salvo no banco de dados: {senha_salva}")