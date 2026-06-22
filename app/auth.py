from functools import wraps

from authlib.integrations.base_client.errors import OAuthError
from flask import (
    Blueprint,
    abort,
    current_app,
    flash,
    g,
    redirect,
    render_template,
    session,
    url_for,
)

from app.extensions import oauth
from app.utils.usuarios import buscar_usuario_por_id, criar_ou_atualizar_usuario


bp = Blueprint("auth", __name__)


def oauth_configurado():
    return bool(
        current_app.config.get("GOOGLE_CLIENT_ID")
        and current_app.config.get("GOOGLE_CLIENT_SECRET")
    )


def carregar_usuario_logado():
    usuario_id = session.get("usuario_id")
    g.usuario = buscar_usuario_por_id(usuario_id) if usuario_id else None

    if g.usuario and not g.usuario["ativo"]:
        session.clear()
        g.usuario = None


def login_required(view):
    @wraps(view)
    def wrapped_view(*args, **kwargs):
        if g.usuario is None:
            flash("Entre com sua conta Google para continuar.", "aviso")
            return redirect(url_for("auth.login"))
        return view(*args, **kwargs)

    return wrapped_view


def roles_required(*roles):
    def decorator(view):
        @wraps(view)
        @login_required
        def wrapped_view(*args, **kwargs):
            if g.usuario["role"] not in roles:
                abort(403)
            return view(*args, **kwargs)

        return wrapped_view

    return decorator


@bp.route("/login")
def login():
    if g.usuario:
<<<<<<< HEAD
        return redirect(url_for("main.index"))
    return render_template("login.html", oauth_configurado=oauth_configurado())


=======
        return redirect(url_for("main.dashboard"))

    if request.method == "POST":
        email = request.form.get("email", "").strip()
        senha = request.form.get("senha", "")

        usuario = autenticar_senha(email, senha)
        if not usuario:
            flash("E-mail ou senha incorretos.", "erro")
            return redirect(url_for("auth.login"))

        session.clear()
        session["usuario_id"] = usuario["id"]
        flash(f"Bem-vindo, {usuario['nome']}!", "sucesso")
        return redirect(url_for("main.dashboard"))

    return render_template("login.html", oauth_configurado=oauth_configurado())


@bp.route("/registrar", methods=["GET", "POST"])
def registrar():
    if g.usuario:
        return redirect(url_for("main.dashboard"))

    if request.method == "POST":
        nome = request.form.get("nome", "").strip()
        email = request.form.get("email", "").strip()
        senha = request.form.get("senha", "")

        if not nome or not email or len(senha) < 6:
            flash("Preencha nome, e-mail e uma senha com pelo menos 6 caracteres.", "erro")
            return redirect(url_for("auth.registrar"))

        usuario, erro = criar_usuario_senha(nome, email, senha)
        if erro:
            flash(erro, "erro")
            return redirect(url_for("auth.registrar"))

        session.clear()
        session["usuario_id"] = usuario["id"]
        flash(f"Conta criada! Bem-vindo, {usuario['nome']}.", "sucesso")
        return redirect(url_for("main.dashboard"))

    return render_template("registrar.html", oauth_configurado=oauth_configurado())


>>>>>>> 6e30b9d (Add user dashboard, simplify access to Pro features, remove unused files)
@bp.route("/login/google")
def login_google():
    if not oauth_configurado():
        flash("O login Google ainda não foi configurado no servidor.", "erro")
        return redirect(url_for("auth.login"))

    callback_url = url_for("auth.callback_google", _external=True)
    return oauth.google.authorize_redirect(callback_url)


@bp.route("/login/google/callback")
def callback_google():
    if not oauth_configurado():
        abort(503)

    try:
        token = oauth.google.authorize_access_token()
    except OAuthError as e:
        current_app.logger.error(f"OAuth error: {e}")
        flash("Não foi possível concluir o login com Google.", "erro")
        return redirect(url_for("auth.login"))

    dados_google = token.get("userinfo", {})
    google_id = dados_google.get("sub")
    email = dados_google.get("email")
    nome = dados_google.get("name") or email

    if not google_id or not email or not dados_google.get("email_verified"):
        flash("O Google não retornou um e-mail confirmado.", "erro")
        return redirect(url_for("auth.login"))

    try:
        usuario = criar_ou_atualizar_usuario(google_id, email, nome)
    except Exception as e:
        current_app.logger.error(f"Error creating user: {e}")
        flash("Erro ao criar conta. Tente novamente.", "erro")
        return redirect(url_for("auth.login"))

    if not usuario or not usuario.get("ativo"):
        abort(403)

    session.clear()
    session["usuario_id"] = usuario["id"]
    flash(f"Bem-vindo, {usuario['nome']}!", "sucesso")
    return redirect(url_for("main.dashboard"))


@bp.route("/logout", methods=["POST"])
def logout():
    session.clear()
    return redirect(url_for("main.index"))
