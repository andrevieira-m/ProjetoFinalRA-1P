import sqlite3

database = sqlite3.connect("users.db")
cursor = database.cursor()

cursor.execute("CREATE TABLE users (Usuário text, Email text,Senha text)")

database.commit()
