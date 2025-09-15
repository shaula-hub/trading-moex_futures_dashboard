import pytest
import requests
from config import Config

config = Config()


class TestIntegration:
    def test_full_stack_communication(self):
        """Test that frontend can communicate with backend"""
        # Test backend first
        backend_response = requests.get(
            f"{config.BACKEND_URL}{config.BACKEND_HEALTH_ENDPOINT}"
        )
        assert backend_response.status_code == 200

        # Test frontend accessibility
        try:
            frontend_response = requests.get(config.FRONTEND_URL, timeout=5)
            assert frontend_response.status_code == 200
        except requests.exceptions.ConnectionError:
            pytest.skip("Frontend not running, skipping frontend test")

    # Add more integration tests
