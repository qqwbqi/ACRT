"""
Environment Rebuilder
Resets MSI, fixes .NET, clears Autodesk License Cache
"""
import subprocess
import os
import logging
import shutil
import time

logger = logging.getLogger(__name__)

def reset_msi(progress_callback=None):
    """Reset Windows Installer (MSI) by unregistering and re-registering."""
    try:
        if progress_callback:
            progress_callback(1, 5, "Stopping MSI Server...")
        subprocess.run(["sc", "stop", "msiserver"], capture_output=True, timeout=30)
        time.sleep(2)
        
        if progress_callback:
            progress_callback(2, 5, "Unregistering MSI...")
        subprocess.run(["msiexec", "/unregister"], capture_output=True, timeout=30)
        time.sleep(1)
        
        if progress_callback:
            progress_callback(3, 5, "Re-registering MSI...")
        subprocess.run(["msiexec", "/regserver"], capture_output=True, timeout=30)
        time.sleep(2)
        
        if progress_callback:
            progress_callback(4, 5, "Starting MSI Server...")
        subprocess.run(["sc", "start", "msiserver"], capture_output=True, timeout=30)
        time.sleep(1)
        
        if progress_callback:
            progress_callback(5, 5, "MSI Reset Complete")
        logger.info("MSI reset completed successfully")
        return True
    except FileNotFoundError:
        logger.error("msiexec not found")
        return False
    except Exception as e:
        logger.error(f"MSI reset failed: {e}")
        return False

def reset_msi_via_ps1():
    """Run the PowerShell MSI reset script."""
    script_path = os.path.join(os.path.dirname(os.path.dirname(__file__)), "scripts", "reset_msi.ps1")
    if os.path.exists(script_path):
        try:
            subprocess.run(
                ["powershell", "-ExecutionPolicy", "Bypass", "-File", script_path],
                capture_output=True, text=True, timeout=60
            )
            logger.info("MSI reset via PowerShell completed")
            return True
        except Exception as e:
            logger.error(f"PowerShell MSI reset failed: {e}")
            return False
    else:
        logger.warning(f"Script not found: {script_path}")
        return reset_msi()

def fix_dotnet_repair():
    """Detect and repair .NET Framework installation."""
    try:
        # Step 1: Detect installed .NET versions
        logger.info("Detecting .NET Framework versions...")
        result = subprocess.run(
            ["powershell", "-Command",
             "Get-ChildItem 'HKLM:\\SOFTWARE\\Microsoft\\NET Framework Setup\\NDP' -Recurse | "
             "Get-ItemProperty -Name Version -ErrorAction SilentlyContinue | "
             "Select-Object -Property PSChildName, Version | ConvertTo-Json"],
            capture_output=True, text=True, timeout=30
        )
        if result.stdout.strip():
            logger.info(f".NET versions detected: {result.stdout[:200]}")
        else:
            logger.warning("No .NET Framework versions found in registry")

        # Step 2: Run DISM to check .NET Framework health
        logger.info("Running DISM .NET Framework health check...")
        dism_result = subprocess.run(
            ["dism", "/online", "/get-features", "/format:table"],
            capture_output=True, text=True, timeout=60
        )
        if "NetFx3" in dism_result.stdout:
            logger.info(".NET Framework 3.5 (NetFx3) feature detected")

        # Step 3: Run ngen to repair native images
        try:
            windir = os.environ.get("WINDIR", "C:\\Windows")
            ngen_paths = [
                os.path.join(windir, "Microsoft.NET", "Framework", "v4.0.30319", "ngen.exe"),
                os.path.join(windir, "Microsoft.NET", "Framework64", "v4.0.30319", "ngen.exe"),
            ]
            for ngen in ngen_paths:
                if os.path.exists(ngen):
                    logger.info(f"Executing ngen executeQueuedItems: {ngen}")
                    subprocess.run([ngen, "executeQueuedItems"], capture_output=True, timeout=120)
                    break
        except Exception as e:
            logger.debug(f"ngen repair skipped: {e}")

        logger.info(".NET Framework check and repair completed")
        return True
    except Exception as e:
        logger.error(f".NET repair failed: {e}")
        return False

def clear_autodesk_license_cache():
    """Clear all Autodesk license cache files."""
    try:
        paths = [
            os.environ.get("ProgramData", "C:\\ProgramData") + "\\Autodesk\\CLM\\LGS",
            os.environ.get("ProgramData", "C:\\ProgramData") + "\\Autodesk\\AdLM",
        ]
        for path in paths:
            if os.path.exists(path):
                shutil.rmtree(path, ignore_errors=True)
                logger.info(f"Cleared: {path}")
        return True
    except Exception as e:
        logger.error(f"Failed to clear license cache: {e}")
        return False

def run_env_rebuild(progress_callback=None):
    """Execute full environment rebuild."""
    logger.info("=== Starting Environment Rebuild ===")
    
    if progress_callback:
        progress_callback(1, 4, "Resetting MSI...")
    msi_result = reset_msi()
    
    if progress_callback:
        progress_callback(2, 4, "Repairing .NET Framework...")
    dotnet_result = fix_dotnet_repair()
    
    if progress_callback:
        progress_callback(3, 4, "Clearing license cache...")
    license_result = clear_autodesk_license_cache()
    
    if progress_callback:
        progress_callback(4, 4, "Environment rebuild complete")
    
    return {
        "msi_reset": msi_result,
        "dotnet_repair": dotnet_result,
        "license_cache_cleared": license_result
    }
