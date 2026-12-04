"""Generate local-only credentials without printing them."""

import secrets
from pathlib import Path


def configure():
    env = Path(".env")
    if not env.exists():
        env.write_text(
            f"JWT_SECRET={secrets.token_urlsafe(48)}\nDEMO_PASSWORD={secrets.token_urlsafe(18)}\nPOSTGRES_PASSWORD={secrets.token_urlsafe(24)}\nLLM_PROVIDER=deterministic\nEMBEDDING_PROVIDER=hash\n",
            encoding="utf-8",
        )
    if "READONLY_PASSWORD=" not in env.read_text(encoding="utf-8"):
        with env.open("a", encoding="utf-8") as file:
            file.write(f"READONLY_PASSWORD={secrets.token_urlsafe(24)}\n")


if __name__ == "__main__":
    configure()
    print("Local configuration ready in .env; no secrets printed.")
