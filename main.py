#!/usr/bin/env python3
"""
ACRT Pro v2.0 - Autodesk Cleanup & Repair Tool Enterprise Suite
Main Entry Point
"""
import sys
import os
import logging
import ctypes

def is_admin():
    """Check if the program is running as administrator."""
    try:
        return ctypes.windll.shell32.IsUserAnAdmin()
    except Exception:
        return False

def elevate():
    """Re-launch the program as administrator."""
    try:
        ctypes.windll.shell32.ShellExecuteW(
            None, "runas", sys.executable, " ".join(sys.argv), None, 1
        )
        sys.exit(0)
    except Exception as e:
        print(f"Elevation failed: {e}")
        sys.exit(1)

def setup_logging():
    """Configure logging for the application."""
    log_dir = os.path.join(os.path.dirname(__file__), "logs")
    os.makedirs(log_dir, exist_ok=True)
    
    log_file = os.path.join(log_dir, "audit.log")
    
    logging.basicConfig(
        level=logging.INFO,
        format="[%(asctime)s] %(levelname)s: %(message)s",
        datefmt="%Y-%m-%d %H:%M:%S",
        handlers=[
            logging.FileHandler(log_file, encoding="utf-8"),
            logging.StreamHandler(sys.stdout)
        ]
    )
    
    return logging.getLogger(__name__)

def main():
    """Main entry point."""
    logger = setup_logging()
    
    logger.info("=== ACRT Pro v2.0 Starting ===")
    logger.info(f"Python: {sys.version}")
    logger.info(f"Admin: {is_admin()}")
    
    # Check admin
    if not is_admin():
        logger.warning("Not running as administrator. Attempting elevation...")
        print("This tool requires administrator privileges.")
        print("Re-launching as administrator...")
        elevate()
        return
    
    logger.info("Running with administrator privileges")
    
    # Import and launch UI
    try:
        from PySide6.QtWidgets import QApplication
        logger.info("PySide6 loaded successfully")
        
        # Add project root to path for imports
        project_root = os.path.dirname(__file__)
        if project_root not in sys.path:
            sys.path.insert(0, project_root)
        
        from ui.main_window import MainWindow
        
        app = QApplication(sys.argv)
        app.setApplicationName("ACRT Pro v2.0")
        app.setOrganizationName("ACRT")
        
        window = MainWindow()
        window.show()
        
        logger.info("UI launched successfully")
        
        sys.exit(app.exec())
        
    except ImportError as e:
        logger.error(f"Failed to import PySide6: {e}")
        print(f"Error: PySide6 is not installed.\nPlease install it: pip install PySide6")
        print(f"Detail: {e}")
        input("Press Enter to exit...")
    except Exception as e:
        logger.error(f"Application error: {e}", exc_info=True)
        print(f"Application error: {e}")
        input("Press Enter to exit...")

if __name__ == "__main__":
    main()
