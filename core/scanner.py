"""
Autodesk Scanner Module
Scans registry for installed Autodesk products
"""
import winreg
import logging

logger = logging.getLogger(__name__)

AUTODESK_KEYWORDS = [
    'Autodesk', 'AutoCAD', 'Revit', '3ds Max', 'Maya',
    'Inventor', 'Navisworks', 'Civil 3D', 'Fusion 360',
    '3ds Max', 'AutoCAD LT', 'AutoCAD Architecture',
    'AutoCAD MEP', 'AutoCAD Plant 3D', 'AutoCAD Electrical',
    'Advance Steel', 'Alias', 'Arnold', 'AutoCAD Map 3D',
    'BIM 360', 'CADmep', 'Character Generator', 'Dynamo',
    'DWG TrueView', 'Factory Design Utilities', 'Flame',
    'FormIt', 'Fusion', 'Helius Composite', 'InfraWorks',
    'Insight', 'Inventor', 'Inventor HSM', 'Inventor LT',
    'Maya LT', 'Maya Creative', 'Media & Entertainment',
    'Meshmixer', 'MotionBuilder', 'Mudbox', 'Netfabb',
    'PartMaker', 'Point Layout', 'PowerInspect', 'PowerMill',
    'PowerShape', 'ReCap', 'ReCap Pro', 'Revit LT',
    'Robot Structural Analysis', 'Shotgun', 'SketchBook',
    'Smoke', 'Stingray', 'Structural Bridge Design',
    'Substance 3D', 'Substance Painter', 'Tandem',
    'Tinkercad', 'TruComposites', 'TruNest', 'Vault',
    'VRED', 'Within Medical'
]

def scan_registry():
    """Scan Uninstall registry key for Autodesk products."""
    products = []
    reg_paths = [
        r"SOFTWARE\Microsoft\Windows\CurrentVersion\Uninstall",
        r"SOFTWARE\WOW6432Node\Microsoft\Windows\CurrentVersion\Uninstall",
    ]
    
    for reg_path in reg_paths:
        try:
            key = winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, reg_path, 0, winreg.KEY_READ | winreg.KEY_WOW64_64KEY)
            _scan_key(key, reg_path, products)
            winreg.CloseKey(key)
        except PermissionError:
            logger.warning(f"No permission to read: {reg_path}")
        except FileNotFoundError:
            logger.warning(f"Registry path not found: {reg_path}")
        except Exception as e:
            logger.error(f"Error scanning {reg_path}: {e}")
    
    # Sort by name
    products.sort(key=lambda x: x.get('name', '').lower())
    logger.info(f"Found {len(products)} Autodesk products")
    return products

def _scan_key(key, reg_path, products):
    """Scan individual registry key."""
    i = 0
    while True:
        try:
            subkey_name = winreg.EnumKey(key, i)
            subkey_path = f"{reg_path}\\{subkey_name}"
            try:
                subkey = winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, subkey_path, 0, winreg.KEY_READ | winreg.KEY_WOW64_64KEY)
                _check_subkey(subkey, subkey_name, products)
                winreg.CloseKey(subkey)
            except (OSError, PermissionError):
                pass
            i += 1
        except OSError:
            break

def _check_subkey(subkey, guid, products):
    """Check if a registry subkey represents an Autodesk product."""
    try:
        display_name, _ = winreg.QueryValueEx(subkey, "DisplayName")
        if display_name and any(kw.lower() in display_name.lower() for kw in AUTODESK_KEYWORDS):
            version = ""
            try:
                version, _ = winreg.QueryValueEx(subkey, "DisplayVersion")
            except FileNotFoundError:
                pass
            products.append({
                "name": display_name.strip(),
                "guid": guid.strip('{}'),
                "version": version.strip() if version else ""
            })
    except FileNotFoundError:
        pass
    except Exception as e:
        logger.debug(f"Error reading subkey: {e}")

def get_autodesk_paths():
    """Get common Autodesk installation paths."""
    import os
    paths = []
    base_dirs = [
        os.environ.get("ProgramFiles", "C:\\Program Files"),
        os.environ.get("ProgramFiles(x86)", "C:\\Program Files (x86)"),
        os.environ.get("ProgramData", "C:\\ProgramData"),
        os.environ.get("LOCALAPPDATA", ""),
    ]
    for base in base_dirs:
        if base and os.path.exists(base):
            for item in os.listdir(base):
                if 'Autodesk' in item:
                    paths.append(os.path.join(base, item))
    return paths

def scan_all():
    """Run all scans and return combined results."""
    products = scan_registry()
    paths = get_autodesk_paths()
    return {
        "products": products,
        "paths": paths,
        "count": len(products)
    }
