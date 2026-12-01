import os
import tempfile

os.environ["DATABASE_URL"] = "sqlite://"
os.environ["SECRET_KEY"] = "test-secret-key-that-is-long-enough"
os.environ["TASK_ALWAYS_EAGER"] = "true"
os.environ["PRIVATE_STORAGE_ROOT"] = tempfile.mkdtemp(prefix="hireflow-test-storage-")
os.environ["EMBEDDING_PROVIDER"] = "hash"

import pymupdf
import pytest
from docx import Document
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.pool import StaticPool

from backend.app.db.session import Base, get_db
from backend.app.main import app

engine = create_engine(
    "sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool
)
TestingSession = sessionmaker(bind=engine, autoflush=False, expire_on_commit=False)


@pytest.fixture(autouse=True)
def database():
    Base.metadata.create_all(engine)
    yield
    Base.metadata.drop_all(engine)


@pytest.fixture
def db() -> Session:
    with TestingSession() as session:
        yield session


@pytest.fixture
def client() -> TestClient:
    def override_db():
        with TestingSession() as session:
            yield session

    app.dependency_overrides[get_db] = override_db
    with TestClient(app) as test_client:
        yield test_client
    app.dependency_overrides.clear()


@pytest.fixture
def registered_client(client: TestClient) -> tuple[TestClient, dict[str, str]]:
    response = client.post(
        "/api/v1/auth/register",
        json={
            "email": "owner@example.com",
            "password": "correct-horse-battery-staple",
            "full_name": "Avery Recruiter",
            "organization_name": "Acme Hiring",
        },
    )
    token = response.json()["access_token"]
    return client, {"Authorization": f"Bearer {token}"}


@pytest.fixture
def synthetic_pdf() -> bytes:
    document = pymupdf.open()
    first = document.new_page()
    first.insert_text(
        (72, 72),
        "Alex Morgan\nalex@example.com\n+91 98765 43210\n\nSkills\nPython, FastAPI, PostgreSQL",
    )
    second = document.new_page()
    second.insert_text(
        (72, 72),
        "Experience\nSenior Engineer | Northstar Labs | 2021-2025\n\n"
        "Education\nB.Tech Computer Science | Sample University\n\n"
        "Projects\nEvidence Pipeline | Built traceable extraction workflows",
    )
    content = document.tobytes()
    document.close()
    return content


@pytest.fixture
def synthetic_docx() -> bytes:
    import io

    document = Document()
    document.add_heading("Jamie Rivera", level=1)
    document.add_paragraph("jamie@example.com")
    document.add_heading("Skills", level=2)
    document.add_paragraph("Python, SQL, React")
    document.add_heading("Experience", level=2)
    document.add_paragraph("Software Engineer | Example Systems | 2022-2026")
    document.add_heading("Education", level=2)
    document.add_paragraph("B.Sc. Computer Science | Example University")
    stream = io.BytesIO()
    document.save(stream)
    return stream.getvalue()

