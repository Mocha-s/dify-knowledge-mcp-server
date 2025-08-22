"""
Test Runner Script
Convenience script to run the comprehensive test suite with different configurations
"""
import pytest
import sys
import os
from pathlib import Path


def main():
    """Main test runner function"""
    # Get the project root directory
    project_root = Path(__file__).parent.parent
    test_dir = project_root / "tests"
    
    # Default pytest arguments
    default_args = [
        str(test_dir),
        "-v",  # Verbose output
        "--tb=short",  # Short traceback format
        "--strict-markers",  # Strict marker validation
        "--disable-warnings",  # Disable warnings for cleaner output
    ]
    
    # Parse command line arguments
    if len(sys.argv) > 1:
        command = sys.argv[1]
        
        if command == "unit":
            # Run only unit tests
            args = default_args + ["-m", "unit"]
            print("Running unit tests...")
            
        elif command == "integration":
            # Run integration tests
            args = default_args + ["-m", "integration", "--run-integration"]
            print("Running integration tests...")
            
        elif command == "compliance":
            # Run MCP compliance tests
            args = default_args + [str(test_dir / "test_mcp_compliance.py")]
            print("Running MCP protocol compliance tests...")
            
        elif command == "error-handling":
            # Run error handling tests
            args = default_args + [str(test_dir / "test_error_handling.py")]
            print("Running error handling tests...")
            
        elif command == "config":
            # Run configuration tests
            args = default_args + [str(test_dir / "test_configuration.py")]
            print("Running configuration tests...")
            
        elif command == "api-client":
            # Run API client tests
            args = default_args + [str(test_dir / "test_dify_api_client.py")]
            print("Running API client tests...")
            
        elif command == "services":
            # Run service tests
            args = default_args + [str(test_dir / "test_services.py")]
            print("Running service tests...")
            
        elif command == "fast":
            # Run tests quickly (skip slow tests)
            args = default_args + ["--skip-slow"]
            print("Running fast test suite (skipping slow tests)...")
            
        elif command == "coverage":
            # Run tests with coverage reporting
            args = default_args + [
                "--cov=src",
                "--cov-report=html",
                "--cov-report=term-missing",
                "--cov-fail-under=70"
            ]
            print("Running tests with coverage reporting...")
            
        elif command == "critical":
            # Run only critical path tests
            args = default_args + [
                str(test_dir / "test_mcp_compliance.py"),
                str(test_dir / "test_dify_api_client.py"),
                str(test_dir / "test_services.py::TestDifyListDefaultStrategy::test_execute_success"),
                str(test_dir / "test_integration.py::TestEndToEndToolExecution::test_list_knowledge_bases_complete_workflow")
            ]
            print("Running critical path tests...")
            
        elif command == "help":
            print_help()
            return 0
            
        else:
            print(f"Unknown command: {command}")
            print_help()
            return 1
    else:
        # Run all tests by default
        args = default_args
        print("Running full test suite...")
    
    # Add environment setup
    os.environ.setdefault("PYTHONPATH", str(project_root))
    
    # Run pytest with the specified arguments
    exit_code = pytest.main(args)
    
    # Print summary
    if exit_code == 0:
        print("\n✅ All tests passed!")
    else:
        print(f"\n❌ Tests failed with exit code: {exit_code}")
    
    return exit_code


def print_help():
    """Print help information"""
    help_text = """
Dify Knowledge MCP Server Test Runner

Usage: python run_tests.py [COMMAND]

Commands:
  unit                Run unit tests only
  integration         Run integration tests only  
  compliance          Run MCP protocol compliance tests
  error-handling      Run error handling and retry tests
  config              Run configuration and environment tests
  api-client          Run API client tests
  services            Run service layer tests
  fast                Run tests quickly (skip slow tests)
  coverage            Run tests with coverage reporting
  critical            Run critical path tests only
  help                Show this help message

Examples:
  python run_tests.py                    # Run all tests
  python run_tests.py unit               # Run unit tests only
  python run_tests.py integration        # Run integration tests
  python run_tests.py coverage           # Run with coverage
  python run_tests.py fast               # Quick test run

Environment Variables:
  DIFY_API_KEY        Test API key (required for some tests)
  DIFY_API_BASE_URL   Test API base URL
  DIFY_TIMEOUT        Test timeout in seconds
  DIFY_MAX_RETRIES    Test max retry count

Test Markers:
  @pytest.mark.unit           Unit test
  @pytest.mark.integration    Integration test  
  @pytest.mark.slow           Slow running test
  @pytest.mark.asyncio        Async test

Directory Structure:
  tests/
  ├── test_dify_api_client.py     # API client unit tests
  ├── test_services.py            # Service layer unit tests
  ├── test_mcp_compliance.py      # MCP protocol compliance tests
  ├── test_error_handling.py      # Error handling and retry tests
  ├── test_configuration.py       # Configuration and environment tests
  ├── test_integration.py         # End-to-end integration tests
  ├── conftest.py                 # Pytest configuration and fixtures
  └── run_tests.py               # This test runner script

For more information about pytest options, run: pytest --help
"""
    print(help_text.strip())


if __name__ == "__main__":
    sys.exit(main())