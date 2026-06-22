
"""
Installer Fix Engine
Diagnoses and fixes common Windows installer errors:
  1603 (fatal), 1625 (policy), 1402 (registry), 1935 (COM+),
  0x80070005 (access denied), restart loop
"""
import subprocess
import os
import sys
import logging
import shutil
import tempfile
import time
import winreg

logger = logging.getLogger(__name__)

ERROR_CODES = {
    1603: "Fatal error during installation (permissions/cache/temp)",
    1935: "Error during COM+ / .NET assembly installation",
    1625: "Installation prohibited by system policy / pending reboot",
    1402: "Could not open registry key for installer",
    "0x80070005": "Access denied - insufficient permissions",
    1618: "Another installation is already in progress",
    1719: "Windows Installer Service could not be accessed",
}

# ???????? Low-level utility functions ????????

def reset_msiserver():
    """Stop then restart the Windows Installer service."""
    try:
        subprocess.run(["sc", "stop", "msiserver"], capture_output=True, timeout=30)
        time.sleep(2)
        subprocess.run(["sc", "start", "msiserver"], capture_output=True, timeout=30)
        time.sleep(1)
        logger.info("MSI Server reset complete")
        return True
    except Exception as e:
        logger.error(f"MSI Server reset failed: {e}")
        return False


def fix_installer_permissions():
    """Fix Windows Installer directory permissions (takeown + icacls)."""
    try:
        windir = os.environ.get("WINDIR", r"C:\Windows")
        installer_dir = os.path.join(windir, "Installer")
        if os.path.exists(installer_dir):
            subprocess.run([
                "powershell", "-Command",
                f"Takeown /f '{installer_dir}' /r /d y 2>$null; "
                f"Icacls '{installer_dir}' /grant Administrators:F /T /Q 2>$null; "
                f"Icacls '{installer_dir}' /grant SYSTEM:F /T /Q 2>$null"
            ], capture_output=True, timeout=60)
            logger.info("Installer dir permissions fixed")
            return True
        return False
    except Exception as e:
        logger.error(f"Permission fix failed: {e}")
        return False


def repair_installer_cache():
    """Remove the PatchCache folder inside Windows Installer."""
    try:
        windir = os.environ.get("WINDIR", r"C:\Windows")
        cache_dir = os.path.join(windir, "Installer", "$PatchCache$")
        if os.path.exists(cache_dir):
            shutil.rmtree(cache_dir, ignore_errors=True)
            logger.info("Installer cache cleared")
        return True
    except Exception as e:
        logger.error(f"Cache repair failed: {e}")
        return False


def repair_msi_registration():
    """Re-register msiexec via /unregister + /regserver."""
    try:
        subprocess.run(["msiexec", "/unregister"], capture_output=True, timeout=15)
        time.sleep(1)
        subprocess.run(["msiexec", "/regserver"], capture_output=True, timeout=15)
        time.sleep(2)
        # Verify
        check = subprocess.run(["msiexec", "/?", "/quiet"], capture_output=True, timeout=10)
        logger.info(f"MSI re-registered (return code: {check.returncode})")
        return True
    except Exception as e:
        logger.error(f"MSI registration repair failed: {e}")
        return False


def clean_temp_directories():
    """Clean temporary directories that often cause 1603 errors."""
    paths = [
        os.environ.get("TEMP", os.path.join(os.environ["WINDIR"], "Temp")),
        os.environ.get("TMP", ""),
        os.path.join(os.environ.get("WINDIR", r"C:\Windows"), "Temp"),
    ]
    results = []
    for p in paths:
        if p and os.path.exists(p):
            try:
                for item in os.listdir(p):
                    item_path = os.path.join(p, item)
                    try:
                        if os.path.isfile(item_path):
                            os.remove(item_path)
                        elif os.path.isdir(item_path):
                            shutil.rmtree(item_path, ignore_errors=True)
                    except Exception:
                        pass
                logger.info(f"Cleaned temp dir: {p}")
                results.append(True)
            except Exception as e:
                logger.debug(f"Could not clean {p}: {e}")
                results.append(False)
    return any(results)


