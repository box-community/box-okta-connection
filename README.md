# Connect Okta identities to Box App Users

A minimal, runnable Flask app that signs people in with your company Okta
organization, then finds or creates a matching Box App User and makes Box
API calls scoped to that user.

You need an Okta administrator for that organization. Creating the app
integration happens in the Okta Admin Console.

That matching identity is a Box App User: an account that exists only
inside your application and has no Box login of its own. You bind the two
records together with `external_app_user_id`, which stores the Okta user
ID (`sub`) on the Box user. The app looks up that ID so one Okta user
resolves to one Box user, and you can make Box API calls as that person
rather than as your application.

This is the companion repository to the tutorial:
**[Connect Okta identities to Box App Users](https://developer.box.com/tutorials/connect-okta-to-app-users)**.

To keep the focus on the identity flow, this app has no user interface.
`/box_auth` returns `text/plain` so the browser keeps line breaks, and
the app writes progress to the terminal.

## What it does

| Capability | How |
| --- | --- |
| Sign in with Okta | OpenID Connect Authorization Code via `flask_oidc` |
| Look up the Box App User | `GET /2.0/users?external_app_user_id={sub}` |
| Provision on first sign-in | `POST /2.0/users` with `is_platform_access_only` |
| Act as that user | CCG `with_user_subject`, then `GET /2.0/users/me` |
| Sign out of Flask and Okta | `/sign-out` redirects to Okta's `end_session_endpoint` |

On the first sign-in the browser displays both `New user created:
{{USERNAME}}` and `Hello {{USERNAME}}`. Later sign-ins display only
`Hello {{USERNAME}}`. The hello line is the call as that user, so a
broken user-token setting fails on the first visit instead of looking
successful.

## Project layout

```
box-okta-connection/
├── server.py                       # Flask app, OIDC routes, Box lookup/provision
├── seed.py                         # Optional: create the App User before first sign-in
├── .env.example                    # Flask session key + Box CCG credentials
├── client_secrets.json.example     # Okta OIDC client ID, secret, issuer
├── requirements.txt
├── .gitignore
└── LICENSE
```

Copy the example files to `.env` and `client_secrets.json` before
running. Both hold secrets and are gitignored. The Okta client secret
stays in `client_secrets.json` because `flask-oidc` reads that file.

## Prerequisites

- **Python 3.11 or higher**
- A [free Box developer account](https://account.box.com/signup/developer#ty9l3),
  or a Box account with access to the Box Developer Console
- An Okta administrator for your company Okta org, with permission to
  create app integrations and people. Setup step 3 uses the Okta Admin
  Console.
- A Box Platform App that uses **Client Credentials Grant (CCG)**
  authentication. You configure and authorize it in setup step 6, so you
  can start without it.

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

The lookup and the create are separate requests. Two first sign-ins at
the same time can each see no user and each create one. Box does not
require `external_app_user_id` to be unique. The sample stops when more
than one Box user matches that Okta ID, so it does not choose between
them.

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

   Install exactly one Box package: `boxsdk` v10 or later. Do not also
   install `box-sdk-gen` — both ship the `box_sdk_gen` module and
   conflict. After activation, `which python` points at
   `.venv/bin/python`. Open a new terminal and run
   `source .venv/bin/activate` again before you install packages or
   start Flask.

3. **Create the Okta app integration**

   Sign in to your company Okta org and select **Admin**. You need
   permission to create an app integration.

   Go to **Applications and Resources** > **Applications**. Select
   **Create App Integration**. Select **OIDC - OpenID Connect** as the
   sign-in method, then **Web Application** as the app type. Select
   **Next**.

   Set these values:

   - **App integration name**: any name you like
   - **Client definition**: **Use Okta-generated client ID**
   - **Grant type**: **Authorization Code**
   - **Sign-in redirect URIs**: `http://127.0.0.1:5000/authorize`
   - **Sign-out redirect URIs**: `http://127.0.0.1:5000/`
   - **Controlled access**: **Allow everyone in your organization to
     access**, or limit access and assign the test user from step 5

   Select **Save**.

   Match **Sign-in redirect URIs** exactly, including `http` and the
   port. A person who is not assigned to the app cannot sign in. If you
   skip assignment while you create the app, assign the test user on the
   **Assignments** tab before you run it.

   `/authorize` is where the Flask OIDC connector receives the response
   from Okta. The connector also registers `/login` and `/logout`.
   `/logout` only clears the Flask cookie. `/sign-out` also ends the
   Okta session. **Sign-out redirect URIs** must include
   `http://127.0.0.1:5000/`, because that is where Okta returns after
   logout.

4. **Copy Okta credentials**

   ```bash
   cp client_secrets.json.example client_secrets.json
   ```

   You need the client ID, the client secret, and the issuer from the
   same application. Stay on the application **General** tab. Under
   **Client Credentials**, copy **Client ID** and **Client Secret** and
   paste them into `client_secrets.json`.

   The issuer is an Okta authorization server. Use the host in the Okta
   Admin Console address bar. If that address is
   `https://{yourOktaDomain}-admin.okta.com/...`, drop `-admin`. The
   issuer is `https://{yourOktaDomain}`. Open its discovery URL in a
   browser and confirm the page returns JSON. Use the issuer for the URL
   that returns JSON.

   | Authorization server | Issuer | Discovery URL |
   | --- | --- | --- |
   | Org authorization server | `https://{yourOktaDomain}` | `https://{yourOktaDomain}/.well-known/openid-configuration` |
   | Default custom authorization server | `https://{yourOktaDomain}/oauth2/default` | `https://{yourOktaDomain}/oauth2/default/.well-known/openid-configuration` |

   `{yourOktaDomain}` is the host in your Admin Console URL, such as
   `example.okta.com`.

   For the org authorization server on `example.okta.com`, the finished
   file looks like this:

   ```json
   {
     "web": {
       "client_id": "0oaexampleClientId",
       "client_secret": "example-okta-client-secret",
       "issuer": "https://example.okta.com"
     }
   }
   ```

   Flask loads `{issuer}/.well-known/openid-configuration` at sign-in
   and discovers the other Okta URLs from that document. A discovery URL
   that does not return JSON makes `/login` fail. After you edit
   `client_secrets.json`, restart Flask.

   `client_secrets.json` is one JSON object. It starts with `{` and ends
   with `}`. Flask reads it at startup. A missing brace raises
   `JSONDecodeError` with `Expecting ',' delimiter` or `Expecting
   value`. An extra `}` or a second value after the object raises
   `JSONDecodeError: Extra data`. Keep `.env` and `client_secrets.json`
   out of source control.

   > **Never commit `client_secrets.json`.** It is already in
   > `.gitignore`.

5. **Create a test Okta user**

   1. Go to **Directory** > **People**.
   2. Select **Add Person**.
   3. Enter a first name, a last name, and a username. Use an email
      address as the username.
   4. Select **I will set password**, but don't select the **User must
      change password on first login** option.
   5. Select **Save**.

   `create_user` reads the `name` claim. Okta includes that claim when
   the profile has a first name and a last name and the app requests the
   `profile` scope. The first sign-in fails without it.

   If you did not allow everyone in the org to access the app, select
   the user you just created, select the **Assign Application** tab,
   select **Assign** next to your application name, and then select
   **Save and Go Back**.

   Setting a password as the administrator keeps testing quick, but do
   not carry this practice into production.

6. **Configure and authorize the Box application**

   1. Go to the [Box Developer Console](https://app.box.com/developers/console).
   2. Select **New App**.
   3. Enter the app name.
   4. Select **Server** as the application type and **Client Credentials
      Grant (CCG)** as the authentication method.
   5. Select **Create**.
   6. In **App Access Level**, select **App Access Only**.
   7. In **Administrative Actions**, enable **Manage Users**.
   8. In **Additional Configuration**, enable **Generate user access
      tokens**.
   9. Select **Save**.

   To reuse an existing Client Credentials Grant application, confirm
   those same settings on its **Configuration** page.

   **Generate user access tokens** lets this client secret mint a token
   for a user. That stays limited to App Users the app created while
   **App Access Level** is **App Access Only**. If you switch the app to
   **App + Enterprise Access**, the same client secret can act as
   managed users in the enterprise. Leave the access level on **App
   Access Only**. Do not enable **Read and write all files** for this
   demo.

   A new application cannot call the Box API until an enterprise admin
   authorizes it. Follow
   [platform app approval](https://developer.box.com/guides/authorization/platform-app-approval).
   After you change scopes or advanced features, reauthorize the app so
   the change takes effect.

   ```bash
   cp .env.example .env
   ```

   Copy the client ID and client secret from **App Details**, and the
   enterprise ID from **Properties**, into `BOX_CLIENT_ID`,
   `BOX_CLIENT_SECRET`, and `BOX_ENTERPRISE_ID` in `.env`. Viewing the
   client secret requires two-factor authentication.
   `FLASK_SECRET_KEY` signs Flask session cookies — any long random
   string works. Generate one with:

   ```bash
   python3 -c "import secrets; print(secrets.token_urlsafe(32))"
   ```

   ```bash
   FLASK_SECRET_KEY=a-long-random-string-for-session-signing
   BOX_CLIENT_ID=YOUR_BOX_CLIENT_ID
   BOX_CLIENT_SECRET=YOUR_BOX_CLIENT_SECRET
   BOX_ENTERPRISE_ID=YOUR_BOX_ENTERPRISE_ID
   OKTA_USER_ID=
   OKTA_USER_NAME=
   ```

   Leave `OKTA_USER_ID` and `OKTA_USER_NAME` empty unless you use the
   seed script. Only that script reads them.

   > **Never commit `.env`.** It is already in `.gitignore`.

7. **Create the App User before first sign-in (optional)**

   Skip this step to let the app create the Box user on the first
   sign-in. To create that App User before you start Flask, set
   `OKTA_USER_ID` and `OKTA_USER_NAME` in `.env`. `OKTA_USER_ID` is the
   Okta user ID, which this app stores as the `sub` claim. In the Okta
   Admin Console, open the person under **Directory** > **People**. The
   user ID is the `00u` value in the page URL. `OKTA_USER_NAME` is the
   name stored on the Box user.

   `seed.py` authenticates as your application's service account, the
   same way `server.py` does. That account only creates the App User.
   You do not add it as a collaborator on the user's content. The
   script:

   - Reuses the App User whose `external_app_user_id` equals
     `OKTA_USER_ID`, or creates one.
   - Stops when more than one Box user has that Okta ID.

   It needs the **Manage Users** scope from step 6. Leave **App Access
   Only** as it is. This script creates an App User, so it does not
   need **App + Enterprise Access**. The script finds the existing App
   User by Okta ID, so you can run it again safely.

## Run

With the virtual environment still active, start from your application
directory. `python -m flask` uses the venv's Python, so the `flask`
executable does not need to be on your `PATH`. If you set
`OKTA_USER_ID`, run the seed script, then Flask:

```bash
source .venv/bin/activate
python3 seed.py
python -m flask --app server.py run
```

When `OKTA_USER_ID` is empty, skip `seed.py`. The app creates the Box
user on the first sign-in:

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
sign-in, when you skipped the seed script, no Box user carries that
Okta ID yet, so the app creates one and then calls Box as that user.
The browser displays both lines:

```text
New user created: Test User
Hello Test User
```

If you ran `seed.py` first, the App User already exists, so the
browser displays only `Hello`.

If **Generate user access tokens** is off, or the app was not
reauthorized after you enabled it, this first response fails. If the
call as that user fails, the request errors and the browser does not
show `New user created`. The Box user from that request can already
exist.

Reload the page. The lookup finds the Box user, the app acts as them
again, and the browser displays:

```text
Hello Test User
```

Seeing `Hello` confirms the whole chain: Okta authenticated the person,
Box resolved them to an App User, and the app called the Box API with a
token scoped to that user.

To see the sign-in form again, open `http://127.0.0.1:5000/sign-out`.
That ends the Flask session and the Okta session, then returns to
`http://127.0.0.1:5000/`. Opening `/logout` only clears the Flask
cookie, and Okta signs you back in without the form.

Keep the app on port **5000** unless you also change Okta's redirect
URIs. If you see `Address already in use`, stop the other process or
turn off AirPlay Receiver (see Troubleshooting). To use another port,
run `flask run --port 5001`, then change the port in both Okta redirect
URIs and in `post_logout_redirect_uri` in `server.py`.

While you test, complete the first sign-in once, from one browser.

## How the code works

1. A visitor requests `/` and is redirected to `/box_auth`.
2. `@oidc.require_login` sends anyone who is not signed in to Okta. The
   `openid profile` scopes return the permanent `sub` ID and the `name`
   claim.
3. `Box.validate_user` searches enterprise users for
   `external_app_user_id` equal to that `sub`. It treats a missing
   `entries` list as empty (`users.entries or []`). If more than one
   user matches, it stops instead of picking one.
4. If no match exists, `create_user` provisions an App User
   (`is_platform_access_only=True`) and stamps the same `sub` onto it.
   The same request then calls `authenticate_as_user`. Both lines are
   one `text/plain` response, so the browser keeps the line break. If
   the call as that user fails, the request errors and the browser does
   not show `New user created`.
5. If a user exists, `authenticate_as_user` requests a
   [user-scoped CCG token](https://developer.box.com/guides/authentication/client-credentials)
   with `with_user_subject` and calls `users.get_user_me()`.
6. `/sign-out` reads `id_token` from the Okta token response in the
   Flask session, clears that session, then sends the browser to Okta's
   `end_session_endpoint` with `id_token_hint`.

`is_platform_access_only=True` is the flag that creates an App User.
Keep `authenticate_as_user` indented at the same level as
`create_user`. A method at the left margin is not part of the class,
and the next request returns an internal server error because
`validate_user` cannot call it.

## Security notes

- Keep the Box client secret, Okta client secret, and Flask session key
  server-side. Do not commit `.env` or `client_secrets.json`.
- Leave **App Access Level** on **App Access Only**. With **Generate
  user access tokens**, **App + Enterprise Access** lets the client
  secret act as managed users.
- Serve the app over HTTPS anywhere other than your own machine, and
  update **Sign-in redirect URIs** and **Sign-out redirect URIs** to
  the `https://` address at the same time.

## Troubleshooting

| Symptom | Fix |
| --- | --- |
| Okta rejects the sign-in or redirects to an error page | Compare **Sign-in redirect URIs** with `http://127.0.0.1:5000/authorize`. Confirm **Authorization Code** is a selected grant type. Confirm the person is assigned to the app, or that everyone in the org can access it. |
| Okta signs the user in but denies access to the app | Assign the test user on the **Assignments** tab, or set **Controlled access** to **Allow everyone in your organization to access**. |
| The connector cannot reach the Okta endpoints | Open `{issuer}/.well-known/openid-configuration`. It has to return JSON. After you edit `client_secrets.json`, restart Flask. |
| The Box user is created with a missing or wrong name | Give the test user a first and last name, confirm `OIDC_SCOPES` is `'openid profile'`, then open `/sign-out` and sign in again. |
| Sign-out does not display the Okta form | Open `/sign-out`, not `/logout`. `/logout` only clears the Flask cookie. `http://127.0.0.1:5000/` has to be listed under **Sign-out redirect URIs**. |
| Box rejects the user search or user creation | An admin has not authorized the app, or **Manage Users** is off. Authorize the app, or enable the scope and [reauthorize](https://developer.box.com/guides/authorization/platform-app-approval). |
| `invalid_grant` / Box client cannot authenticate | Confirm `BOX_CLIENT_ID`, `BOX_CLIENT_SECRET`, and `BOX_ENTERPRISE_ID` in `.env` match **App Details** and **Properties** on the **Configuration** tab. |
| A new Box user is created on every sign-in | Confirm `create_user` sets `external_app_user_id` to the `sub` claim and that `validate_user` searches for that same value. |
| More than one Box user is bound to this Okta ID | Two sign-ins created two Box users with the same Okta ID. Delete the extra App User in the Box Admin Console, then sign in once. |
| Acting as the user fails, even though the user exists | Enable **Generate user access tokens**, save, then reauthorize the app. If that call fails, the browser shows an error. The Box user can already exist, so the next sign-in looks that user up and calls Box as them. |
| `Set OKTA_USER_ID and OKTA_USER_NAME in .env before you run seed.py.` | Fill those two fields in `.env`. `OKTA_USER_ID` is the `00u` value in the person's Okta URL. Leave them empty and skip `seed.py` to create the user on first sign-in. |
| `KeyError: 'FLASK_SECRET_KEY'` / missing Box env vars | Copy `.env.example` to `.env` and fill in your Flask session key and Box credentials. |
| `env: flask: No such file or directory` | Activate the venv (`source .venv/bin/activate`) and run `python -m flask --app server.py run`. |
| `Address already in use` / port 5000 / `403 Forbidden` | On macOS 12 and later, AirPlay Receiver listens on port 5000. Turn it off in **System Settings** > **General** > **AirDrop & Handoff**, or stop the other process (`lsof -nP -iTCP:5000 -sTCP:LISTEN`). To use another port, run `flask run --port 5001`, then change the port in both Okta redirect URIs and in `post_logout_redirect_uri` in `server.py`. |
| `JSONDecodeError: Extra data` | `client_secrets.json` must be a single JSON object (one `{` … `}`). |

## Scaling to production

- This sample already reads the Flask session key and the Box
  credentials from `.env`. In production, load those values from a
  secrets manager and generate the session key randomly per deployment.
  `flask-oidc` still reads the Okta client secret from
  `client_secrets.json`, so supply that file from the secrets manager
  at startup.
- Serve the app over HTTPS anywhere other than your own machine. Update
  **Sign-in redirect URIs** and **Sign-out redirect URIs** to the
  `https://` address at the same time, since Okta matches them exactly.
- The sample searches, and if it finds nobody, it creates a user.
  Nothing in that sequence stops a second request from creating another
  user with the same Okta ID. In production, create the user in one
  place, search again, and stop when the lookup returns more than one
  user.
- Each page view calls `GET /2.0/users` with that Okta ID. Resolve the
  Box user once per session and cache the ID, so the lookup runs only
  when a person signs in for the first time.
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
