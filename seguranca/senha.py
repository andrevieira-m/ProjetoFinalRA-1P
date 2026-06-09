from hashlib import sha512


def criptografar_senha(senha):
    return sha512(senha.encode()).hexdigest()


def verificar_senha(senha_digitada, hash_salvo):
    return criptografar_senha(senha_digitada) == hash_salvo