def clear_pending_rename_operations():
    """Clear pending file rename operations that block installation."""
    try:
        key_path = r"SYSTEM\CurrentControlSet\Control\Session Manager"
        key = winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, key_path, 0,
                             winreg.KEY_ALL_ACCESS | winreg.KEY_WOW64_64KEY)
        try:
            val, _ = winreg.QueryValueEx(key, "PendingFileRenameOperations")
            logger.warning(f"Found pending rename ops ({len(val)} entries), clearing...")
            winreg.DeleteValue(key, "PendingFileRenameOperations")
            logger.info("Cleared PendingFileRenameOperations")
        except FileNotFoundError:
            logger.info("No pending rename operations found")
        winreg.CloseKey(key)
        return True
    except Exception as e:
        logger.error(f"Failed to clear pending renames: {e}")
        return False


def clear_pending_reboot():
    """Clear pending reboot flags that cause install loops."""
    flags_cleared = 0
    reg_paths = [
        (winreg.HKEY_LOCAL_MACHINE, r"SOFTWARE\Microsoft\Windows\CurrentVersion\WindowsUpdate\Auto Update",
         "RebootRequired"),
        (winreg.HKEY_LOCAL_MACHINE, r"SOFTWARE\Microsoft\Windows\CurrentVersion\WindowsUpdate",
         "RebootRequired"),
        (winreg.HKEY_LOCAL_MACHINE, r"SYSTEM\CurrentControlSet\Control\Session Manager",
         "PendingFileRenameOperations"),
        (winreg.HKEY_LOCAL_MACHINE, r"SOFTWARE\Microsoft\ServerManager",
         "CurrentRebootAttempts"),
    ]
    for hive, path, name in reg_paths:
        try:
            key = winreg.OpenKey(hive, path, 0,
                                 winreg.KEY_ALL_ACCESS | winreg.KEY_WOW64_64KEY)
            try:
                winreg.QueryValueEx(key, name)
                winreg.DeleteValue(key, name)
                flags_cleared += 1
                logger.info(f"Cleared reboot flag: {path}\\{name}")
            except FileNotFoundError:
                pass
            winreg.CloseKey(key)
        except Exception:
            pass
    logger.info(f"Cleared {flags_cleared} pending reboot flags")
    return flags_cleared


# ???????? High-level error fixes ????????

def fix_error_1603(progress_callback=None):
    """Fix error 1603 (fatal) ? clean temp + reset MSI + fix permissions + cache."""
    steps = [
        ("Cleaning temp directories", clean_temp_directories),
        ("Resetting MSI Server", reset_msiserver),
        ("Fixing Installer Permissions", fix_installer_permissions),
        ("Repairing Installer Cache", repair_installer_cache),
    ]
    results = {}
    for i, (label, func) in enumerate(steps):
        if progress_callback:
            progress_callback(i + 1, len(steps), label)
        results[label] = func()
    logger.info("Error 1603 fix complete")
    return results


def fix_error_1625(progress_callback=None):
    """Fix error 1625 (policy) ? clear pending reboots, do NOT disable UAC."""
    steps = [
        ("Checking pending reboot flags", clear_pending_reboot),
        ("Clearing pending rename operations", clear_pending_rename_operations),
    ]
    results = {}
    for i, (label, func) in enumerate(steps):
        if progress_callback:
            progress_callback(i + 1, len(steps), label)
        results[label] = func()
    logger.info("Error 1625 fix complete (reboot flags cleared)")
    return results


