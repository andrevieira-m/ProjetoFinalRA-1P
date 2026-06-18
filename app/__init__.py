from flask import Flask
from app.utils.database import criar_tabelas


def create_app():
    app = Flask(__name__)

    criar_tabelas()

    from app.routes import bp
    app.register_blueprint(bp)

    return app
