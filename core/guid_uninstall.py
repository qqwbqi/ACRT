"""
GUID-based Uninstall Engine
Uses msiexec /x {GUID} for silent uninstall
"""
import subprocess
import logging
import time

logger = logging.getLogger(__name__)

MAX_RETRIES = 3
RETRY_DELAY = 2

def uninstall_single(guid, name="", quiet=True, timeout=120):
    """Uninstall a single product by GUID using msiexec."""
    if not guid:
        logger.error("No GUID provided")
        return {"success": False, "error": "No GUID provided"}
    
    guid_formatted = f"{{{guid}}}" if not guid.startswith("{") else guid
    product_label = name or guid
    
    for attempt in range(1, MAX_RETRIES + 1):
        logger.info(f"Uninstall attempt {attempt}/{MAX_RETRIES}: {product_label}")
        try:
            args = ["msiexec", "/x", guid_formatted]
            if quiet:
                args.extend(["/quiet", "/norestart"])
            
            result = subprocess.run(
                args,
                capture_output=True,
                text=True,
                timeout=timeout
            )
            
            if result.returncode == 0:
                logger.info(f"Successfully uninstalled: {product_label}")
                return {"success": True, "product": product_label}
            elif result.returncode == 1618:  # Another installation in progress
                logger.warning(f"Installation in progress, retrying... ({product_label})")
                time.sleep(RETRY_DELAY * 2)
                continue
            elif result.returncode == 1605:  # Already removed
                logger.info(f"Product already removed: {product_label}")
                return {"success": True, "product": product_label, "note": "Already removed"}
            else:
                error_msg = _get_msi_error(result.returncode)
                logger.warning(f"Attempt {attempt} failed: {error_msg} (code: {result.returncode})")
                if attempt < MAX_RETRIES:
                    time.sleep(RETRY_DELAY)
        except subprocess.TimeoutExpired:
            logger.warning(f"Timeout on attempt {attempt} for {product_label}")
            if attempt < MAX_RETRIES:
                time.sleep(RETRY_DELAY)
        except FileNotFoundError:
            logger.error("msiexec not found - not a Windows system")
            return {"success": False, "error": "msiexec not found"}
        except Exception as e:
            logger.error(f"Unexpected error: {e}")
            if attempt < MAX_RETRIES:
                time.sleep(RETRY_DELAY)
    
    logger.error(f"All {MAX_RETRIES} attempts failed for: {product_label}")
    return {"success": False, "product": product_label, "error": "Max retries exceeded"}

def uninstall_batch(products, progress_callback=None, quiet=True):
    """Uninstall multiple products in batch."""
    results = []
    total = len(products)
    
    for i, product in enumerate(products):
        guid = product.get("guid", "")
        name = product.get("name", "")
        
        if progress_callback:
            progress_callback(i + 1, total, f"Uninstalling: {name}")
        
        result = uninstall_single(guid, name, quiet)
        results.append(result)
        
        # Small delay between uninstalls
        time.sleep(1)
    
    success_count = sum(1 for r in results if r.get("success"))
    logger.info(f"Batch uninstall complete: {success_count}/{total} succeeded")
    
    return {
        "results": results,
        "total": total,
        "success_count": success_count,
        "failed_count": total - success_count
    }

def _get_msi_error(code):
    """Map MSI return codes to human-readable messages."""
    errors = {
        0: "Success",
        1602: "User cancelled installation",
        1603: "Fatal error during installation",
        1605: "Product is not installed",
        1606: "Feature not available",
        1618: "Another installation is in progress",
        1619: "Installation package could not be opened",
        1620: "Installation package is not valid",
        1622: "Error opening installation log file",
        1624: "Error applying transforms",
        1625: "System policy prohibits installation",
        1641: "Restart required",
        3010: "Restart required"
    }
    return errors.get(code, f"Unknown error (code: {code})")
