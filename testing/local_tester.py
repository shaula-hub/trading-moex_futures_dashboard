#!/usr/bin/env python3
import subprocess
import requests
import time
import sys
import os
import psutil
import signal
from pathlib import Path
from colorama import init, Fore, Style
from config import Config

# Initialize colorama for cross-platform colored output
init()


class LocalTester:
    def __init__(self):
        self.config = Config()
        self.backend_process = None
        self.frontend_process = None
        self.processes_to_cleanup = []

    def print_status(self, message, status_type="INFO"):
        colors = {
            "INFO": Fore.CYAN,
            "SUCCESS": Fore.GREEN,
            "ERROR": Fore.RED,
            "WARNING": Fore.YELLOW,
        }
        color = colors.get(status_type, Fore.WHITE)
        print(f"{color}[{status_type}] {message}{Style.RESET_ALL}")

    def check_port_available(self, port):
        """Check if a port is available"""
        for conn in psutil.net_connections():
            if conn.laddr.port == port and conn.status == "LISTEN":
                return False
        return True

    def kill_process_on_port(self, port):
        """Kill any process using the specified port"""
        for conn in psutil.net_connections():
            if conn.laddr.port == port and conn.status == "LISTEN":
                try:
                    process = psutil.Process(conn.pid)
                    process.terminate()
                    process.wait(timeout=5)
                    self.print_status(f"Killed process on port {port}", "WARNING")
                    return True
                except (psutil.NoSuchProcess, psutil.TimeoutExpired):
                    pass
        return False

    def start_backend(self):
        """Start the FastAPI backend"""
        self.print_status("Starting backend server...")

        # Check if backend directory exists
        if not self.config.BACKEND_DIR.exists():
            self.print_status(
                f"Backend directory not found: {self.config.BACKEND_DIR}", "ERROR"
            )
            return False

        # Check if port is available
        if not self.check_port_available(self.config.BACKEND_PORT):
            self.print_status(
                f"Port {self.config.BACKEND_PORT} is in use. Attempting to kill process...",
                "WARNING",
            )
            self.kill_process_on_port(self.config.BACKEND_PORT)
            time.sleep(2)

        try:
            self.backend_process = subprocess.Popen(
                self.config.BACKEND_START_CMD,
                cwd=self.config.BACKEND_DIR,
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                text=True,
            )
            self.processes_to_cleanup.append(self.backend_process)
            self.print_status(
                f"Backend process started with PID: {self.backend_process.pid}"
            )
            return True
        except FileNotFoundError:
            self.print_status("uvicorn not found. Make sure it's installed.", "ERROR")
            return False
        except Exception as e:
            self.print_status(f"Failed to start backend: {e}", "ERROR")
            return False

    def wait_for_backend(self):
        """Wait for backend to be ready"""
        self.print_status("Waiting for backend to be ready...")

        for i in range(self.config.BACKEND_STARTUP_TIMEOUT):
            try:
                # Try to connect to health endpoint
                response = requests.get(
                    f"{self.config.BACKEND_URL}{self.config.BACKEND_HEALTH_ENDPOINT}",
                    timeout=2,
                )
                if response.status_code == 200:
                    self.print_status("Backend is ready! ✅", "SUCCESS")
                    return True
            except requests.exceptions.RequestException:
                pass

            # Check if process is still running
            if self.backend_process and self.backend_process.poll() is not None:
                self.print_status("Backend process died!", "ERROR")
                return False

            self.print_status(
                f"Waiting for backend... ({i+1}/{self.config.BACKEND_STARTUP_TIMEOUT})"
            )
            time.sleep(1)

        self.print_status("Backend failed to start within timeout period", "ERROR")
        return False

    def start_frontend(self):
        """Start the frontend server"""
        self.print_status("Starting frontend server...")

        # Check if frontend directory exists
        if not self.config.FRONTEND_DIR.exists():
            self.print_status(
                f"Frontend directory not found: {self.config.FRONTEND_DIR}", "ERROR"
            )
            return False

        # Check if package.json exists
        if not (self.config.FRONTEND_DIR / "package.json").exists():
            self.print_status("package.json not found in frontend directory", "ERROR")
            return False

        # Check if port is available
        if not self.check_port_available(self.config.FRONTEND_PORT):
            self.print_status(
                f"Port {self.config.FRONTEND_PORT} is in use. Attempting to kill process...",
                "WARNING",
            )
            self.kill_process_on_port(self.config.FRONTEND_PORT)
            time.sleep(2)

        try:
            # Set environment variable to avoid browser opening
            env = os.environ.copy()
            env["BROWSER"] = "none"

            self.frontend_process = subprocess.Popen(
                self.config.FRONTEND_START_CMD,
                cwd=self.config.FRONTEND_DIR,
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                text=True,
                env=env,
            )
            self.processes_to_cleanup.append(self.frontend_process)
            self.print_status(
                f"Frontend process started with PID: {self.frontend_process.pid}"
            )
            return True
        except FileNotFoundError:
            self.print_status("npm not found. Make sure Node.js is installed.", "ERROR")
            return False
        except Exception as e:
            self.print_status(f"Failed to start frontend: {e}", "ERROR")
            return False

    def wait_for_frontend(self):
        """Wait for frontend to be ready"""
        self.print_status("Waiting for frontend to be ready...")

        for i in range(self.config.FRONTEND_STARTUP_TIMEOUT):
            try:
                response = requests.get(self.config.FRONTEND_URL, timeout=2)
                if response.status_code == 200:
                    self.print_status("Frontend is ready! ✅", "SUCCESS")
                    return True
            except requests.exceptions.RequestException:
                pass

            # Check if process is still running
            if self.frontend_process and self.frontend_process.poll() is not None:
                self.print_status("Frontend process died!", "ERROR")
                return False

            if i % 5 == 0:  # Print less frequently for frontend
                self.print_status(
                    f"Waiting for frontend... ({i+1}/{self.config.FRONTEND_STARTUP_TIMEOUT})"
                )
            time.sleep(1)

        self.print_status("Frontend failed to start within timeout period", "ERROR")
        return False

    def run_tests(self):
        """Run the test suite"""
        self.print_status("Running test suite...")

        if not self.config.TESTS_DIR.exists():
            self.print_status("Tests directory not found. Skipping tests.", "WARNING")
            return True

        try:
            # Run pytest with HTML report
            result = subprocess.run(
                [
                    "pytest",
                    str(self.config.TESTS_DIR),
                    "-v",
                    "--html",
                    str(self.config.TEST_REPORT_FILE),
                    "--self-contained-html",
                ],
                capture_output=True,
                text=True,
            )

            if result.returncode == 0:
                self.print_status("All tests passed! ✅", "SUCCESS")
                self.print_status(
                    f"Test report generated: {self.config.TEST_REPORT_FILE}"
                )
                return True
            else:
                self.print_status("Some tests failed! ❌", "ERROR")
                print(result.stdout)
                print(result.stderr)
                return False

        except FileNotFoundError:
            self.print_status("pytest not found. Make sure it's installed.", "ERROR")
            return False

    def cleanup(self):
        """Clean up all processes"""
        self.print_status("Cleaning up processes...")

        for process in self.processes_to_cleanup:
            if process and process.poll() is None:
                try:
                    # Send SIGTERM first
                    process.terminate()
                    try:
                        process.wait(timeout=5)
                    except subprocess.TimeoutExpired:
                        # Force kill if SIGTERM didn't work
                        process.kill()
                        process.wait()
                    self.print_status(f"Process {process.pid} terminated")
                except Exception as e:
                    self.print_status(f"Error terminating process: {e}", "ERROR")

    def run_full_test_suite(self):
        """Run the complete testing process"""
        success = True

        try:
            # Start backend
            if not self.start_backend():
                return False

            if not self.wait_for_backend():
                return False

            # Start frontend (optional)
            if self.config.FRONTEND_DIR.exists():
                if not self.start_frontend():
                    success = False
                elif not self.wait_for_frontend():
                    success = False
            else:
                self.print_status(
                    "Frontend directory not found. Skipping frontend startup.",
                    "WARNING",
                )

            # Run tests
            if not self.run_tests():
                success = False

            if success:
                self.print_status(
                    "🎉 All systems started and tests completed successfully!",
                    "SUCCESS",
                )
                self.print_status(f"Backend: {self.config.BACKEND_URL}")
                if self.config.FRONTEND_DIR.exists():
                    self.print_status(f"Frontend: {self.config.FRONTEND_URL}")
                self.print_status("Press Ctrl+C to stop all services")

                # Keep services running until user interrupts
                try:
                    while True:
                        time.sleep(1)
                except KeyboardInterrupt:
                    self.print_status("Received interrupt signal")

        except KeyboardInterrupt:
            self.print_status("Received interrupt signal")
        except Exception as e:
            self.print_status(f"Unexpected error: {e}", "ERROR")
            success = False
        finally:
            self.cleanup()

        return success


def main():
    tester = LocalTester()

    # Set up signal handlers for graceful shutdown
    def signal_handler(signum, frame):
        tester.print_status("Received shutdown signal")
        tester.cleanup()
        sys.exit(0)

    signal.signal(signal.SIGINT, signal_handler)
    signal.signal(signal.SIGTERM, signal_handler)

    success = tester.run_full_test_suite()
    sys.exit(0 if success else 1)


if __name__ == "__main__":
    main()
