from fastapi.testclient import TestClient
from main import app  # Импортируем ваш объект FastAPI

client = TestClient(app)

# 1. Положительный тест
def test_b2c_summary_good_response():
    response = client.get("/api/sla/b2c/summary?date_from=2025-12-11&date_to=2025-12-15")
    assert response.status_code == 200

# 2. Тест на ошибку валидации (Pydantic)
def test_b2c_summary_valid_error():
    response = client.get("/api/sla/b2c/summary?date_from=202-11&date_to=2025-")
    assert response.status_code == 422

def test_b2c_summary_date_to_less_date_to():
    response = client.get("/api/sla/b2c/summary?date_from=2025-12-11&date_to=2024-12-15")
    assert response.status_code == 400