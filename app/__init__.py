from flask import Flask, render_template
from werkzeug.middleware.proxy_fix import ProxyFix

from app.config import Config
from app.extensions import configurar_oauth
from app.utils.database import criar_tabelas


def create_app():
    app = Flask(__name__)
    app.config.from_object(Config)
    app.wsgi_app = ProxyFix(app.wsgi_app, x_for=1, x_proto=1, x_host=1)

    criar_tabelas()
    configurar_oauth(app)

    from app.routes import bp
    app.register_blueprint(bp)

    from app.auth import bp as auth_bp, carregar_usuario_logado
    app.register_blueprint(auth_bp)
    app.before_request(carregar_usuario_logado)

    @app.errorhandler(403)
    def acesso_negado(_erro):
        return render_template("403.html"), 403

    return app
