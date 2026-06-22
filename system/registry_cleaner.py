"""
Registry Cleaner Module
Clean Autodesk-related registry entries
"""
import winreg
import logging

logger = logging.getLogger(__name__)

AUTODESK_REG_PATHS = [
    r"SOFTWARE\Autodesk",
    r"SOFTWARE\WOW6432Node\Autodesk",
    r"SOFTWARE\Microsoft\Windows\CurrentVersion\Uninstall",
]

KEYS_TO_CLEAN = [
    r"SOFTWARE\Autodesk",
    r"SOFTWARE\WOW6432Node\Autodesk",
]

def clean_autodesk_registry(progress_callback=None):
    """Remove Autodesk registry entries (safe level)."""
    results = []
    
    for reg_path in KEYS_TO_CLEAN:
        try:
            if progress_callback:
                progress_callback(0, 1, f"Cleaning: HKLM\\{reg_path}")
            
            key = winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, reg_path, 0,
                                 winreg.KEY_ALL_ACCESS | winreg.KEY_WOW64_64KEY)
            
            # List subkeys before deletion
            subkeys = []
            i = 0
            while True:
                try:
                    subkeys.append(winreg.EnumKey(key, i))
                    i += 1
                except OSError:
                    break
            
            winreg.CloseKey(key)
            
            # Delete each subkey
            for sk in subkeys:
                try:
                    _delete_key_recursive(winreg.HKEY_LOCAL_MACHINE, f"{reg_path}\\{sk}")
                    logger.info(f"Deleted registry key: {reg_path}\\{sk}")
                except Exception as e:
                    logger.debug(f"Could not delete {reg_path}\\{sk}: {e}")
            
            results.append({"path": reg_path, "success": True, "deleted": len(subkeys)})
        except FileNotFoundError:
            logger.info(f"Registry path not found: {reg_path}")
            results.append({"path": reg_path, "success": True, "note": "Not found"})
        except PermissionError:
            logger.warning(f"Permission denied: {reg_path}")
            results.append({"path": reg_path, "success": False, "error": "Permission denied"})
        except Exception as e:
            logger.error(f"Error cleaning {reg_path}: {e}")
            results.append({"path": reg_path, "success": False, "error": str(e)})
    
    return results

def _delete_key_recursive(key_handle, subkey_path):
    """Recursively delete a registry key and all subkeys."""
    try:
        key = winreg.OpenKey(key_handle, subkey_path, 0,
                             winreg.KEY_ALL_ACCESS | winreg.KEY_WOW64_64KEY)
        # Delete all subkeys first
        i = 0
        while True:
            try:
                sk_name = winreg.EnumKey(key, 0)
                _delete_key_recursive(key_handle, f"{subkey_path}\\{sk_name}")
                i += 1
            except OSError:
                break
        winreg.CloseKey(key)
        winreg.DeleteKey(key_handle, subkey_path)
    except FileNotFoundError:
        pass
    except Exception as e:
        raise e

def clean_uninstall_registry(products, progress_callback=None):
    """Clean residual uninstall registry entries for removed products."""
    results = []
    try:
        reg_path = r"SOFTWARE\Microsoft\Windows\CurrentVersion\Uninstall"
        key = winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, reg_path, 0,
                             winreg.KEY_READ | winreg.KEY_WOW64_64KEY)
        
        i = 0
        while True:
            try:
                subkey_name = winreg.EnumKey(key, i)
                # Check if this key corresponds to an Autodesk product
                try:
                    sk = winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, f"{reg_path}\\{subkey_name}", 0,
                                        winreg.KEY_READ | winreg.KEY_WOW64_64KEY)
                    try:
                        name, _ = winreg.QueryValueEx(sk, "DisplayName")
                        if name and 'Autodesk' in name:
                            # Verify it's not in the current products list
                            is_current = any(
                                p.get("guid", "").strip('{}') == subkey_name.strip('{}')
                                for p in products
                            )
                            if not is_current:
                                winreg.CloseKey(sk)
                                winreg.DeleteKey(winreg.HKEY_LOCAL_MACHINE, f"{reg_path}\\{subkey_name}")
                                logger.info(f"Cleaned orphaned entry: {subkey_name} ({name})")
                                results.append({"guid": subkey_name, "name": name})
                    except FileNotFoundError:
                        pass
                    winreg.CloseKey(sk)
                except Exception:
                    pass
                i += 1
            except OSError:
                break
        
        winreg.CloseKey(key)
    except Exception as e:
        logger.error(f"Error cleaning uninstall registry: {e}")
    
    return results