def fix_error_1402(progress_callback=None):
    """Fix error 1402 ? take ownership of installer registry keys."""
    reg_keys = [
        r"Software\Microsoft\Windows\CurrentVersion\Installer",
        r"Software\Classes\Installer",
        r"Software\Microsoft\Windows\CurrentVersion\Uninstall",
    ]
    results = {}
    for i, key_path in enumerate(reg_keys):
        label = f"Fixing registry: {key_path}"
        if progress_callback:
            progress_callback(i + 1, len(reg_keys), label)
        try:
            # Take ownership via PowerShell
            subprocess.run([
                "powershell", "-Command",
                f"Takeown /regkey 'HKLM\\{key_path}' 2>$null; "
                f"Icacls 'HKLM\\{key_path}' /grant 'Administrators:F' /T /Q 2>$null"
            ], capture_output=True, timeout=30)
            logger.info(f"Registry permission fix applied: {key_path}")
            results[key_path] = True
        except Exception as e:
            logger.error(f"Failed to fix {key_path}: {e}")
            results[key_path] = False
    logger.info("Error 1402 fix complete")
    return results


def fix_error_1935(progress_callback=None):
    """Fix error 1935 ? re-register COM+ and .NET assemblies."""
    steps = []

    # 1. Re-register COM+ core DLLs
    dlls = [
        r"C:\Windows\system32\comsvcs.dll",
        r"C:\Windows\system32\comadmin.dll",
        r"C:\Windows\system32\colbact.dll",
    ]
    for dll in dlls:
        if os.path.exists(dll):
            steps.append((f"RegSvr32: {os.path.basename(dll)}",
                          lambda d=dll: subprocess.run(
                              ["regsvr32", "/s", d], capture_output=True, timeout=30).returncode == 0))

    # 2. Re-register msiexec
    steps.append(("Re-registering MSI (COM+)", lambda: subprocess.run(
        ["msiexec", "/regserver"], capture_output=True, timeout=15).returncode == 0))

    # 3. Run ngen for .NET
    try:
        windir = os.environ.get("WINDIR", r"C:\Windows")
        ngen_64 = os.path.join(windir, "Microsoft.NET", "Framework64", "v4.0.30319", "ngen.exe")
        ngen_32 = os.path.join(windir, "Microsoft.NET", "Framework", "v4.0.30319", "ngen.exe")
        for ngen in (ngen_64, ngen_32):
            if os.path.exists(ngen):
                ng = ngen
                steps.append(("NGEN executeQueuedItems (.NET)", lambda: subprocess.run(
                    [ng, "executeQueuedItems"], capture_output=True, timeout=120).returncode == 0))
                break
    except Exception:
        pass

    # Execute
    results = {}
    for i, (label, func) in enumerate(steps):
        if progress_callback:
            progress_callback(i + 1, len(steps), label)
        try:
            results[label] = func()
        except Exception as e:
            logger.error(f"Step failed: {label} - {e}")
            results[label] = False
    logger.info("Error 1935 fix complete")
    return results


def fix_error_0x80070005(progress_callback=None):
    """Fix 0x80070005 ? fix permissions on critical install paths."""
    paths = [
        os.environ.get("WINDIR", r"C:\Windows") + r"\Temp",
        os.environ.get("WINDIR", r"C:\Windows") + r"\Installer",
        os.environ.get("TEMP", ""),
        os.environ.get("ProgramData", r"C:\ProgramData"),
    ]
    results = {}
    for i, p in enumerate(paths):
        if p and os.path.exists(p):
            label = f"Fixing permissions: {p}"
            if progress_callback:
                progress_callback(i + 1, len([x for x in paths if x and os.path.exists(x)]), label)
            try:
                subprocess.run([
                    "powershell", "-Command",
                    f"Takeown /f '{p}' /r /d y 2>$null; "
                    f"Icacls '{p}' /grant Administrators:F /T /Q 2>$null; "
                    f"Icacls '{p}' /grant SYSTEM:F /T /Q 2>$null"
                ], capture_output=True, timeout=60)
                logger.info(f"Permissions fixed: {p}")
                results[p] = True
            except Exception as e:
                logger.error(f"Failed to fix {p}: {e}")
                results[p] = False
    # Also fix MSI-related registry that can cause access denied
    fix_error_1402()  # re-use registry fix
    logger.info("Error 0x80070005 fix complete")
    return results


