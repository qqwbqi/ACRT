
"""
VC++ Redistributable Module
Install, Uninstall, and Detect Visual C++ Redistributable for Autodesk environments
"""
import subprocess
import os
import sys
import logging
import time
import urllib.request
import tempfile
import winreg

logger = logging.getLogger(__name__)

VC_REDIST_URLS = {
    "vc2015_2022_x64": "https://aka.ms/vs/17/release/vc_redist.x64.exe",
    "vc2015_2022_x86": "https://aka.ms/vs/17/release/vc_redist.x86.exe",
}

VC_REDIST_NAMES = {
    "vc2015_2022_x64": "Microsoft Visual C++ 2015-2022 Redistributable (x64)",
    "vc2015_2022_x86": "Microsoft Visual C++ 2015-2022 Redistributable (x86)",
}


def detect_vc_versions():
    """Detect installed Visual C++ Redistributable versions from registry."""
    versions = []
    try:
        result = subprocess.run(
            ["powershell", "-Command",
             r"Get-ChildItem HKLM:\SOFTWARE\Microsoft\Windows\CurrentVersion\Uninstall | "
             "Get-ItemProperty | Where-Object { $_.DisplayName -like '*Visual C++*' } | "
             "Select-Object DisplayName, DisplayVersion, PSChildName | ConvertTo-Json"],
            capture_output=True, text=True, timeout=30
        )
        if result.stdout.strip():
            import json
            try:
                data = json.loads(result.stdout)
                if isinstance(data, list):
                    versions = data
                elif isinstance(data, dict):
                    versions = [data]
            except json.JSONDecodeError:
                pass
    except Exception as e:
        logger.error(f"Failed to detect VC++ versions: {e}")

    logger.info(f"Found {len(versions)} VC++ redistributables")
    return versions


def check_vc_installed():
    """Check if modern VC++ redistributables (2015+) are installed."""
    try:
        result = subprocess.run(
            ["powershell", "-Command",
             r"$installed = Get-ChildItem HKLM:\SOFTWARE\Microsoft\Windows\CurrentVersion\Uninstall | "
             "Get-ItemProperty | Where-Object { "
             "$_.DisplayName -like '*Visual C++*2015*' -or "
             "$_.DisplayName -like '*Visual C++*2017*' -or "
             "$_.DisplayName -like '*Visual C++*2019*' -or "
             "$_.DisplayName -like '*Visual C++*2022*' }; "
             "if ($installed) { $true } else { $false }"],
            capture_output=True, text=True, timeout=30
        )
        return "True" in result.stdout
    except Exception:
        return False


def get_vc_redist_guids():
    """Get GUIDs of installed VC++ redistributables for uninstall."""
    guid_list = []
    reg_paths = [
        r"SOFTWARE\Microsoft\Windows\CurrentVersion\Uninstall",
        r"SOFTWARE\WOW6432Node\Microsoft\Windows\CurrentVersion\Uninstall",
    ]
    for reg_path in reg_paths:
        try:
            key = winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, reg_path, 0,
                                 winreg.KEY_READ | winreg.KEY_WOW64_64KEY)
            i = 0
            while True:
                try:
                    subkey_name = winreg.EnumKey(key, i)
                    subkey_path = f"{reg_path}\\" + subkey_name
                    try:
                        sk = winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, subkey_path, 0,
                                            winreg.KEY_READ | winreg.KEY_WOW64_64KEY)
                        try:
                            name, _ = winreg.QueryValueEx(sk, "DisplayName")
                            if name and ('Visual C++' in name):
                                guid = subkey_name.strip("{}")
                                version = ""
                                try:
                                    version, _ = winreg.QueryValueEx(sk, "DisplayVersion")
                                except FileNotFoundError:
                                    pass
                                guid_list.append({
                                    "name": name,
                                    "guid": guid,
                                    "version": version
                                })
                        except FileNotFoundError:
                            pass
                        winreg.CloseKey(sk)
                    except Exception:
                        pass
                    i += 1
                except OSError:
                    break
            winreg.CloseKey(key)
        except Exception:
            pass
    return guid_list


def download_vc_redist(url, target_path, progress_callback=None):
    """Download VC++ redistributable from Microsoft."""
    logger.info(f"Downloading VC++ redist from: {url}")
    if progress_callback:
        progress_callback(0, 1, "Downloading VC++ Redistributable...")

    try:
        urllib.request.urlretrieve(url, target_path)
        logger.info(f"Downloaded to: {target_path}")
        return True
    except Exception as e:
        logger.error(f"Download failed: {e}")
        return False


