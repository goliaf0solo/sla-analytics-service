from sqlmodel import create_engine, Session, text
import os
from dotenv import load_dotenv

load_dotenv()

DB_URL = f"postgresql://{os.getenv("DB_USER", "postgres")}:{os.getenv("DB_PASS", "")}@{os.getenv("DB_HOST", "localhost")}:{int(os.getenv("DB_PORT", 5432))}/{os.getenv("DB_NAME", "test_base")}"
engine = create_engine(DB_URL, echo=True)
def get_session():
    with Session(engine) as session:
        yield session


