import sqlite3

database = sqlite3.connect("databse.db")
cursor = database.cursor()

cursor.execute("CREATE TABLE users (Usuário text, Email text,Senha text)")
cursor.execute("CREATE TABLE tournaments (ID text, Esporte text, Nome text, Data text)")
cursor.execute("CREATE TABLE ranking (Esporte text, Nome text,Posicao text)")

database.commit()
