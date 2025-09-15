# test_deployment.py
import subprocess
import requests
import time
import sys
import os


def start_backend():
    """Start FastAPI backend"""
    backend_process = subprocess.Popen(
        ["uvicorn", "main:app", "--host", "0.0.0.0", "--port", "8000"], cwd="./backend"
    )
    return backend_process


def wait_for_backend(max_retries=30):
    """Wait for backend to be ready"""
    for i in range(max_retries):
        try:
            response = requests.get("http://localhost:8000/health")
            if response.status_code == 200:
                print("✅ Backend is ready!")
                return True
        except requests.exceptions.ConnectionError:
            print(f"⏳ Waiting for backend... ({i+1}/{max_retries})")
            time.sleep(1)
    return False


def start_frontend():
    """Start frontend"""
    frontend_process = subprocess.Popen(["npm", "start"], cwd="./frontend")
    return frontend_process


def run_tests():
    """Run your actual tests"""
    # Example: run pytest for API tests
    result = subprocess.run(["pytest", "tests/"], cwd="./backend")
    return result.returncode == 0


def main():
    backend_process = None
    frontend_process = None

    try:
        # Start backend
        print("🚀 Starting backend...")
        backend_process = start_backend()

        # Wait for backend to be ready
        if not wait_for_backend():
            print("❌ Backend failed to start")
            sys.exit(1)

        # Start frontend
        print("🚀 Starting frontend...")
        frontend_process = start_frontend()
        time.sleep(5)  # Give frontend time to start

        # Run tests
        print("🧪 Running tests...")
        if run_tests():
            print("✅ All tests passed!")
        else:
            print("❌ Tests failed!")
            sys.exit(1)

    finally:
        # Cleanup
        if backend_process:
            backend_process.terminate()
        if frontend_process:
            frontend_process.terminate()
        print("🧹 Cleanup completed")


if __name__ == "__main__":
    main()
