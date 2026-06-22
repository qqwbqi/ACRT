"""
Service Control Module
SYSTEM-level service stop/delete operations for Autodesk services
"""
import subprocess
import logging
import time

logger = logging.getLogger(__name__)

AUTODESK_SERVICES = [
    "AdskLicensingService",
    "Autodesk Genuine Service",
    "Autodesk Access Service",
    "AdskODISService",
    "FLEXnet Licensing Service",
    "FLEXnet Licensing Service 64",
    "AdskLicensingAppService",
    "AutodeskDesktopApp",
    "LMS",
    "AdskScInstSvc",
]

def stop_service(service_name):
    """Stop a single Windows service."""
    try:
        logger.info(f"Stopping service: {service_name}")
        result = subprocess.run(
            ["sc", "stop", service_name],
            capture_output=True, text=True, timeout=30
        )
        time.sleep(2)
        
        # Verify
        verify = subprocess.run(
            ["sc", "query", service_name],
            capture_output=True, text=True, timeout=15
        )
        if "STOPPED" in verify.stdout or "1060" in verify.stdout:
            logger.info(f"Service stopped: {service_name}")
            return True
        else:
            # Try net stop
            subprocess.run(["net", "stop", service_name], capture_output=True, timeout=30)
            return True
    except subprocess.TimeoutExpired:
        logger.warning(f"Timeout stopping {service_name}")
        return False
    except Exception as e:
        logger.error(f"Error stopping {service_name}: {e}")
        return False

def delete_service(service_name):
    """Delete a service from the system."""
    try:
        # Stop first
        stop_service(service_name)
        
        # Then delete
        logger.info(f"Deleting service: {service_name}")
        result = subprocess.run(
            ["sc", "delete", service_name],
            capture_output=True, text=True, timeout=15
        )
        
        if result.returncode == 0:
            logger.info(f"Service deleted: {service_name}")
            return True
        elif "1060" in result.stderr:
            logger.info(f"Service already deleted: {service_name}")
            return True
        else:
            logger.warning(f"Failed to delete {service_name}: {result.stderr}")
            return False
    except Exception as e:
        logger.error(f"Error deleting {service_name}: {e}")
        return False

def stop_all_autodesk_services(progress_callback=None):
    """Stop all Autodesk services."""
    results = []
    total = len(AUTODESK_SERVICES)
    for i, svc in enumerate(AUTODESK_SERVICES):
        if progress_callback:
            progress_callback(i + 1, total, f"Stopping: {svc}")
        
        result = stop_service(svc)
        results.append({"service": svc, "stopped": result})
    
    return results

def delete_all_autodesk_services(progress_callback=None):
    """Delete all Autodesk services from the system."""
    results = []
    total = len(AUTODESK_SERVICES)
    for i, svc in enumerate(AUTODESK_SERVICES):
        if progress_callback:
            progress_callback(i + 1, total, f"Deleting: {svc}")
        
        result = delete_service(svc)
        results.append({"service": svc, "deleted": result})
    
    return results

def stop_and_delete_services(progress_callback=None):
    """Stop and delete all Autodesk services."""
    logger.info("=== Stopping and deleting all Autodesk services ===")
    stop_results = stop_all_autodesk_services(progress_callback)
    delete_results = delete_all_autodesk_services(progress_callback)
    return {
        "stop_results": stop_results,
        "delete_results": delete_results
    }
