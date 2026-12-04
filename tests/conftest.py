import os

os.environ["JWT_SECRET"] = "test-secret-that-is-at-least-32-characters-long"
os.environ["DEMO_PASSWORD"] = "testing-password-only"

import pytest
from sqlalchemy.orm import sessionmaker
from apps.api.models import Base, make_engine
from pipelines.generate import generate, seed_users
from pipelines.documents import seed_documents


@pytest.fixture(scope="session")
def factory(tmp_path_factory):
    engine = make_engine("sqlite:///" + str(tmp_path_factory.mktemp("db") / "test.db"))
    Base.metadata.create_all(engine)
    factory = sessionmaker(engine, expire_on_commit=False)
    with factory() as session:
        generate(session, "test")
        seed_users(session)
        seed_documents(session)
    return factory


@pytest.fixture
def session(factory):
    with factory() as session:
        yield session


@pytest.fixture
def executive():
    from apps.api.security import Principal

    return Principal("executive", "executive", None, "executive")


@pytest.fixture
def south():
    from apps.api.security import Principal

    return Principal("south", "regional", "South India", "operations")
