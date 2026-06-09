from hashlib import sha512
from Password.cript_password import gerar_senha

def verificar_senha(senha_digitada, hash_salvo):
    novo_hash = gerar_senha(senha_digitada)
    return novo_hash == hash_salvo


senha_tentativa = input("Digite sua senha para entrar: ")
#hash_senha_login = sha512(senha_tentativa.encode()).hexdigest()
#senha: 123456
banco_de_dados = "ba3253876aed6bc22d4a6ff53d8406c6ad864195ed144ab5c87621b6c233b548baeae6956df346ec8c17f5ea10f35ee3cbc514797ed7ddd3145464e2a0bab413"

if verificar_senha(senha_tentativa, banco_de_dados):
    print("Senha correta.")
else:
    print("Senha incorreta.")