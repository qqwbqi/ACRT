"""
Licensing Reset Engine
Clears Autodesk license cache and FLEXnet licensing
"""
import os
import shutil
import subprocess
import logging
import time

logger = logging.getLogger(__name__)

LICENSE_PATHS = [
    os.environ.get("ProgramData", "C:\\ProgramData") + "\\Autodesk\\CLM",
    os.environ.get("ProgramData", "C:\\ProgramData") + "\\FLEXnet",
    os.environ.get("ProgramData", "C:\\ProgramData") + "\\Autodesk\\AdLM",
    os.environ.get("LOCALAPPDATA", "") + "\\Autodesk\\CLM",
    os.environ.get("APPDATA", "") + "\\Autodesk\\CLM",
]

def stop_licensing_service():
    """Stop Autodesk Licensing Service."""
    services = ["AdskLicensingService", "FLEXnet Licensing Service", "FLEXnet Licensing Service 64"]
    for svc in services:
        try:
            subprocess.run(["sc", "stop", svc], capture_output=True, timeout=15)
            time.sleep(1)
            subprocess.run(["sc", "delete", svc], capture_output=True, timeout=15)
            logger.info(f"Stopped/deleted service: {svc}")
        except Exception as e:
            logger.debug(f"Could not stop {svc}: {e}")

def delete_license_files(progress_callback=None):
    """Delete license cache directories."""
    results = []
    for path in LICENSE_PATHS:
        if path and os.path.exists(path):
            try:
                if progress_callback:
                    progress_callback(0, 1, f"Clearing: {path}")
                
                # Reset permissions first
                subprocess.run(
                    ["powershell", "-Command",
                     f"Takeown /f '{path}' /r /d y 2>$null; "
                     f"Icacls '{path}' /grant Administrators:F /T /Q 2>$null"],
                    capture_output=True, timeout=30
                )
                
                shutil.rmtree(path, ignore_errors=True)
                time.sleep(0.5)
                
                if os.path.exists(path):
                    subprocess.run(
                        ["powershell", "-Command", f"Remove-Item -Path '{path}' -Recurse -Force -ErrorAction SilentlyContinue"],
                        capture_output=True, timeout=30
                    )
                
                if not os.path.exists(path):
                    logger.info(f"Cleared license: {path}")
                    results.append({"path": path, "success": True})
                else:
                    results.append({"path": path, "success": False, "error": "Still exists"})
            except Exception as e:
                logger.error(f"Error clearing license {path}: {e}")
                results.append({"path": path, "success": False, "error": str(e)})
        else:
            logger.info(f"License path not found: {path}")
            results.append({"path": path, "success": True, "note": "Not found"})
    return results

def reset_adsk_license_cache():
    """Reset Autodesk license cache via registry."""
    import winreg
    try:
        key_path = r"SOFTWARE\Autodesk\CLM"
        key = winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, key_path, 0, winreg.KEY_ALL_ACCESS | winreg.KEY_WOW64_64KEY)
        # Delete CLM entries
        try:
            winreg.DeleteKey(key, "LGS")
        except Exception:
            pass
        winreg.CloseKey(key)
        logger.info("Reset CLM registry cache")
        return True
    except Exception as e:
        logger.debug(f"Could not reset CLM registry: {e}")
        return False

def run_licensing_reset(progress_callback=None):
    """Execute full licensing reset."""
    if progress_callback:
        progress_callback(1, 3, "Stopping licensing services...")
    stop_licensing_service()
    
    if progress_callback:
        progress_callback(2, 3, "Deleting license files...")
    file_results = delete_license_files(progress_callback)
    
    if progress_callback:
        progress_callback(3, 3, "Resetting license cache...")
    reset_adsk_license_cache()
    
    return {
        "licensing_reset": True,
        "files_cleared": file_results
    }
