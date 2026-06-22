"""
Safe Mode Cleaner
Force delete with takeown, icacls, attrib reset, rmdir
"""
import subprocess
import os
import logging
import shutil

logger = logging.getLogger(__name__)

AUTODESK_CLEANUP_PATHS = [
    os.environ.get("ProgramData", "C:\\ProgramData") + "\\Autodesk",
    os.environ.get("LOCALAPPDATA", "") + "\\Autodesk",
    os.environ.get("APPDATA", "") + "\\Autodesk",
]

def force_takeown(path):
    """Take ownership of a file or directory."""
    try:
        result = subprocess.run(
            ["takeown", "/f", path, "/r", "/d", "y"],
            capture_output=True, text=True, timeout=60
        )
        return result.returncode == 0
    except Exception as e:
        logger.error(f"takeown failed for {path}: {e}")
        return False

def force_icacls(path):
    """Grant full control via icacls."""
    try:
        result = subprocess.run(
            ["icacls", path, "/grant", "Administrators:F", "/T", "/Q"],
            capture_output=True, text=True, timeout=60
        )
        subprocess.run(
            ["icacls", path, "/grant", "SYSTEM:F", "/T", "/Q"],
            capture_output=True, text=True, timeout=60
        )
        return True
    except Exception as e:
        logger.error(f"icacls failed for {path}: {e}")
        return False

def reset_attributes(path):
    """Reset file attributes."""
    try:
        subprocess.run(
            ["attrib", "-r", "-s", "-h", path, "/s", "/d"],
            capture_output=True, timeout=30
        )
        return True
    except Exception as e:
        logger.error(f"attrib reset failed for {path}: {e}")
        return False

def safe_rmdir(path):
    """Safely force remove a directory."""
    try:
        subprocess.run(
            ["rmdir", "/s", "/q", path],
            capture_output=True, timeout=60
        )
        if not os.path.exists(path):
            return True
        # Fallback: PowerShell
        subprocess.run(
            ["powershell", "-Command",
             f"Remove-Item -Path '{path}' -Recurse -Force -ErrorAction SilentlyContinue"],
            capture_output=True, timeout=60
        )
        return not os.path.exists(path)
    except Exception as e:
        logger.error(f"rmdir failed for {path}: {e}")
        return False

def force_delete_path(path):
    """Complete force delete pipeline for a single path."""
    if not os.path.exists(path):
        return {"path": path, "success": True, "note": "Not found"}
    
    logger.info(f"Force deleting: {path}")
    
    reset_attributes(path)
    force_takeown(path)
    force_icacls(path)
    
    if os.path.isfile(path):
        try:
            os.remove(path)
            return {"path": path, "success": not os.path.exists(path)}
        except Exception:
            try:
                subprocess.run(["del", "/f", "/q", path], capture_output=True, timeout=30)
            except Exception:
                pass
            return {"path": path, "success": not os.path.exists(path)}
    else:
        success = safe_rmdir(path)
        return {"path": path, "success": success}

def run_safe_cleanup(progress_callback=None):
    """Execute safe cleanup on common Autodesk paths."""
    results = []
    for path in AUTODESK_CLEANUP_PATHS:
        if path and os.path.exists(path):
            if progress_callback:
                progress_callback(0, 1, f"Cleaning: {path}")
            result = force_delete_path(path)
            results.append(result)
    
    logger.info(f"Safe cleanup completed: {len(results)} paths processed")
    return results

def force_delete_specific(path, progress_callback=None):
    """Force delete a specific path with all methods."""
    if progress_callback:
        progress_callback(0, 1, f"Force deleting: {path}")
    return force_delete_path(path)
