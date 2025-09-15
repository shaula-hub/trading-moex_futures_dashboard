import os
from pathlib import Path


class Config:
    # Paths (relative to the testing directory)
    PROJECT_ROOT = Path(__file__).parent.parent
    BACKEND_DIR = PROJECT_ROOT / "backend"
    FRONTEND_DIR = PROJECT_ROOT / "frontend"

    # Backend settings
    BACKEND_HOST = "localhost"
    BACKEND_PORT = 8000
    BACKEND_URL = f"http://{BACKEND_HOST}:{BACKEND_PORT}"
    BACKEND_HEALTH_ENDPOINT = "/health"  # Adjust to your health endpoint

    # Frontend settings
    FRONTEND_HOST = "localhost"
    FRONTEND_PORT = 3000
    FRONTEND_URL = f"http://{FRONTEND_HOST}:{FRONTEND_PORT}"

    # Startup timeouts (seconds)
    BACKEND_STARTUP_TIMEOUT = 30
    FRONTEND_STARTUP_TIMEOUT = 60

    # Commands
    BACKEND_START_CMD = [
        "uvicorn",
        "main:app",
        "--host",
        BACKEND_HOST,
        "--port",
        str(BACKEND_PORT),
    ]
    FRONTEND_START_CMD = ["npm", "start"]  # or ["yarn", "start"]

    # Test settings
    TESTS_DIR = Path(__file__).parent / "tests"
    TEST_REPORT_FILE = Path(__file__).parent / "test_report.html"
