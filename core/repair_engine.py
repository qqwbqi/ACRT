"""
Repair Engine Module
General system repair and integrity checking
"""
import subprocess
import logging
import os
import time

logger = logging.getLogger(__name__)

def run_sfc_scan():
    """Run System File Checker (SFC) scan."""
    try:
        logger.info("Running SFC scan...")
        result = subprocess.run(
            ["sfc", "/scannow"],
            capture_output=True, text=True, timeout=600
        )
        if "found corrupt files" in result.stdout.lower():
            logger.warning("SFC found corrupt files")
            return {"fixed": False, "message": "Corrupt files found"}
        elif "did not find any" in result.stdout.lower():
            logger.info("SFC: No integrity violations")
            return {"fixed": True, "message": "No issues found"}
        else:
            logger.info(f"SFC completed (code: {result.returncode})")
            return {"fixed": result.returncode == 0, "message": result.stdout[:200]}
    except subprocess.TimeoutExpired:
        logger.error("SFC scan timed out")
        return {"fixed": False, "message": "Timed out"}
    except Exception as e:
        logger.error(f"SFC scan failed: {e}")
        return {"fixed": False, "message": str(e)}

def run_dism_scan():
    """Run DISM health check."""
    try:
        logger.info("Running DISM health check...")
        result = subprocess.run(
            ["dism", "/online", "/cleanup-image", "/restorehealth"],
            capture_output=True, text=True, timeout=600
        )
        if "restoration completed" in result.stdout.lower():
            logger.info("DISM: Restoration completed")
            return {"fixed": True, "message": "Component store repaired"}
        else:
            return {"fixed": result.returncode == 0, "message": result.stdout[:200]}
    except subprocess.TimeoutExpired:
        logger.error("DISM scan timed out")
        return {"fixed": False, "message": "Timed out"}
    except Exception as e:
        logger.error(f"DISM scan failed: {e}")
        return {"fixed": False, "message": str(e)}

def check_windows_update():
    """Check Windows Update status."""
    try:
        result = subprocess.run(
            ["powershell", "-Command",
             "Get-Service wuauserv | Select-Object Status, StartType | ConvertTo-Json"],
            capture_output=True, text=True, timeout=15
        )
        logger.info(f"Windows Update service: {result.stdout.strip()}")
        return {"success": True, "info": result.stdout.strip()}
    except Exception as e:
        logger.error(f"Failed to check Windows Update: {e}")
        return {"success": False, "error": str(e)}

def run_repair_scan(progress_callback=None):
    """Run complete repair scan."""
    logger.info("=== Running Repair Scan ===")
    results = {}
    
    if progress_callback:
        progress_callback(1, 3, "Running SFC scan (may take long)...")
    results["sfc"] = run_sfc_scan()
    
    if progress_callback:
        progress_callback(2, 3, "Running DISM scan (may take long)...")
    results["dism"] = run_dism_scan()
    
    if progress_callback:
        progress_callback(3, 3, "Checking Windows Update...")
    results["windows_update"] = check_windows_update()
    
    return results
