# Connect Okta identities to Box App Users

A minimal, runnable Flask app that signs users in with Okta, finds or
creates a matching Box App User, and makes Box API calls scoped to that
user.

[Okta](https://www.okta.com/) is an access management and identity
platform. Companies use it so people can sign in to many applications
with one set of credentials and a single secure dashboard. When you
connect Okta to a custom Box application, Okta becomes the single
sign-on mechanism for your app, and every Okta user gets a matching Box
identity behind the scenes.

That matching identity is a Box App User: an account that exists only
inside your application and has no Box login of its own. You bind the
two records together with `external_app_user_id`, which stores the Okta
user ID (`sub`) on the Box user. From then on, one Okta user always
resolves to one Box user, and you can make Box API calls as that person
rather than as your application.

This is the companion repository to the tutorial:
**[Connect Okta identities to Box App Users](https://developer.box.com/tutorials/connect-okta-to-app-users)**.

To keep the focus on the identity flow, this app has no user interface.
It returns plain text to the browser and writes progress to the
terminal.

## What it does

| Capability | How |
| --- | --- |
| Sign in with Okta | OpenID Connect Authorization Code via `flask_oidc` |
| Look up the Box App User | `GET /2.0/users?external_app_user_id={sub}` |
| Provision on first sign-in | `POST /2.0/users` with `is_platform_access_only` |
| Act as that user | CCG `with_user_subject`, then `GET /2.0/users/me` |

The app prints `New user created: {{USERNAME}}` on the first sign-in and
`Hello {{USERNAME}}` on every sign-in after that.

## Project layout

```
box-okta-connection/
├── server.py                       # Flask app, OIDC routes, Box lookup/provision
├── config.py.example               # Flask session key + Box CCG credentials
├── client_secrets.json.example     # Okta OIDC client ID, secret, issuer
├── requirements.txt
├── .gitignore
└── LICENSE
```

Copy the example files to `config.py` and `client_secrets.json` before
running. Both hold secrets and are gitignored.

## Prerequisites

- **Python 3.11 or higher**
- A [free Box developer account](https://account.box.com/signup/developer#ty9l3),
  or a Box account with access to the Box Developer Console
- An [Okta Customer Identity (Auth0)](https://developer.okta.com/signup/)
  account with permission to create applications and users. Setup step 3
  covers signing up if you do not have one.
- A Box Platform App that uses **Client Credentials Grant (CCG)**
  authentication. You configure and authorize it in setup step 6, so you
  can start without it.

Do **not** use the Workforce Identity **Integrator Free Plan**. That
product's Admin Console has no **Regular Web Application** type.

## How it works

Okta uses [OAuth 2.0](https://oauth.net/2/) for authorization and
[OpenID Connect](https://openid.net/) for authentication. Flask's OIDC
connector handles the callback routes and the sign-in / sign-out flow.

A single request flows through four stages:

| Stage | What happens | Where |
| --- | --- | --- |
| **Sign in** | The OIDC connector redirects the visitor to Okta and returns their name and unique `sub` ID | `flask_oidc` |
| **Look up** | The app searches enterprise users for `external_app_user_id` matching the Okta ID | `GET /2.0/users` |
| **Provision** | If no match exists, the app creates an App User carrying that Okta ID | `POST /2.0/users` |
| **Act as user** | The app requests a user-scoped token and calls Box as that person | `POST /oauth2/token` |

The lookup is what makes the flow repeatable. Because
`external_app_user_id` is stored on the Box user and is searchable, the
app never needs its own mapping table.

Use `sub` rather than username or email as the binding value. It never
changes for a given Okta user, so renaming someone in Okta does not
strand their Box account.

## Setup

1. **Clone and enter the project**

   ```bash
   git clone https://github.com/box-community/box-okta-connection.git
   cd box-okta-connection
   ```

2. **Create a virtual environment and install dependencies**

   Use `python3`. On a Homebrew Python install, the `python` command
   does not exist until the environment is active. `pip install` against
   the Homebrew Python fails with `externally managed`.

   ```bash
   python3 -m venv .venv
   source .venv/bin/activate
   python -m pip install -r requirements.txt
   ```

   Install exactly one Box package: `boxsdk` v10 or later. After activation, `which python` points at
   `.venv/bin/python`. Open a new terminal and run
   `source .venv/bin/activate` again before you install packages or
   start Flask.

3. **Create the Okta app integration**

   If you do not have an account yet, go to the
   [Okta sign-up page](https://developer.okta.com/signup/) and create an
   Okta Customer Identity account. That account opens the Auth0
   dashboard.

   After you log in, select **Applications** > **Applications**. Select
   **Create Application**. In the dialog, select **Regular Web
   Application**.

   On the application **Settings** page, confirm **Allow this
   application to identify the user** is enabled under **OpenID Connect
   Settings**. Under **Advanced Settings**, select **Authorization
   Code** as the grant type.

   Then set these values:

   - **Name**: any name you like
   - **Allowed Callback URLs**: `http://127.0.0.1:5000/authorize`
   - **Allowed Logout URLs**: `http://127.0.0.1:5000/`

   On the **Login Experience** tab, select **Individuals** or **Both**.

   Match **Allowed Callback URLs** exactly, including `http` and the
   port. **Application Login URI** is a different field. Leave it empty.

   `/authorize` is where the Flask OIDC connector receives the response
   from Okta. The connector also registers `/login` and `/logout`.

   Open the **Connections** tab and turn on
   **Username-Password-Authentication**. Save your changes.

   This dashboard has no **Assignments** tab. Leave the application
   unassigned. Choosing **Business** on **Login Experience** accepts
   organization users only, so a user you create under **User
   Management** cannot sign in.

4. **Copy Okta credentials**

   ```bash
   cp client_secrets.json.example client_secrets.json
   ```

   You need three values from the same application. Open
   **Applications** > **Applications**, select the application, and stay
   on the **Settings** tab. Under **Basic Information**, copy
   **Domain**, **Client ID**, and **Client Secret**. **Domain** is the
   tenant host, such as `dev-example.us.auth0.com`, and it is listed
   only in that section. The client ID and client secret are also on the
   **Credentials** tab.

   | Field | Value |
   | --- | --- |
   | `client_id` | **Client ID** under **Basic Information** |
   | `client_secret` | **Client Secret** under **Basic Information** |
   | `issuer` | `https://` + **Domain** under **Basic Information** |

   For a domain of `dev-example.us.auth0.com`, the finished file looks
   like this:

   ```json
   {
     "web": {
       "client_id": "y0exampleClientId",
       "client_secret": "example-auth0-client-secret",
       "issuer": "https://dev-example.us.auth0.com"
     }
   }
   ```

   Leave `.okta.com` and `/oauth2/default` off the issuer. Flask loads
   `{issuer}/.well-known/openid-configuration` at sign-in and discovers
   the other Okta URLs from that document. A Workforce issuer returns
   401, and the browser displays an internal server error on `/login`.
   Open the discovery URL and confirm it returns JSON, then restart
   Flask.

   `client_secrets.json` is one JSON object. It starts with `{` and ends
   with `}`. Flask reads it at startup, and a missing brace raises
   `JSONDecodeError: Extra data` before anyone can sign in.

   > **Never commit `client_secrets.json`.** It is already in
   > `.gitignore`.

5. **Create a test Okta user**

   1. Go to **User Management** > **Users**.
   2. Select **Create User**.
   3. Enter an email address for the user you want to create.
   4. Set a password for the user.
   5. Select **Save**.

   On the next page, set a first name and a last name.
   `create_user` reads the `name` claim. Okta includes that claim only
   when both names are set, and the first sign-in fails without it.

   Setting a password as the administrator keeps testing quick, but do
   not carry this practice into production.

6. **Configure and authorize the Box application**

   1. Go to the [Box Developer Console](https://app.box.com/developers/console).
   2. Select **New App**.
   3. Enter the app name.
   4. Select **Server** as the application type and **Client Credentials
      Grant (CCG)** as the authentication method.
   5. Select **Create**.
   6. In **Application Scopes**, enable at least **Read and write all
      files and folders stored in Box** and **Manage Users**.
   7. In **Additional Configuration**, enable **Generate user access
      tokens**.
   8. Select **Save**.

   To reuse an existing Client Credentials Grant application, confirm
   those same settings on its **Configuration** page.

   A new application cannot call the Box API until an enterprise admin
   authorizes it. Follow
   [platform app approval](https://developer.box.com/guides/authorization/platform-app-approval).
   After you change scopes or advanced features, reauthorize the app so
   the change takes effect.

   ```bash
   cp config.py.example config.py
   ```

   Copy the client ID and client secret from **App Details**, and the
   enterprise ID from **Properties**, into `box_client_id`,
   `box_client_secret`, and `box_enterprise_id` in `config.py`. Viewing
   the client secret requires two-factor authentication.
   `flask_secret_key` signs Flask session cookies — any long random
   string works. Generate one with:

   ```bash
   python3 -c "import secrets; print(secrets.token_urlsafe(32))"
   ```

   ```python
   flask_secret_key = 'a-long-random-string-for-session-signing'
   box_client_id = 'YOUR_BOX_CLIENT_ID'
   box_client_secret = 'YOUR_BOX_CLIENT_SECRET'
   box_enterprise_id = 'YOUR_BOX_ENTERPRISE_ID'
   ```

   > **Never commit `config.py`.** It is already in `.gitignore`.

## Run

With the virtual environment still active, start the server from your
application directory. `python -m flask` uses the venv's Python, so the
`flask` executable does not need to be on your `PATH`:

```bash
source .venv/bin/activate
python -m flask --app server.py run
```

If `flask` is already on your `PATH` (the venv is active and
`.venv/bin` is first), the tutorial command is equivalent:

```bash
env FLASK_APP=server.py flask run
```

Flask reports that it is running on `http://127.0.0.1:5000/`. Open that
address in a browser. Because no one is signed in yet, the OIDC
connector sends you to the Okta sign-in form.

Sign in with the test user you created in step 5. On this first
sign-in, no Box user carries that Okta ID yet, so the app creates one
and the browser displays:

```text
New user created: Test User
```

Reload the page. This time the lookup finds the Box user, the app acts
as them, and the browser displays:

```text
Hello Test User
```

Seeing the second message confirms the whole chain: Okta authenticated
the person, Box resolved them to an App User, and the app called the
Box API with a token scoped to that user.

To run the sign-in from the beginning again, go to
`http://127.0.0.1:5000/logout` to clear the session, then open
`http://127.0.0.1:5000/` once more.

Keep the app on port **5000**. Okta's **Allowed Callback URLs** must
match `http://127.0.0.1:5000/authorize` exactly. If you see `Address
already in use`, stop the other process (`lsof -nP -iTCP:5000
-sTCP:LISTEN`) rather than changing the port.

## How the code works

1. A visitor requests `/` and is redirected to `/box_auth`.
2. `@oidc.require_login` sends anyone who is not signed in to Okta. The
   `openid profile` scopes return the permanent `sub` ID and the `name`
   claim.
3. `Box.validate_user` searches enterprise users for
   `external_app_user_id` equal to that `sub`.
4. If no match exists, `create_user` provisions an App User
   (`is_platform_access_only=True`) and stamps the same `sub` onto it.
5. If a user exists, `authenticate_as_user` requests a
   [user-scoped CCG token](https://developer.box.com/guides/authentication/client-credentials)
   with `with_user_subject` and calls `users.get_user_me()` to confirm
   it.

`is_platform_access_only=True` is the flag that creates an App User.
Indent `authenticate_as_user` at the same level as `create_user`. A
method at the left margin is not part of the class, and the next
request returns an internal server error because `box.validate_user`
cannot call it.

## Security notes

- Keep the Box client secret, Okta client secret, and Flask session key
  server-side. Do not commit `config.py` or `client_secrets.json`.
- App Users belong to your application and cannot sign in to Box
  directly. Grant only the scopes this sample needs (**Manage Users**
  plus read/write files, and **Generate user access tokens**).
- Serve the app over HTTPS anywhere other than your own machine, and
  update **Allowed Callback URLs** and **Allowed Logout URLs** to the
  `https://` address at the same time.

## Troubleshooting

| Symptom | Fix |
| --- | --- |
| Okta rejects the sign-in or redirects to an error page | Compare **Allowed Callback URLs** with `http://127.0.0.1:5000/authorize`, and leave **Application Login URI** empty. Confirm **Authorization Code** is a selected grant type. |
| Okta signs the user in but denies access to the app | On the application, turn on **Username-Password-Authentication** and set **Login Experience** to **Individuals** or **Both**. |
| The connector cannot reach the Okta endpoints | Open `{issuer}/.well-known/openid-configuration`. A 401 means `issuer` still points at a Workforce authorization server. Leave `.okta.com` and `/oauth2/default` off the issuer. After you edit `client_secrets.json`, restart Flask. |
| The Box user is created with a missing or wrong name | Give the test user a first and last name, confirm `OIDC_SCOPES` is `'openid profile'`, then sign out and sign in again. |
| Box rejects the user search or user creation | An admin has not authorized the app, or **Manage Users** is off. Authorize the app, or enable the scope and [reauthorize](https://developer.box.com/guides/authorization/platform-app-approval). |
| `invalid_grant` / Box client cannot authenticate | Confirm `box_client_id`, `box_client_secret`, and `box_enterprise_id` in `config.py` match **App Details** and **Properties** on the **Configuration** tab. |
| A new Box user is created on every sign-in | Confirm `create_user` sets `external_app_user_id` to the `sub` claim and that `validate_user` searches for that same value. |
| Acting as the user fails, even though the user exists | Enable **Generate user access tokens**, save, then reauthorize the app. |
| `ModuleNotFoundError: config` | Copy `config.py.example` to `config.py` and fill in your Box credentials. |
| `env: flask: No such file or directory` | Activate the venv (`source .venv/bin/activate`) and run `python -m flask --app server.py run`. |
| `Address already in use` / port 5000 | Stop the other process: `lsof -nP -iTCP:5000 -sTCP:LISTEN`. On macOS, AirPlay Receiver can also claim 5000. |
| `JSONDecodeError: Extra data` | `client_secrets.json` must be a single JSON object (one `{` … `}`). |

## Scaling to production

- Load the credentials from environment variables or a secrets manager,
  and generate the Flask session key randomly per deployment.
- Serve the app over HTTPS anywhere other than your own machine. Update
  **Allowed Callback URLs** and **Allowed Logout URLs** to the
  `https://` address at the same time, since Okta matches them exactly.
- Resolve the Box user once per session and cache the ID, so the
  enterprise-user search runs only at first sign-in.
- Give new App Users the folder structure and collaborations they need
  at creation time. See
  [user provisioning](https://developer.box.com/guides/users/provision/index)
  and
  [provisioning architecture](https://developer.box.com/guides/users/provision/architecture).
- When someone is deactivated in Okta,
  [deprovision](https://developer.box.com/guides/users/deprovision/index)
  the Box account and
  [transfer their content](https://developer.box.com/guides/users/deprovision/transfer-folders).
- App Users suit applications where Box is invisible to the person
  using it. If users also need to sign in to Box directly, follow
  [connecting existing identities](https://developer.box.com/guides/sso-identities-and-app-users/connect-identities)
  to create managed users instead.

## Related

- Tutorial: [Connect Okta identities to Box App Users](https://developer.box.com/tutorials/connect-okta-to-app-users)
- [SSO and App Users](https://developer.box.com/guides/sso-identities-and-app-users)
- [Create an App User](https://developer.box.com/guides/sso-identities-and-app-users/create-app-user)
- [Find an App User](https://developer.box.com/guides/sso-identities-and-app-users/find-app-user)
- [Connect existing identities](https://developer.box.com/guides/sso-identities-and-app-users/connect-identities)
- [Client Credentials Grant](https://developer.box.com/guides/authentication/client-credentials)
- [Platform app approval](https://developer.box.com/guides/authorization/platform-app-approval)

## License

[MIT](./LICENSE)