def install_vc_redist(variant="vc2015_2022_x64", progress_callback=None):
    """Download and install VC++ Redistributable."""
    url = VC_REDIST_URLS.get(variant)
    name = VC_REDIST_NAMES.get(variant, variant)
    if not url:
        logger.error(f"Unknown variant: {variant}")
        return {"success": False, "error": f"Unknown variant: {variant}"}

    temp_dir = tempfile.gettempdir()
    installer_path = os.path.join(temp_dir, f"vc_redist_{variant}.exe")

    if progress_callback:
        progress_callback(1, 4, f"Downloading {name}...")
    logger.info(f"Downloading {name} from {url}")
    try:
        urllib.request.urlretrieve(url, installer_path)
    except Exception as e:
        logger.error(f"Download failed: {e}")
        return {"success": False, "error": f"Download failed: {e}"}

    if progress_callback:
        progress_callback(2, 4, "Verifying installer...")
    if not os.path.exists(installer_path) or os.path.getsize(installer_path) < 100000:
        return {"success": False, "error": "Downloaded file invalid"}

    if progress_callback:
        progress_callback(3, 4, f"Installing {name}...")
    try:
        result = subprocess.run(
            [installer_path, "/install", "/passive", "/norestart"],
            capture_output=True, text=True, timeout=300
        )
        if result.returncode == 0:
            logger.info(f"Installed: {name}")
            if progress_callback:
                progress_callback(4, 4, f"{name} installed")
            return {"success": True, "variant": variant, "name": name}
        else:
            error_msg = f"Installer returned code {result.returncode}"
            logger.error(f"{error_msg}: {name}")
            if progress_callback:
                progress_callback(4, 4, error_msg)
            return {"success": False, "error": error_msg, "variant": variant}
    except subprocess.TimeoutExpired:
        logger.error(f"Timeout installing {name}")
        return {"success": False, "error": "Timeout", "variant": variant}
    except Exception as e:
        logger.error(f"Install error: {e}")
        return {"success": False, "error": str(e), "variant": variant}
    finally:
        try:
            if os.path.exists(installer_path):
                os.remove(installer_path)
        except Exception:
            pass


def uninstall_vc_redist(guid, name="", progress_callback=None):
    """Uninstall VC++ redist by GUID using msiexec."""
    if not guid:
        return {"success": False, "error": "No GUID"}
    guid_fmt = f"{{{guid}}}" if not guid.startswith("{") else guid
    label = name or guid
    logger.info(f"Uninstalling: {label}")

    if progress_callback:
        progress_callback(0, 1, f"Uninstalling {label}...")
    try:
        result = subprocess.run(
            ["msiexec", "/x", guid_fmt, "/quiet", "/norestart"],
            capture_output=True, text=True, timeout=120
        )
        if result.returncode == 0:
            logger.info(f"Uninstalled: {label}")
            return {"success": True, "product": label}
        elif result.returncode == 1605:
            logger.info(f"Already removed: {label}")
            return {"success": True, "product": label, "note": "Already removed"}
        else:
            msg = f"msiexec returned {result.returncode}"
            logger.error(f"{msg}: {label}")
            return {"success": False, "error": msg, "product": label}
    except Exception as e:
        logger.error(f"Uninstall error: {e}")
        return {"success": False, "error": str(e), "product": label}


def uninstall_all_vc_redist(progress_callback=None):
    """Uninstall ALL detected VC++ redistributables."""
    guids = get_vc_redist_guids()
    results = []
    total = max(len(guids), 1)
    for i, entry in enumerate(guids):
        if progress_callback:
            progress_callback(i + 1, total, f"Uninstalling: {entry.get('name', entry['guid'])}")
        results.append(uninstall_vc_redist(entry["guid"], entry.get("name", "")))
        time.sleep(1)
    success = sum(1 for r in results if r.get("success"))
    logger.info(f"Uninstalled {success}/{len(results)} VC++ redistributables")
    return {"results": results, "total": len(results), "success_count": success}


def install_default_vc_redist(progress_callback=None):
    """Install both x64 and x86 VC++ 2015-2022 redistributables."""
    if progress_callback:
        progress_callback(1, 2, "Installing VC++ 2015-2022 x64...")
    r64 = install_vc_redist("vc2015_2022_x64", progress_callback)
    if progress_callback:
        progress_callback(2, 2, "Installing VC++ 2015-2022 x86...")
    r86 = install_vc_redist("vc2015_2022_x86", progress_callback)
    return {"x64": r64, "x86": r86, "overall": r64.get("success", False) and r86.get("success", False)}


def run_vc_install(progress_callback=None):
    """Main entry: detect + install latest VC++ redistributables."""
    logger.info("=== VC++ Redistributable Installation ===")
    if progress_callback:
        progress_callback(1, 3, "Checking current VC++ installation...")
    installed = detect_vc_versions()
    has_modern = check_vc_installed()
    if progress_callback:
        progress_callback(2, 3, "Installing latest VC++ Redistributables...")
    result = install_default_vc_redist(progress_callback)
    if progress_callback:
        progress_callback(3, 3, "VC++ installation complete")
    return {"previously_installed": len(installed), "has_modern": has_modern, "install_results": result}
