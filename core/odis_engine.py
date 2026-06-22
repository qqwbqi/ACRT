"""
Autodesk ODIS Cleanup Engine
Stops ODIS service and cleans related directories
"""
import os
import shutil
import subprocess
import logging
import time

logger = logging.getLogger(__name__)

ODIS_SERVICE = "AdskODISService"
ODIS_PATHS = [
    os.environ.get("ProgramFiles(x86)", "C:\\Program Files (x86)") + "\\Common Files\\Autodesk Shared\\ODIS",
    os.environ.get("ProgramData", "C:\\ProgramData") + "\\Autodesk\\ODIS",
]

def stop_odis_service():
    """Stop the Autodesk ODIS service."""
    logger.info(f"Stopping service: {ODIS_SERVICE}")
    try:
        subprocess.run(
            ["sc", "stop", ODIS_SERVICE],
            capture_output=True, text=True, timeout=30
        )
        time.sleep(2)
        # Verify stopped
        result = subprocess.run(
            ["sc", "query", ODIS_SERVICE],
            capture_output=True, text=True, timeout=15
        )
        if "STOPPED" in result.stdout:
            logger.info(f"Service {ODIS_SERVICE} stopped successfully")
            return True
        else:
            # Force kill
            subprocess.run(["sc", "delete", ODIS_SERVICE], capture_output=True, timeout=15)
            logger.info(f"Service {ODIS_SERVICE} deleted")
            return True
    except Exception as e:
        logger.error(f"Failed to stop ODIS service: {e}")
        return False

def delete_odis_directories(progress_callback=None):
    """Delete ODIS-related directories."""
    results = []
    for path in ODIS_PATHS:
        if os.path.exists(path):
            try:
                # Try to remove read-only attributes
                subprocess.run(["attrib", "-r", path, "/s", "/d"], capture_output=True, timeout=30)
                
                if progress_callback:
                    progress_callback(0, 1, f"Removing: {path}")
                
                shutil.rmtree(path, ignore_errors=False, onerror=_handle_remove_error)
                
                if not os.path.exists(path):
                    logger.info(f"Deleted: {path}")
                    results.append({"path": path, "success": True})
                else:
                    # Force with PowerShell
                    _force_delete(path)
                    if not os.path.exists(path):
                        results.append({"path": path, "success": True})
                    else:
                        results.append({"path": path, "success": False, "error": "Could not delete after force"})
            except Exception as e:
                logger.error(f"Error deleting {path}: {e}")
                results.append({"path": path, "success": False, "error": str(e)})
        else:
            logger.info(f"Path does not exist: {path}")
            results.append({"path": path, "success": True, "note": "Not found"})
    return results

def _handle_remove_error(func, path, exc_info):
    """Handle shutil.rmtree errors by trying force deletion."""
    logger.warning(f"Error removing {path}: {exc_info[1]}")
    _force_delete(path)

def _force_delete(path):
    """Force delete a directory using PowerShell."""
    try:
        subprocess.run([
            "powershell", "-Command",
            f"Takeown /f '{path}' /r /d y 2>$null; "
            f"Icacls '{path}' /grant Administrators:F /T /Q 2>$null; "
            f"Remove-Item -Path '{path}' -Recurse -Force -ErrorAction SilentlyContinue"
        ], capture_output=True, timeout=60)
    except Exception as e:
        logger.error(f"Force delete failed: {e}")

def cleanup_odis(progress_callback=None):
    """Execute full ODIS cleanup."""
    if progress_callback:
        progress_callback(1, 4, "Stopping ODIS services...")
    stop_odis_service()
    
    if progress_callback:
        progress_callback(2, 4, "Deleting service...")
    try:
        subprocess.run(["sc", "delete", ODIS_SERVICE], capture_output=True, timeout=15)
    except Exception:
        pass
    
    if progress_callback:
        progress_callback(3, 4, "Removing ODIS directories...")
    dir_results = delete_odis_directories(progress_callback)
    
    if progress_callback:
        progress_callback(4, 4, "ODIS cleanup complete")
    
    return {
        "service_stopped": True,
        "directories": dir_results
    }
