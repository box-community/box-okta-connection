import json
import os
from urllib.parse import urlencode
from urllib.request import urlopen

from dotenv import load_dotenv
from flask import Flask, Response, g, redirect, session, url_for
from flask_oidc import OpenIDConnect
from box_sdk_gen import BoxClient, BoxCCGAuth, CCGConfig

load_dotenv()

app = Flask(__name__)
app.config.update({
    'SECRET_KEY': os.environ['FLASK_SECRET_KEY'],
    'OIDC_CLIENT_SECRETS': './client_secrets.json',
    'OIDC_SCOPES': 'openid profile'
})

oidc = OpenIDConnect(app)

# Main application route
@app.route('/')
def start():
    return redirect(url_for('.box_auth'))


# Box user verification
@app.route('/box_auth')
@oidc.require_login
def box_auth():
    box = Box()
    return Response(box.validate_user(g.oidc_user.profile), mimetype='text/plain')


# End the Flask session and the Okta session
@app.route('/sign-out')
def sign_out():
    token = session.get('oidc_auth_token')
    if not isinstance(token, dict):
        token = {}
    id_token = token.get('id_token')
    if not isinstance(id_token, str):
        id_token = ''
    session.pop('oidc_auth_token', None)
    session.pop('oidc_auth_profile', None)
    with open('./client_secrets.json') as secrets_file:
        issuer = json.load(secrets_file)['web']['issuer'].rstrip('/')
    with urlopen(f'{issuer}/.well-known/openid-configuration') as response:
        end_session = json.load(response)['end_session_endpoint']
    query = urlencode({
        'id_token_hint': id_token,
        'post_logout_redirect_uri': 'http://127.0.0.1:5000/',
    })
    return redirect(f'{end_session}?{query}')


# Box user class
class Box(object):
    def __init__(self):
        ccg_config = CCGConfig(
            client_id=os.environ['BOX_CLIENT_ID'],
            client_secret=os.environ['BOX_CLIENT_SECRET'],
            enterprise_id=os.environ['BOX_ENTERPRISE_ID'],
        )
        self.auth = BoxCCGAuth(config=ccg_config)
        self.box_client = BoxClient(auth=self.auth)

    # Find the Box user bound to this Okta user, or create one and call Box as them
    def validate_user(self, okta_user):
        users = self.box_client.users.get_users(
            external_app_user_id=okta_user['sub']
        )
        entries = users.entries or []

        if len(entries) > 1:
            return "More than one Box user is bound to this Okta ID."

        if not entries:
            user = self.create_user(okta_user)
            return f"New user created: {user.name}\n{self.authenticate_as_user(user)}"

        return self.authenticate_as_user(entries[0])

    # Create a Box App User bound to this Okta user
    def create_user(self, okta_user):
        space = 1073741824   # ~1 GB

        return self.box_client.users.create_user(
            okta_user['name'],
            is_platform_access_only=True,
            space_amount=space,
            external_app_user_id=okta_user['sub']
        )

    def authenticate_as_user(self, box_user):
        user_auth = self.auth.with_user_subject(box_user.id)
        user_client = BoxClient(auth=user_auth)
        current_user = user_client.users.get_user_me()
        return f'Hello {current_user.name}'
