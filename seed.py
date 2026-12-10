import sys

from box_sdk_gen import BoxClient, BoxCCGAuth, CCGConfig

import config

SPACE = 1073741824  # ~1 GB


def get_box_client() -> BoxClient:
    ccg_config = CCGConfig(
        client_id=config.box_client_id,
        client_secret=config.box_client_secret,
        enterprise_id=config.box_enterprise_id,
    )
    return BoxClient(auth=BoxCCGAuth(config=ccg_config))


def main() -> None:
    okta_user_id = getattr(config, "okta_user_id", "") or ""
    okta_user_name = getattr(config, "okta_user_name", "") or ""
    if not okta_user_id or not okta_user_name:
        sys.exit("Set okta_user_id and okta_user_name in config.py before you run seed.py.")

    client = get_box_client()
    users = client.users.get_users(external_app_user_id=okta_user_id)
    entries = users.entries or []
    if len(entries) > 1:
        sys.exit("More than one Box user is bound to this Okta ID.")
    if entries:
        user = entries[0]
        print(f"Using existing App User: {user.name} (ID: {user.id})")
    else:
        user = client.users.create_user(
            okta_user_name,
            is_platform_access_only=True,
            space_amount=SPACE,
            external_app_user_id=okta_user_id,
        )
        print(f"Created App User: {user.name} (ID: {user.id})")

    print("Next, run: env FLASK_APP=server.py flask run")


if __name__ == "__main__":
    main()