def fix_restart_loop(progress_callback=None):
    """Fix infinite restart loops ? clear all pending reboot flags."""
    steps = [
        ("Clearing pending reboot flags", clear_pending_reboot),
        ("Clearing pending rename operations", clear_pending_rename_operations),
        ("Clearing installer in-progress state", lambda: (
            subprocess.run(["powershell", "-Command",
                           "Get-ChildItem 'HKLM:\\SOFTWARE\\Microsoft\\Windows\\CurrentVersion\\Installer\\InProgress' "
                           "-ErrorAction SilentlyContinue | Remove-Item -Recurse -Force"],
                          capture_output=True, timeout=15),
            True
        )),
    ]
    results = {}
    for i, (label, func) in enumerate(steps):
        if progress_callback:
            progress_callback(i + 1, len(steps), label)
        try:
            results[label] = func()
        except Exception as e:
            logger.error(f"Step failed: {label} - {e}")
            results[label] = False
    logger.info("Restart loop fix complete")
    return results


def run_installer_fix(progress_callback=None):
    """Run ALL installer fixes in sequence."""
    logger.info("=== Running ALL Installer Fixes ===")
    stages = [
        ("Resetting MSI Server", reset_msiserver),
        ("Fixing Installer Permissions", fix_installer_permissions),
        ("Repairing Installer Cache", repair_installer_cache),
        ("Fixing MSI registration", repair_msi_registration),
        ("Cleaning temp directories", clean_temp_directories),
        ("Fixing error 1603 (fatal installation)", lambda: fix_error_1603(progress_callback)),
        ("Fixing error 1625 (policy/reboot)", lambda: fix_error_1625(progress_callback)),
        ("Fixing error 1402 (registry access)", lambda: fix_error_1402(progress_callback)),
        ("Fixing error 1935 (COM+/NET)", lambda: fix_error_1935(progress_callback)),
        ("Fixing error 0x80070005 (access denied)", lambda: fix_error_0x80070005(progress_callback)),
        ("Clearing restart loop", lambda: fix_restart_loop(progress_callback)),
    ]
    results = {}
    total = len(stages)
    for i, (label, func) in enumerate(stages):
        if progress_callback:
            progress_callback(i + 1, total, label)
        try:
            results[label] = func()
        except Exception as e:
            logger.error(f"Stage failed [{i+1}/{total}]: {label} - {e}")
            results[label] = False
    logger.info("=== All installer fixes complete ===")
    return results

# ???????? Convenience runner for the UI ????????

INSTALLER_FIX_STEPS = [
    ("Reset MSI Server", reset_msiserver, "Resetting Windows Installer service..."),
    ("Fix Permissions", fix_installer_permissions, "Fixing installer directory permissions..."),
    ("Repair Cache", repair_installer_cache, "Repairing installer cache..."),
    ("Fix MSI Registration", repair_msi_registration, "Re-registering MSI..."),
    ("Clean Temp", clean_temp_directories, "Cleaning temporary files..."),
    ("Fix 1603", lambda: fix_error_1603(), "Applying error 1603 fix..."),
    ("Fix 1625", lambda: fix_error_1625(), "Applying error 1625 fix..."),
    ("Fix 1402", lambda: fix_error_1402(), "Applying error 1402 fix..."),
    ("Fix 1935", lambda: fix_error_1935(), "Applying error 1935 fix..."),
    ("Fix 0x80070005", lambda: fix_error_0x80070005(), "Applying access denied fix..."),
    ("Fix Restart Loop", lambda: fix_restart_loop(), "Clearing restart loop..."),
]
