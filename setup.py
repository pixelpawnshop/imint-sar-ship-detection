"""
SAR Ship Detection System - Startup Script

This script helps you get started with the ship detection system.
"""
import sys
import subprocess
from pathlib import Path


def check_python_version():
    """Check Python version."""
    version = sys.version_info
    print(f"Python version: {version.major}.{version.minor}.{version.micro}")
    
    if version.major < 3 or (version.major == 3 and version.minor < 9):
        print("❌ Python 3.9 or higher is required")
        return False
    
    print("✓ Python version OK")
    return True


def check_virtual_env():
    """Check if running in virtual environment."""
    in_venv = sys.prefix != sys.base_prefix
    
    if in_venv:
        print(f"✓ Running in virtual environment: {sys.prefix}")
    else:
        print("⚠ Not running in a virtual environment")
        print("  Recommendation: Create a virtual environment")
        print("  Windows: python -m venv venv && .\\venv\\Scripts\\activate")
        print("  Linux/Mac: python -m venv venv && source venv/bin/activate")
    
    return True


def install_dependencies():
    """Install required dependencies."""
    print("\nInstalling dependencies...")
    
    try:
        subprocess.check_call([
            sys.executable,
            "-m",
            "pip",
            "install",
            "-r",
            "requirements.txt"
        ])
        print("✓ Dependencies installed successfully")
        return True
    except subprocess.CalledProcessError as e:
        print(f"❌ Failed to install dependencies: {e}")
        return False


def setup_directories():
    """Create necessary directories."""
    print("\nSetting up directories...")
    
    from src.utils.config import ensure_directories
    ensure_directories()
    
    # Create config directory
    Path("config").mkdir(exist_ok=True)
    
    print("✓ Directories created")
    return True


def setup_env_file():
    """Setup .env file."""
    env_file = Path(".env")
    env_example = Path(".env.example")
    
    if env_file.exists():
        print("\n✓ .env file already exists")
        return True
    
    if env_example.exists():
        print("\nCreating .env file from .env.example...")
        env_file.write_text(env_example.read_text())
        print("✓ .env file created")
        print("\n⚠ Important: Edit .env and add your GEE project ID")
        return True
    else:
        print("\n❌ .env.example not found")
        return False


def authenticate_gee():
    """Guide user through GEE authentication."""
    print("\n" + "=" * 60)
    print("Google Earth Engine Authentication")
    print("=" * 60)
    
    print("\nTo use this system, you need a Google Earth Engine account.")
    print("\nSteps:")
    print("1. Sign up at: https://earthengine.google.com/signup/")
    print("2. Create a Cloud project at: https://console.cloud.google.com/")
    print("3. Run: earthengine authenticate")
    print("4. Update .env with your GEE project ID")
    
    response = input("\nHave you already authenticated with GEE? (y/n): ")
    
    if response.lower() == 'y':
        print("✓ GEE authentication assumed complete")
        return True
    else:
        print("\nRun the following command to authenticate:")
        print("  earthengine authenticate")
        return False


def run_tests():
    """Run unit tests."""
    print("\n" + "=" * 60)
    print("Running tests...")
    print("=" * 60)
    
    try:
        subprocess.check_call([sys.executable, "-m", "pytest", "tests/", "-v"])
        print("\n✓ All tests passed")
        return True
    except subprocess.CalledProcessError:
        print("\n⚠ Some tests failed")
        return False


def main():
    """Main setup routine."""
    print("=" * 60)
    print("SAR Ship Detection - Setup & Startup")
    print("=" * 60)
    
    # Check Python version
    if not check_python_version():
        return
    
    # Check virtual environment
    check_virtual_env()
    
    # Ask what to do
    print("\n" + "=" * 60)
    print("What would you like to do?")
    print("=" * 60)
    print("1. Full setup (install dependencies, setup directories, etc.)")
    print("2. Start API server")
    print("3. Run example detection (direct)")
    print("4. Run tests")
    print("5. Exit")
    
    choice = input("\nEnter choice (1-5): ")
    
    if choice == "1":
        # Full setup
        print("\n" + "=" * 60)
        print("Running full setup...")
        print("=" * 60)
        
        setup_directories()
        setup_env_file()
        
        if input("\nInstall dependencies? (y/n): ").lower() == 'y':
            install_dependencies()
        
        authenticate_gee()
        
        if input("\nRun tests? (y/n): ").lower() == 'y':
            run_tests()
        
        print("\n" + "=" * 60)
        print("Setup complete!")
        print("=" * 60)
        print("\nNext steps:")
        print("1. Edit .env and add your GEE project ID")
        print("2. Start API: python -m src.api.main")
        print("3. Or run direct detection: python examples/direct_detection.py")
        
    elif choice == "2":
        # Start API server
        print("\nStarting API server...")
        subprocess.call([sys.executable, "-m", "uvicorn", "src.api.main:app", "--reload"])
        
    elif choice == "3":
        # Run example
        print("\nRunning direct detection example...")
        subprocess.call([sys.executable, "examples/direct_detection.py"])
        
    elif choice == "4":
        # Run tests
        run_tests()
        
    else:
        print("\nExiting...")


if __name__ == "__main__":
    main()
