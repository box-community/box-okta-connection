import os
import sys

from dotenv import load_dotenv
from box_sdk_gen import BoxClient, BoxCCGAuth, CCGConfig

load_dotenv()

SPACE = 1073741824  # ~1 GB


def get_box_client() -> BoxClient:
    ccg_config = CCGConfig(
        client_id=os.environ['BOX_CLIENT_ID'],
        client_secret=os.environ['BOX_CLIENT_SECRET'],
        enterprise_id=os.environ['BOX_ENTERPRISE_ID'],
    )
    return BoxClient(auth=BoxCCGAuth(config=ccg_config))


def main() -> None:
    okta_user_id = os.environ.get("OKTA_USER_ID", "")
    okta_user_name = os.environ.get("OKTA_USER_NAME", "")
    if not okta_user_id or not okta_user_name:
        sys.exit("Set OKTA_USER_ID and OKTA_USER_NAME in .env before you run seed.py.")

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
