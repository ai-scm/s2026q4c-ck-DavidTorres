import os
from flask import Flask, redirect, url_for, session, render_template_string
from authlib.integrations.flask_client import OAuth

app = Flask(__name__)
app.secret_key = os.urandom(24)

KEYCLOAK_URL = "http://localhost:8080"
REALM = "semillero-realm"
CLIENT_ID = "dummy-app"
CLIENT_SECRET = os.environ.get("KEYCLOAK_CLIENT_SECRET", "")

oauth = OAuth(app)
keycloak = oauth.register(
    name="keycloak",
    client_id=CLIENT_ID,
    client_secret=CLIENT_SECRET,
    server_metadata_url=f"{KEYCLOAK_URL}/realms/{REALM}/.well-known/openid-configuration",
    client_kwargs={"scope": "openid profile email"},
)

HTML_INDEX = """
<!doctype html>
<html lang="es">
<head><meta charset="utf-8"><title>Dummy App - Keycloak</title></head>
<body style="font-family: sans-serif; margin: 3rem;">
  {% if user %}
    <h1>Hola Mundo, {{ user.get('name') or user.get('preferred_username') }}</h1>
    <p><strong>Email:</strong> {{ user.get('email') }}</p>
    <p><strong>Subject (sub):</strong> {{ user.get('sub') }}</p>
    <a href="/logout">Cerrar sesión</a>
  {% else %}
    <h1>Aplicación Dummy OIDC</h1>
    <p>No has iniciado sesión.</p>
    <a href="/login"><button style="padding: 10px 20px; font-size: 16px;">Iniciar sesión con Keycloak</button></a>
  {% endif %}
</body>
</html>
"""

@app.route("/")
def index():
    user = session.get("user")
    return render_template_string(HTML_INDEX, user=user)

@app.route("/login")
def login():
    redirect_uri = url_for("callback", _external=True)
    return keycloak.authorize_redirect(redirect_uri)

@app.route("/callback")
def callback():
    token = keycloak.authorize_access_token()
    session["user"] = token.get("userinfo")
    session["id_token"] = token.get("id_token")
    return redirect(url_for("index"))

@app.route("/logout")
def logout():
    id_token = session.pop("id_token", None)
    session.clear()
    end_session_url = f"{KEYCLOAK_URL}/realms/{REALM}/protocol/openid-connect/logout"
    post_logout_uri = url_for("index", _external=True)
    if id_token:
        return redirect(f"{end_session_url}?id_token_hint={id_token}&post_logout_redirect_uri={post_logout_uri}")
    return redirect(post_logout_uri)

if __name__ == "__main__":
    app.run(host="localhost", port=3000, debug=True)