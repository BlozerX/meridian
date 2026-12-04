"""Create ignored local secrets, migrate, and seed an empty warehouse."""

from pathlib import Path


def main():
    from scripts.configure import configure

    configure()
    from alembic.config import Config
    from alembic import command

    command.upgrade(Config("alembic.ini"), "head")
    from scripts.database_security import provision_reader

    provision_reader()
    from sqlalchemy import func, select
    from apps.api.models import Sale, Session
    from pipelines.generate import generate, seed_users
    from pipelines.documents import seed_documents
    import json

    with Session() as session:
        if not session.scalar(select(func.count()).select_from(Sale)):
            truth = generate(session)
            path = Path("data/generated")
            path.mkdir(parents=True, exist_ok=True)
            (path / "ground_truth.json").write_text(json.dumps(truth, indent=2))
        seed_users(session)
        seed_documents(session)
    print("Meridian initialized. Read the ignored .env file for DEMO_PASSWORD. No secrets printed.")


if __name__ == "__main__":
    main()
