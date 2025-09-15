import pytest
import requests
from config import Config

config = Config()


class TestAPI:
    def test_health_endpoint(self):
        """Test that the health endpoint is working"""
        response = requests.get(f"{config.BACKEND_URL}{config.BACKEND_HEALTH_ENDPOINT}")
        assert response.status_code == 200
        # Add more assertions based on your health endpoint response

    def test_backend_is_running(self):
        """Test that backend is accessible"""
        try:
            response = requests.get(config.BACKEND_URL, timeout=5)
            # Should get some response (even 404 is fine, means server is running)
            assert response.status_code in [200, 404, 422]  # Common FastAPI responses
        except requests.exceptions.ConnectionError:
            pytest.fail("Backend server is not accessible")

    # Add more API tests based on your endpoints
    # def test_create_user(self):
    #     response = requests.post(f"{config.BACKEND_URL}/users", json={"name": "Test User"})
    #     assert response.status_code == 201
