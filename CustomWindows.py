from __future__ import annotations

import base64
import ctypes
import json
import os
import shutil
import subprocess
import sys
import threading
import time
from ctypes import wintypes
from dataclasses import dataclass
from typing import Callable, Optional

if sys.platform != "win32":
    print("Эта программа предназначена только для Windows 10 и Windows 11.")
    sys.exit(1)

import winreg

from PyQt5.QtCore import (
    QEasingCurve,
    QFileInfo,
    QPropertyAnimation,
    QRect,
    QRectF,
    Qt,
    QThread,
    QTimer,
    pyqtProperty,
    pyqtSignal,
)
from PyQt5.QtGui import (
    QBrush,
    QColor,
    QIcon,
    QLinearGradient,
    QPainter,
    QPainterPath,
    QPen,
    QPixmap,
)
from PyQt5.QtWidgets import (
    QApplication,
    QCheckBox,
    QColorDialog,
    QComboBox,
    QFileDialog,
    QFileIconProvider,
    QFrame,
    QHBoxLayout,
    QInputDialog,
    QLabel,
    QLineEdit,
    QListWidget,
    QListWidgetItem,
    QMainWindow,
    QMessageBox,
    QPushButton,
    QScrollArea,
    QSizePolicy,
    QVBoxLayout,
    QWidget,
)

APP_USER_MODEL_ID = "CustomWindows.ControlCenter.App"

CREATE_NO_WINDOW = 0x08000000
HWND_BROADCAST = 0xFFFF
WM_SETTINGCHANGE = 0x001A
WM_THEMECHANGED = 0x031A
WM_DWMCOLORIZATIONCOLORCHANGED = 0x0320
SMTO_NORMAL = 0x0000
SMTO_ABORTIFHUNG = 0x0002

SPI_SETMOUSE = 0x0004
SPI_SETDESKWALLPAPER = 0x0014
SPI_SETANIMATION = 0x0049
SPI_SETCURSORS = 0x0057
SPI_SETMENUSHOWDELAY = 0x006B
SPIF_UPDATEINIFILE = 0x0001
SPIF_SENDCHANGE = 0x0002

COLOR_HIGHLIGHT = 13
COLOR_HIGHLIGHTTEXT = 14
COLOR_HOTLIGHT = 26

SHCNE_ASSOCCHANGED = 0x08000000
SHCNF_IDLIST = 0x0000
CSIDL_DESKTOPDIRECTORY = 0x0010

REG_64 = winreg.KEY_WOW64_64KEY

CBS_REG_PATH = r"SOFTWARE\Microsoft\Windows\CurrentVersion\Component Based Servicing"
CUSTOM_BACKUP_PATH = r"Software\CustomWindows"
NAMING_TEMPLATES_PATH = (
    r"Software\Microsoft\Windows\CurrentVersion\Explorer\NamingTemplates"
)

_CBS_PRIV_CS = (
    "using System; "
    "using System.Runtime.InteropServices; "
    "public static class CbsPrivHelper { "
    '[DllImport("advapi32.dll", ExactSpelling = true, SetLastError = true)] '
    "private static extern bool AdjustTokenPrivileges(IntPtr htok, bool disall, ref TokPriv1Luid newst, int len, IntPtr prev, IntPtr relen); "
    '[DllImport("advapi32.dll", ExactSpelling = true, SetLastError = true)] '
    "private static extern bool OpenProcessToken(IntPtr h, int acc, ref IntPtr phtok); "
    '[DllImport("advapi32.dll", SetLastError = true, CharSet = CharSet.Unicode)] '
    "private static extern bool LookupPrivilegeValue(string host, string name, ref long pluid); "
    '[DllImport("kernel32.dll", SetLastError = true)] '
    "private static extern bool CloseHandle(IntPtr h); "
    "[StructLayout(LayoutKind.Sequential, Pack = 1)] "
    "private struct TokPriv1Luid { public int Count; public long Luid; public int Attr; } "
    "public static bool Enable(string privilege) { "
    "IntPtr htok = IntPtr.Zero; "
    "if (!OpenProcessToken(System.Diagnostics.Process.GetCurrentProcess().Handle, 0x0028, ref htok)) return false; "
    "try { "
    "TokPriv1Luid tp; tp.Count = 1; tp.Luid = 0; tp.Attr = 0x00000002; "
    "if (!LookupPrivilegeValue(null, privilege, ref tp.Luid)) return false; "
    "return AdjustTokenPrivileges(htok, false, ref tp, 0, IntPtr.Zero, IntPtr.Zero); "
    "} finally { CloseHandle(htok); } "
    "} }"
)

ACCENT_PRESETS: list[tuple[str, str]] = [
    ("Синий Windows", "#0078D4"),
    ("Изумрудный", "#10B981"),
    ("Фиолетовый", "#8B5CF6"),
    ("Малиновый", "#E11D48"),
    ("Янтарный", "#F59E0B"),
    ("Бирюзовый", "#06B6D4"),
    ("Красный", "#DC2626"),
    ("Розовый", "#EC4899"),
    ("Графитовый", "#4B5563"),
    ("Лаймовый", "#65A30D"),
]

SELECTION_PRESETS: list[tuple[str, str]] = [
    ("Стандартный синий", "#0078D7"),
    ("Графитовый", "#52525B"),
    ("Изумрудный", "#10B981"),
    ("Фиолетовый", "#7C3AED"),
    ("Малиновый", "#E11D48"),
    ("Оранжевый", "#EA580C"),
    ("Бирюзовый", "#0891B2"),
    ("Золотой", "#CA8A04"),
    ("Неон-розовый", "#DB2777"),
    ("Индиго", "#4F46E5"),
]

WALLPAPER_STYLES: list[tuple[str, str, str]] = [
    ("Заполнение", "10", "0"),
    ("По размеру", "6", "0"),
    ("Растянуть", "2", "0"),
    ("Замостить", "0", "1"),
    ("По центру", "0", "0"),
    ("Расширить", "22", "0"),
]

KEYBOARD_LAYOUT_CATALOG: list[tuple[str, str, str]] = [
    ("Русский (ЙЦУКЕН)", "ru-RU", "0419:00000419"),
    ("Русский (Машинопись)", "ru-RU", "0419:00010419"),
    ("Английский — США (QWERTY)", "en-US", "0409:00000409"),
    ("Английский — Великобритания", "en-GB", "0809:00000809"),
    ("Украинский (расширенная)", "uk-UA", "0422:00020422"),
    ("Украинский (стандартная)", "uk-UA", "0422:00000422"),
    ("Белорусский", "be-BY", "0423:00000423"),
    ("Казахский", "kk-KZ", "043F:0000043F"),
    ("Немецкий (QWERTZ)", "de-DE", "0407:00000407"),
    ("Французский (AZERTY)", "fr-FR", "040C:0000040C"),
    ("Испанский", "es-ES", "0C0A:0000040A"),
    ("Итальянский", "it-IT", "0410:00000410"),
    ("Польский (программиста)", "pl-PL", "0415:00000415"),
    ("Турецкий (Q)", "tr-TR", "041F:0000041F"),
    ("Чешский", "cs-CZ", "0405:00000405"),
    ("Португальский (Бразилия)", "pt-BR", "0416:00000416"),
    (
        "Японский (Microsoft IME)",
        "ja-JP",
        "0411:{03B5835F-F03C-411B-9CE2-AA23E1171E36}{A76C93D9-5523-4E90-AAFA-4DB112F9AC76}",
    ),
    (
        "Китайский упрощённый (Pinyin)",
        "zh-CN",
        "0804:{81D4E9C9-1D3B-41BC-9E6C-4B40BF79E35E}{FA550B04-5AD7-411F-A5AC-CA038EC515D7}",
    ),
    (
        "Корейский (Microsoft IME)",
        "ko-KR",
        "0412:{A028AE76-01B1-46C2-99C4-ACD9858AE02F}{B5FE1F02-D5F2-4445-9C03-C568F23C99A1}",
    ),
    ("Арабский (101)", "ar-SA", "0401:00000401"),
]

SYSTEM_REGIONS: list[tuple[str, int, str]] = [
    ("Россия", 203, "ru-RU"),
    ("США", 244, "en-US"),
    ("Великобритания", 242, "en-GB"),
    ("Беларусь", 29, "be-BY"),
    ("Казахстан", 137, "kk-KZ"),
    ("Украина", 241, "uk-UA"),
    ("Германия", 94, "de-DE"),
    ("Польша", 191, "pl-PL"),
    ("Франция", 84, "fr-FR"),
    ("Турция", 235, "tr-TR"),
    ("Нидерланды", 176, "nl-NL"),
    ("Испания", 217, "es-ES"),
    ("Италия", 118, "it-IT"),
    ("Канада", 39, "en-CA"),
    ("Австралия", 12, "en-AU"),
    ("Япония", 122, "ja-JP"),
    ("Китай", 45, "zh-CN"),
    ("Южная Корея", 134, "ko-KR"),
    ("Бразилия", 32, "pt-BR"),
    ("ОАЭ", 224, "ar-AE"),
    ("Сербия", 271, "sr-Latn-RS"),
    ("Грузия", 88, "ka-GE"),
    ("Армения", 7, "hy-AM"),
    ("Узбекистан", 247, "uz-Latn-UZ"),
]

LANGUAGE_DISPLAY_NAMES: dict[str, str] = {
    "ru-ru": "Русский",
    "en-us": "English (United States)",
    "en-gb": "English (United Kingdom)",
    "uk-ua": "Українська",
    "be-by": "Беларуская",
    "kk-kz": "Қазақша",
    "de-de": "Deutsch",
    "fr-fr": "Français",
    "es-es": "Español",
    "it-it": "Italiano",
    "pl-pl": "Polski",
    "tr-tr": "Türkçe",
    "cs-cz": "Čeština",
    "pt-br": "Português (Brasil)",
    "pt-pt": "Português (Portugal)",
    "ja-jp": "日本語 (Japanese)",
    "zh-cn": "中文 (简体 / Chinese Simplified)",
    "zh-tw": "中文 (繁體 / Chinese Traditional)",
    "ko-kr": "한국어 (Korean)",
    "ar-sa": "العربية (Arabic)",
}

CURSOR_ROLES = [
    "Arrow",
    "Help",
    "AppStarting",
    "Wait",
    "Crosshair",
    "IBeam",
    "NWPen",
    "No",
    "SizeNS",
    "SizeWE",
    "SizeNWSE",
    "SizeNESW",
    "SizeAll",
    "UpArrow",
    "Hand",
]

CURSOR_EXTRA_ROLES = ["Pin", "Person"]

CURSOR_MATCH_KEYWORDS: dict[str, tuple[str, ...]] = {
    "Arrow": ("arrow", "normal", "pointer", "default", "select", "обычн", "основн", "стрелк"),
    "Help": ("help", "question", "справк", "помощ"),
    "AppStarting": ("appstart", "working", "work", "background", "bg", "фон"),
    "Wait": ("wait", "busy", "loading", "hourglass", "занят", "ожидан"),
    "Crosshair": ("cross", "precision", "prec", "target", "точн", "прицел"),
    "IBeam": ("ibeam", "beam", "text", "текст"),
    "NWPen": ("nwpen", "pen", "handwrit", "pencil", "рукопис", "перо"),
    "No": ("unavailable", "unavail", "no", "deny", "block", "недоступ", "запрет"),
    "SizeNS": ("sizens", "vertical", "vert", "ns", "вертик"),
    "SizeWE": ("sizewe", "horizontal", "horz", "we", "горизонт"),
    "SizeNWSE": ("sizenwse", "dgn1", "diag1", "nwse", "диаг1"),
    "SizeNESW": ("sizenesw", "dgn2", "diag2", "nesw", "диаг2"),
    "SizeAll": ("sizeall", "move", "all", "перемещ"),
    "UpArrow": ("uparrow", "alternate", "alt", "up", "альтерн"),
    "Hand": ("hand", "link", "finger", "ссылк", "рук"),
}

_user32 = ctypes.windll.user32
_user32.SendMessageTimeoutW.argtypes = [
    wintypes.HWND,
    wintypes.UINT,
    wintypes.WPARAM,
    wintypes.LPARAM,
    wintypes.UINT,
    wintypes.UINT,
    ctypes.POINTER(wintypes.DWORD),
]
_user32.SendMessageTimeoutW.restype = wintypes.LPARAM

_user32.SystemParametersInfoW.argtypes = [
    wintypes.UINT,
    wintypes.UINT,
    ctypes.c_void_p,
    wintypes.UINT,
]
_user32.SystemParametersInfoW.restype = wintypes.BOOL

_user32.SetSysColors.argtypes = [
    ctypes.c_int,
    ctypes.POINTER(ctypes.c_int),
    ctypes.POINTER(wintypes.DWORD),
]
_user32.SetSysColors.restype = wintypes.BOOL

_user32.DestroyIcon.argtypes = [wintypes.HICON]
_user32.DestroyIcon.restype = wintypes.BOOL

_shell32 = ctypes.windll.shell32
_shell32.SHChangeNotify.argtypes = [
    wintypes.LONG,
    wintypes.UINT,
    ctypes.c_void_p,
    ctypes.c_void_p,
]
_shell32.SHChangeNotify.restype = None

_shell32.ExtractIconExW.argtypes = [
    wintypes.LPCWSTR,
    ctypes.c_int,
    ctypes.POINTER(wintypes.HICON),
    ctypes.POINTER(wintypes.HICON),
    wintypes.UINT,
]
_shell32.ExtractIconExW.restype = wintypes.UINT

_shell32.SHGetFolderPathW.argtypes = [
    wintypes.HWND,
    ctypes.c_int,
    wintypes.HANDLE,
    wintypes.DWORD,
    wintypes.LPWSTR,
]
_shell32.SHGetFolderPathW.restype = ctypes.HRESULT

try:
    _shell32.SetCurrentProcessExplicitAppUserModelID.argtypes = [wintypes.LPCWSTR]
    _shell32.SetCurrentProcessExplicitAppUserModelID.restype = ctypes.HRESULT
except Exception:
    pass


class ANIMATIONINFO(ctypes.Structure):
    _fields_ = [
        ("cbSize", wintypes.UINT),
        ("iMinAnimate", ctypes.c_int),
    ]


def set_app_user_model_id(app_id: str) -> None:
    try:
        _shell32.SetCurrentProcessExplicitAppUserModelID(app_id)
    except Exception:
        pass


def _extract_icon_from_binary(exe_path: str) -> QIcon:
    icon = QIcon()
    try:
        from PyQt5.QtWinExtras import QtWin

        large = (wintypes.HICON * 1)()
        small = (wintypes.HICON * 1)()
        count = _shell32.ExtractIconExW(exe_path, 0, large, small, 1)
        if count > 0:
            for arr in (large, small):
                hicon = arr[0]
                if hicon:
                    try:
                        pix = QtWin.fromHICON(hicon)
                        if not pix.isNull():
                            icon.addPixmap(pix)
                    finally:
                        _user32.DestroyIcon(hicon)
    except Exception:
        pass
    return icon


def load_app_icon() -> QIcon:
    if getattr(sys, "frozen", False):
        exe_path = sys.executable
        icon = _extract_icon_from_binary(exe_path)
        if not icon.isNull():
            return icon
        return QFileIconProvider().icon(QFileInfo(exe_path))

    script_dir = os.path.dirname(os.path.abspath(__file__))
    stem = os.path.splitext(os.path.basename(__file__))[0]
    for candidate in (f"{stem}.ico", "icon.ico", "app.ico"):
        ico_path = os.path.join(script_dir, candidate)
        if os.path.isfile(ico_path):
            ic = QIcon(ico_path)
            if not ic.isNull():
                return ic

    icon = _extract_icon_from_binary(sys.executable)
    if not icon.isNull():
        return icon
    return QFileIconProvider().icon(QFileInfo(sys.executable))


def apply_dark_titlebar(hwnd: int) -> None:
    try:
        dwmapi = ctypes.windll.dwmapi
        value = ctypes.c_int(1)
        res = dwmapi.DwmSetWindowAttribute(
            ctypes.c_void_p(hwnd), 20, ctypes.byref(value), ctypes.sizeof(value)
        )
        if res != 0:
            dwmapi.DwmSetWindowAttribute(
                ctypes.c_void_p(hwnd), 19, ctypes.byref(value), ctypes.sizeof(value)
            )
    except Exception:
        pass


def is_admin() -> bool:
    try:
        return bool(_shell32.IsUserAnAdmin())
    except Exception:
        return False


def relaunch_as_admin() -> None:
    if getattr(sys, "frozen", False):
        exe = sys.executable
        params = " ".join(f'"{arg}"' for arg in sys.argv[1:])
    else:
        exe = sys.executable
        params = " ".join(f'"{arg}"' for arg in sys.argv)
    _shell32.ShellExecuteW(None, "runas", exe, params, None, 1)
    sys.exit(0)


def detect_windows_info() -> tuple[str, int, str]:
    ver = sys.getwindowsversion()
    build = ver.build
    os_name = "Windows 11" if build >= 22000 else "Windows 10"
    edition = str(
        reg_read(
            winreg.HKEY_LOCAL_MACHINE,
            r"SOFTWARE\Microsoft\Windows NT\CurrentVersion",
            "EditionID",
            "",
        )
        or ""
    )
    return os_name, build, edition


def is_windows_home(edition: str) -> bool:
    ed = edition.lower()
    return ed.startswith("core") or "home" in ed


def get_desktop_path() -> str:
    buf = ctypes.create_unicode_buffer(wintypes.MAX_PATH)
    if _shell32.SHGetFolderPathW(None, CSIDL_DESKTOPDIRECTORY, None, 0, buf) == 0:
        if buf.value and os.path.isdir(buf.value):
            return buf.value
    return os.path.join(os.path.expanduser("~"), "Desktop")


def clean_existing_desktop_shortcuts() -> int:
    desktop = get_desktop_path()
    if not os.path.isdir(desktop):
        return 0

    suffixes = (" — ярлык", " - ярлык", " — shortcut", " - shortcut")
    renamed = 0

    for fname in os.listdir(desktop):
        if not fname.lower().endswith(".lnk"):
            continue
        stem, ext = os.path.splitext(fname)
        low_stem = stem.lower()
        new_stem = stem
        for sfx in suffixes:
            if low_stem.endswith(sfx):
                new_stem = stem[: len(stem) - len(sfx)].rstrip()
                break
        if new_stem != stem and new_stem:
            src = os.path.join(desktop, fname)
            dst = os.path.join(desktop, new_stem + ext)
            if not os.path.exists(dst):
                try:
                    os.rename(src, dst)
                    renamed += 1
                except OSError:
                    pass

    if renamed > 0:
        broadcast_setting_change(["ShellState"], refresh_shell=True)
    return renamed


def run_powershell(command: str, timeout: int = 25) -> tuple[int, str, str]:
    wrapped = f"[Console]::OutputEncoding = [System.Text.Encoding]::UTF8;\n{command}"
    encoded = base64.b64encode(wrapped.encode("utf-16-le")).decode("ascii")
    res = subprocess.run(
        [
            "powershell",
            "-NoProfile",
            "-NonInteractive",
            "-ExecutionPolicy",
            "Bypass",
            "-EncodedCommand",
            encoded,
        ],
        creationflags=CREATE_NO_WINDOW,
        capture_output=True,
        timeout=timeout,
    )

    def _decode(data: bytes) -> str:
        if not data:
            return ""
        for enc in ("utf-8", "cp866", "cp1251"):
            try:
                return data.decode(enc).strip()
            except UnicodeDecodeError:
                continue
        return data.decode("cp866", errors="replace").strip()

    return res.returncode, _decode(res.stdout), _decode(res.stderr)


def cbs_grant_admin_access() -> None:
    ps = (
        "$ErrorActionPreference = 'Stop'\n"
        "$cs = @'\n"
        f"{_CBS_PRIV_CS}\n"
        "'@\n"
        "Add-Type -TypeDefinition $cs\n"
        "if (-not [CbsPrivHelper]::Enable('SeTakeOwnershipPrivilege')) {\n"
        "    throw 'Не удалось включить привилегию SeTakeOwnershipPrivilege.'\n"
        "}\n"
        "[void][CbsPrivHelper]::Enable('SeRestorePrivilege')\n"
        f"$subKey = '{CBS_REG_PATH}'\n"
        "$adminSid = New-Object System.Security.Principal.SecurityIdentifier('S-1-5-32-544')\n"
        "$baseKey = [Microsoft.Win32.RegistryKey]::OpenBaseKey(\n"
        "    [Microsoft.Win32.RegistryHive]::LocalMachine,\n"
        "    [Microsoft.Win32.RegistryView]::Registry64\n"
        ")\n"
        "$key = $baseKey.OpenSubKey(\n"
        "    $subKey,\n"
        "    [Microsoft.Win32.RegistryKeyPermissionCheck]::ReadWriteSubTree,\n"
        "    [System.Security.AccessControl.RegistryRights]::TakeOwnership\n"
        ")\n"
        "if ($null -eq $key) { throw 'Не найден раздел Component Based Servicing.' }\n"
        "$aclOwner = New-Object System.Security.AccessControl.RegistrySecurity\n"
        "$aclOwner.SetOwner($adminSid)\n"
        "$key.SetAccessControl($aclOwner)\n"
        "$key.Close()\n"
        "$key = $baseKey.OpenSubKey(\n"
        "    $subKey,\n"
        "    [Microsoft.Win32.RegistryKeyPermissionCheck]::ReadWriteSubTree,\n"
        "    ([System.Security.AccessControl.RegistryRights]::ChangePermissions -bor "
        "[System.Security.AccessControl.RegistryRights]::ReadPermissions)\n"
        ")\n"
        "$acl = $key.GetAccessControl([System.Security.AccessControl.AccessControlSections]::Access)\n"
        "$rule = New-Object System.Security.AccessControl.RegistryAccessRule(\n"
        "    $adminSid,\n"
        "    [System.Security.AccessControl.RegistryRights]::FullControl,\n"
        "    [System.Security.AccessControl.InheritanceFlags]::None,\n"
        "    [System.Security.AccessControl.PropagationFlags]::None,\n"
        "    [System.Security.AccessControl.AccessControlType]::Allow\n"
        ")\n"
        "$acl.AddAccessRule($rule)\n"
        "$key.SetAccessControl($acl)\n"
        "$key.Close()\n"
        "$baseKey.Close()\n"
    )
    code, _, err = run_powershell(ps, timeout=25)
    if code != 0:
        raise RuntimeError(
            err or "Не удалось получить права на ветку Component Based Servicing."
        )


def cbs_restore_trustedinstaller() -> None:
    ps = (
        "$ErrorActionPreference = 'SilentlyContinue'\n"
        "$cs = @'\n"
        f"{_CBS_PRIV_CS}\n"
        "'@\n"
        "Add-Type -TypeDefinition $cs\n"
        "[void][CbsPrivHelper]::Enable('SeTakeOwnershipPrivilege')\n"
        "[void][CbsPrivHelper]::Enable('SeRestorePrivilege')\n"
        f"$subKey = '{CBS_REG_PATH}'\n"
        "$adminSid = New-Object System.Security.Principal.SecurityIdentifier('S-1-5-32-544')\n"
        "$tiSid = New-Object System.Security.Principal.SecurityIdentifier("
        "'S-1-5-80-956008885-3418522649-1831038044-1853292631-2271478464')\n"
        "$baseKey = [Microsoft.Win32.RegistryKey]::OpenBaseKey(\n"
        "    [Microsoft.Win32.RegistryHive]::LocalMachine,\n"
        "    [Microsoft.Win32.RegistryView]::Registry64\n"
        ")\n"
        "$rights = (\n"
        "    [System.Security.AccessControl.RegistryRights]::ChangePermissions -bor\n"
        "    [System.Security.AccessControl.RegistryRights]::TakeOwnership -bor\n"
        "    [System.Security.AccessControl.RegistryRights]::ReadPermissions\n"
        ")\n"
        "$key = $baseKey.OpenSubKey($subKey, "
        "[Microsoft.Win32.RegistryKeyPermissionCheck]::ReadWriteSubTree, $rights)\n"
        "if ($null -ne $key) {\n"
        "    $acl = $key.GetAccessControl(\n"
        "        [System.Security.AccessControl.AccessControlSections]::Access -bor\n"
        "        [System.Security.AccessControl.AccessControlSections]::Owner\n"
        "    )\n"
        "    $rule = New-Object System.Security.AccessControl.RegistryAccessRule(\n"
        "        $adminSid,\n"
        "        [System.Security.AccessControl.RegistryRights]::FullControl,\n"
        "        [System.Security.AccessControl.InheritanceFlags]::None,\n"
        "        [System.Security.AccessControl.PropagationFlags]::None,\n"
        "        [System.Security.AccessControl.AccessControlType]::Allow\n"
        "    )\n"
        "    [void]$acl.RemoveAccessRuleSpecific($rule)\n"
        "    $acl.SetOwner($tiSid)\n"
        "    $key.SetAccessControl($acl)\n"
        "    $key.Close()\n"
        "}\n"
        "$baseKey.Close()\n"
    )
    try:
        run_powershell(ps, timeout=25)
    except Exception:
        pass


def open_defender_settings() -> None:
    legacy_path = os.path.expandvars(r"%ProgramFiles%\Windows Defender\MSASCui.exe")
    target = (
        legacy_path
        if os.path.exists(legacy_path)
        else "windowsdefender://Threatsettings"
    )
    os.startfile(target)


def check_tamper_protection() -> Optional[bool]:
    try:
        code, out, _ = run_powershell(
            "(Get-MpComputerStatus).IsTamperProtected", timeout=8
        )
        if code == 0 and out:
            low = out.strip().lower()
            if low == "true":
                return True
            if low == "false":
                return False
    except Exception:
        pass

    val = reg_read(
        winreg.HKEY_LOCAL_MACHINE,
        r"SOFTWARE\Microsoft\Windows Defender\Features",
        "TamperProtection",
        None,
    )
    if val in (1, 5):
        return True
    if val in (0, 4):
        return False
    return None


def _send_setting_change_sync(
    areas: list[str],
    send_theme_msg: bool = False,
    dwm_color_argb: Optional[int] = None,
) -> None:
    result = wintypes.DWORD(0)
    if dwm_color_argb is not None:
        try:
            _user32.SendMessageTimeoutW(
                HWND_BROADCAST,
                WM_DWMCOLORIZATIONCOLORCHANGED,
                wintypes.WPARAM(dwm_color_argb),
                1,
                SMTO_ABORTIFHUNG | SMTO_NORMAL,
                2000,
                ctypes.byref(result),
            )
        except Exception:
            pass

    for area in areas:
        try:
            buf = ctypes.create_unicode_buffer(area)
            _user32.SendMessageTimeoutW(
                HWND_BROADCAST,
                WM_SETTINGCHANGE,
                0,
                ctypes.addressof(buf),
                SMTO_ABORTIFHUNG | SMTO_NORMAL,
                2000,
                ctypes.byref(result),
            )
        except Exception:
            pass

    if send_theme_msg:
        try:
            _user32.SendMessageTimeoutW(
                HWND_BROADCAST,
                WM_THEMECHANGED,
                0,
                0,
                SMTO_ABORTIFHUNG | SMTO_NORMAL,
                2000,
                ctypes.byref(result),
            )
        except Exception:
            pass


def broadcast_setting_change(
    areas: list[str] | None = None,
    send_theme_msg: bool = False,
    refresh_shell: bool = False,
    dwm_color_argb: Optional[int] = None,
) -> None:
    target_areas = areas or ["ImmersiveColorSet"]

    def worker():
        _send_setting_change_sync(
            target_areas,
            send_theme_msg=send_theme_msg,
            dwm_color_argb=dwm_color_argb,
        )
        if refresh_shell:
            try:
                _shell32.SHChangeNotify(SHCNE_ASSOCCHANGED, SHCNF_IDLIST, None, None)
            except Exception:
                pass

    threading.Thread(target=worker, daemon=True).start()


def reg_read(root, subkey: str, name: str, default=None):
    try:
        with winreg.OpenKey(root, subkey, 0, winreg.KEY_READ | REG_64) as key:
            val, _ = winreg.QueryValueEx(key, name)
            return val
    except OSError:
        return default


def reg_write(root, subkey: str, name: str, value, reg_type: int) -> None:
    with winreg.CreateKeyEx(
        root, subkey, 0, winreg.KEY_SET_VALUE | REG_64
    ) as key:
        winreg.SetValueEx(key, name, 0, reg_type, value)


def reg_enum_values(root, subkey: str) -> list[tuple[str, object]]:
    items: list[tuple[str, object]] = []
    try:
        with winreg.OpenKey(root, subkey, 0, winreg.KEY_READ | REG_64) as key:
            idx = 0
            while True:
                try:
                    name, val, _ = winreg.EnumValue(key, idx)
                    items.append((name, val))
                    idx += 1
                except OSError:
                    break
    except OSError:
        pass
    return items


def reg_enum_subkeys(root, subkey: str) -> list[str]:
    names: list[str] = []
    try:
        with winreg.OpenKey(root, subkey, 0, winreg.KEY_READ | REG_64) as key:
            idx = 0
            while True:
                try:
                    names.append(winreg.EnumKey(key, idx))
                    idx += 1
                except OSError:
                    break
    except OSError:
        pass
    return names


def reg_delete_value(root, subkey: str, name: str) -> None:
    try:
        with winreg.OpenKey(root, subkey, 0, winreg.KEY_SET_VALUE | REG_64) as key:
            winreg.DeleteValue(key, name)
    except OSError:
        pass


def reg_key_exists(root, subkey: str) -> bool:
    try:
        with winreg.OpenKey(root, subkey, 0, winreg.KEY_READ | REG_64):
            return True
    except OSError:
        return False


def reg_delete_tree(root, subkey: str) -> None:
    try:
        with winreg.OpenKey(
            root, subkey, 0, winreg.KEY_ALL_ACCESS | REG_64
        ) as key:
            while True:
                try:
                    child = winreg.EnumKey(key, 0)
                    reg_delete_tree(root, f"{subkey}\\{child}")
                except OSError:
                    break
        winreg.DeleteKeyEx(root, subkey, REG_64, 0)
    except FileNotFoundError:
        pass


def restart_explorer(with_start_menu: bool = False) -> None:
    cmd = ["taskkill", "/f", "/im", "explorer.exe"]
    if with_start_menu:
        cmd.extend(
            [
                "/im",
                "StartMenuExperienceHost.exe",
                "/im",
                "ShellExperienceHost.exe",
            ]
        )
    subprocess.run(cmd, creationflags=CREATE_NO_WINDOW, check=False)
    time.sleep(0.85)
    res = subprocess.run(
        ["tasklist", "/FI", "IMAGENAME eq explorer.exe"],
        creationflags=CREATE_NO_WINDOW,
        capture_output=True,
    )
    if b"explorer.exe" not in res.stdout.lower():
        subprocess.Popen(["explorer.exe"])


@dataclass
class InstalledKeyboardLayout:
    tag: str
    localized_name: str
    tip: str

    def display_text(self) -> str:
        for label, c_tag, c_tip in KEYBOARD_LAYOUT_CATALOG:
            if c_tag.lower() == self.tag.lower() and c_tip.lower() == self.tip.lower():
                return f"{label}  [{self.tag}]"
        name = self.localized_name or LANGUAGE_DISPLAY_NAMES.get(self.tag.lower(), self.tag)
        short_tip = self.tip if len(self.tip) <= 18 else "IME"
        return f"{name}  [{self.tag} • {short_tip}]" if short_tip else f"{name}  [{self.tag}]"


def _ps_escape(text: str) -> str:
    return text.replace("'", "''")


def get_keyboard_layouts() -> list[InstalledKeyboardLayout]:
    ps = r"""
    $list = Get-WinUserLanguageList
    $out = @()
    foreach ($l in $list) {
        $tips = @($l.InputMethodTips)
        if ($tips.Count -eq 0) {
            $out += [PSCustomObject]@{ Tag = [string]$l.LanguageTag; Name = [string]$l.LocalizedName; Tip = "" }
        } else {
            foreach ($t in $tips) {
                $out += [PSCustomObject]@{ Tag = [string]$l.LanguageTag; Name = [string]$l.LocalizedName; Tip = [string]$t }
            }
        }
    }
    ConvertTo-Json -InputObject $out -Compress
    """
    code, out, err = run_powershell(ps, timeout=15)
    if code != 0:
        raise RuntimeError(err or "Не удалось получить список раскладок.")
    if not out:
        return []
    raw = json.loads(out)
    if isinstance(raw, dict):
        raw = [raw]
    result: list[InstalledKeyboardLayout] = []
    for item in raw:
        if not isinstance(item, dict):
            continue
        tag = str(item.get("Tag") or "").strip()
        name = str(item.get("Name") or "").strip()
        tip = str(item.get("Tip") or "").strip()
        if tag:
            result.append(InstalledKeyboardLayout(tag=tag, localized_name=name, tip=tip))
    return result


def add_keyboard_layout(tag: str, tip: str) -> None:
    t_tag = _ps_escape(tag)
    t_tip = _ps_escape(tip)
    ps = f"""
    $list = Get-WinUserLanguageList
    $existing = $list | Where-Object {{ $_.LanguageTag -ieq '{t_tag}' }} | Select-Object -First 1
    if ($existing) {{
        if ('{t_tip}' -ne '' -and $existing.InputMethodTips -notcontains '{t_tip}') {{
            $existing.InputMethodTips.Add('{t_tip}')
        }}
    }} else {{
        $newLang = New-WinUserLanguageList -Language '{t_tag}'
        $entry = $newLang[0]
        if ('{t_tip}' -ne '') {{
            $entry.InputMethodTips.Clear()
            $entry.InputMethodTips.Add('{t_tip}')
        }}
        $list.Add($entry)
    }}
    Set-WinUserLanguageList $list -Force
    """
    code, _, err = run_powershell(ps, timeout=20)
    if code != 0:
        raise RuntimeError(err or "Ошибка при добавлении раскладки.")


def remove_keyboard_layout(tag: str, tip: str) -> None:
    t_tag = _ps_escape(tag)
    t_tip = _ps_escape(tip)
    ps = f"""
    $list = Get-WinUserLanguageList
    $total = 0
    foreach ($l in $list) {{ $total += [Math]::Max(1, $l.InputMethodTips.Count) }}
    if ($total -le 1) {{
        Write-Error "Нельзя удалить последнюю раскладку клавиатуры."
        exit 2
    }}
    for ($i = $list.Count - 1; $i -ge 0; $i--) {{
        if ($list[$i].LanguageTag -ieq '{t_tag}') {{
            if ('{t_tip}' -ne '' -and $list[$i].InputMethodTips.Count -gt 1) {{
                [void]$list[$i].InputMethodTips.Remove('{t_tip}')
            }} else {{
                $list.RemoveAt($i)
            }}
            break
        }}
    }}
    Set-WinUserLanguageList $list -Force
    """
    code, _, err = run_powershell(ps, timeout=20)
    if code != 0:
        raise RuntimeError(err or "Ошибка при удалении раскладки.")


def read_current_region_info() -> tuple[Optional[int], str]:
    HKCU = winreg.HKEY_CURRENT_USER
    nation = reg_read(HKCU, r"Control Panel\International\Geo", "Nation", None)
    geo_id: Optional[int] = None
    if nation is not None:
        try:
            geo_id = int(str(nation).strip())
        except ValueError:
            geo_id = None
    culture = str(
        reg_read(HKCU, r"Control Panel\International", "LocaleName", "") or ""
    )
    return geo_id, culture


def apply_system_region(geo_id: int, culture: Optional[str] = None) -> None:
    code, _, err = run_powershell(f"Set-WinHomeLocation -GeoId {int(geo_id)}", timeout=15)
    if code != 0:
        raise RuntimeError(err or "Не удалось изменить регион системы.")
    if culture:
        c_esc = _ps_escape(culture)
        code2, _, err2 = run_powershell(f"Set-Culture -CultureInfo '{c_esc}'", timeout=15)
        if code2 != 0:
            raise RuntimeError(err2 or "Регион изменён, но не удалось сменить региональный формат.")
    broadcast_setting_change(["intl"])


def read_installed_ui_languages() -> tuple[list[str], str]:
    HKLM = winreg.HKEY_LOCAL_MACHINE
    HKCU = winreg.HKEY_CURRENT_USER

    installed = reg_enum_subkeys(
        HKLM, r"SYSTEM\CurrentControlSet\Control\MUI\UILanguages"
    )
    installed = sorted(set(installed), key=lambda s: s.lower())

    current = ""
    for root, subkey, val_name in (
        (HKCU, r"Control Panel\Desktop", "PreferredUILanguages"),
        (HKCU, r"Control Panel\Desktop\MuiCached", "MachinePreferredUILanguages"),
    ):
        val = reg_read(root, subkey, val_name, None)
        if isinstance(val, list) and val:
            current = str(val[0]).strip()
            break
        if isinstance(val, str) and val.strip():
            current = val.strip()
            break

    if not current and installed:
        current = installed[0]
    elif current and all(x.lower() != current.lower() for x in installed):
        installed.insert(0, current)

    return installed, current


def format_language_label(tag: str) -> str:
    pretty = LANGUAGE_DISPLAY_NAMES.get(tag.lower())
    return f"{pretty} ({tag})" if pretty else tag


def apply_display_language(tag: str) -> None:
    t_esc = _ps_escape(tag)
    code, _, err = run_powershell(
        f"Set-WinUILanguageOverride -Language '{t_esc}'", timeout=20
    )
    if code != 0:
        raise RuntimeError(err or "Не удалось изменить основной язык интерфейса.")


def _blend_rgb(r: int, g: int, b: int, target: int, factor: float) -> tuple[int, int, int]:
    nr = int(round(r + (target - r) * factor))
    ng = int(round(g + (target - g) * factor))
    nb = int(round(b + (target - b) * factor))
    return max(0, min(255, nr)), max(0, min(255, ng)), max(0, min(255, nb))


def build_accent_palette_bytes(r: int, g: int, b: int) -> bytes:
    shades = [
        _blend_rgb(r, g, b, 255, 0.56),
        _blend_rgb(r, g, b, 255, 0.36),
        _blend_rgb(r, g, b, 255, 0.18),
        (r, g, b),
        _blend_rgb(r, g, b, 0, 0.18),
        _blend_rgb(r, g, b, 0, 0.38),
        _blend_rgb(r, g, b, 0, 0.58),
        _blend_rgb(r, g, b, 255, 0.25),
    ]
    buf = bytearray()
    for sr, sg, sb in shades:
        buf.extend((sr, sg, sb, 0x00))
    return bytes(buf)


def read_windows_accent_color() -> QColor:
    HKCU = winreg.HKEY_CURRENT_USER
    val = reg_read(HKCU, r"Software\Microsoft\Windows\DWM", "AccentColor", None)
    if isinstance(val, int):
        u = val & 0xFFFFFFFF
        r = u & 0xFF
        g = (u >> 8) & 0xFF
        b = (u >> 16) & 0xFF
        return QColor(r, g, b)
    return QColor("#0078D4")


def apply_windows_accent_color(color: QColor) -> None:
    HKCU = winreg.HKEY_CURRENT_USER
    r, g, b = color.red(), color.green(), color.blue()

    abgr = (0xFF << 24) | (b << 16) | (g << 8) | r
    argb = (0xC4 << 24) | (r << 16) | (g << 8) | b
    dr, dg, db = _blend_rgb(r, g, b, 0, 0.22)
    start_abgr = (0xFF << 24) | (db << 16) | (dg << 8) | dr
    palette = build_accent_palette_bytes(r, g, b)

    dwm_key = r"Software\Microsoft\Windows\DWM"
    accent_key = r"Software\Microsoft\Windows\CurrentVersion\Explorer\Accent"

    reg_write(HKCU, r"Control Panel\Desktop", "AutoColorization", 0, winreg.REG_DWORD)
    reg_write(HKCU, dwm_key, "AccentColor", abgr, winreg.REG_DWORD)
    reg_write(HKCU, dwm_key, "ColorizationColor", argb, winreg.REG_DWORD)
    reg_write(HKCU, dwm_key, "ColorizationAfterglow", argb, winreg.REG_DWORD)
    reg_write(HKCU, accent_key, "AccentColorMenu", abgr, winreg.REG_DWORD)
    reg_write(HKCU, accent_key, "StartColorMenu", start_abgr, winreg.REG_DWORD)
    reg_write(HKCU, accent_key, "AccentPalette", palette, winreg.REG_BINARY)

    broadcast_setting_change(
        ["ImmersiveColorSet", "WindowsThemeElement", "TraySettings"],
        send_theme_msg=True,
        dwm_color_argb=argb,
    )


def read_accent_prevalence() -> tuple[bool, bool]:
    HKCU = winreg.HKEY_CURRENT_USER
    on_titlebar = (
        reg_read(HKCU, r"Software\Microsoft\Windows\DWM", "ColorPrevalence", 0) == 1
    )
    on_taskbar = (
        reg_read(
            HKCU,
            r"Software\Microsoft\Windows\CurrentVersion\Themes\Personalize",
            "ColorPrevalence",
            0,
        )
        == 1
    )
    return on_titlebar, on_taskbar


def set_accent_prevalence(on_titlebar: bool, on_taskbar: bool) -> None:
    HKCU = winreg.HKEY_CURRENT_USER
    reg_write(
        HKCU,
        r"Software\Microsoft\Windows\DWM",
        "ColorPrevalence",
        1 if on_titlebar else 0,
        winreg.REG_DWORD,
    )
    reg_write(
        HKCU,
        r"Software\Microsoft\Windows\CurrentVersion\Themes\Personalize",
        "ColorPrevalence",
        1 if on_taskbar else 0,
        winreg.REG_DWORD,
    )
    broadcast_setting_change(
        ["ImmersiveColorSet", "WindowsThemeElement", "TraySettings"],
        send_theme_msg=True,
    )


def _parse_rgb_string(raw: object, fallback: QColor) -> QColor:
    if isinstance(raw, str):
        parts = raw.strip().split()
        if len(parts) == 3:
            try:
                r, g, b = (max(0, min(255, int(p))) for p in parts)
                return QColor(r, g, b)
            except ValueError:
                pass
    return QColor(fallback)


def read_selection_color() -> QColor:
    raw = reg_read(winreg.HKEY_CURRENT_USER, r"Control Panel\Colors", "Hilight", "")
    return _parse_rgb_string(raw, QColor(0, 120, 215))


def apply_selection_color(
    fill_color: QColor, border_color: Optional[QColor] = None
) -> None:
    HKCU = winreg.HKEY_CURRENT_USER
    colors_key = r"Control Panel\Colors"

    r, g, b = fill_color.red(), fill_color.green(), fill_color.blue()
    if border_color is None:
        br, bg, bb = _blend_rgb(r, g, b, 0, 0.14)
    else:
        br, bg, bb = border_color.red(), border_color.green(), border_color.blue()

    luminance = 0.299 * r + 0.587 * g + 0.114 * b
    tr, tg, tb = (0, 0, 0) if luminance > 155 else (255, 255, 255)

    reg_write(HKCU, colors_key, "Hilight", f"{r} {g} {b}", winreg.REG_SZ)
    reg_write(HKCU, colors_key, "HotTrackingColor", f"{br} {bg} {bb}", winreg.REG_SZ)
    reg_write(HKCU, colors_key, "HilightText", f"{tr} {tg} {tb}", winreg.REG_SZ)
    reg_write(HKCU, colors_key, "MenuHilight", f"{r} {g} {b}", winreg.REG_SZ)

    elements = (ctypes.c_int * 3)(
        COLOR_HIGHLIGHT, COLOR_HIGHLIGHTTEXT, COLOR_HOTLIGHT
    )
    rgb_vals = (wintypes.DWORD * 3)(
        r | (g << 8) | (b << 16),
        tr | (tg << 8) | (tb << 16),
        br | (bg << 8) | (bb << 16),
    )
    _user32.SetSysColors(3, elements, rgb_vals)
    broadcast_setting_change(["Colors", "WindowsThemeElement"], send_theme_msg=True)


def read_current_wallpaper() -> tuple[str, str, str]:
    HKCU = winreg.HKEY_CURRENT_USER
    desk = r"Control Panel\Desktop"
    path = str(reg_read(HKCU, desk, "WallPaper", "") or "")
    if not path or not os.path.isfile(path):
        transcoded = os.path.join(
            os.environ.get("APPDATA", ""),
            r"Microsoft\Windows\Themes\TranscodedWallpaper",
        )
        if os.path.isfile(transcoded):
            path = transcoded
    style = str(reg_read(HKCU, desk, "WallpaperStyle", "10") or "10")
    tile = str(reg_read(HKCU, desk, "TileWallpaper", "0") or "0")
    return path, style, tile


def apply_wallpaper(image_path: str, style: str = "10", tile: str = "0") -> str:
    abs_path = os.path.abspath(image_path)
    if not os.path.isfile(abs_path):
        raise FileNotFoundError(f"Файл не найден: {abs_path}")

    ext = os.path.splitext(abs_path)[1].lower()
    target_path = abs_path
    if ext not in (".jpg", ".jpeg", ".png", ".bmp", ".dib"):
        pix = QPixmap(abs_path)
        if pix.isNull():
            raise ValueError("Не удалось прочитать изображение.")
        cache_dir = os.path.join(
            os.environ.get("LOCALAPPDATA", os.path.expanduser("~")),
            "CustomWindows",
        )
        os.makedirs(cache_dir, exist_ok=True)
        target_path = os.path.join(cache_dir, "current_wallpaper.png")
        if not pix.save(target_path, "PNG"):
            raise RuntimeError("Не удалось конвертировать изображение в PNG.")

    HKCU = winreg.HKEY_CURRENT_USER
    desk = r"Control Panel\Desktop"
    reg_write(HKCU, desk, "WallpaperStyle", style, winreg.REG_SZ)
    reg_write(HKCU, desk, "TileWallpaper", tile, winreg.REG_SZ)
    reg_write(HKCU, desk, "WallPaper", target_path, winreg.REG_SZ)

    buf = ctypes.create_unicode_buffer(target_path)
    ok = _user32.SystemParametersInfoW(
        SPI_SETDESKWALLPAPER,
        0,
        ctypes.cast(buf, ctypes.c_void_p),
        SPIF_UPDATEINIFILE | SPIF_SENDCHANGE,
    )
    if not ok:
        raise RuntimeError("Windows не смогла применить выбранный файл как обои.")
    return target_path


@dataclass
class CursorScheme:
    name: str
    display_name: str
    source: int
    paths: list[str]


def list_cursor_schemes() -> list[CursorScheme]:
    HKCU = winreg.HKEY_CURRENT_USER
    HKLM = winreg.HKEY_LOCAL_MACHINE

    schemes: list[CursorScheme] = [
        CursorScheme(
            name="",
            display_name="По умолчанию Windows (Без схемы)",
            source=0,
            paths=[""] * len(CURSOR_ROLES),
        )
    ]

    user_entries = reg_enum_values(HKCU, r"Control Panel\Cursors\Schemes")
    for name, raw in sorted(user_entries, key=lambda x: x[0].lower()):
        if not name or not isinstance(raw, str):
            continue
        parts = [p.strip() for p in raw.split(",")]
        schemes.append(
            CursorScheme(
                name=name,
                display_name=f"[Добавлен] {name}",
                source=1,
                paths=parts,
            )
        )

    sys_entries = reg_enum_values(
        HKLM,
        r"SOFTWARE\Microsoft\Windows\CurrentVersion\Control Panel\Cursors\Schemes",
    )
    for name, raw in sorted(sys_entries, key=lambda x: x[0].lower()):
        if not name or not isinstance(raw, str):
            continue
        parts = [p.strip() for p in raw.split(",")]
        schemes.append(
            CursorScheme(
                name=name,
                display_name=f"[Система] {name}",
                source=2,
                paths=parts,
            )
        )

    return schemes


def get_active_cursor_scheme() -> tuple[str, int]:
    HKCU = winreg.HKEY_CURRENT_USER
    name = reg_read(HKCU, r"Control Panel\Cursors", "", "")
    source = reg_read(HKCU, r"Control Panel\Cursors", "Scheme Source", 0)
    if not isinstance(name, str):
        name = ""
    if not isinstance(source, int):
        source = 0
    return name, source


def apply_cursor_scheme(scheme: CursorScheme) -> None:
    HKCU = winreg.HKEY_CURRENT_USER
    base = r"Control Panel\Cursors"

    reg_write(HKCU, base, "", scheme.name, winreg.REG_SZ)
    reg_write(HKCU, base, "Scheme Source", scheme.source, winreg.REG_DWORD)

    padded = list(scheme.paths) + [""] * max(0, len(CURSOR_ROLES) - len(scheme.paths))
    for idx, role in enumerate(CURSOR_ROLES):
        path = padded[idx]
        reg_write(HKCU, base, role, path, winreg.REG_EXPAND_SZ)

    for extra_idx, role in enumerate(CURSOR_EXTRA_ROLES, start=len(CURSOR_ROLES)):
        path = scheme.paths[extra_idx] if extra_idx < len(scheme.paths) else ""
        reg_write(HKCU, base, role, path, winreg.REG_EXPAND_SZ)

    _user32.SystemParametersInfoW(
        SPI_SETCURSORS,
        0,
        None,
        SPIF_UPDATEINIFILE | SPIF_SENDCHANGE,
    )


def save_user_cursor_scheme(name: str, paths: list[str]) -> CursorScheme:
    HKCU = winreg.HKEY_CURRENT_USER
    padded = list(paths[: len(CURSOR_ROLES)]) + [""] * max(
        0, len(CURSOR_ROLES) - len(paths)
    )
    raw_value = ",".join(padded)
    reg_write(
        HKCU,
        r"Control Panel\Cursors\Schemes",
        name,
        raw_value,
        winreg.REG_EXPAND_SZ,
    )
    return CursorScheme(
        name=name,
        display_name=f"[Добавлен] {name}",
        source=1,
        paths=padded,
    )


def delete_user_cursor_scheme(name: str) -> None:
    reg_delete_value(
        winreg.HKEY_CURRENT_USER, r"Control Panel\Cursors\Schemes", name
    )


def map_folder_to_cursor_paths(folder: str) -> tuple[list[str], int]:
    files = [
        os.path.join(folder, f)
        for f in sorted(os.listdir(folder))
        if f.lower().endswith((".cur", ".ani"))
        and os.path.isfile(os.path.join(folder, f))
    ]
    if not files:
        return [], 0

    assigned: dict[str, str] = {}
    used_files: set[str] = set()

    for role in CURSOR_ROLES:
        keywords = CURSOR_MATCH_KEYWORDS.get(role, ())
        for full_path in files:
            if full_path in used_files:
                continue
            stem = os.path.splitext(os.path.basename(full_path))[0].lower()
            clean = stem.replace("-", " ").replace("_", " ")
            tokens = clean.split()
            matched = any(
                kw in tokens or (len(kw) >= 3 and kw in stem)
                for kw in keywords
            )
            if matched:
                assigned[role] = full_path
                used_files.add(full_path)
                break

    if "Arrow" not in assigned:
        for full_path in files:
            if full_path not in used_files:
                assigned["Arrow"] = full_path
                used_files.add(full_path)
                break

    paths = [assigned.get(role, "") for role in CURSOR_ROLES]
    count = sum(1 for p in paths if p)
    return paths, count


class TamperProtectionError(RuntimeError):
    pass


StepList = list[tuple[str, Callable[[], None]]]


class TweakStepWorker(QThread):
    step_started = pyqtSignal(int, int, str)
    step_completed = pyqtSignal(int, int, str)
    finished_ok = pyqtSignal()
    failed = pyqtSignal(object)

    def __init__(self, steps: StepList, parent=None):
        super().__init__(parent)
        self._steps = steps

    def run(self) -> None:
        total = len(self._steps)
        try:
            for idx, (label, fn) in enumerate(self._steps, start=1):
                self.step_started.emit(idx, total, label)
                fn()
                self.step_completed.emit(idx, total, label)
            self.finished_ok.emit()
        except Exception as exc:
            self.failed.emit(exc)


@dataclass
class TweakItem:
    id: str
    title: str
    description: str
    category: str
    getter: Callable[[], bool]
    setter: Optional[Callable[[bool], None]] = None
    steps_builder: Optional[Callable[[bool], StepList]] = None
    action_label: Optional[str] = None
    action_tooltip: str = ""
    action_callback: Optional[Callable[[], str]] = None
    win11_only: bool = False
    win10_only: bool = False
    is_beta: bool = False
    needs_admin: bool = False
    needs_explorer_restart: bool = False
    needs_reboot: bool = False


def build_tweaks() -> list[TweakItem]:
    HKCU = winreg.HKEY_CURRENT_USER
    HKLM = winreg.HKEY_LOCAL_MACHINE

    PERSONALIZE = r"Software\Microsoft\Windows\CurrentVersion\Themes\Personalize"
    EXPLORER_ADV = r"Software\Microsoft\Windows\CurrentVersion\Explorer\Advanced"
    EXPLORER_POL_CU = r"Software\Policies\Microsoft\Windows\Explorer"
    EXPLORER_POL_LM = r"SOFTWARE\Policies\Microsoft\Windows\Explorer"
    WIN_POL_EXP_CU = r"Software\Microsoft\Windows\CurrentVersion\Policies\Explorer"
    WIN_POL_EXP_LM = r"SOFTWARE\Microsoft\Windows\CurrentVersion\Policies\Explorer"
    POLICY_MGR_START = r"SOFTWARE\Microsoft\PolicyManager\current\device\Start"
    DEFENDER_POL = r"SOFTWARE\Policies\Microsoft\Windows Defender"
    DEFENDER_RT_POL = DEFENDER_POL + r"\Real-Time Protection"
    DEFENDER_SPY_POL = DEFENDER_POL + r"\Spynet"
    DEFENDER_NOTIF_POL = (
        r"SOFTWARE\Policies\Microsoft\Windows Defender Security Center\Notifications"
    )

    CLASSIC_MENU_CLSIDS = (
        r"{86ca1aa0-34aa-4e8b-a509-50c905bae2a2}",
        r"{51668040-5e31-4023-bbe3-149163bd80f1}",
    )

    def get_classic_menu() -> bool:
        return any(
            reg_key_exists(
                HKCU,
                rf"Software\Classes\CLSID\{clsid}\InprocServer32",
            )
            for clsid in CLASSIC_MENU_CLSIDS
        )

    def set_classic_menu(enabled: bool) -> None:
        for clsid in CLASSIC_MENU_CLSIDS:
            base = rf"Software\Classes\CLSID\{clsid}"
            if enabled:
                reg_write(HKCU, base + r"\InprocServer32", "", "", winreg.REG_SZ)
            else:
                reg_delete_tree(HKCU, base)
        restart_explorer(with_start_menu=True)

    def get_no_shortcut_suffix() -> bool:
        tpl = reg_read(HKCU, NAMING_TEMPLATES_PATH, "ShortcutNameTemplate", None)
        if isinstance(tpl, str):
            return tpl.strip() == '"%s.lnk"'
        link_val = reg_read(
            HKCU,
            r"Software\Microsoft\Windows\CurrentVersion\Explorer",
            "link",
            b"\x1e\x00\x00\x00",
        )
        return link_val == b"\x00\x00\x00\x00"

    def set_no_shortcut_suffix(enabled: bool) -> None:
        exp_key = r"Software\Microsoft\Windows\CurrentVersion\Explorer"
        if enabled:
            reg_write(
                HKCU,
                NAMING_TEMPLATES_PATH,
                "ShortcutNameTemplate",
                '"%s.lnk"',
                winreg.REG_SZ,
            )
            reg_delete_value(HKCU, exp_key, "link")
        else:
            reg_delete_value(HKCU, NAMING_TEMPLATES_PATH, "ShortcutNameTemplate")
            reg_delete_value(HKCU, exp_key, "link")
        broadcast_setting_change(["ShellState"], refresh_shell=True)

    def action_clean_desktop_shortcuts() -> str:
        count = clean_existing_desktop_shortcuts()
        if count > 0:
            return f"[Ярлыки] Убрана приписка «— ярлык» у ярлыков на Рабочем столе: {count} шт."
        return "[Ярлыки] На Рабочем столе не найдено ярлыков с припиской «— ярлык»."

    def get_mct_0x20000_fix() -> bool:
        val = reg_read(HKLM, CBS_REG_PATH, "CountryCode", "")
        return isinstance(val, str) and val.strip().upper() == "US"

    def steps_mct_0x20000_fix(enabled: bool) -> StepList:
        geo_key = r"Control Panel\International\Geo"

        def step_check_and_backup() -> None:
            if not is_admin():
                raise PermissionError("Требуются права администратора.")
            if enabled:
                has_backup = reg_read(
                    HKCU, CUSTOM_BACKUP_PATH, "CBS_CountryCode_Existed", None
                )
                current = reg_read(HKLM, CBS_REG_PATH, "CountryCode", None)
                if has_backup is None and (
                    not isinstance(current, str) or current.strip().upper() != "US"
                ):
                    if current is None:
                        reg_write(
                            HKCU,
                            CUSTOM_BACKUP_PATH,
                            "CBS_CountryCode_Existed",
                            0,
                            winreg.REG_DWORD,
                        )
                        reg_delete_value(
                            HKCU, CUSTOM_BACKUP_PATH, "CBS_CountryCode_Backup"
                        )
                    else:
                        reg_write(
                            HKCU,
                            CUSTOM_BACKUP_PATH,
                            "CBS_CountryCode_Existed",
                            1,
                            winreg.REG_DWORD,
                        )
                        reg_write(
                            HKCU,
                            CUSTOM_BACKUP_PATH,
                            "CBS_CountryCode_Backup",
                            str(current),
                            winreg.REG_SZ,
                        )

                if reg_read(HKCU, CUSTOM_BACKUP_PATH, "Geo_Nation_Backup", None) is None:
                    cur_nation = reg_read(HKCU, geo_key, "Nation", "")
                    cur_name = reg_read(HKCU, geo_key, "Name", "")
                    if cur_nation:
                        reg_write(
                            HKCU,
                            CUSTOM_BACKUP_PATH,
                            "Geo_Nation_Backup",
                            str(cur_nation),
                            winreg.REG_SZ,
                        )
                    if cur_name:
                        reg_write(
                            HKCU,
                            CUSTOM_BACKUP_PATH,
                            "Geo_Name_Backup",
                            str(cur_name),
                            winreg.REG_SZ,
                        )

        def step_take_ownership() -> None:
            cbs_grant_admin_access()

        def step_write_country_code() -> None:
            try:
                if enabled:
                    reg_write(HKLM, CBS_REG_PATH, "CountryCode", "US", winreg.REG_SZ)
                    check = reg_read(HKLM, CBS_REG_PATH, "CountryCode", "")
                    if str(check).strip().upper() != "US":
                        raise RuntimeError(
                            "Не удалось подтвердить запись CountryCode = US."
                        )
                else:
                    existed = reg_read(
                        HKCU, CUSTOM_BACKUP_PATH, "CBS_CountryCode_Existed", None
                    )
                    backup_val = reg_read(
                        HKCU, CUSTOM_BACKUP_PATH, "CBS_CountryCode_Backup", None
                    )
                    if existed == 0:
                        reg_delete_value(HKLM, CBS_REG_PATH, "CountryCode")
                    else:
                        restore_val = (
                            str(backup_val).strip()
                            if isinstance(backup_val, str) and backup_val.strip()
                            else "RU"
                        )
                        reg_write(
                            HKLM,
                            CBS_REG_PATH,
                            "CountryCode",
                            restore_val,
                            winreg.REG_SZ,
                        )
                    reg_delete_value(
                        HKCU, CUSTOM_BACKUP_PATH, "CBS_CountryCode_Existed"
                    )
                    reg_delete_value(
                        HKCU, CUSTOM_BACKUP_PATH, "CBS_CountryCode_Backup"
                    )
            except Exception:
                cbs_restore_trustedinstaller()
                raise

        def step_restore_owner() -> None:
            cbs_restore_trustedinstaller()

        def step_geo_tls_cache() -> None:
            if enabled:
                reg_write(HKCU, geo_key, "Nation", "244", winreg.REG_SZ)
                reg_write(HKCU, geo_key, "Name", "US", winreg.REG_SZ)

                winhttp_path = (
                    r"SOFTWARE\Microsoft\Windows\CurrentVersion\Internet Settings\WinHttp"
                )
                reg_write(
                    HKLM,
                    winhttp_path,
                    "DefaultSecureProtocols",
                    0x00000A00,
                    winreg.REG_DWORD,
                )
                try:
                    with winreg.CreateKeyEx(
                        HKLM,
                        winhttp_path,
                        0,
                        winreg.KEY_SET_VALUE | winreg.KEY_WOW64_32KEY,
                    ) as key32:
                        winreg.SetValueEx(
                            key32,
                            "DefaultSecureProtocols",
                            0,
                            winreg.REG_DWORD,
                            0x00000A00,
                        )
                except OSError:
                    pass

                reg_write(
                    HKCU,
                    r"Software\Microsoft\Windows\CurrentVersion\Internet Settings",
                    "SecureProtocols",
                    0x00000A80,
                    winreg.REG_DWORD,
                )

                ws_cache = os.path.join(
                    os.environ.get("SystemDrive", "C:") + "\\", "$Windows.~WS"
                )
                if os.path.isdir(ws_cache):
                    shutil.rmtree(ws_cache, ignore_errors=True)
            else:
                old_nation = reg_read(
                    HKCU, CUSTOM_BACKUP_PATH, "Geo_Nation_Backup", None
                )
                old_name = reg_read(HKCU, CUSTOM_BACKUP_PATH, "Geo_Name_Backup", None)
                if isinstance(old_nation, str) and old_nation.strip():
                    reg_write(HKCU, geo_key, "Nation", old_nation.strip(), winreg.REG_SZ)
                if isinstance(old_name, str) and old_name.strip():
                    reg_write(HKCU, geo_key, "Name", old_name.strip(), winreg.REG_SZ)
                reg_delete_value(HKCU, CUSTOM_BACKUP_PATH, "Geo_Nation_Backup")
                reg_delete_value(HKCU, CUSTOM_BACKUP_PATH, "Geo_Name_Backup")

            _send_setting_change_sync(["intl"])

        if enabled:
            return [
                ("Проверка прав администратора и бэкап параметров...", step_check_and_backup),
                ("Получение прав на Component Based Servicing (TrustedInstaller)...", step_take_ownership),
                ("Запись параметра CountryCode = US в реестр...", step_write_country_code),
                ("Возврат владельца NT SERVICE\\TrustedInstaller...", step_restore_owner),
                ("Настройка Geo (US), TLS 1.2 и очистка кэша $Windows.~WS...", step_geo_tls_cache),
            ]
        return [
            ("Проверка прав администратора...", step_check_and_backup),
            ("Получение прав на Component Based Servicing (TrustedInstaller)...", step_take_ownership),
            ("Восстановление исходного значения CountryCode...", step_write_country_code),
            ("Возврат владельца NT SERVICE\\TrustedInstaller...", step_restore_owner),
            ("Восстановление исходного региона Geo...", step_geo_tls_cache),
        ]

    def get_minimal_start_win10() -> bool:
        hklm_recent = reg_read(HKLM, EXPLORER_POL_LM, "HideRecentlyAddedApps", 0) == 1
        hklm_most = reg_read(HKLM, EXPLORER_POL_LM, "ShowOrHideMostUsedApps", 0) == 2
        return hklm_recent and hklm_most

    def steps_minimal_start_win10(enabled: bool) -> StepList:
        def step_check_and_clean() -> None:
            if not is_admin():
                raise PermissionError("Требуются права администратора.")
            for root_key, sub in ((HKCU, EXPLORER_POL_CU), (HKLM, EXPLORER_POL_LM)):
                reg_delete_value(root_key, sub, "LockedStartLayout")
                reg_delete_value(root_key, sub, "StartLayoutFile")

        def step_policies() -> None:
            if enabled:
                reg_write(HKLM, EXPLORER_POL_LM, "HideRecentlyAddedApps", 1, winreg.REG_DWORD)
                reg_write(HKLM, EXPLORER_POL_LM, "ShowOrHideMostUsedApps", 2, winreg.REG_DWORD)
                reg_write(HKCU, EXPLORER_POL_CU, "HideRecentlyAddedApps", 1, winreg.REG_DWORD)
                reg_write(HKCU, EXPLORER_POL_CU, "ShowOrHideMostUsedApps", 2, winreg.REG_DWORD)

                reg_write(HKLM, WIN_POL_EXP_LM, "NoStartMenuMFUprogramsList", 1, winreg.REG_DWORD)
                reg_write(HKCU, WIN_POL_EXP_CU, "NoStartMenuMFUprogramsList", 1, winreg.REG_DWORD)

                try:
                    reg_write(HKLM, POLICY_MGR_START, "HideRecentlyAddedApps", 1, winreg.REG_DWORD)
                    reg_write(HKLM, POLICY_MGR_START, "HideFrequentProgramList", 1, winreg.REG_DWORD)
                    reg_write(HKLM, POLICY_MGR_START, "HideRecentJumplists", 1, winreg.REG_DWORD)
                except OSError:
                    pass
            else:
                for root_key, sub in ((HKLM, EXPLORER_POL_LM), (HKCU, EXPLORER_POL_CU)):
                    reg_delete_value(root_key, sub, "HideRecentlyAddedApps")
                    reg_delete_value(root_key, sub, "ShowOrHideMostUsedApps")

                reg_delete_value(HKLM, WIN_POL_EXP_LM, "NoStartMenuMFUprogramsList")
                reg_delete_value(HKCU, WIN_POL_EXP_CU, "NoStartMenuMFUprogramsList")

                for key_name in (
                    "HideRecentlyAddedApps",
                    "HideFrequentProgramList",
                    "HideRecentJumplists",
                ):
                    reg_delete_value(HKLM, POLICY_MGR_START, key_name)

        def step_start_options() -> None:
            start_key = r"Software\Microsoft\Windows\CurrentVersion\Start"
            cdm = r"Software\Microsoft\Windows\CurrentVersion\ContentDeliveryManager"
            if enabled:
                reg_write(HKCU, EXPLORER_ADV, "Start_TrackProgs", 0, winreg.REG_DWORD)
                reg_write(HKCU, EXPLORER_ADV, "Start_TrackDocs", 0, winreg.REG_DWORD)
                reg_write(HKCU, EXPLORER_ADV, "Start_LargeMFUIcons", 0, winreg.REG_DWORD)
                reg_write(HKCU, EXPLORER_ADV, "Start_Layout", 0, winreg.REG_DWORD)

                reg_write(HKCU, start_key, "ShowFrequentList", 0, winreg.REG_DWORD)
                reg_write(HKCU, start_key, "ShowRecentList", 0, winreg.REG_DWORD)
                reg_write(HKCU, start_key, "ShowMoreTiles", 0, winreg.REG_DWORD)

                for name in (
                    "SystemPaneSuggestionsEnabled",
                    "SubscribedContent-338388Enabled",
                    "SubscribedContent-338389Enabled",
                    "SubscribedContent-310093Enabled",
                    "SubscribedContent-353694Enabled",
                    "SubscribedContent-353696Enabled",
                    "SoftLandingEnabled",
                ):
                    reg_write(HKCU, cdm, name, 0, winreg.REG_DWORD)
            else:
                reg_write(HKCU, EXPLORER_ADV, "Start_TrackProgs", 1, winreg.REG_DWORD)
                reg_write(HKCU, EXPLORER_ADV, "Start_TrackDocs", 1, winreg.REG_DWORD)
                reg_write(HKCU, start_key, "ShowFrequentList", 1, winreg.REG_DWORD)
                reg_write(HKCU, start_key, "ShowRecentList", 1, winreg.REG_DWORD)

        def step_unpin_tiles() -> None:
            try:
                run_powershell(
                    r"""
                    $shell = New-Object -ComObject Shell.Application
                    $apps = $shell.NameSpace('shell:::{4234d49b-0245-4df3-b780-3893943456e1}').Items()
                    foreach ($item in $apps) {
                        foreach ($verb in $item.Verbs()) {
                            $n = ($verb.Name -replace '&', '').ToLower()
                            if ($n -like '*unpin from start*' -or $n -like '*открепить от начального*' -or $n -like '*открепить от меню*') {
                                $verb.DoIt()
                            }
                        }
                    }
                    """,
                    timeout=18,
                )
            except Exception:
                pass

        def step_gpupdate() -> None:
            try:
                subprocess.run(
                    ["gpupdate", "/force"],
                    creationflags=CREATE_NO_WINDOW,
                    capture_output=True,
                    timeout=20,
                )
            except Exception:
                pass

        def step_restart_shell() -> None:
            restart_explorer(with_start_menu=True)
            _send_setting_change_sync(["Policy", "ShellState"])

        if enabled:
            return [
                ("Проверка прав и очистка старых ключей...", step_check_and_clean),
                ("Запись политик HKLM и PolicyManager...", step_policies),
                ("Отключение рекомендаций и списков «Пуск»...", step_start_options),
                ("Открепление плиток начального экрана...", step_unpin_tiles),
                ("Обновление групповых политик (gpupdate)...", step_gpupdate),
                ("Перезапуск Проводника и меню «Пуск»...", step_restart_shell),
            ]
        return [
            ("Проверка прав доступа...", step_check_and_clean),
            ("Удаление политик «Минимальный пуск»...", step_policies),
            ("Восстановление параметров «Пуск»...", step_start_options),
            ("Обновление групповых политик (gpupdate)...", step_gpupdate),
            ("Перезапуск Проводника и меню «Пуск»...", step_restart_shell),
        ]

    def steps_hibernation(enabled: bool) -> StepList:
        def step_powercfg() -> None:
            cmd = ["powercfg", "/h", "on" if enabled else "off"]
            res = subprocess.run(cmd, creationflags=CREATE_NO_WINDOW, capture_output=True)
            if res.returncode != 0:
                raise PermissionError("Требуются права администратора для powercfg.")

        def step_reg() -> None:
            reg_write(
                HKLM,
                r"SYSTEM\CurrentControlSet\Control\Power",
                "HibernateEnabled",
                1 if enabled else 0,
                winreg.REG_DWORD,
            )

        action = "Включение" if enabled else "Отключение"
        return [
            (f"{action} гибернации через powercfg...", step_powercfg),
            ("Обновление параметра HibernateEnabled в реестре...", step_reg),
        ]

    def set_mouse_no_accel(disabled: bool) -> None:
        params = (
            (ctypes.c_int * 3)(0, 0, 0) if disabled else (ctypes.c_int * 3)(6, 10, 1)
        )
        _user32.SystemParametersInfoW(
            SPI_SETMOUSE,
            0,
            ctypes.byref(params),
            SPIF_UPDATEINIFILE | SPIF_SENDCHANGE,
        )
        key = r"Control Panel\Mouse"
        reg_write(HKCU, key, "MouseSpeed", "0" if disabled else "1", winreg.REG_SZ)
        reg_write(
            HKCU, key, "MouseThreshold1", "0" if disabled else "6", winreg.REG_SZ
        )
        reg_write(
            HKCU, key, "MouseThreshold2", "0" if disabled else "10", winreg.REG_SZ
        )

    def set_instant_menus(enabled: bool) -> None:
        delay = 0 if enabled else 400
        _user32.SystemParametersInfoW(
            SPI_SETMENUSHOWDELAY,
            delay,
            None,
            SPIF_UPDATEINIFILE | SPIF_SENDCHANGE,
        )
        reg_write(
            HKCU, r"Control Panel\Desktop", "MenuShowDelay", str(delay), winreg.REG_SZ
        )

    def set_disable_win_anim(disabled: bool) -> None:
        anim = ANIMATIONINFO(ctypes.sizeof(ANIMATIONINFO), 0 if disabled else 1)
        _user32.SystemParametersInfoW(
            SPI_SETANIMATION,
            anim.cbSize,
            ctypes.byref(anim),
            SPIF_UPDATEINIFILE | SPIF_SENDCHANGE,
        )
        reg_write(
            HKCU,
            r"Control Panel\Desktop\WindowMetrics",
            "MinAnimate",
            "0" if disabled else "1",
            winreg.REG_SZ,
        )

    def set_dark_apps(dark: bool) -> None:
        reg_write(
            HKCU, PERSONALIZE, "AppsUseLightTheme", 0 if dark else 1, winreg.REG_DWORD
        )
        broadcast_setting_change(
            ["ImmersiveColorSet", "WindowsThemeElement"],
            send_theme_msg=True,
            refresh_shell=True,
        )

    def set_dark_system(dark: bool) -> None:
        if not dark:
            reg_write(HKCU, PERSONALIZE, "ColorPrevalence", 0, winreg.REG_DWORD)
        reg_write(
            HKCU,
            PERSONALIZE,
            "SystemUsesLightTheme",
            0 if dark else 1,
            winreg.REG_DWORD,
        )
        broadcast_setting_change(
            ["ImmersiveColorSet", "WindowsThemeElement", "TraySettings"],
            send_theme_msg=True,
            refresh_shell=True,
        )

    def set_transparency(enabled: bool) -> None:
        reg_write(
            HKCU, PERSONALIZE, "EnableTransparency", 1 if enabled else 0, winreg.REG_DWORD
        )
        broadcast_setting_change(
            ["ImmersiveColorSet", "WindowsThemeElement"], send_theme_msg=True
        )

    def set_this_pc_desktop(show: bool) -> None:
        val = 0 if show else 1
        guid = "{20D04FE0-3AEA-1069-A2D8-08002B30309D}"
        reg_write(
            HKCU,
            r"Software\Microsoft\Windows\CurrentVersion\Explorer\HideDesktopIcons\NewStartPanel",
            guid,
            val,
            winreg.REG_DWORD,
        )
        reg_write(
            HKCU,
            r"Software\Microsoft\Windows\CurrentVersion\Explorer\HideDesktopIcons\ClassicStartMenu",
            guid,
            val,
            winreg.REG_DWORD,
        )
        broadcast_setting_change(["ShellState"], refresh_shell=True)

    def set_bing_disabled(disabled: bool) -> None:
        reg_write(
            HKCU,
            EXPLORER_POL_CU,
            "DisableSearchBoxSuggestions",
            1 if disabled else 0,
            winreg.REG_DWORD,
        )
        reg_write(
            HKCU,
            r"Software\Microsoft\Windows\CurrentVersion\Search",
            "BingSearchEnabled",
            0 if disabled else 1,
            winreg.REG_DWORD,
        )

    def set_gamedvr_disabled(disabled: bool) -> None:
        reg_write(
            HKCU,
            r"System\GameConfigStore",
            "GameDVR_Enabled",
            0 if disabled else 1,
            winreg.REG_DWORD,
        )
        reg_write(
            HKCU,
            r"Software\Microsoft\Windows\CurrentVersion\GameDVR",
            "AppCaptureEnabled",
            0 if disabled else 1,
            winreg.REG_DWORD,
        )

    def set_copilot_disabled(disabled: bool) -> None:
        reg_write(
            HKCU,
            r"Software\Policies\Microsoft\Windows\WindowsCopilot",
            "TurnOffWindowsCopilot",
            1 if disabled else 0,
            winreg.REG_DWORD,
        )
        reg_write(
            HKCU,
            EXPLORER_ADV,
            "ShowCopilotButton",
            0 if disabled else 1,
            winreg.REG_DWORD,
        )
        broadcast_setting_change(["TraySettings"])

    def set_explorer_adv(name: str, value: int, tray: bool = False) -> None:
        reg_write(HKCU, EXPLORER_ADV, name, value, winreg.REG_DWORD)
        broadcast_setting_change(
            ["TraySettings"] if tray else ["ShellState"],
            refresh_shell=not tray,
        )

    def ensure_defender_writable() -> None:
        if not is_admin():
            raise PermissionError("Требуются права администратора.")
        if check_tamper_protection() is True:
            raise TamperProtectionError(
                "Включена «Защита от подделки» (Tamper Protection). "
                "Отключите её в окне Безопасности Windows, иначе система заблокирует изменение."
            )

    def get_rt_disabled() -> bool:
        pol = reg_read(HKLM, DEFENDER_RT_POL, "DisableRealtimeMonitoring", None)
        if pol is not None:
            return pol == 1
        live = reg_read(
            HKLM,
            r"SOFTWARE\Microsoft\Windows Defender\Real-Time Protection",
            "DisableRealtimeMonitoring",
            0,
        )
        return live == 1

    def steps_rt_disabled(disabled: bool) -> StepList:
        def step_reg() -> None:
            keys = (
                "DisableRealtimeMonitoring",
                "DisableBehaviorMonitoring",
                "DisableOnAccessProtection",
                "DisableScanOnRealtimeEnable",
            )
            if disabled:
                for key_name in keys:
                    reg_write(HKLM, DEFENDER_RT_POL, key_name, 1, winreg.REG_DWORD)
            else:
                for key_name in keys:
                    reg_delete_value(HKLM, DEFENDER_RT_POL, key_name)

        def step_ps() -> None:
            flag = "$true" if disabled else "$false"
            run_powershell(
                f"Set-MpPreference -DisableRealtimeMonitoring {flag} "
                f"-DisableBehaviorMonitoring {flag} -ErrorAction SilentlyContinue"
            )

        return [
            ("Проверка прав и Защиты от подделки...", ensure_defender_writable),
            ("Запись политик Real-Time Protection в реестр...", step_reg),
            ("Применение параметров через Set-MpPreference...", step_ps),
        ]

    def get_cloud_disabled() -> bool:
        pol = reg_read(HKLM, DEFENDER_SPY_POL, "SpynetReporting", None)
        if pol is not None:
            return pol == 0
        live = reg_read(
            HKLM,
            r"SOFTWARE\Microsoft\Windows Defender\Spynet",
            "SpynetReporting",
            2,
        )
        return live == 0

    def steps_cloud_disabled(disabled: bool) -> StepList:
        def step_reg() -> None:
            if disabled:
                reg_write(HKLM, DEFENDER_SPY_POL, "SpynetReporting", 0, winreg.REG_DWORD)
                reg_write(
                    HKLM, DEFENDER_SPY_POL, "SubmitSamplesConsent", 2, winreg.REG_DWORD
                )
            else:
                reg_delete_value(HKLM, DEFENDER_SPY_POL, "SpynetReporting")
                reg_delete_value(HKLM, DEFENDER_SPY_POL, "SubmitSamplesConsent")

        def step_ps() -> None:
            if disabled:
                run_powershell(
                    "Set-MpPreference -MAPSReporting 0 -SubmitSamplesConsent 2 "
                    "-ErrorAction SilentlyContinue"
                )
            else:
                run_powershell(
                    "Set-MpPreference -MAPSReporting 2 -SubmitSamplesConsent 1 "
                    "-ErrorAction SilentlyContinue"
                )

        return [
            ("Проверка прав и Защиты от подделки...", ensure_defender_writable),
            ("Обновление политик Spynet в реестре...", step_reg),
            ("Применение MAPSReporting через PowerShell...", step_ps),
        ]

    def get_defender_policy_disabled() -> bool:
        return reg_read(HKLM, DEFENDER_POL, "DisableAntiSpyware", 0) == 1

    def steps_defender_policy_disabled(disabled: bool) -> StepList:
        def step_main_pol() -> None:
            if disabled:
                reg_write(HKLM, DEFENDER_POL, "DisableAntiSpyware", 1, winreg.REG_DWORD)
                reg_write(HKLM, DEFENDER_POL, "DisableAntiVirus", 1, winreg.REG_DWORD)
            else:
                reg_delete_value(HKLM, DEFENDER_POL, "DisableAntiSpyware")
                reg_delete_value(HKLM, DEFENDER_POL, "DisableAntiVirus")

        def step_rt_pol() -> None:
            if disabled:
                reg_write(
                    HKLM,
                    DEFENDER_RT_POL,
                    "DisableRealtimeMonitoring",
                    1,
                    winreg.REG_DWORD,
                )
            else:
                reg_delete_value(HKLM, DEFENDER_RT_POL, "DisableRealtimeMonitoring")

        def step_ps() -> None:
            flag = "$true" if disabled else "$false"
            run_powershell(
                f"Set-MpPreference -DisableRealtimeMonitoring {flag} "
                "-ErrorAction SilentlyContinue"
            )

        return [
            ("Проверка прав и Защиты от подделки...", ensure_defender_writable),
            ("Запись политик DisableAntiSpyware / DisableAntiVirus...", step_main_pol),
            ("Обновление Real-Time политики...", step_rt_pol),
            ("Синхронизация через Set-MpPreference...", step_ps),
        ]

    def get_smartscreen_disabled() -> bool:
        val = str(
            reg_read(
                HKLM,
                r"SOFTWARE\Microsoft\Windows\CurrentVersion\Explorer",
                "SmartScreenEnabled",
                "Warn",
            )
        ).lower()
        return val == "off"

    def steps_smartscreen_disabled(disabled: bool) -> StepList:
        def step_exp() -> None:
            reg_write(
                HKLM,
                r"SOFTWARE\Microsoft\Windows\CurrentVersion\Explorer",
                "SmartScreenEnabled",
                "Off" if disabled else "Warn",
                winreg.REG_SZ,
            )

        def step_apphost() -> None:
            reg_write(
                HKCU,
                r"Software\Microsoft\Windows\CurrentVersion\AppHost",
                "EnableWebContentEvaluation",
                0 if disabled else 1,
                winreg.REG_DWORD,
            )

        def step_pol() -> None:
            reg_write(
                HKLM,
                r"SOFTWARE\Policies\Microsoft\Windows\System",
                "EnableSmartScreen",
                0 if disabled else 1,
                winreg.REG_DWORD,
            )

        return [
            ("Обновление SmartScreen Проводника...", step_exp),
            ("Обновление веб-оценки AppHost...", step_apphost),
            ("Запись системной политики EnableSmartScreen...", step_pol),
        ]

    def get_defender_notif_disabled() -> bool:
        return reg_read(HKLM, DEFENDER_NOTIF_POL, "DisableNotifications", 0) == 1

    def steps_defender_notif_disabled(disabled: bool) -> StepList:
        val = 1 if disabled else 0

        def step_hklm() -> None:
            reg_write(
                HKLM, DEFENDER_NOTIF_POL, "DisableNotifications", val, winreg.REG_DWORD
            )
            reg_write(
                HKLM,
                DEFENDER_NOTIF_POL,
                "DisableEnhancedNotifications",
                val,
                winreg.REG_DWORD,
            )

        def step_hkcu() -> None:
            reg_write(
                HKCU,
                r"Software\Microsoft\Windows Defender Security Center\Notifications",
                "DisableNotifications",
                val,
                winreg.REG_DWORD,
            )

        return [
            ("Запись системных политик уведомлений HKLM...", step_hklm),
            ("Обновление параметров уведомлений HKCU...", step_hkcu),
        ]

    return [
        TweakItem(
            id="mct_0x20000_fix",
            title="Фикс 0x20000 - Media Creation Tool",
            description="Обход ошибки 0xC1900500 - 0x20000: забирает права у TrustedInstaller на Component Based Servicing, меняет CountryCode и Geo на US (с бэкапом), включает TLS 1.2, чистит C:\\$Windows.~WS и возвращает владельца TrustedInstaller.",
            category="Питание и система",
            needs_admin=True,
            getter=get_mct_0x20000_fix,
            steps_builder=steps_mct_0x20000_fix,
        ),
        TweakItem(
            id="fast_startup",
            title="Быстрая загрузка Windows (Fast Startup)",
            description="Управляет функцией «Включить быстрый запуск» в схеме электропитания (HiberbootEnabled).",
            category="Питание и система",
            needs_admin=True,
            needs_reboot=True,
            getter=lambda: reg_read(
                HKLM,
                r"SYSTEM\CurrentControlSet\Control\Session Manager\Power",
                "HiberbootEnabled",
                1,
            ) == 1,
            setter=lambda v: reg_write(
                HKLM,
                r"SYSTEM\CurrentControlSet\Control\Session Manager\Power",
                "HiberbootEnabled",
                1 if v else 0,
                winreg.REG_DWORD,
            ),
        ),
        TweakItem(
            id="hibernation",
            title="Режим гибернации (hiberfil.sys)",
            description="Включает или полностью отключает гибернацию, освобождая место на диске C:.",
            category="Питание и система",
            needs_admin=True,
            getter=lambda: reg_read(
                HKLM,
                r"SYSTEM\CurrentControlSet\Control\Power",
                "HibernateEnabled",
                1,
            ) == 1,
            steps_builder=steps_hibernation,
        ),
        TweakItem(
            id="verbose_status",
            title="Подробные сообщения загрузки и выключения",
            description="Показывает, какие именно службы запускаются или завершаются на экране приветствия.",
            category="Питание и система",
            needs_admin=True,
            getter=lambda: reg_read(
                HKLM,
                r"SOFTWARE\Microsoft\Windows\CurrentVersion\Policies\System",
                "VerboseStatus",
                0,
            ) == 1,
            setter=lambda v: reg_write(
                HKLM,
                r"SOFTWARE\Microsoft\Windows\CurrentVersion\Policies\System",
                "VerboseStatus",
                1 if v else 0,
                winreg.REG_DWORD,
            ),
        ),
        TweakItem(
            id="auto_end_tasks",
            title="Принудительно закрывать зависшие программы при выключении",
            description="Ускоряет выключение ПК, автоматически завершая не отвечающие процессы.",
            category="Питание и система",
            getter=lambda: str(
                reg_read(HKCU, r"Control Panel\Desktop", "AutoEndTasks", "0")
            ) == "1",
            setter=lambda v: reg_write(
                HKCU,
                r"Control Panel\Desktop",
                "AutoEndTasks",
                "1" if v else "0",
                winreg.REG_SZ,
            ),
        ),
        TweakItem(
            id="long_paths",
            title="Поддержка длинных путей Win32 (>260 символов)",
            description="Снимает ограничение Windows на максимальную длину пути к файлам и папкам.",
            category="Питание и система",
            needs_admin=True,
            needs_reboot=True,
            getter=lambda: reg_read(
                HKLM,
                r"SYSTEM\CurrentControlSet\Control\FileSystem",
                "LongPathsEnabled",
                0,
            ) == 1,
            setter=lambda v: reg_write(
                HKLM,
                r"SYSTEM\CurrentControlSet\Control\FileSystem",
                "LongPathsEnabled",
                1 if v else 0,
                winreg.REG_DWORD,
            ),
        ),
        TweakItem(
            id="disable_sticky_keys",
            title="Отключить окно залипания клавиш (5× Shift)",
            description="Убирает всплывающее предупреждение при частом нажатии клавиши Shift.",
            category="Питание и система",
            getter=lambda: str(
                reg_read(
                    HKCU, r"Control Panel\Accessibility\StickyKeys", "Flags", "510"
                )
            ) == "506",
            setter=lambda v: reg_write(
                HKCU,
                r"Control Panel\Accessibility\StickyKeys",
                "Flags",
                "506" if v else "510",
                winreg.REG_SZ,
            ),
        ),
        TweakItem(
            id="instant_menus",
            title="Мгновенное открытие выпадающих меню (MenuShowDelay = 0)",
            description="Убирает стандартную задержку 400 мс перед появлением вложенных меню.",
            category="Питание и система",
            getter=lambda: str(
                reg_read(HKCU, r"Control Panel\Desktop", "MenuShowDelay", "400")
            ) == "0",
            setter=set_instant_menus,
        ),
        TweakItem(
            id="minimal_start_win10",
            title="Минимальный пуск (Beta, Win10)",
            description="Пошаговый постоянный патч (HKLM + PolicyManager + gpupdate): убирает плитки, рекомендации, «Недавно добавленные» и «Часто используемые», затем перезапускает оболочку. На Windows 10 Home пункт «Недавно добавленные» может требовать отключения в Параметрах.",
            category="Кастомизация",
            win10_only=True,
            is_beta=True,
            needs_admin=True,
            getter=get_minimal_start_win10,
            steps_builder=steps_minimal_start_win10,
        ),
        TweakItem(
            id="classic_context_menu",
            title="Классическое контекстное меню (Win11)",
            description="Возвращает полное классическое меню ПКМ без нажатия «Показать дополнительные параметры».",
            category="Кастомизация",
            win11_only=True,
            getter=get_classic_menu,
            setter=set_classic_menu,
        ),
        TweakItem(
            id="dark_apps",
            title="Тёмная тема приложений Windows",
            description="Переключает Проводник, Параметры и UWP-приложения между тёмной и светлой темой.",
            category="Кастомизация",
            getter=lambda: reg_read(HKCU, PERSONALIZE, "AppsUseLightTheme", 1) == 0,
            setter=set_dark_apps,
        ),
        TweakItem(
            id="dark_system",
            title="Тёмная тема панели задач и меню «Пуск»",
            description="Переключает оформление панели задач, «Пуска» и центра уведомлений.",
            category="Кастомизация",
            getter=lambda: reg_read(HKCU, PERSONALIZE, "SystemUsesLightTheme", 1) == 0,
            setter=set_dark_system,
        ),
        TweakItem(
            id="transparency",
            title="Эффекты прозрачности (Acrylic / Mica)",
            description="Включает или отключает полупрозрачность окон, меню «Пуск» и панели задач.",
            category="Кастомизация",
            getter=lambda: reg_read(HKCU, PERSONALIZE, "EnableTransparency", 1) == 1,
            setter=set_transparency,
        ),
        TweakItem(
            id="taskbar_left",
            title="Выравнивание панели задач по левому краю (Win11)",
            description="Перемещает кнопку «Пуск» и значки панели задач влево, как в Windows 10.",
            category="Кастомизация",
            win11_only=True,
            getter=lambda: reg_read(HKCU, EXPLORER_ADV, "TaskbarAl", 1) == 0,
            setter=lambda v: set_explorer_adv("TaskbarAl", 0 if v else 1, tray=True),
        ),
        TweakItem(
            id="hide_widgets",
            title="Скрыть кнопку «Виджеты» на панели задач (Win11)",
            description="Убирает иконку погоды и ленты новостей с панели задач.",
            category="Кастомизация",
            win11_only=True,
            getter=lambda: reg_read(HKCU, EXPLORER_ADV, "TaskbarDa", 1) == 0,
            setter=lambda v: set_explorer_adv("TaskbarDa", 0 if v else 1, tray=True),
        ),
        TweakItem(
            id="hide_chat",
            title="Скрыть значок «Чат / Teams» (Win11)",
            description="Убирает встроенную кнопку чата с панели задач Windows 11.",
            category="Кастомизация",
            win11_only=True,
            getter=lambda: reg_read(HKCU, EXPLORER_ADV, "TaskbarMn", 1) == 0,
            setter=lambda v: set_explorer_adv("TaskbarMn", 0 if v else 1, tray=True),
        ),
        TweakItem(
            id="taskbar_end_task",
            title="Пункт «Завершить задачу» по ПКМ на панели задач (Win11)",
            description="Добавляет быструю кнопку принудительного закрытия приложений без Диспетчера задач.",
            category="Кастомизация",
            win11_only=True,
            getter=lambda: reg_read(
                HKCU,
                EXPLORER_ADV + r"\TaskbarDeveloperSettings",
                "TaskbarEndTask",
                0,
            ) == 1,
            setter=lambda v: reg_write(
                HKCU,
                EXPLORER_ADV + r"\TaskbarDeveloperSettings",
                "TaskbarEndTask",
                1 if v else 0,
                winreg.REG_DWORD,
            ),
        ),
        TweakItem(
            id="hide_task_view",
            title="Скрыть кнопку «Просмотр задач» (Task View)",
            description="Убирает кнопку переключения виртуальных рабочих столов с панели задач.",
            category="Кастомизация",
            getter=lambda: reg_read(HKCU, EXPLORER_ADV, "ShowTaskViewButton", 1) == 0,
            setter=lambda v: set_explorer_adv(
                "ShowTaskViewButton", 0 if v else 1, tray=True
            ),
        ),
        TweakItem(
            id="clock_seconds",
            title="Показывать секунды в часах на панели задач",
            description="Отображает точное время с секундами в системном трее.",
            category="Кастомизация",
            needs_explorer_restart=True,
            getter=lambda: reg_read(
                HKCU, EXPLORER_ADV, "ShowSecondsInSystemClock", 0
            ) == 1,
            setter=lambda v: set_explorer_adv(
                "ShowSecondsInSystemClock", 1 if v else 0, tray=True
            ),
        ),
        TweakItem(
            id="no_shortcut_suffix",
            title="Убрать текст «— ярлык» у ярлыков",
            description="Новые создаваемые ярлыки не получают суффикс «— ярлык» / «- Shortcut» (через ShortcutNameTemplate, Win10 и Win11). Кнопка справа очищает уже созданные ярлыки на Рабочем столе.",
            category="Кастомизация",
            getter=get_no_shortcut_suffix,
            setter=set_no_shortcut_suffix,
            action_label="Очистить старые",
            action_tooltip="Убрать текст «— ярлык» у всех существующих ярлыков на Рабочем столе",
            action_callback=action_clean_desktop_shortcuts,
        ),
        TweakItem(
            id="show_file_ext",
            title="Показывать расширения файлов (.exe, .txt, .dll)",
            description="Отключает скрытие расширений для зарегистрированных типов файлов.",
            category="Проводник",
            getter=lambda: reg_read(HKCU, EXPLORER_ADV, "HideFileExt", 1) == 0,
            setter=lambda v: set_explorer_adv("HideFileExt", 0 if v else 1),
        ),
        TweakItem(
            id="show_hidden",
            title="Показывать скрытые файлы и папки",
            description="Отображает скрытые элементы (например, AppData) в Проводнике.",
            category="Проводник",
            getter=lambda: reg_read(HKCU, EXPLORER_ADV, "Hidden", 2) == 1,
            setter=lambda v: set_explorer_adv("Hidden", 1 if v else 2),
        ),
        TweakItem(
            id="launch_this_pc",
            title="Открывать Проводник сразу на «Этот компьютер»",
            description="Вместо «Быстрого доступа / Главной» Проводник будет показывать диски.",
            category="Проводник",
            getter=lambda: reg_read(HKCU, EXPLORER_ADV, "LaunchTo", 2) == 1,
            setter=lambda v: set_explorer_adv("LaunchTo", 1 if v else 2),
        ),
        TweakItem(
            id="this_pc_desktop",
            title="Значок «Этот компьютер» на рабочем столе",
            description="Добавляет классическую системную иконку «Этот компьютер» на рабочий стол.",
            category="Проводник",
            getter=lambda: reg_read(
                HKCU,
                r"Software\Microsoft\Windows\CurrentVersion\Explorer\HideDesktopIcons\NewStartPanel",
                "{20D04FE0-3AEA-1069-A2D8-08002B30309D}",
                1,
            ) == 0,
            setter=set_this_pc_desktop,
        ),
        TweakItem(
            id="compact_explorer",
            title="Компактный режим Проводника (Win11)",
            description="Уменьшает вертикальные отступы между файлами и папками в списках.",
            category="Проводник",
            win11_only=True,
            getter=lambda: reg_read(HKCU, EXPLORER_ADV, "UseCompactMode", 0) == 1,
            setter=lambda v: set_explorer_adv("UseCompactMode", 1 if v else 0),
        ),
        TweakItem(
            id="hide_gallery",
            title="Скрыть раздел «Галерея» в Проводнике (Win11)",
            description="Убирает пункт «Галерея» из левой боковой панели навигации Проводника.",
            category="Проводник",
            win11_only=True,
            needs_explorer_restart=True,
            getter=lambda: reg_read(
                HKCU,
                r"Software\Classes\CLSID\{e88865ea-0e1c-4e20-9aa6-edcd0212c87c}",
                "System.IsPinnedToNameSpaceTree",
                1,
            ) == 0,
            setter=lambda v: reg_write(
                HKCU,
                r"Software\Classes\CLSID\{e88865ea-0e1c-4e20-9aa6-edcd0212c87c}",
                "System.IsPinnedToNameSpaceTree",
                0 if v else 1,
                winreg.REG_DWORD,
            ),
        ),
        TweakItem(
            id="disable_aero_shake",
            title="Отключить Aero Shake (сворачивание при встряхивании окна)",
            description="Запрещает сворачивать все остальные окна, если быстро потрясти заголовком одного.",
            category="Проводник",
            needs_explorer_restart=True,
            getter=lambda: reg_read(HKCU, EXPLORER_ADV, "DisallowShaking", 0) == 1,
            setter=lambda v: set_explorer_adv("DisallowShaking", 1 if v else 0),
        ),
        TweakItem(
            id="disable_telemetry",
            title="Отключить телеметрию Windows (AllowTelemetry = 0)",
            description="Минимизирует отправку диагностических данных на серверы Microsoft.",
            category="Приватность",
            needs_admin=True,
            needs_reboot=True,
            getter=lambda: reg_read(
                HKLM,
                r"SOFTWARE\Policies\Microsoft\Windows\DataCollection",
                "AllowTelemetry",
                1,
            ) == 0,
            setter=lambda v: reg_write(
                HKLM,
                r"SOFTWARE\Policies\Microsoft\Windows\DataCollection",
                "AllowTelemetry",
                0 if v else 1,
                winreg.REG_DWORD,
            ),
        ),
        TweakItem(
            id="disable_bing_search",
            title="Отключить веб-поиск Bing в меню «Пуск»",
            description="Поиск в «Пуске» будет искать только локальные файлы и программы без интернета.",
            category="Приватность",
            needs_explorer_restart=True,
            getter=lambda: reg_read(
                HKCU,
                EXPLORER_POL_CU,
                "DisableSearchBoxSuggestions",
                0,
            ) == 1,
            setter=set_bing_disabled,
        ),
        TweakItem(
            id="disable_ad_id",
            title="Отключить рекламный идентификатор Windows",
            description="Запрещает приложениям использовать рекламный ID для персонализации рекламы.",
            category="Приватность",
            getter=lambda: reg_read(
                HKCU,
                r"Software\Microsoft\Windows\CurrentVersion\AdvertisingInfo",
                "Enabled",
                1,
            ) == 0,
            setter=lambda v: reg_write(
                HKCU,
                r"Software\Microsoft\Windows\CurrentVersion\AdvertisingInfo",
                "Enabled",
                0 if v else 1,
                winreg.REG_DWORD,
            ),
        ),
        TweakItem(
            id="disable_start_ads",
            title="Отключить советы и рекомендации в меню «Пуск»",
            description="Убирает рекламные предложения приложений и подсказки Windows.",
            category="Приватность",
            getter=lambda: reg_read(
                HKCU,
                r"Software\Microsoft\Windows\CurrentVersion\ContentDeliveryManager",
                "SystemPaneSuggestionsEnabled",
                1,
            ) == 0,
            setter=lambda v: reg_write(
                HKCU,
                r"Software\Microsoft\Windows\CurrentVersion\ContentDeliveryManager",
                "SystemPaneSuggestionsEnabled",
                0 if v else 1,
                winreg.REG_DWORD,
            ),
        ),
        TweakItem(
            id="disable_activity_history",
            title="Отключить журнал действий (Activity History)",
            description="Останавливает сбор и синхронизацию истории открытых файлов и приложений.",
            category="Приватность",
            needs_admin=True,
            getter=lambda: reg_read(
                HKLM,
                r"SOFTWARE\Policies\Microsoft\Windows\System",
                "EnableActivityFeed",
                1,
            ) == 0,
            setter=lambda v: reg_write(
                HKLM,
                r"SOFTWARE\Policies\Microsoft\Windows\System",
                "EnableActivityFeed",
                0 if v else 1,
                winreg.REG_DWORD,
            ),
        ),
        TweakItem(
            id="disable_copilot",
            title="Отключить Windows Copilot (Win11)",
            description="Отключает встроенного ассистента Copilot и скрывает его кнопку.",
            category="Приватность",
            win11_only=True,
            needs_explorer_restart=True,
            getter=lambda: reg_read(
                HKCU,
                r"Software\Policies\Microsoft\Windows\WindowsCopilot",
                "TurnOffWindowsCopilot",
                0,
            ) == 1,
            setter=set_copilot_disabled,
        ),
        TweakItem(
            id="defender_disable_rt",
            title="Отключить защиту в реальном времени (Windows Defender)",
            description="Выключает Real-Time и поведенческий мониторинг через Set-MpPreference и политики. Требует отключённой Защиты от подделки.",
            category="Безопасность",
            needs_admin=True,
            getter=get_rt_disabled,
            steps_builder=steps_rt_disabled,
        ),
        TweakItem(
            id="defender_disable_cloud",
            title="Отключить облачную защиту и отправку образцов (Defender)",
            description="Отключает MAPSReporting и автоматическую отправку подозрительных файлов в Microsoft.",
            category="Безопасность",
            needs_admin=True,
            getter=get_cloud_disabled,
            steps_builder=steps_cloud_disabled,
        ),
        TweakItem(
            id="defender_disable_policy",
            title="Отключить антивирус Windows Defender (политика DisableAntiSpyware)",
            description="Обратимо записывает политики отключения Defender; компоненты Windows не удаляются. Защита от подделки может блокировать изменения; может потребоваться перезагрузка. Новые версии Windows могут игнорировать эти политики.",
            category="Безопасность",
            needs_admin=True,
            needs_reboot=True,
            getter=get_defender_policy_disabled,
            steps_builder=steps_defender_policy_disabled,
        ),
        TweakItem(
            id="disable_smartscreen",
            title="Отключить фильтр SmartScreen (Проводник и приложения)",
            description="Убирает окно «Система Windows защитила ваш компьютер» при запуске скачанных .exe.",
            category="Безопасность",
            needs_admin=True,
            getter=get_smartscreen_disabled,
            steps_builder=steps_smartscreen_disabled,
        ),
        TweakItem(
            id="disable_defender_notif",
            title="Отключить уведомления Безопасности Windows",
            description="Скрывает всплывающие оповещения Центра безопасности об отключённой защите.",
            category="Безопасность",
            needs_admin=True,
            getter=get_defender_notif_disabled,
            steps_builder=steps_defender_notif_disabled,
        ),
        TweakItem(
            id="game_mode",
            title="Игровой режим Windows (Game Mode)",
            description="Оптимизирует распределение ресурсов ПК во время запущенных игр.",
            category="Игры и скорость",
            getter=lambda: reg_read(
                HKCU, r"Software\Microsoft\GameBar", "AllowAutoGameMode", 1
            ) == 1,
            setter=lambda v: reg_write(
                HKCU,
                r"Software\Microsoft\GameBar",
                "AllowAutoGameMode",
                1 if v else 0,
                winreg.REG_DWORD,
            ),
        ),
        TweakItem(
            id="disable_gamedvr",
            title="Отключить фоновую запись Xbox Game DVR",
            description="Снижает нагрузку на видеокарту и может уменьшить микрофризы в играх.",
            category="Игры и скорость",
            getter=lambda: reg_read(
                HKCU, r"System\GameConfigStore", "GameDVR_Enabled", 1
            ) == 0,
            setter=set_gamedvr_disabled,
        ),
        TweakItem(
            id="disable_mouse_accel",
            title="Отключить ускорение мыши (Raw-отклик)",
            description="Мгновенно выключает «Повышенную точность указателя» для стабильной сенсы.",
            category="Игры и скорость",
            getter=lambda: str(
                reg_read(HKCU, r"Control Panel\Mouse", "MouseSpeed", "1")
            ) == "0",
            setter=set_mouse_no_accel,
        ),
        TweakItem(
            id="hags",
            title="Аппаратное планирование GPU (HAGS)",
            description="Передаёт управление видеопамятью напрямую видеокарте (снижает задержку).",
            category="Игры и скорость",
            needs_admin=True,
            needs_reboot=True,
            getter=lambda: reg_read(
                HKLM,
                r"SYSTEM\CurrentControlSet\Control\GraphicsDrivers",
                "HwSchMode",
                1,
            ) == 2,
            setter=lambda v: reg_write(
                HKLM,
                r"SYSTEM\CurrentControlSet\Control\GraphicsDrivers",
                "HwSchMode",
                2 if v else 1,
                winreg.REG_DWORD,
            ),
        ),
        TweakItem(
            id="disable_win_anim",
            title="Отключить анимацию сворачивания/разворачивания окон",
            description="Окна открываются и сворачиваются мгновенно, без плавных переходов.",
            category="Игры и скорость",
            getter=lambda: str(
                reg_read(
                    HKCU, r"Control Panel\Desktop\WindowMetrics", "MinAnimate", "1"
                )
            ) == "0",
            setter=set_disable_win_anim,
        ),
    ]


class RoundedProgressBar(QWidget):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setFixedHeight(10)
        self._display_value = 0.0
        self._anim = QPropertyAnimation(self, b"display_value", self)
        self._anim.setDuration(260)
        self._anim.setEasingCurve(QEasingCurve.OutCubic)

    @pyqtProperty(float)
    def display_value(self) -> float:
        return self._display_value

    @display_value.setter
    def display_value(self, val: float) -> None:
        self._display_value = max(0.0, min(100.0, float(val)))
        self.update()

    def setValueInstant(self, val: float) -> None:
        self._anim.stop()
        self._display_value = max(0.0, min(100.0, float(val)))
        self.update()

    def setValueAnimated(self, val: float) -> None:
        target = max(0.0, min(100.0, float(val)))
        self._anim.stop()
        self._anim.setStartValue(self._display_value)
        self._anim.setEndValue(target)
        self._anim.start()

    def paintEvent(self, event) -> None:
        painter = QPainter(self)
        painter.setRenderHint(QPainter.Antialiasing)

        w = float(self.width())
        h = float(self.height())
        r = h / 2.0

        track_rect = QRectF(0.5, 0.5, w - 1.0, h - 1.0)
        painter.setPen(QPen(QColor("#343434"), 1.0))
        painter.setBrush(QBrush(QColor("#222222")))
        painter.drawRoundedRect(track_rect, r, r)

        if self._display_value > 0.2:
            inner_rect = QRectF(1.0, 1.0, w - 2.0, h - 2.0)
            inner_r = (h - 2.0) / 2.0

            clip_path = QPainterPath()
            clip_path.addRoundedRect(inner_rect, inner_r, inner_r)
            painter.setClipPath(clip_path)

            fill_w = (w - 2.0) * (self._display_value / 100.0)
            fill_rect = QRectF(1.0, 1.0, max(fill_w, inner_r * 2.0), h - 2.0)
            if fill_w < inner_r * 2.0:
                fill_rect.setWidth(fill_w)

            grad = QLinearGradient(0.0, 1.0, 0.0, h - 1.0)
            grad.setColorAt(0.0, QColor("#ffffff"))
            grad.setColorAt(1.0, QColor("#dcdcdc"))

            painter.setPen(Qt.NoPen)
            painter.setBrush(QBrush(grad))
            painter.drawRoundedRect(fill_rect, inner_r, inner_r)

        painter.end()


class InlineProgressBlock(QWidget):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setStyleSheet("background: transparent;")
        self._busy = False
        self._hide_timer = QTimer(self)
        self._hide_timer.setSingleShot(True)
        self._hide_timer.timeout.connect(self._hide_if_idle)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 2, 0, 0)
        layout.setSpacing(5)

        meta = QHBoxLayout()
        meta.setContentsMargins(0, 0, 0, 0)
        self.step_label = QLabel("")
        self.step_label.setObjectName("ProgressStepLabel")
        self.percent_label = QLabel("0%")
        self.percent_label.setObjectName("ProgressPercentLabel")
        meta.addWidget(self.step_label, 1)
        meta.addWidget(self.percent_label, 0)
        layout.addLayout(meta)

        self.bar = RoundedProgressBar()
        layout.addWidget(self.bar)
        self.setVisible(False)

    def start(self, text: str) -> None:
        self._hide_timer.stop()
        self._busy = True
        self.bar.setValueInstant(6.0)
        self.step_label.setText(text)
        self.percent_label.setText("0%")
        self.setVisible(True)

    def update_state(self, percent: float, text: str) -> None:
        self.step_label.setText(text)
        self.percent_label.setText(f"{int(round(percent))}%")
        self.bar.setValueAnimated(percent)

    def finish(self, success: bool, done_text: str = "Готово") -> None:
        self._busy = False
        if success:
            self.step_label.setText(done_text)
            self.percent_label.setText("100%")
            self.bar.setValueAnimated(100.0)
            self._hide_timer.start(1000)
        else:
            self.setVisible(False)

    def _hide_if_idle(self) -> None:
        if not self._busy:
            self.setVisible(False)


class ToggleSwitch(QCheckBox):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setFixedSize(46, 24)
        self.setCursor(Qt.PointingHandCursor)
        self._circle_pos = 3.0
        self._anim = QPropertyAnimation(self, b"circle_pos", self)
        self._anim.setDuration(150)
        self._anim.setEasingCurve(QEasingCurve.OutCubic)
        self.toggled.connect(self._on_toggled)

    @pyqtProperty(float)
    def circle_pos(self) -> float:
        return self._circle_pos

    @circle_pos.setter
    def circle_pos(self, pos: float) -> None:
        self._circle_pos = pos
        self.update()

    def setCheckedInstant(self, checked: bool) -> None:
        self.blockSignals(True)
        self.setChecked(checked)
        self._circle_pos = 25.0 if checked else 3.0
        self.blockSignals(False)
        self.update()

    def _on_toggled(self, checked: bool) -> None:
        self._anim.stop()
        self._anim.setStartValue(self._circle_pos)
        self._anim.setEndValue(25.0 if checked else 3.0)
        self._anim.start()

    def hitButton(self, pos) -> bool:
        return self.contentsRect().contains(pos)

    def paintEvent(self, event) -> None:
        painter = QPainter(self)
        painter.setRenderHint(QPainter.Antialiasing)

        if not self.isEnabled():
            bg = QColor("#222222")
            border = QColor("#2f2f2f")
            knob = QColor("#555555")
        elif self.isChecked():
            bg = QColor("#22c55e")
            border = QColor("#22c55e")
            knob = QColor("#0d0d0d")
        else:
            bg = QColor("#2a2a2a")
            border = QColor("#3d3d3d")
            knob = QColor("#b5b5b5")

        painter.setPen(QPen(border, 1))
        painter.setBrush(QBrush(bg))
        painter.drawRoundedRect(1, 1, self.width() - 2, self.height() - 2, 11, 11)

        painter.setPen(Qt.NoPen)
        painter.setBrush(QBrush(knob))
        painter.drawEllipse(QRect(int(self._circle_pos), 3, 18, 18))
        painter.end()


class ColorSwatchButton(QPushButton):
    def __init__(self, name: str, hex_color: str, parent=None):
        super().__init__(parent)
        self.color = QColor(hex_color)
        self.color_name = name
        self.setFixedSize(28, 28)
        self.setCursor(Qt.PointingHandCursor)
        self.setToolTip(f"{name} ({hex_color.upper()})")
        self._selected = False
        self._update_style()

    def setSelected(self, selected: bool) -> None:
        self._selected = selected
        self._update_style()

    def _update_style(self) -> None:
        border = "2px solid #ffffff" if self._selected else "1px solid #3a3a3a"
        self.setStyleSheet(
            f"QPushButton {{ background-color: {self.color.name()}; "
            f"border: {border}; border-radius: 7px; padding: 0px; }}"
            f"QPushButton:hover {{ border: 2px solid #d4d4d4; }}"
        )


class KeyboardLayoutsCard(QFrame):
    layouts_loaded = pyqtSignal(object)

    def __init__(self, on_status: Callable[[str], None], parent=None):
        super().__init__(parent)
        self.on_status = on_status
        self.layouts: list[InstalledKeyboardLayout] = []
        self._worker: Optional[TweakStepWorker] = None
        self.setObjectName("TweakCard")

        self.layouts_loaded.connect(self._on_layouts_loaded)

        root = QVBoxLayout(self)
        root.setContentsMargins(16, 13, 16, 13)
        root.setSpacing(10)

        header = QHBoxLayout()
        header.setSpacing(8)
        title_lbl = QLabel("Раскладки клавиатуры")
        title_lbl.setObjectName("CardTitle")
        header.addWidget(title_lbl)

        badge = QLabel("Win10 / Win11")
        badge.setObjectName("BadgeHint")
        header.addWidget(badge)
        header.addStretch()

        self.count_lbl = QLabel("Загрузка...")
        self.count_lbl.setObjectName("CardDesc")
        header.addWidget(self.count_lbl)
        root.addLayout(header)

        desc = QLabel(
            "Добавляйте новые или удаляйте лишние раскладки клавиатуры. "
            "Изменения сразу применяются в языковой панели (Win + Пробел)."
        )
        desc.setObjectName("CardDesc")
        desc.setWordWrap(True)
        root.addWidget(desc)

        self.list_widget = QListWidget()
        self.list_widget.setObjectName("LayoutList")
        self.list_widget.setFixedHeight(106)
        root.addWidget(self.list_widget)

        ctrl = QHBoxLayout()
        ctrl.setSpacing(8)

        self.add_combo = QComboBox()
        self.add_combo.setMinimumWidth(250)
        for label, tag, _tip in KEYBOARD_LAYOUT_CATALOG:
            self.add_combo.addItem(f"{label} [{tag}]")
        ctrl.addWidget(self.add_combo, 1)

        self.add_btn = QPushButton("+ Добавить")
        self.add_btn.setObjectName("PrimaryBtn")
        self.add_btn.clicked.connect(self._handle_add)
        ctrl.addWidget(self.add_btn)

        self.remove_btn = QPushButton("Удалить выбранную")
        self.remove_btn.clicked.connect(self._handle_remove)
        ctrl.addWidget(self.remove_btn)

        self.reload_btn = QPushButton("Обновить")
        self.reload_btn.clicked.connect(self.refresh_async)
        ctrl.addWidget(self.reload_btn)

        root.addLayout(ctrl)

        self.progress = InlineProgressBlock()
        root.addWidget(self.progress)

        self.refresh_async()

    def _set_controls_enabled(self, enabled: bool) -> None:
        self.add_combo.setEnabled(enabled)
        self.add_btn.setEnabled(enabled)
        self.remove_btn.setEnabled(enabled and len(self.layouts) > 1)
        self.reload_btn.setEnabled(enabled)

    def refresh_async(self) -> None:
        self.count_lbl.setText("Обновление...")

        def worker():
            try:
                data = get_keyboard_layouts()
            except Exception as exc:
                data = exc
            self.layouts_loaded.emit(data)

        threading.Thread(target=worker, daemon=True).start()

    def _on_layouts_loaded(self, data: object) -> None:
        self.list_widget.clear()
        if isinstance(data, Exception):
            self.layouts = []
            self.count_lbl.setText("Ошибка чтения")
            self.on_status(f"Не удалось прочитать раскладки: {data}")
            self._set_controls_enabled(True)
            return

        self.layouts = list(data) if isinstance(data, list) else []
        for item in self.layouts:
            self.list_widget.addItem(QListWidgetItem(item.display_text()))
        if self.layouts:
            self.list_widget.setCurrentRow(0)
        self.count_lbl.setText(f"Установлено: {len(self.layouts)}")
        self._set_controls_enabled(self._worker is None)

    def _run_steps(self, steps: StepList, done_msg: str) -> None:
        if self._worker is not None:
            return
        self._set_controls_enabled(False)
        self.progress.start(f"Шаг 1/{len(steps)} • {steps[0][0]}")
        worker = TweakStepWorker(steps, self)
        self._worker = worker

        def on_started(idx: int, total: int, label: str) -> None:
            pct = min(((idx - 1) / total) * 100.0 + (35.0 / total), 95.0)
            self.progress.update_state(pct, f"Шаг {idx}/{total} • {label}")
            self.on_status(f"[Раскладки] {label}")

        def on_done_step(idx: int, total: int, label: str) -> None:
            self.progress.update_state(
                (idx / total) * 100.0, f"Выполнено {idx}/{total} • {label}"
            )

        def on_ok() -> None:
            self._worker = None
            self.progress.finish(True, "Готово")
            self.on_status(done_msg)
            self.refresh_async()
            worker.deleteLater()

        def on_fail(exc: Exception) -> None:
            self._worker = None
            self.progress.finish(False)
            self._set_controls_enabled(True)
            self.on_status(f"Ошибка раскладок: {exc}")
            QMessageBox.warning(self, "Раскладки клавиатуры", str(exc))
            worker.deleteLater()

        worker.step_started.connect(on_started)
        worker.step_completed.connect(on_done_step)
        worker.finished_ok.connect(on_ok)
        worker.failed.connect(on_fail)
        worker.start()

    def _handle_add(self) -> None:
        idx = self.add_combo.currentIndex()
        if not (0 <= idx < len(KEYBOARD_LAYOUT_CATALOG)):
            return
        label, tag, tip = KEYBOARD_LAYOUT_CATALOG[idx]
        for existing in self.layouts:
            if existing.tag.lower() == tag.lower() and existing.tip.lower() == tip.lower():
                self.on_status(f"[Раскладки] «{label}» уже добавлена.")
                return

        steps: StepList = [
            (f"Добавление раскладки «{label}»...", lambda: add_keyboard_layout(tag, tip)),
            ("Синхронизация языковой панели...", lambda: time.sleep(0.25)),
        ]
        self._run_steps(steps, f"[Раскладки] Добавлена раскладка «{label}».")

    def _handle_remove(self) -> None:
        row = self.list_widget.currentRow()
        if not (0 <= row < len(self.layouts)):
            return
        if len(self.layouts) <= 1:
            QMessageBox.information(
                self,
                "Удаление невозможно",
                "В системе должна оставаться хотя бы одна раскладка клавиатуры.",
            )
            return

        target = self.layouts[row]
        title = target.display_text()
        steps: StepList = [
            (
                f"Удаление раскладки «{title}»...",
                lambda: remove_keyboard_layout(target.tag, target.tip),
            ),
            ("Обновление языковой панели...", lambda: time.sleep(0.25)),
        ]
        self._run_steps(steps, f"[Раскладки] Удалена раскладка «{title}».")

    def wait_worker(self) -> None:
        if self._worker is not None:
            self._worker.wait(1500)


class SystemRegionCard(QFrame):
    def __init__(self, on_status: Callable[[str], None], parent=None):
        super().__init__(parent)
        self.on_status = on_status
        self._worker: Optional[TweakStepWorker] = None
        self.setObjectName("TweakCard")

        root = QVBoxLayout(self)
        root.setContentsMargins(16, 13, 16, 13)
        root.setSpacing(10)

        header = QHBoxLayout()
        header.setSpacing(8)
        title_lbl = QLabel("Регион системы (Страна и формат)")
        title_lbl.setObjectName("CardTitle")
        header.addWidget(title_lbl)

        badge = QLabel("Win10 / Win11")
        badge.setObjectName("BadgeHint")
        header.addWidget(badge)
        header.addStretch()

        self.current_lbl = QLabel("")
        self.current_lbl.setObjectName("CardDesc")
        header.addWidget(self.current_lbl)
        root.addLayout(header)

        desc = QLabel(
            "Меняет страну/регион Windows (GeoID — влияет на Microsoft Store, новости и сервисы) "
            "и при необходимости региональный формат дат, времени и валюты."
        )
        desc.setObjectName("CardDesc")
        desc.setWordWrap(True)
        root.addWidget(desc)

        ctrl = QHBoxLayout()
        ctrl.setSpacing(8)

        self.region_combo = QComboBox()
        self.region_combo.setMinimumWidth(240)
        for name, geo_id, culture in SYSTEM_REGIONS:
            self.region_combo.addItem(f"{name} ({culture}, GeoID {geo_id})")
        ctrl.addWidget(self.region_combo, 1)

        self.apply_btn = QPushButton("Применить регион")
        self.apply_btn.setObjectName("PrimaryBtn")
        self.apply_btn.clicked.connect(self._handle_apply)
        ctrl.addWidget(self.apply_btn)
        root.addLayout(ctrl)

        self.chk_format = QCheckBox(
            "Также поменять региональный формат (даты, время, валюта)"
        )
        self.chk_format.setObjectName("SmallCheck")
        self.chk_format.setChecked(False)
        root.addWidget(self.chk_format)

        self.progress = InlineProgressBlock()
        root.addWidget(self.progress)

        self.refresh_from_registry()

    def refresh_from_registry(self) -> None:
        geo_id, culture = read_current_region_info()
        matched_name = f"GeoID {geo_id}" if geo_id is not None else "Неизвестно"
        for idx, (name, g_id, _cult) in enumerate(SYSTEM_REGIONS):
            if geo_id == g_id:
                self.region_combo.setCurrentIndex(idx)
                matched_name = name
                break
        cult_txt = f" • формат: {culture}" if culture else ""
        self.current_lbl.setText(f"Сейчас: {matched_name}{cult_txt}")

    def _handle_apply(self) -> None:
        if self._worker is not None:
            return
        idx = self.region_combo.currentIndex()
        if not (0 <= idx < len(SYSTEM_REGIONS)):
            return
        name, geo_id, culture = SYSTEM_REGIONS[idx]
        change_fmt = self.chk_format.isChecked()

        steps: StepList = [
            (
                f"Установка страны/региона «{name}» (GeoID {geo_id})...",
                lambda: apply_system_region(geo_id, None),
            )
        ]
        if change_fmt:
            steps.append(
                (
                    f"Применение регионального формата {culture}...",
                    lambda: apply_system_region(geo_id, culture),
                )
            )

        self.apply_btn.setEnabled(False)
        self.region_combo.setEnabled(False)
        self.progress.start(f"Шаг 1/{len(steps)} • {steps[0][0]}")

        worker = TweakStepWorker(steps, self)
        self._worker = worker

        def on_started(i: int, total: int, label: str) -> None:
            pct = min(((i - 1) / total) * 100.0 + (35.0 / total), 95.0)
            self.progress.update_state(pct, f"Шаг {i}/{total} • {label}")
            self.on_status(f"[Регион] {label}")

        def on_done_step(i: int, total: int, label: str) -> None:
            self.progress.update_state(
                (i / total) * 100.0, f"Выполнено {i}/{total} • {label}"
            )

        def on_ok() -> None:
            self._worker = None
            self.apply_btn.setEnabled(True)
            self.region_combo.setEnabled(True)
            self.progress.finish(True, "Регион обновлён")
            self.refresh_from_registry()
            fmt_note = f" + формат {culture}" if change_fmt else ""
            self.on_status(f"[Регион] Установлен регион «{name}»{fmt_note}.")
            worker.deleteLater()

        def on_fail(exc: Exception) -> None:
            self._worker = None
            self.apply_btn.setEnabled(True)
            self.region_combo.setEnabled(True)
            self.progress.finish(False)
            self.on_status(f"Ошибка смены региона: {exc}")
            QMessageBox.warning(self, "Регион системы", str(exc))
            worker.deleteLater()

        worker.step_started.connect(on_started)
        worker.step_completed.connect(on_done_step)
        worker.finished_ok.connect(on_ok)
        worker.failed.connect(on_fail)
        worker.start()

    def wait_worker(self) -> None:
        if self._worker is not None:
            self._worker.wait(1500)


class DisplayLanguageCard(QFrame):
    def __init__(self, on_status: Callable[[str], None], parent=None):
        super().__init__(parent)
        self.on_status = on_status
        self.installed_tags: list[str] = []
        self._worker: Optional[TweakStepWorker] = None
        self.setObjectName("TweakCard")

        root = QVBoxLayout(self)
        root.setContentsMargins(16, 13, 16, 13)
        root.setSpacing(10)

        header = QHBoxLayout()
        header.setSpacing(8)
        title_lbl = QLabel("Основной язык интерфейса Windows")
        title_lbl.setObjectName("CardTitle")
        header.addWidget(title_lbl)

        badge_os = QLabel("Win10 / Win11")
        badge_os.setObjectName("BadgeHint")
        header.addWidget(badge_os)

        badge_relog = QLabel("Перезаход")
        badge_relog.setObjectName("BadgeHint")
        badge_relog.setToolTip(
            "Для смены языка всего интерфейса Windows нужен выход из учётной записи или перезагрузка"
        )
        header.addWidget(badge_relog)
        header.addStretch()

        self.current_lbl = QLabel("")
        self.current_lbl.setObjectName("CardDesc")
        header.addWidget(self.current_lbl)
        root.addLayout(header)

        desc = QLabel(
            "Выбирайте основной язык отображения Windows среди установленных в системе языковых пакетов (MUI). "
            "Чтобы установить новый языковой пакет, нажмите «Параметры языков Windows»."
        )
        desc.setObjectName("CardDesc")
        desc.setWordWrap(True)
        root.addWidget(desc)

        ctrl = QHBoxLayout()
        ctrl.setSpacing(8)

        self.lang_combo = QComboBox()
        self.lang_combo.setMinimumWidth(240)
        ctrl.addWidget(self.lang_combo, 1)

        self.apply_btn = QPushButton("Сделать основным")
        self.apply_btn.setObjectName("PrimaryBtn")
        self.apply_btn.clicked.connect(self._handle_apply)
        ctrl.addWidget(self.apply_btn)

        open_btn = QPushButton("Параметры языков Windows")
        open_btn.clicked.connect(self._open_win_lang_settings)
        ctrl.addWidget(open_btn)

        root.addLayout(ctrl)

        self.progress = InlineProgressBlock()
        root.addWidget(self.progress)

        self.refresh_from_registry()

    def refresh_from_registry(self) -> None:
        self.installed_tags, current = read_installed_ui_languages()
        self.lang_combo.clear()
        selected_idx = 0
        for idx, tag in enumerate(self.installed_tags):
            self.lang_combo.addItem(format_language_label(tag), tag)
            if tag.lower() == current.lower():
                selected_idx = idx
        if self.installed_tags:
            self.lang_combo.setCurrentIndex(selected_idx)
        self.apply_btn.setEnabled(bool(self.installed_tags))
        self.current_lbl.setText(
            f"Установлено: {len(self.installed_tags)} • сейчас: {current or '—'}"
        )

    def _open_win_lang_settings(self) -> None:
        try:
            os.startfile("ms-settings:regionlanguage")
            self.on_status("Открыты «Параметры → Время и язык → Язык».")
        except Exception as exc:
            self.on_status(f"Не удалось открыть параметры языков: {exc}")

    def _handle_apply(self) -> None:
        if self._worker is not None:
            return
        idx = self.lang_combo.currentIndex()
        if not (0 <= idx < len(self.installed_tags)):
            return
        tag = self.installed_tags[idx]
        label = format_language_label(tag)

        steps: StepList = [
            (
                f"Назначение языка интерфейса «{label}»...",
                lambda: apply_display_language(tag),
            ),
            (
                "Уведомление системной оболочки...",
                lambda: _send_setting_change_sync(["intl"]),
            ),
        ]

        self.apply_btn.setEnabled(False)
        self.lang_combo.setEnabled(False)
        self.progress.start(f"Шаг 1/{len(steps)} • {steps[0][0]}")

        worker = TweakStepWorker(steps, self)
        self._worker = worker

        def on_started(i: int, total: int, text: str) -> None:
            pct = min(((i - 1) / total) * 100.0 + (35.0 / total), 95.0)
            self.progress.update_state(pct, f"Шаг {i}/{total} • {text}")
            self.on_status(f"[Язык Windows] {text}")

        def on_done_step(i: int, total: int, text: str) -> None:
            self.progress.update_state(
                (i / total) * 100.0, f"Выполнено {i}/{total} • {text}"
            )

        def on_ok() -> None:
            self._worker = None
            self.apply_btn.setEnabled(True)
            self.lang_combo.setEnabled(True)
            self.progress.finish(True, "Готово — перезайдите в систему")
            self.refresh_from_registry()
            self.on_status(
                f"[Язык Windows] Выбран основной язык «{label}» — вступит в силу после выхода из системы или перезагрузки."
            )
            worker.deleteLater()

        def on_fail(exc: Exception) -> None:
            self._worker = None
            self.apply_btn.setEnabled(True)
            self.lang_combo.setEnabled(True)
            self.progress.finish(False)
            self.on_status(f"Ошибка смены языка Windows: {exc}")
            QMessageBox.warning(self, "Основной язык Windows", str(exc))
            worker.deleteLater()

        worker.step_started.connect(on_started)
        worker.step_completed.connect(on_done_step)
        worker.finished_ok.connect(on_ok)
        worker.failed.connect(on_fail)
        worker.start()

    def wait_worker(self) -> None:
        if self._worker is not None:
            self._worker.wait(1500)


class AccentColorCard(QFrame):
    def __init__(self, on_status: Callable[[str], None], parent=None):
        super().__init__(parent)
        self.on_status = on_status
        self.current_color = QColor("#0078D4")
        self.swatch_buttons: list[ColorSwatchButton] = []
        self.setObjectName("TweakCard")

        root = QVBoxLayout(self)
        root.setContentsMargins(16, 13, 16, 13)
        root.setSpacing(10)

        header = QHBoxLayout()
        header.setSpacing(8)
        title_lbl = QLabel("Основной цвет Windows (Акцент)")
        title_lbl.setObjectName("CardTitle")
        header.addWidget(title_lbl)

        badge = QLabel("Win10 / Win11")
        badge.setObjectName("BadgeHint")
        header.addWidget(badge)
        header.addStretch()

        self.preview_dot = QFrame()
        self.preview_dot.setFixedSize(16, 16)
        header.addWidget(self.preview_dot)

        self.hex_label = QLabel("#0078D4")
        self.hex_label.setObjectName("CardDesc")
        header.addWidget(self.hex_label)
        root.addLayout(header)

        desc = QLabel(
            "Меняет системный цвет акцента (кнопки, элементы Windows, Пуск и заголовки). "
            "Выберите готовый вариант или любой оттенок через палитру."
        )
        desc.setObjectName("CardDesc")
        desc.setWordWrap(True)
        root.addWidget(desc)

        swatches_row = QHBoxLayout()
        swatches_row.setSpacing(7)
        for name, hex_code in ACCENT_PRESETS:
            btn = ColorSwatchButton(name, hex_code)
            btn.clicked.connect(
                lambda _checked=False, c=QColor(hex_code), n=name: self._apply_color(c, n)
            )
            self.swatch_buttons.append(btn)
            swatches_row.addWidget(btn)

        swatches_row.addStretch()

        palette_btn = QPushButton("Палитра...")
        palette_btn.setObjectName("PrimaryBtn")
        palette_btn.clicked.connect(self._open_palette)
        swatches_row.addWidget(palette_btn)

        reset_btn = QPushButton("Сбросить")
        reset_btn.clicked.connect(
            lambda: self._apply_color(QColor("#0078D4"), "Синий Windows")
        )
        swatches_row.addWidget(reset_btn)
        root.addLayout(swatches_row)

        opts_row = QHBoxLayout()
        opts_row.setSpacing(18)

        self.chk_titlebar = QCheckBox("Окрашивать заголовки и границы окон")
        self.chk_titlebar.setObjectName("SmallCheck")
        self.chk_titlebar.toggled.connect(self._on_prevalence_changed)
        opts_row.addWidget(self.chk_titlebar)

        self.chk_taskbar = QCheckBox("Окрашивать «Пуск» и панель задач")
        self.chk_taskbar.setObjectName("SmallCheck")
        self.chk_taskbar.toggled.connect(self._on_prevalence_changed)
        opts_row.addWidget(self.chk_taskbar)

        opts_row.addStretch()
        root.addLayout(opts_row)

        self.refresh_from_registry()

    def _update_visuals(self) -> None:
        hx = self.current_color.name().upper()
        self.hex_label.setText(hx)
        self.preview_dot.setStyleSheet(
            f"background-color: {hx}; border: 1px solid #555555; border-radius: 4px;"
        )
        for btn in self.swatch_buttons:
            btn.setSelected(btn.color.name().upper() == hx)

    def refresh_from_registry(self) -> None:
        self.current_color = read_windows_accent_color()
        self._update_visuals()

        on_titlebar, on_taskbar = read_accent_prevalence()
        self.chk_titlebar.blockSignals(True)
        self.chk_taskbar.blockSignals(True)
        self.chk_titlebar.setChecked(on_titlebar)
        self.chk_taskbar.setChecked(on_taskbar)
        self.chk_titlebar.blockSignals(False)
        self.chk_taskbar.blockSignals(False)

    def _apply_color(self, color: QColor, label: str = "") -> None:
        if not color.isValid():
            return
        try:
            apply_windows_accent_color(color)
            self.current_color = QColor(color)
            self._update_visuals()
            hx = color.name().upper()
            name_part = f"«{label}» " if label else ""
            self.on_status(f"[Основной цвет] Установлен {name_part}({hx}).")
        except Exception as exc:
            self.on_status(f"Ошибка смены основного цвета: {exc}")
            QMessageBox.warning(self, "Ошибка цвета", str(exc))

    def _open_palette(self) -> None:
        picked = QColorDialog.getColor(
            self.current_color, self, "Выберите основной цвет Windows"
        )
        if picked.isValid():
            self._apply_color(picked, "Кастомный")

    def _on_prevalence_changed(self) -> None:
        try:
            set_accent_prevalence(
                self.chk_titlebar.isChecked(),
                self.chk_taskbar.isChecked(),
            )
            self.on_status("[Основной цвет] Обновлены области окрашивания интерфейса.")
        except Exception as exc:
            self.on_status(f"Ошибка применения области цвета: {exc}")


class SelectionColorCard(QFrame):
    def __init__(self, on_status: Callable[[str], None], parent=None):
        super().__init__(parent)
        self.on_status = on_status
        self.current_color = QColor(0, 120, 215)
        self.swatch_buttons: list[ColorSwatchButton] = []
        self.setObjectName("TweakCard")

        root = QVBoxLayout(self)
        root.setContentsMargins(16, 13, 16, 13)
        root.setSpacing(10)

        header = QHBoxLayout()
        header.setSpacing(8)
        title_lbl = QLabel("Цвет выделения Windows (Рамка и текст)")
        title_lbl.setObjectName("CardTitle")
        header.addWidget(title_lbl)

        badge_os = QLabel("Win10 / Win11")
        badge_os.setObjectName("BadgeHint")
        header.addWidget(badge_os)

        badge_exp = QLabel("Explorer")
        badge_exp.setObjectName("BadgeHint")
        badge_exp.setToolTip(
            "Классические программы обновляются сразу; для рамки рабочего стола перезапустите Проводник или перелогиньтесь"
        )
        header.addWidget(badge_exp)
        header.addStretch()

        self.preview_dot = QFrame()
        self.preview_dot.setFixedSize(16, 16)
        header.addWidget(self.preview_dot)

        self.hex_label = QLabel("#0078D7")
        self.hex_label.setObjectName("CardDesc")
        header.addWidget(self.hex_label)
        root.addLayout(header)

        desc = QLabel(
            "Меняет цвет заливки и рамки выделения (Hilight и HotTrackingColor) с автоподбором читаемого цвета текста. "
            "Для обновления рамки на рабочем столе нажмите «Перезапустить Проводник» (или перезайдите в систему)."
        )
        desc.setObjectName("CardDesc")
        desc.setWordWrap(True)
        root.addWidget(desc)

        swatches_row = QHBoxLayout()
        swatches_row.setSpacing(7)
        for name, hex_code in SELECTION_PRESETS:
            btn = ColorSwatchButton(name, hex_code)
            btn.clicked.connect(
                lambda _checked=False, c=QColor(hex_code), n=name: self._apply_color(c, n)
            )
            self.swatch_buttons.append(btn)
            swatches_row.addWidget(btn)

        swatches_row.addStretch()

        palette_btn = QPushButton("Палитра...")
        palette_btn.setObjectName("PrimaryBtn")
        palette_btn.clicked.connect(self._open_palette)
        swatches_row.addWidget(palette_btn)

        reset_btn = QPushButton("Сбросить")
        reset_btn.clicked.connect(self._reset_default)
        swatches_row.addWidget(reset_btn)
        root.addLayout(swatches_row)

        self.refresh_from_registry()

    def _update_visuals(self) -> None:
        hx = self.current_color.name().upper()
        self.hex_label.setText(hx)
        self.preview_dot.setStyleSheet(
            f"background-color: {hx}; border: 1px solid #555555; border-radius: 4px;"
        )
        for btn in self.swatch_buttons:
            btn.setSelected(btn.color.name().upper() == hx)

    def refresh_from_registry(self) -> None:
        self.current_color = read_selection_color()
        self._update_visuals()

    def _apply_color(
        self,
        color: QColor,
        label: str = "",
        border_color: Optional[QColor] = None,
    ) -> None:
        if not color.isValid():
            return
        try:
            apply_selection_color(color, border_color=border_color)
            self.current_color = QColor(color)
            self._update_visuals()
            hx = color.name().upper()
            name_part = f"«{label}» " if label else ""
            self.on_status(
                f"[Цвет выделения] Установлен {name_part}({hx}) — для рамки рабочего стола перезапустите Проводник."
            )
        except Exception as exc:
            self.on_status(f"Ошибка смены цвета выделения: {exc}")
            QMessageBox.warning(self, "Ошибка цвета выделения", str(exc))

    def _open_palette(self) -> None:
        picked = QColorDialog.getColor(
            self.current_color, self, "Выберите цвет выделения Windows"
        )
        if picked.isValid():
            self._apply_color(picked, "Кастомный")

    def _reset_default(self) -> None:
        self._apply_color(
            QColor(0, 120, 215),
            "Стандартный синий",
            border_color=QColor(0, 102, 204),
        )


class WallpaperCard(QFrame):
    def __init__(self, on_status: Callable[[str], None], parent=None):
        super().__init__(parent)
        self.on_status = on_status
        self.selected_path = ""
        self.setObjectName("TweakCard")

        outer = QHBoxLayout(self)
        outer.setContentsMargins(16, 13, 16, 13)
        outer.setSpacing(14)

        self.preview_lbl = QLabel("Нет превью")
        self.preview_lbl.setObjectName("WallpaperPreview")
        self.preview_lbl.setFixedSize(124, 72)
        self.preview_lbl.setAlignment(Qt.AlignCenter)
        outer.addWidget(self.preview_lbl, 0, Qt.AlignVCenter)

        right = QVBoxLayout()
        right.setSpacing(8)

        header = QHBoxLayout()
        header.setSpacing(8)
        title_lbl = QLabel("Обои рабочего стола")
        title_lbl.setObjectName("CardTitle")
        header.addWidget(title_lbl)

        badge = QLabel("Win10 / Win11")
        badge.setObjectName("BadgeHint")
        header.addWidget(badge)
        header.addStretch()
        right.addLayout(header)

        self.path_lbl = QLabel("Текущий файл не найден")
        self.path_lbl.setObjectName("CardDesc")
        self.path_lbl.setWordWrap(True)
        right.addWidget(self.path_lbl)

        ctrl = QHBoxLayout()
        ctrl.setSpacing(8)

        self.style_combo = QComboBox()
        self.style_combo.setMinimumWidth(145)
        for label, _st, _tl in WALLPAPER_STYLES:
            self.style_combo.addItem(label)
        ctrl.addWidget(self.style_combo)

        browse_btn = QPushButton("Выбрать файл...")
        browse_btn.setObjectName("PrimaryBtn")
        browse_btn.clicked.connect(self._choose_file)
        ctrl.addWidget(browse_btn)

        apply_btn = QPushButton("Применить режим")
        apply_btn.clicked.connect(self._apply_current)
        ctrl.addWidget(apply_btn)

        ctrl.addStretch()
        right.addLayout(ctrl)

        outer.addLayout(right, 1)
        self.refresh_from_registry()

    def _update_preview(self, path: str) -> None:
        if path and os.path.isfile(path):
            pix = QPixmap(path)
            if not pix.isNull():
                scaled = pix.scaled(
                    self.preview_lbl.size(),
                    Qt.KeepAspectRatioByExpanding,
                    Qt.SmoothTransformation,
                )
                self.preview_lbl.setPixmap(scaled)
                self.preview_lbl.setText("")
                self.path_lbl.setText(path)
                return
        self.preview_lbl.setPixmap(QPixmap())
        self.preview_lbl.setText("Нет превью")
        self.path_lbl.setText(path if path else "Обои не заданы")

    def refresh_from_registry(self) -> None:
        path, style, tile = read_current_wallpaper()
        self.selected_path = path
        self._update_preview(path)

        matched_idx = 0
        for idx, (_lbl, st, tl) in enumerate(WALLPAPER_STYLES):
            if st == style and tl == tile:
                matched_idx = idx
                break
        self.style_combo.setCurrentIndex(matched_idx)

    def _selected_style_pair(self) -> tuple[str, str]:
        idx = self.style_combo.currentIndex()
        if 0 <= idx < len(WALLPAPER_STYLES):
            _, st, tl = WALLPAPER_STYLES[idx]
            return st, tl
        return "10", "0"

    def _choose_file(self) -> None:
        start_dir = (
            os.path.dirname(self.selected_path)
            if self.selected_path and os.path.isfile(self.selected_path)
            else os.path.expanduser("~")
        )
        file_path, _ = QFileDialog.getOpenFileName(
            self,
            "Выберите изображение для обоев рабочего стола",
            start_dir,
            "Изображения (*.jpg *.jpeg *.png *.bmp *.webp);;Все файлы (*.*)",
        )
        if not file_path:
            return
        self.selected_path = file_path
        self._apply_current()

    def _apply_current(self) -> None:
        if not self.selected_path or not os.path.isfile(self.selected_path):
            QMessageBox.information(
                self,
                "Файл не выбран",
                "Сначала выберите изображение кнопкой «Выбрать файл...».",
            )
            return
        style, tile = self._selected_style_pair()
        try:
            applied_path = apply_wallpaper(self.selected_path, style=style, tile=tile)
            self.selected_path = applied_path
            self._update_preview(applied_path)
            name = os.path.basename(applied_path)
            self.on_status(f"[Обои] Установлены обои «{name}».")
        except Exception as exc:
            self.on_status(f"Ошибка смены обоев: {exc}")
            QMessageBox.warning(self, "Ошибка обоев", str(exc))


class WindowsUpdatePage(QFrame):
    POLICY = r"SOFTWARE\Policies\Microsoft\Windows\WindowsUpdate"
    AU_POLICY = POLICY + r"\AU"

    def __init__(self, on_status: Callable[[str], None], parent=None):
        super().__init__(parent)
        self.on_status = on_status
        self.en = False
        self._paused_services = None
        self.setObjectName("TweakCard")
        outer = QVBoxLayout(self)
        outer.setContentsMargins(20, 18, 20, 18)
        outer.setSpacing(14)

        self.heading = QLabel("Центр обновления Windows")
        self.heading.setStyleSheet("font-size: 24px; font-weight: 600; color: #f4f4f4;")
        outer.addWidget(self.heading)

        self.pause_label = QLabel("Приостановить обновления Windows")
        outer.addWidget(self.pause_label)
        self.pause_btn = QPushButton("Приостановить")
        self.pause_btn.setFixedWidth(150)
        self.pause_btn.clicked.connect(self.toggle_update_services)
        outer.addWidget(self.pause_btn, 0, Qt.AlignLeft)

        self.cache_label = QLabel("Очистить кэш Windows Update")
        outer.addWidget(self.cache_label)
        self.cache_btn = QPushButton("Очистить")
        self.cache_btn.setMinimumWidth(150)
        self.cache_btn.clicked.connect(self.clear_cache)
        outer.addWidget(self.cache_btn, 0, Qt.AlignLeft)

        self.version_label = QLabel("Заблокировать обновления на выбранной версии Windows")
        outer.addWidget(self.version_label)
        version_row = QHBoxLayout()
        self.version_combo = QComboBox()
        self.version_combo.addItems(["22H2", "23H2", "24H2", "25H2", "26H2"])
        self.version_combo.setMinimumWidth(150)
        version_row.addWidget(self.version_combo)
        self.block_btn = QPushButton("Заблокировать")
        self.block_btn.clicked.connect(self.block_version)
        version_row.addWidget(self.block_btn)
        self.unblock_btn = QPushButton("Снять блокировку")
        self.unblock_btn.clicked.connect(self.unblock_version)
        version_row.addWidget(self.unblock_btn)
        version_row.addStretch()
        outer.addLayout(version_row)

        self.update_switch = self.add_switch_row(
            outer, "Отключить автоматические обновления Windows", "disable_updates"
        )
        self.driver_switch = self.add_switch_row(
            outer, "Отключить обновление драйверов через Центр обновления", "disable_drivers"
        )
        self.diagnostic_switch = self.add_switch_row(
            outer, "Ограничить отправку диагностических данных", "limit_diagnostics"
        )

        self.reserved_label = QLabel("Зарезервированное хранилище обновлений")
        outer.addWidget(self.reserved_label)
        self.reserved_btn = QPushButton("Отключить резерв хранилища")
        self.reserved_btn.clicked.connect(self.disable_reserved_storage)
        outer.addWidget(self.reserved_btn, 0, Qt.AlignLeft)
        outer.addStretch()

    def add_switch_row(self, layout, text, key):
        row = QHBoxLayout()
        label = QLabel(text)
        label.setWordWrap(True)
        row.addWidget(label, 1)
        state_label = QLabel("Выкл.")
        row.addWidget(state_label)
        switch = ToggleSwitch()
        switch.state_label = state_label
        switch.title_label = label
        switch.toggled.connect(lambda checked: self.update_switch_label(switch, checked))
        switch.setToolTip(text)
        switch.toggled.connect(lambda checked, k=key, sw=switch: self.set_policy_toggle(k, sw, checked))
        row.addWidget(switch)
        layout.addLayout(row)
        if not is_admin():
            switch.setEnabled(False)
        return switch

    def update_switch_label(self, switch, checked):
        switch.state_label.setText(("On" if checked else "Off") if self.en else ("Вкл." if checked else "Выкл."))

    def set_language(self, en: bool) -> None:
        self.en = en
        for switch, ru, english in (
            (self.update_switch, "Отключить автоматические обновления Windows", "Disable automatic Windows updates"),
            (self.driver_switch, "Отключить обновление драйверов через Центр обновления", "Disable driver updates through Windows Update"),
            (self.diagnostic_switch, "Ограничить отправку диагностических данных", "Limit diagnostic data"),
        ):
            switch.title_label.setText(english if en else ru)
            self.update_switch_label(switch, switch.isChecked())
        self.heading.setText("Windows Update" if en else "Центр обновления Windows")
        self.pause_label.setText("Pause Windows Update" if en else "Приостановить обновления Windows")
        self.pause_btn.setText(("Resume" if self._paused_services is not None else "Pause") if en else ("Возобновить" if self._paused_services is not None else "Приостановить"))
        self.cache_label.setText("Clear downloaded Windows Update files" if en else "Очистить загруженные файлы Windows Update")
        self.cache_btn.setText("Clear" if en else "Очистить")
        self.version_label.setText("Block updates on a selected Windows version" if en else "Заблокировать обновления на выбранной версии Windows")
        self.block_btn.setText("Block" if en else "Заблокировать")
        self.unblock_btn.setText("Unblock" if en else "Снять блокировку")
        self.reserved_label.setText("Reserved storage for updates" if en else "Зарезервированное хранилище обновлений")
        self.reserved_btn.setText("Disable reserved storage" if en else "Отключить резерв хранилища")

    @staticmethod
    def _service_running(service):
        result = subprocess.run(
            ["sc.exe", "query", service], capture_output=True, text=True,
            errors="replace", timeout=10, creationflags=CREATE_NO_WINDOW
        )
        return bool(re.search(r"\bRUNNING\b", result.stdout, re.IGNORECASE))

    @staticmethod
    def _service_action(action, service):
        result = subprocess.run(
            ["net.exe", action, service, "/y"], capture_output=True, text=True,
            errors="replace", timeout=45, creationflags=CREATE_NO_WINDOW
        )
        if result.returncode and action == "stop" and not WindowsUpdatePage._service_running(service):
            return
        if result.returncode:
            detail = (result.stdout or result.stderr or "").strip()
            raise RuntimeError(detail or f"{action} {service} failed ({result.returncode})")

    def toggle_update_services(self):
        if not is_admin():
            QMessageBox.information(self, "Нужны права администратора" if not self.en else "Administrator required",
                                    "Запустите программу от администратора." if not self.en else "Run the app as administrator.")
            return
        services = ("wuauserv", "bits")
        if self._paused_services is None:
            running = [name for name in services if self._service_running(name)]
            if not running:
                self.on_status("Службы обновления уже остановлены." if not self.en else "Update services are already stopped.")
                return
            if not ask(self, "Приостановить Windows Update" if not self.en else "Pause Windows Update",
                       "Временно остановить службы обновлений? Автоматические обновления не будут работать, пока вы не нажмёте «Возобновить»." if not self.en
                       else "Temporarily stop update services? Updates will not run until you press Resume."):
                return
            stopped = []
            try:
                self.on_status("Останавливаются службы Windows Update и BITS…" if not self.en else "Stopping Windows Update and BITS services…")
                QApplication.processEvents()
                for service in running:
                    self._service_action("stop", service)
                    stopped.append(service)
                self._paused_services = running
                self.pause_btn.setText("Возобновить" if not self.en else "Resume")
                self.on_status("Службы обновлений приостановлены. Нажмите «Возобновить», чтобы включить их снова." if not self.en else "Update services paused. Press Resume to start them again.")
            except Exception as exc:
                for service in reversed(stopped):
                    try:
                        self._service_action("start", service)
                    except Exception:
                        pass
                QMessageBox.warning(self, "Windows Update", str(exc))
                self.on_status(f"Не удалось приостановить обновления: {exc}" if not self.en else f"Could not pause updates: {exc}")
        else:
            try:
                self.on_status("Запускаются службы обновлений…" if not self.en else "Starting update services…")
                for service in self._paused_services:
                    self._service_action("start", service)
                self._paused_services = None
                self.pause_btn.setText("Приостановить" if not self.en else "Pause")
                self.on_status("Службы обновлений возобновлены." if not self.en else "Update services resumed.")
            except Exception as exc:
                QMessageBox.warning(self, "Windows Update", str(exc))
                self.on_status(f"Не удалось возобновить обновления: {exc}" if not self.en else f"Could not resume updates: {exc}")

    def clear_cache(self):
        if not is_admin():
            QMessageBox.information(self, "Нужны права администратора" if not self.en else "Administrator required",
                                    "Запустите программу от администратора." if not self.en else "Run the app as administrator.")
            return
        if not ask(self, "Очистить кэш Windows Update" if not self.en else "Clear Windows Update cache",
                   "Удалить уже загруженные файлы обновлений? Windows сможет скачать их снова." if not self.en
                   else "Delete downloaded update files? Windows can download them again."):
            return
        cache_dir = os.path.join(os.environ.get("SystemRoot", r"C:\Windows"), "SoftwareDistribution", "Download")
        was_paused = set(self._paused_services or ())
        running = [name for name in ("wuauserv", "bits") if self._service_running(name)]
        stopped = []
        try:
            self.on_status("Останавливаются службы и очищается кэш Windows Update…" if not self.en else "Stopping services and clearing Windows Update cache…")
            QApplication.processEvents()
            for service in running:
                self._service_action("stop", service)
                stopped.append(service)
            if os.path.isdir(cache_dir):
                for name in os.listdir(cache_dir):
                    item = os.path.join(cache_dir, name)
                    if os.path.isdir(item) and not os.path.islink(item):
                        shutil.rmtree(item)
                    else:
                        os.remove(item)
            self.on_status("Кэш Windows Update очищен." if not self.en else "Windows Update cache cleared.")
        except Exception as exc:
            QMessageBox.warning(self, "Windows Update", str(exc))
            self.on_status(f"Ошибка очистки кэша: {exc}" if not self.en else f"Cache cleanup failed: {exc}")
        finally:
            for service in reversed(stopped):
                if service not in was_paused:
                    try:
                        self._service_action("start", service)
                    except Exception as exc:
                        self.on_status(f"Не удалось запустить {service}: {exc}" if not self.en else f"Could not start {service}: {exc}")

    def disable_reserved_storage(self):
        if not is_admin():
            QMessageBox.information(self, "Нужны права администратора" if not self.en else "Administrator required",
                                    "Запустите программу от администратора." if not self.en else "Run the app as administrator.")
            return
        if not ask(self, "Зарезервированное хранилище" if not self.en else "Reserved storage",
                   "Отключить зарезервированное хранилище Windows? Может потребоваться перезагрузка." if not self.en
                   else "Disable Windows reserved storage? A restart may be required."):
            return
        try:
            subprocess.Popen(
                ["dism.exe", "/Online", "/Set-ReservedStorageState", "/State:Disabled"],
                creationflags=subprocess.CREATE_NEW_CONSOLE
            )
            self.on_status("DISM запущен для отключения резервного хранилища." if not self.en else "DISM started to disable reserved storage.")
        except Exception as exc:
            QMessageBox.warning(self, "Windows Update", str(exc))

    def block_version(self):
        if not is_admin():
            QMessageBox.information(self, "Нужны права администратора" if not self.en else "Administrator required",
                                    "Запустите программу от администратора." if not self.en else "Run the app as administrator.")
            return
        version = self.version_combo.currentText()
        if not ask(self, "Закрепить версию Windows" if not self.en else "Pin Windows version",
                   f"Ограничить обновления выпуском Windows {version}?" if not self.en
                   else f"Limit feature updates to Windows {version}?"):
            return
        product = "Windows 10" if "10" in getattr(self.window(), "detected_os", "") else "Windows 11"
        try:
            reg_write(winreg.HKEY_LOCAL_MACHINE, self.POLICY, "ProductVersion", product, winreg.REG_SZ)
            reg_write(winreg.HKEY_LOCAL_MACHINE, self.POLICY, "TargetReleaseVersionInfo", version, winreg.REG_SZ)
            reg_write(winreg.HKEY_LOCAL_MACHINE, self.POLICY, "TargetReleaseVersion", 1, winreg.REG_DWORD)
            self.on_status(f"Целевая версия Windows задана: {version}." if not self.en else f"Target Windows release set to {version}.")
        except Exception as exc:
            QMessageBox.warning(self, "Windows Update", str(exc))

    @staticmethod
    def delete_policy_value(path, name):
        try:
            with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, path, 0,
                                winreg.KEY_SET_VALUE | REG_64) as key:
                try:
                    winreg.DeleteValue(key, name)
                except FileNotFoundError:
                    pass
        except FileNotFoundError:
            pass

    def unblock_version(self):
        if not is_admin():
            QMessageBox.information(self, "Нужны права администратора" if not self.en else "Administrator required",
                                    "Запустите программу от администратора." if not self.en else "Run the app as administrator.")
            return
        try:
            for name in ("TargetReleaseVersion", "TargetReleaseVersionInfo", "ProductVersion"):
                self.delete_policy_value(self.POLICY, name)
            self.on_status("Ограничение целевой версии удалено." if not self.en else "Target release restriction removed.")
        except Exception as exc:
            QMessageBox.warning(self, "Windows Update", str(exc))

    def set_policy_toggle(self, key, switch, enabled):
        if not is_admin():
            switch.setCheckedInstant(not enabled)
            self.update_switch_label(switch, not enabled)
            return
        labels = {
            "disable_updates": ("Отключить автоматические обновления Windows? Это может оставить систему без исправлений безопасности.",
                                "Disable automatic Windows updates? This may leave the system without security fixes."),
            "disable_drivers": ("Запретить получать драйверы через Windows Update?", "Stop receiving drivers through Windows Update?"),
            "limit_diagnostics": ("Установить минимальный уровень диагностических данных политикой Windows?", "Set the minimum Windows diagnostic data level by policy?"),
        }
        ru, en = labels[key]
        if not ask(self, "Подтверждение" if not self.en else "Confirm", en if self.en else ru):
            switch.setCheckedInstant(not enabled)
            self.update_switch_label(switch, not enabled)
            return
        try:
            if key == "disable_updates":
                path, name = self.AU_POLICY, "NoAutoUpdate"
            elif key == "disable_drivers":
                path, name = self.POLICY, "ExcludeWUDriversInQualityUpdate"
            else:
                path, name = r"SOFTWARE\Policies\Microsoft\Windows\DataCollection", "AllowTelemetry"
            if key == "limit_diagnostics":
                if enabled:
                    reg_write(winreg.HKEY_LOCAL_MACHINE, path, name, 0, winreg.REG_DWORD)
                else:
                    self.delete_policy_value(path, name)
            elif enabled:
                reg_write(winreg.HKEY_LOCAL_MACHINE, path, name, 1, winreg.REG_DWORD)
            else:
                self.delete_policy_value(path, name)
            self.on_status("Политика Windows Update обновлена." if not self.en else "Windows Update policy updated.")
        except Exception as exc:
            switch.setCheckedInstant(not enabled)
            self.update_switch_label(switch, not enabled)
            QMessageBox.warning(self, "Windows Update", str(exc))

    def refresh_states(self):
        hklm = winreg.HKEY_LOCAL_MACHINE
        self.update_switch.setCheckedInstant(reg_read(hklm, self.AU_POLICY, "NoAutoUpdate", 0) == 1)
        self.driver_switch.setCheckedInstant(reg_read(hklm, self.POLICY, "ExcludeWUDriversInQualityUpdate", 0) == 1)
        self.diagnostic_switch.setCheckedInstant(reg_read(hklm, r"SOFTWARE\Policies\Microsoft\Windows\DataCollection", "AllowTelemetry", 1) == 0)
        for switch in (self.update_switch, self.driver_switch, self.diagnostic_switch):
            self.update_switch_label(switch, switch.isChecked())
        if not is_admin():
            for switch in (self.update_switch, self.driver_switch, self.diagnostic_switch):
                switch.setEnabled(False)


class TweakCard(QFrame):
    def __init__(
        self,
        tweak: TweakItem,
        on_toggle: Callable[[TweakItem, bool, TweakCard], None],
        on_status: Callable[[str], None],
        parent=None,
    ):
        super().__init__(parent)
        self.tweak = tweak
        self.on_toggle = on_toggle
        self.on_status = on_status
        self.is_busy = False
        self._os_locked = False
        self.action_btn: Optional[QPushButton] = None

        self.setObjectName("TweakCard")

        outer = QVBoxLayout(self)
        outer.setContentsMargins(16, 13, 16, 13)
        outer.setSpacing(10)

        top_row = QHBoxLayout()
        top_row.setSpacing(12)

        text_box = QVBoxLayout()
        text_box.setSpacing(4)

        title_row = QHBoxLayout()
        title_row.setSpacing(7)

        self.title_label = QLabel(tweak.title)
        self.title_label.setObjectName("CardTitle")
        self.title_label.setWordWrap(True)
        title_row.addWidget(self.title_label)

        if tweak.is_beta:
            badge_beta = QLabel("Beta")
            badge_beta.setObjectName("BadgeBeta")
            badge_beta.setSizePolicy(QSizePolicy.Fixed, QSizePolicy.Fixed)
            title_row.addWidget(badge_beta)

        if tweak.win10_only:
            badge_w10 = QLabel("Win10")
            badge_w10.setObjectName("BadgeWin10")
            badge_w10.setSizePolicy(QSizePolicy.Fixed, QSizePolicy.Fixed)
            title_row.addWidget(badge_w10)

        if tweak.win11_only:
            badge_w11 = QLabel("Win11")
            badge_w11.setObjectName("BadgeWin11")
            badge_w11.setSizePolicy(QSizePolicy.Fixed, QSizePolicy.Fixed)
            title_row.addWidget(badge_w11)

        if tweak.needs_admin:
            badge_adm = QLabel("Admin")
            badge_adm.setObjectName("BadgeAdmin")
            badge_adm.setSizePolicy(QSizePolicy.Fixed, QSizePolicy.Fixed)
            title_row.addWidget(badge_adm)

        if tweak.needs_explorer_restart:
            badge_exp = QLabel("Explorer")
            badge_exp.setObjectName("BadgeHint")
            badge_exp.setToolTip("Для применения нажмите «Перезапустить Проводник»")
            badge_exp.setSizePolicy(QSizePolicy.Fixed, QSizePolicy.Fixed)
            title_row.addWidget(badge_exp)
        elif tweak.needs_reboot:
            badge_reb = QLabel("Перезагрузка")
            badge_reb.setObjectName("BadgeHint")
            badge_reb.setToolTip("Изменение вступит в силу после перезагрузки ПК")
            badge_reb.setSizePolicy(QSizePolicy.Fixed, QSizePolicy.Fixed)
            title_row.addWidget(badge_reb)

        title_row.addStretch()
        text_box.addLayout(title_row)

        self.desc_label = QLabel(tweak.description)
        self.desc_label.setObjectName("CardDesc")
        self.desc_label.setWordWrap(True)
        text_box.addWidget(self.desc_label)

        top_row.addLayout(text_box, 1)

        if tweak.action_label and tweak.action_callback is not None:
            self.action_btn = QPushButton(tweak.action_label)
            if tweak.action_tooltip:
                self.action_btn.setToolTip(tweak.action_tooltip)
            self.action_btn.clicked.connect(self._handle_action)
            top_row.addWidget(self.action_btn, 0, Qt.AlignVCenter)

        self.switch = ToggleSwitch()
        self.switch.toggled.connect(self._handle_change)
        top_row.addWidget(self.switch, 0, Qt.AlignVCenter)
        outer.addLayout(top_row)

        self.progress = InlineProgressBlock()
        outer.addWidget(self.progress)

    def _handle_change(self, checked: bool) -> None:
        self.on_toggle(self.tweak, checked, self)

    def _handle_action(self) -> None:
        if self.tweak.action_callback is None:
            return
        try:
            msg = self.tweak.action_callback()
            if msg:
                self.on_status(msg)
        except Exception as exc:
            self.on_status(f"Ошибка ({self.tweak.title}): {exc}")
            QMessageBox.warning(self, self.tweak.title, str(exc))

    def start_progress(self, first_label: str) -> None:
        self.is_busy = True
        self.switch.setEnabled(False)
        if self.action_btn is not None:
            self.action_btn.setEnabled(False)
        self.progress.start(first_label)

    def update_progress(self, percent: float, text: str) -> None:
        self.progress.update_state(percent, text)

    def finish_progress(self, success: bool, done_text: str = "Готово") -> None:
        self.is_busy = False
        self.switch.setEnabled(not self._os_locked)
        if self.action_btn is not None:
            self.action_btn.setEnabled(not self._os_locked)
        self.progress.finish(success, done_text)

    def refresh_from_registry(self) -> None:
        if self.is_busy:
            return
        try:
            state = self.tweak.getter()
        except Exception:
            state = False
        self.switch.setCheckedInstant(state)

    def set_os_locked(self, locked: bool, required_os: str = "") -> None:
        self._os_locked = locked
        enabled = (not locked) and (not self.is_busy)
        self.switch.setEnabled(enabled)
        if self.action_btn is not None:
            self.action_btn.setEnabled(enabled)
        self.setProperty("locked", locked)
        self.title_label.setProperty("locked", locked)
        self.desc_label.setProperty("locked", locked)
        self.setToolTip(
            f"Эта настройка доступна только в режиме {required_os}." if locked else ""
        )
        for widget in (self, self.title_label, self.desc_label):
            widget.style().unpolish(widget)
            widget.style().polish(widget)


class CursorManagerCard(QFrame):
    def __init__(self, on_status: Callable[[str], None], parent=None):
        super().__init__(parent)
        self.on_status = on_status
        self.schemes: list[CursorScheme] = []
        self.setObjectName("TweakCard")

        root = QVBoxLayout(self)
        root.setContentsMargins(16, 13, 16, 13)
        root.setSpacing(10)

        header_row = QHBoxLayout()
        header_row.setSpacing(8)
        title_lbl = QLabel("Изменение курсора Windows")
        title_lbl.setObjectName("CardTitle")
        header_row.addWidget(title_lbl)

        badge = QLabel("Win10 / Win11")
        badge.setObjectName("BadgeHint")
        header_row.addWidget(badge)
        header_row.addStretch()

        self.info_lbl = QLabel("")
        self.info_lbl.setObjectName("CardDesc")
        header_row.addWidget(self.info_lbl)
        root.addLayout(header_row)

        desc_lbl = QLabel(
            "Выберите системную или добавленную схему курсоров из списка. "
            "Можно добавить папку с набором .cur/.ani или отдельный файл указателя."
        )
        desc_lbl.setObjectName("CardDesc")
        desc_lbl.setWordWrap(True)
        root.addWidget(desc_lbl)

        ctrl_row = QHBoxLayout()
        ctrl_row.setSpacing(8)

        self.combo = QComboBox()
        self.combo.setMinimumWidth(260)
        self.combo.currentIndexChanged.connect(self._on_selection_changed)
        ctrl_row.addWidget(self.combo, 1)

        apply_btn = QPushButton("Применить")
        apply_btn.setObjectName("PrimaryBtn")
        apply_btn.clicked.connect(self._apply_selected)
        ctrl_row.addWidget(apply_btn)

        add_folder_btn = QPushButton("+ Папка")
        add_folder_btn.setToolTip("Добавить папку с набором .cur / .ani файлов")
        add_folder_btn.clicked.connect(self._add_from_folder)
        ctrl_row.addWidget(add_folder_btn)

        add_file_btn = QPushButton("+ Файл")
        add_file_btn.setToolTip("Добавить один .cur / .ani файл как основной курсор")
        add_file_btn.clicked.connect(self._add_from_file)
        ctrl_row.addWidget(add_file_btn)

        self.delete_btn = QPushButton("Удалить")
        self.delete_btn.setToolTip("Удалить выбранную пользовательскую схему из системы")
        self.delete_btn.clicked.connect(self._delete_selected)
        ctrl_row.addWidget(self.delete_btn)

        root.addLayout(ctrl_row)
        self.refresh_schemes()

    def refresh_schemes(
        self, select_name: Optional[str] = None, select_source: Optional[int] = None
    ) -> None:
        self.schemes = list_cursor_schemes()
        active_name, active_source = get_active_cursor_scheme()
        target_name = active_name if select_name is None else select_name
        target_source = active_source if select_source is None else select_source

        self.combo.blockSignals(True)
        self.combo.clear()
        selected_idx = 0

        for idx, scheme in enumerate(self.schemes):
            self.combo.addItem(scheme.display_name, idx)
            if scheme.name == target_name and (
                scheme.source == target_source or target_source == 0
            ):
                selected_idx = idx
            elif scheme.name == target_name and selected_idx == 0:
                selected_idx = idx

        self.combo.setCurrentIndex(selected_idx)
        self.combo.blockSignals(False)
        self._on_selection_changed(selected_idx)

    def _current_scheme(self) -> Optional[CursorScheme]:
        idx = self.combo.currentIndex()
        if 0 <= idx < len(self.schemes):
            return self.schemes[idx]
        return None

    def _on_selection_changed(self, _index: int) -> None:
        scheme = self._current_scheme()
        if scheme is None:
            self.delete_btn.setEnabled(False)
            self.info_lbl.setText("")
            return

        self.delete_btn.setEnabled(scheme.source == 1)
        filled = sum(1 for p in scheme.paths[: len(CURSOR_ROLES)] if p)
        if scheme.source == 0:
            self.info_lbl.setText("Стандартные системные курсоры")
        else:
            src_txt = "Добавленная" if scheme.source == 1 else "Системная"
            self.info_lbl.setText(f"{src_txt} • файлов: {filled}/{len(CURSOR_ROLES)}")

    def _apply_selected(self) -> None:
        scheme = self._current_scheme()
        if scheme is None:
            return
        try:
            apply_cursor_scheme(scheme)
            label = scheme.name or "По умолчанию Windows"
            self.on_status(f"[Курсор] Применена схема «{label}».")
        except Exception as exc:
            self.on_status(f"Ошибка применения курсора: {exc}")
            QMessageBox.warning(self, "Ошибка курсора", str(exc))

    def _add_from_folder(self) -> None:
        folder = QFileDialog.getExistingDirectory(
            self, "Выберите папку с курсорами (.cur / .ani)"
        )
        if not folder:
            return

        paths, count = map_folder_to_cursor_paths(folder)
        if count == 0:
            QMessageBox.information(
                self,
                "Курсоры не найдены",
                "В выбранной папке нет файлов .cur или .ani.",
            )
            return

        default_name = os.path.basename(os.path.normpath(folder)) or "Мой курсор"
        name, ok = QInputDialog.getText(
            self,
            "Название схемы курсора",
            f"Найдено и сопоставлено файлов: {count} из {len(CURSOR_ROLES)}.\n"
            "Введите название схемы для сохранения в Windows:",
            text=default_name,
        )
        name = name.strip()
        if not ok or not name:
            return

        try:
            scheme = save_user_cursor_scheme(name, paths)
            apply_cursor_scheme(scheme)
            self.refresh_schemes(select_name=scheme.name, select_source=1)
            self.on_status(
                f"[Курсор] Добавлена и применена схема «{scheme.name}» ({count} курсоров)."
            )
        except Exception as exc:
            self.on_status(f"Не удалось добавить схему курсора: {exc}")
            QMessageBox.warning(self, "Ошибка", str(exc))

    def _add_from_file(self) -> None:
        file_path, _ = QFileDialog.getOpenFileName(
            self,
            "Выберите файл курсора",
            "",
            "Файлы курсоров (*.cur *.ani);;Все файлы (*.*)",
        )
        if not file_path:
            return

        default_name = os.path.splitext(os.path.basename(file_path))[0] or "Мой курсор"
        name, ok = QInputDialog.getText(
            self,
            "Название схемы курсора",
            "Файл будет установлен как основной указатель (Arrow).\n"
            "Введите название схемы:",
            text=default_name,
        )
        name = name.strip()
        if not ok or not name:
            return

        paths = [file_path] + [""] * (len(CURSOR_ROLES) - 1)
        try:
            scheme = save_user_cursor_scheme(name, paths)
            apply_cursor_scheme(scheme)
            self.refresh_schemes(select_name=scheme.name, select_source=1)
            self.on_status(f"[Курсор] Добавлен и применён курсор «{scheme.name}».")
        except Exception as exc:
            self.on_status(f"Не удалось добавить файл курсора: {exc}")
            QMessageBox.warning(self, "Ошибка", str(exc))

    def _delete_selected(self) -> None:
        scheme = self._current_scheme()
        if scheme is None or scheme.source != 1:
            return
        reply = QMessageBox.question(
            self,
            "Удалить схему курсора",
            f"Удалить пользовательскую схему «{scheme.name}» из списка Windows?",
            QMessageBox.Yes | QMessageBox.No,
            QMessageBox.No,
        )
        if reply != QMessageBox.Yes:
            return
        try:
            delete_user_cursor_scheme(scheme.name)
            self.refresh_schemes()
            self.on_status(f"[Курсор] Схема «{scheme.name}» удалена.")
        except Exception as exc:
            self.on_status(f"Ошибка удаления схемы: {exc}")


class SecurityBanner(QFrame):
    def __init__(self, on_open_defender, on_recheck, parent=None):
        super().__init__(parent)
        self.setObjectName("SecurityBanner")
        self.setProperty("state", "unknown")

        layout = QHBoxLayout(self)
        layout.setContentsMargins(16, 12, 16, 12)
        layout.setSpacing(12)

        text_col = QVBoxLayout()
        text_col.setSpacing(3)

        self.title_lbl = QLabel("Защита от подделки (Tamper Protection): проверка...")
        self.title_lbl.setObjectName("BannerTitle")
        self.desc_lbl = QLabel(
            "Пока Tamper Protection включена, Windows блокирует изменение параметров Defender."
        )
        self.desc_lbl.setObjectName("CardDesc")
        self.desc_lbl.setWordWrap(True)

        text_col.addWidget(self.title_lbl)
        text_col.addWidget(self.desc_lbl)
        layout.addLayout(text_col, 1)

        recheck_btn = QPushButton("Проверить")
        recheck_btn.clicked.connect(on_recheck)
        layout.addWidget(recheck_btn)

        open_btn = QPushButton("Открыть Безопасность Windows")
        open_btn.setObjectName("PrimaryBtn")
        open_btn.clicked.connect(on_open_defender)
        layout.addWidget(open_btn)

    def set_tamper_state(self, enabled: Optional[bool]) -> None:
        if enabled is True:
            self.setProperty("state", "on")
            self.title_lbl.setText("Защита от подделки (Tamper Protection): ВКЛЮЧЕНА")
            self.desc_lbl.setText(
                "Сначала откройте Безопасность Windows, отключите «Защита от подделки», затем нажмите «Проверить»."
            )
        elif enabled is False:
            self.setProperty("state", "off")
            self.title_lbl.setText("Защита от подделки (Tamper Protection): ОТКЛЮЧЕНА")
            self.desc_lbl.setText(
                "Можно управлять параметрами Windows Defender с правами администратора."
            )
        else:
            self.setProperty("state", "unknown")
            self.title_lbl.setText(
                "Защита от подделки (Tamper Protection): не удалось определить"
            )
            self.desc_lbl.setText(
                "Служба Defender остановлена или недоступна. При необходимости проверьте вручную."
            )

        self.style().unpolish(self)
        self.style().polish(self)


DARK_STYLESHEET = """
QMainWindow, QWidget, QDialog {
    background-color: #101010;
    color: #ededed;
    font-family: 'Segoe UI', sans-serif;
    font-size: 13px;
}
#TopBar {
    background-color: #161616;
    border-bottom: 1px solid #262626;
}
#AppTitle {
    font-size: 17px;
    font-weight: 700;
    color: #ffffff;
    background: transparent;
}
#OsSubtitle {
    font-size: 12px;
    color: #8c8c8c;
    background: transparent;
}
#Sidebar {
    background-color: #141414;
    border-right: 1px solid #242424;
    outline: none;
    padding: 10px 8px;
}
#Sidebar::item {
    padding: 10px 14px;
    margin: 2px 0px;
    border-radius: 6px;
    border-left: 3px solid transparent;
    color: #a8a8a8;
    font-weight: 500;
}
#Sidebar::item:hover {
    background-color: #1e1e1e;
    color: #f0f0f0;
}
#Sidebar::item:selected {
    background-color: #242424;
    border-left: 3px solid #f0f0f0;
    color: #ffffff;
    font-weight: 600;
}
#LayoutList {
    background-color: #131313;
    border: 1px solid #2a2a2a;
    border-radius: 7px;
    outline: none;
    padding: 4px;
}
#LayoutList::item {
    padding: 6px 10px;
    margin: 1px 0px;
    border-radius: 5px;
    color: #dcdcdc;
}
#LayoutList::item:hover {
    background-color: #1f1f1f;
}
#LayoutList::item:selected {
    background-color: #2b2b2b;
    color: #ffffff;
    font-weight: 600;
}
#SearchInput, QLineEdit, QSpinBox {
    background-color: #1a1a1a;
    border: 1px solid #2c2c2c;
    border-radius: 7px;
    padding: 6px 10px;
    color: #f2f2f2;
    selection-background-color: #404040;
}
#SearchInput {
    padding: 8px 12px;
}
#SearchInput:focus, QLineEdit:focus, QSpinBox:focus {
    border-color: #5a5a5a;
    background-color: #1e1e1e;
}
QComboBox {
    background-color: #1c1c1c;
    border: 1px solid #2e2e2e;
    border-radius: 7px;
    padding: 6px 12px;
    color: #ededed;
    min-width: 145px;
}
QComboBox:hover {
    border-color: #4a4a4a;
    background-color: #222222;
}
QComboBox::drop-down {
    border: none;
    width: 24px;
}
QComboBox QAbstractItemView {
    background-color: #1c1c1c;
    border: 1px solid #333333;
    selection-background-color: #2e2e2e;
    selection-color: #ffffff;
    color: #e0e0e0;
    outline: none;
}
QCheckBox#SmallCheck {
    color: #bdbdbd;
    font-size: 12px;
    spacing: 7px;
    background: transparent;
}
QCheckBox#SmallCheck::indicator {
    width: 15px;
    height: 15px;
    border-radius: 4px;
    border: 1px solid #3e3e3e;
    background-color: #1c1c1c;
}
QCheckBox#SmallCheck::indicator:hover {
    border-color: #666666;
}
QCheckBox#SmallCheck::indicator:checked {
    background-color: #f0f0f0;
    border-color: #ffffff;
}
#WallpaperPreview {
    background-color: #121212;
    border: 1px solid #2e2e2e;
    border-radius: 7px;
    color: #666666;
    font-size: 11px;
}
#SecurityBanner {
    background-color: #171717;
    border: 1px solid #2c2c2c;
    border-left: 4px solid #666666;
    border-radius: 8px;
}
#SecurityBanner[state="on"] {
    background-color: #1d1712;
    border-color: #3d2c19;
    border-left: 4px solid #f59e0b;
}
#SecurityBanner[state="off"] {
    background-color: #131c16;
    border-color: #1f3b29;
    border-left: 4px solid #22c55e;
}
#BannerTitle {
    font-size: 13px;
    font-weight: 700;
    color: #f5f5f5;
    background: transparent;
}
#TweakCard {
    background-color: #181818;
    border: 1px solid #262626;
    border-radius: 8px;
}
#TweakCard:hover {
    background-color: #1d1d1d;
    border-color: #363636;
}
#TweakCard[locked="true"] {
    background-color: #131313;
    border: 1px dashed #262626;
}
#CardTitle {
    font-size: 14px;
    font-weight: 600;
    color: #f3f3f3;
    background: transparent;
}
#CardTitle[locked="true"] {
    color: #636363;
}
#CardDesc {
    font-size: 12px;
    color: #909090;
    background: transparent;
}
#CardDesc[locked="true"] {
    color: #525252;
}
#ProgressStepLabel {
    font-size: 11px;
    color: #b8b8b8;
    background: transparent;
}
#ProgressPercentLabel {
    font-size: 11px;
    font-weight: 700;
    color: #ffffff;
    background: transparent;
}
#BadgeBeta {
    background-color: #291b2e;
    border: 1px solid #5e386b;
    color: #e2b4f5;
    border-radius: 4px;
    padding: 1px 6px;
    font-size: 11px;
    font-weight: 700;
}
#BadgeWin10 {
    background-color: #252525;
    border: 1px solid #4a4a4a;
    color: #dcdcdc;
    border-radius: 4px;
    padding: 1px 6px;
    font-size: 11px;
    font-weight: 600;
}
#BadgeWin11 {
    background-color: #282828;
    border: 1px solid #444444;
    color: #e5e5e5;
    border-radius: 4px;
    padding: 1px 6px;
    font-size: 11px;
    font-weight: 600;
}
#BadgeAdmin {
    background-color: #2a2012;
    border: 1px solid #59411b;
    color: #f0b44c;
    border-radius: 4px;
    padding: 1px 6px;
    font-size: 11px;
    font-weight: 600;
}
#BadgeHint {
    background-color: #1f1f1f;
    border: 1px solid #303030;
    color: #888888;
    border-radius: 4px;
    padding: 1px 6px;
    font-size: 11px;
}
QPushButton {
    background-color: #202020;
    border: 1px solid #323232;
    border-radius: 7px;
    padding: 7px 14px;
    color: #e6e6e6;
    font-weight: 600;
}
QPushButton:hover {
    background-color: #2a2a2a;
    border-color: #484848;
    color: #ffffff;
}
QPushButton:pressed {
    background-color: #1a1a1a;
}
QPushButton:disabled {
    background-color: #161616;
    border-color: #242424;
    color: #555555;
}
QPushButton#PrimaryBtn {
    background-color: #e6e6e6;
    border: 1px solid #ffffff;
    color: #111111;
}
QPushButton#PrimaryBtn:hover {
    background-color: #ffffff;
    color: #000000;
}
QPushButton#AdminBtn {
    background-color: #2a2012;
    border: 1px solid #6b4e20;
    color: #f5be5b;
}
QPushButton#AdminBtn:hover {
    background-color: #362916;
    border-color: #8c6628;
}
#FooterBar {
    background-color: #161616;
    border-top: 1px solid #262626;
}
#StatusLabel {
    color: #9a9a9a;
    font-size: 12px;
    background: transparent;
}
QScrollArea {
    background-color: #101010;
    border: none;
}
QScrollBar:vertical {
    background: #101010;
    width: 9px;
    margin: 2px 0px;
}
QScrollBar::handle:vertical {
    background: #2e2e2e;
    border-radius: 4px;
    min-height: 30px;
}
QScrollBar::handle:vertical:hover {
    background: #464646;
}
QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical {
    height: 0px;
}
"""


class WindowsTweakerWindow(QMainWindow):
    tamper_checked = pyqtSignal(object)

    def __init__(self, app_icon: QIcon):
        super().__init__()
        self.detected_os, self.os_build, self.os_edition = detect_windows_info()
        self.admin_mode = is_admin()
        self.tweaks = build_tweaks()
        self.cards: list[TweakCard] = []
        self.active_workers: dict[str, TweakStepWorker] = {}
        self.current_category = "Все настройки"

        self.setWindowTitle("CustomWindows — Центр настроек 10 / 11")
        if not app_icon.isNull():
            self.setWindowIcon(app_icon)
        self.resize(1100, 760)
        self.setMinimumSize(920, 580)

        self.tamper_checked.connect(self._on_tamper_checked)

        self._build_ui()
        self._apply_mode_and_filters()
        self.refresh_all_states()
        self.refresh_tamper_async()
        apply_dark_titlebar(int(self.winId()))

    def _build_ui(self) -> None:
        central = QWidget()
        self.setCentralWidget(central)
        root = QVBoxLayout(central)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(0)

        top_bar = QFrame()
        top_bar.setObjectName("TopBar")
        top_layout = QHBoxLayout(top_bar)
        top_layout.setContentsMargins(20, 13, 20, 13)
        top_layout.setSpacing(12)

        title_col = QVBoxLayout()
        title_col.setSpacing(2)
        app_title = QLabel("CustomWindows")
        app_title.setObjectName("AppTitle")
        admin_text = "Администратор" if self.admin_mode else "Обычный пользователь"
        ed_txt = f" {self.os_edition}" if self.os_edition else ""
        self.os_subtitle = QLabel(
            f"{self.detected_os}{ed_txt} (Build {self.os_build})  •  Права: {admin_text}"
        )
        self.os_subtitle.setObjectName("OsSubtitle")
        title_col.addWidget(app_title)
        title_col.addWidget(self.os_subtitle)
        top_layout.addLayout(title_col)
        top_layout.addStretch()

        mode_label = QLabel("Режим ОС:")
        mode_label.setStyleSheet("color: #8c8c8c; background: transparent;")
        top_layout.addWidget(mode_label)

        self.mode_combo = QComboBox()
        self.mode_combo.setMinimumWidth(175)
        self.mode_combo.addItems([
            f"Авто ({self.detected_os})",
            "Режим Windows 10",
            "Режим Windows 11",
        ])
        self.mode_combo.currentIndexChanged.connect(self._apply_mode_and_filters)
        top_layout.addWidget(self.mode_combo)

        if not self.admin_mode:
            admin_btn = QPushButton("Запустить от Админа")
            admin_btn.setObjectName("AdminBtn")
            admin_btn.clicked.connect(relaunch_as_admin)
            top_layout.addWidget(admin_btn)

        root.addWidget(top_bar)

        body = QHBoxLayout()
        body.setContentsMargins(0, 0, 0, 0)
        body.setSpacing(0)

        self.sidebar = QListWidget()
        self.sidebar.setObjectName("Sidebar")
        self.sidebar.setFixedWidth(215)
        categories = [
            "Все настройки",
            "Питание и система",
            "Кастомизация",
            "Язык и регион",
            "Проводник",
            "Приватность",
            "Безопасность",
            "Игры и скорость",
            "Центр обновления",
        ]
        for cat in categories:
            self.sidebar.addItem(QListWidgetItem(cat))
        self.sidebar.setCurrentRow(0)
        self.sidebar.currentTextChanged.connect(self._on_category_changed)
        body.addWidget(self.sidebar)

        right_panel = QWidget()
        right_layout = QVBoxLayout(right_panel)
        right_layout.setContentsMargins(20, 16, 20, 10)
        right_layout.setSpacing(12)

        search_row = QHBoxLayout()
        self.search_input = QLineEdit()
        self.search_input.setObjectName("SearchInput")
        self.search_input.setPlaceholderText(
            "Поиск параметров (ярлык, 0x20000, язык, регион, цвет, обои, курсор, Defender)..."
        )
        self.search_input.textChanged.connect(self._apply_mode_and_filters)
        search_row.addWidget(self.search_input)

        self.count_label = QLabel("")
        self.count_label.setStyleSheet("color: #707070; padding-left: 8px;")
        search_row.addWidget(self.count_label)
        right_layout.addLayout(search_row)

        self.security_banner = SecurityBanner(
            on_open_defender=self._handle_open_defender,
            on_recheck=self.refresh_tamper_async,
        )
        right_layout.addWidget(self.security_banner)

        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.NoFrame)
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)

        self.cards_container = QWidget()
        self.cards_layout = QVBoxLayout(self.cards_container)
        self.cards_layout.setContentsMargins(0, 0, 6, 12)
        self.cards_layout.setSpacing(8)

        self.accent_card = AccentColorCard(on_status=self._set_status)
        self.selection_card = SelectionColorCard(on_status=self._set_status)
        self.wallpaper_card = WallpaperCard(on_status=self._set_status)
        self.cursor_card = CursorManagerCard(on_status=self._set_status)
        self.update_page = WindowsUpdatePage(on_status=self._set_status)
        self.cards_layout.addWidget(self.update_page)

        self.keyboard_card = KeyboardLayoutsCard(on_status=self._set_status)
        self.region_card = SystemRegionCard(on_status=self._set_status)
        self.language_card = DisplayLanguageCard(on_status=self._set_status)

        self.special_cards: list[tuple[QFrame, str, tuple[str, ...]]] = [
            (
                self.accent_card,
                "Кастомизация",
                ("цвет", "основн", "акцент", "accent", "color", "палитр", "заголов", "панел"),
            ),
            (
                self.selection_card,
                "Кастомизация",
                ("выделен", "рамк", "цвет", "selection", "hilight", "highlight", "палитр"),
            ),
            (
                self.wallpaper_card,
                "Кастомизация",
                ("обои", "фон", "рабоч", "картинк", "wallpaper", "файл", "изображ"),
            ),
            (
                self.cursor_card,
                "Кастомизация",
                ("курсор", "cursor", "мышь", "указател", "cur", "ani"),
            ),
            (
                self.keyboard_card,
                "Язык и регион",
                ("расклад", "клавиатур", "язык", "keyboard", "layout", "ввод", "ru", "en"),
            ),
            (
                self.region_card,
                "Язык и регион",
                ("регион", "стран", "формат", "region", "country", "geo", "валют", "дат"),
            ),
            (
                self.language_card,
                "Язык и регион",
                ("язык", "основн", "интерфейс", "display", "language", "mui", "перевод"),
            ),
        ]

        for special_card, _cat, _keywords in self.special_cards:
            self.cards_layout.addWidget(special_card)

        for tweak in self.tweaks:
            card = TweakCard(tweak, self._on_tweak_toggled, self._set_status)
            self.cards.append(card)
            self.cards_layout.addWidget(card)

        self.cards_layout.addStretch()
        scroll.setWidget(self.cards_container)
        right_layout.addWidget(scroll)

        body.addWidget(right_panel, 1)
        root.addLayout(body, 1)

        footer = QFrame()
        footer.setObjectName("FooterBar")
        footer_layout = QHBoxLayout(footer)
        footer_layout.setContentsMargins(20, 10, 20, 10)
        footer_layout.setSpacing(10)

        self.status_label = QLabel("Готово. Актуальные значения загружены из реестра.")
        self.status_label.setObjectName("StatusLabel")
        footer_layout.addWidget(self.status_label, 1)

        refresh_btn = QPushButton("Обновить")
        refresh_btn.clicked.connect(self._handle_full_refresh)
        footer_layout.addWidget(refresh_btn)

        restart_exp_btn = QPushButton("Перезапустить Проводник")
        restart_exp_btn.setObjectName("PrimaryBtn")
        restart_exp_btn.clicked.connect(self._handle_restart_explorer)
        footer_layout.addWidget(restart_exp_btn)

        root.addWidget(footer)

    def _set_status(self, message: str) -> None:
        self.status_label.setText(message)

    def _active_os_mode(self) -> str:
        idx = self.mode_combo.currentIndex()
        if idx == 1:
            return "Windows 10"
        if idx == 2:
            return "Windows 11"
        return self.detected_os

    def _on_category_changed(self, category: str) -> None:
        self.current_category = category
        self._apply_mode_and_filters()
        if category == "Безопасность":
            self.refresh_tamper_async()
        elif category == "Центр обновления":
            self.update_page.refresh_states()
        elif category == "Язык и регион":
            self.keyboard_card.refresh_async()
            self.region_card.refresh_from_registry()
            self.language_card.refresh_from_registry()

    def _apply_mode_and_filters(self) -> None:
        query = self.search_input.text().strip().lower()
        active_os = self._active_os_mode()
        is_win10_mode = active_os == "Windows 10"
        is_win11_mode = active_os == "Windows 11"

        show_banner = self.current_category == "Безопасность" or any(
            kw in query for kw in ("defender", "smartscreen", "защит", "антивирус")
        )
        self.security_banner.setVisible(show_banner)

        visible_count = 0
        for special_card, card_cat, keywords in self.special_cards:
            match_cat = (
                self.current_category == "Все настройки"
                or self.current_category == card_cat
            )
            match_q = not query or any(kw in query for kw in keywords)
            show = match_cat and match_q
            special_card.setVisible(show)
            if show:
                visible_count += 1

        for card in self.cards:
            t = card.tweak
            match_cat = (
                self.current_category == "Все настройки"
                or t.category == self.current_category
            )
            match_text = (
                not query
                or query in t.title.lower()
                or query in t.description.lower()
                or (query == "win11" and t.win11_only)
                or (query == "win10" and t.win10_only)
                or (query == "beta" and t.is_beta)
            )
            show = match_cat and match_text
            card.setVisible(show)
            if show:
                visible_count += 1

            if is_win10_mode and t.win11_only:
                card.set_os_locked(True, "Windows 11")
            elif is_win11_mode and t.win10_only:
                card.set_os_locked(True, "Windows 10")
            else:
                card.set_os_locked(False)

        update_query = not query or any(term in query for term in (
            "update", "обнов", "windows update", "драйвер", "кэш", "кеш", "верси"
        ))
        show_update = (
            self.current_category in ("Все настройки", "Центр обновления")
            and update_query
        )
        self.update_page.setVisible(show_update)
        if show_update:
            visible_count += 1

        self.count_label.setText(f"Показано: {visible_count}")

    def refresh_tamper_async(self) -> None:
        def worker():
            try:
                state = check_tamper_protection()
            except Exception:
                state = None
            self.tamper_checked.emit(state)

        threading.Thread(target=worker, daemon=True).start()

    def _on_tamper_checked(self, state: Optional[bool]) -> None:
        self.security_banner.set_tamper_state(state)

    def _handle_open_defender(self) -> None:
        try:
            open_defender_settings()
            self.status_label.setText(
                "Открыто окно «Параметры защиты от вирусов и угроз»."
            )
        except Exception as exc:
            self.status_label.setText(f"Не удалось открыть Безопасность Windows: {exc}")

    def _handle_full_refresh(self) -> None:
        self.refresh_all_states()
        self.accent_card.refresh_from_registry()
        self.selection_card.refresh_from_registry()
        self.wallpaper_card.refresh_from_registry()
        self.cursor_card.refresh_schemes()
        self.keyboard_card.refresh_async()
        self.region_card.refresh_from_registry()
        self.language_card.refresh_from_registry()
        self.refresh_tamper_async()

    def refresh_all_states(self) -> None:
        for card in self.cards:
            card.refresh_from_registry()
        self.status_label.setText("Статусы настроек обновлены из реестра.")

    def _handle_tweak_error(
        self, tweak: TweakItem, enabled: bool, card: TweakCard, exc: Exception
    ) -> None:
        card.switch.setCheckedInstant(not enabled)
        if isinstance(exc, TamperProtectionError):
            self.status_label.setText(str(exc))
            self.refresh_tamper_async()
            reply = QMessageBox.warning(
                self,
                "Активна Защита от подделки",
                f"{exc}\n\nОткрыть окно «Безопасность Windows» сейчас?",
                QMessageBox.Yes | QMessageBox.No,
                QMessageBox.Yes,
            )
            if reply == QMessageBox.Yes:
                self._handle_open_defender()
        elif isinstance(exc, PermissionError):
            self.status_label.setText(
                f"Нет доступа для «{tweak.title}». Запустите от Администратора."
            )
            QMessageBox.warning(
                self,
                "Нужны права администратора",
                f"Для изменения «{tweak.title}» требуются права администратора.\n\n"
                "Нажмите «Запустить от Админа» в правом верхнем углу.",
            )
        else:
            self.status_label.setText(f"Ошибка ({tweak.title}): {exc}")
            QMessageBox.warning(self, f"Ошибка — {tweak.title}", str(exc))

    def _on_tweak_success(self, tweak: TweakItem, enabled: bool) -> None:
        state_txt = "Вкл" if enabled else "Выкл"
        hint = ""
        if tweak.id == "mct_0x20000_fix" and enabled:
            hint = " — можно запускать Media Creation Tool."
        elif tweak.needs_explorer_restart:
            hint = " — нажмите «Перезапустить Проводник» для применения."
        elif tweak.needs_reboot:
            hint = " — вступит в силу после перезагрузки ПК."
        self.status_label.setText(f"[{state_txt}] {tweak.title}{hint}")

        if (
            tweak.id == "minimal_start_win10"
            and enabled
            and is_windows_home(self.os_edition)
        ):
            reply = QMessageBox.information(
                self,
                "Ограничение Windows 10 Home",
                "Патч применён, но в редакции Windows 10 Home система часто игнорирует "
                "политику скрытия блока «Недавно добавленные».\n\n"
                "Если этот блок всё ещё виден — откройте Параметры «Пуск» и выключите "
                "пункт «Показывать недавно добавленные приложения» вручную.\n\n"
                "Открыть Параметры меню «Пуск» сейчас?",
                QMessageBox.Yes | QMessageBox.No,
                QMessageBox.Yes,
            )
            if reply == QMessageBox.Yes:
                try:
                    os.startfile("ms-settings:personalization-start")
                except Exception:
                    pass

    def _on_tweak_toggled(
        self, tweak: TweakItem, enabled: bool, card: TweakCard
    ) -> None:
        if tweak.steps_builder is not None:
            if tweak.id in self.active_workers:
                return

            steps = tweak.steps_builder(enabled)
            first_label = steps[0][0] if steps else "Применение..."
            card.start_progress(f"Шаг 1/{len(steps)} • {first_label}")
            self.status_label.setText(f"Выполняется «{tweak.title}»...")

            worker = TweakStepWorker(steps, self)
            self.active_workers[tweak.id] = worker

            def on_step_started(idx: int, total: int, label: str) -> None:
                base_pct = ((idx - 1) / total) * 100.0
                preview_pct = min(base_pct + (35.0 / total), 95.0)
                card.update_progress(preview_pct, f"Шаг {idx}/{total} • {label}")
                self.status_label.setText(f"[{tweak.title}] {idx}/{total}: {label}")

            def on_step_completed(idx: int, total: int, label: str) -> None:
                pct = (idx / total) * 100.0
                card.update_progress(pct, f"Выполнено {idx}/{total} • {label}")

            def on_ok() -> None:
                self.active_workers.pop(tweak.id, None)
                card.finish_progress(True, "Готово — все этапы выполнены")
                self._on_tweak_success(tweak, enabled)
                worker.deleteLater()

            def on_fail(exc: Exception) -> None:
                self.active_workers.pop(tweak.id, None)
                card.finish_progress(False)
                self._handle_tweak_error(tweak, enabled, card, exc)
                worker.deleteLater()

            worker.step_started.connect(on_step_started)
            worker.step_completed.connect(on_step_completed)
            worker.finished_ok.connect(on_ok)
            worker.failed.connect(on_fail)
            worker.start()
            return

        try:
            if tweak.setter is not None:
                tweak.setter(enabled)
            self._on_tweak_success(tweak, enabled)
        except Exception as exc:
            self._handle_tweak_error(tweak, enabled, card, exc)

    def _handle_restart_explorer(self) -> None:
        restart_explorer(with_start_menu=True)
        self.status_label.setText("Проводник и меню «Пуск» перезапущены.")

    def closeEvent(self, event) -> None:
        paused = getattr(getattr(self, "update_page", None), "_paused_services", None)
        if paused:
            for service in paused:
                try:
                    self.update_page._service_action("start", service)
                except Exception:
                    pass
            self.update_page._paused_services = None
        for worker in list(self.active_workers.values()):
            worker.wait(1500)
        self.keyboard_card.wait_worker()
        self.region_card.wait_worker()
        self.language_card.wait_worker()
        super().closeEvent(event)


"""Оформление в стиле «Параметров» Windows 11 (тёмная тема)."""
import ctypes
import importlib.util
import os
import sys
import traceback
from ctypes import wintypes

from PyQt5.QtCore import QRect, QRectF, QSize, Qt
from PyQt5.QtGui import QColor, QFont, QIcon, QPainter, QPen, QPixmap
from PyQt5.QtWidgets import QApplication, QLabel

BUILD = sys.getwindowsversion().build
TINT = QColor(32, 32, 32, 165) 
BLUR_SIZE = 40 
OPACITY = 1.0
MICA = False


SYSTEM_ICONS = [
    (r"System32\shell32.dll", -137),  
    (r"System32\powercpl.dll", -1), 
    (r"System32\themecpl.dll", -1),  
    (r"System32\intl.cpl", 0),     
    ("explorer.exe", 0),
    (r"System32\shell32.dll", 47),    
    (r"System32\imageres.dll", -78),  
    (r"System32\joy.cpl", 0),         
]
ICONS = ["\uE71D", "\uE7E8", "\uE771", "\uE774", "\uEC50", "\uE72E", "\uEA18", "\uE7FC"]
ACCENT = QColor("#4cc2ff")

QSS = """
QWidget { background: transparent; color: #ffffff; font-size: 14px;
    font-family: 'Segoe UI Variable Text', 'Segoe UI'; }
QDialog, QMessageBox, QToolTip, QComboBox QAbstractItemView { background: #2b2b2b; }
QToolTip { border: 1px solid #454545; padding: 5px; }
#Root[mica="false"] { background: #202020; }
#Root[mica="true"] { background: rgba(32,32,32,40); }
QPushButton#WinBtn, QPushButton#CloseBtn { background: transparent; border: none; border-radius: 0;
    padding: 0; font-family: 'Segoe MDL2 Assets'; font-size: 10px; }
QPushButton#WinBtn:hover { background: rgba(255,255,255,25); }
QPushButton#CloseBtn:hover { background: #c42b1c; }
#PageTitle { font-size: 28px; font-weight: 600; font-family: 'Segoe UI Variable Display', 'Segoe UI'; }
#AppTitle { font-size: 15px; font-weight: 600; }
#OsSubtitle, #CardDesc, #StatusLabel, #ProgressStepLabel { font-size: 12px; color: #c5c5c5; }
#CardTitle { font-size: 14px; }
#CardTitle[locked="true"], #CardDesc[locked="true"] { color: #6d6d6d; }
#Sidebar { border: none; outline: none; padding: 4px 8px; }
#Sidebar::item { height: 36px; padding-left: 8px; margin: 2px 0; border-radius: 5px;
    border-left: 3px solid transparent; }
#Sidebar::item:hover { background: rgba(255,255,255,15); }
#Sidebar::item:selected { background: rgba(255,255,255,22); border-left: 3px solid @A; color: #ffffff; }
#TweakCard, #SecurityBanner, #LayoutList { background: rgba(255,255,255,13);
    border: 1px solid rgba(0,0,0,70); border-radius: 6px; }
#TweakCard:hover { background: rgba(255,255,255,20); }
#TweakCard[locked="true"] { background: rgba(255,255,255,5); }
#SecurityBanner[state="on"] { background: rgba(252,185,0,35); }
#SecurityBanner[state="off"] { background: rgba(108,203,95,30); }
#LayoutList::item { padding: 6px 10px; border-radius: 4px; }
#LayoutList::item:selected { background: rgba(255,255,255,25); }
QPushButton, QComboBox, QLineEdit { background: rgba(255,255,255,16);
    border: 1px solid rgba(255,255,255,20); border-radius: 4px; padding: 6px 12px; }
QPushButton:hover, QComboBox:hover { background: rgba(255,255,255,27); }
QPushButton:disabled { color: #6d6d6d; }
QPushButton#PrimaryBtn { background: @A; color: #000000; border: none; }
QPushButton#AdminBtn { color: #fcb900; }
QLineEdit:focus { border-bottom: 2px solid @A; background: rgba(0,0,0,70); }
QComboBox::drop-down { border: none; width: 24px; }
QCheckBox::indicator { width: 16px; height: 16px; border-radius: 4px; border: 1px solid #9a9a9a; }
QCheckBox::indicator:checked { background: @A; border-color: @A; }
#BadgeHint, #BadgeBeta, #BadgeWin10, #BadgeWin11, #BadgeAdmin {
    background: rgba(255,255,255,18); color: #c5c5c5; border-radius: 4px; padding: 1px 6px; font-size: 11px; }
#BadgeAdmin { color: #fcb900; }
QScrollBar:vertical { width: 8px; }
QScrollBar::handle:vertical { background: rgba(255,255,255,70); border-radius: 3px; min-height: 30px; }
QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical { height: 0; }
"""


def _icon(glyph: str) -> QIcon:
    pix = QPixmap(32, 32)
    pix.fill(Qt.transparent)
    p = QPainter(pix)
    font = QFont("Segoe Fluent Icons")
    font.insertSubstitution("Segoe Fluent Icons", "Segoe MDL2 Assets")
    font.setPixelSize(28)
    p.setFont(font)
    p.setPen(QColor("#ffffff"))
    p.drawText(pix.rect(), Qt.AlignCenter, glyph)
    p.end()
    return QIcon(pix)


def _system_icon(number: int) -> QIcon:
    name, index = SYSTEM_ICONS[number]
    path = os.path.join(os.environ.get("SystemRoot", r"C:\Windows"), name)
    try:
        from PyQt5.QtWinExtras import QtWin

        large = (wintypes.HICON * 1)()
        small = (wintypes.HICON * 1)()
        ctypes.windll.shell32.ExtractIconExW(path, index, large, small, 1)
        pix = QtWin.fromHICON(large[0]) if large[0] else QPixmap()
        for handle in (large[0], small[0]):
            if handle:
                ctypes.windll.user32.DestroyIcon(wintypes.HICON(handle))
        if not pix.isNull():
            return QIcon(pix)
    except Exception as exc:
        print(f"Значок из {name} не загружен: {exc}")
    return _icon(ICONS[number]) 


def _paint_toggle(self, _event) -> None:
    p = QPainter(self)
    p.setRenderHint(QPainter.Antialiasing)
    on = self.isChecked()
    if not self.isEnabled():
        p.setOpacity(0.35)
    p.setPen(Qt.NoPen if on else QPen(QColor("#9e9e9e"), 1))
    p.setBrush(ACCENT if on else QColor(0, 0, 0, 40))
    p.drawRoundedRect(QRectF(3.5, 2.5, 39, 19), 9.5, 9.5)
    x = 13 + (self._circle_pos - 3) / 22 * 20
    r = 7 if self.underMouse() else 6
    p.setPen(Qt.NoPen)
    p.setBrush(QColor("#000000" if on else "#cfcfcf"))
    p.drawEllipse(QRectF(x - r, 12 - r, 2 * r, 2 * r))
    p.end()


def _blurred_wallpaper(path: str, size) -> QPixmap:
    source = QPixmap(path)
    if source.isNull():
        return source
    full = source.scaled(size, Qt.KeepAspectRatioByExpanding, Qt.SmoothTransformation)
    full = full.copy((full.width() - size.width()) // 2,
                     (full.height() - size.height()) // 2, size.width(), size.height())
    small = full.scaledToWidth(BLUR_SIZE, Qt.SmoothTransformation)
    middle = small.scaledToWidth(BLUR_SIZE * 8, Qt.SmoothTransformation)
    return middle.scaled(size, Qt.IgnoreAspectRatio, Qt.SmoothTransformation)


def _add_glass(window, root, path: str) -> None:
    cache = {}

    def paint(_event):
        screen = window.screen().geometry()
        key = (screen.width(), screen.height())
        if key not in cache:
            cache[key] = _blurred_wallpaper(path, screen.size())
        if cache[key].isNull() or not getattr(window, "glass", True):
            return
        painter = QPainter(root)
        offset = root.mapToGlobal(root.rect().topLeft()) - screen.topLeft()
        painter.drawPixmap(root.rect(), cache[key], QRect(offset, root.size()))
        painter.fillRect(root.rect(), QColor(32, 32, 32, getattr(window, "tint", 165)))
        painter.end()

    root.paintEvent = paint


def patch(app_module) -> None:
    """Вызывать ДО создания окна."""
    app_module.ToggleSwitch.paintEvent = _paint_toggle
    window_cls = app_module.WindowsTweakerWindow
    build_ui = window_cls._build_ui

    def build(self):
        build_ui(self)
        root = self.centralWidget()
        root.setObjectName("Root")
        root.setAttribute(Qt.WA_StyledBackground)
        root.setProperty("mica", MICA)
        self.sidebar.setFixedWidth(260)
        self.sidebar.setIconSize(QSize(20, 20))
        for i in range(min(self.sidebar.count(), len(SYSTEM_ICONS))):
            self.sidebar.item(i).setIcon(_system_icon(i))
        if self.sidebar.count() > 8:
            self.sidebar.item(8).setIcon(app_module._icon("\uE895"))
            self.sidebar.item(8).setToolTip("Windows Update")
        _add_glass(self, root, app_module.read_current_wallpaper()[0])
        install(self, app_module)

    window_cls._build_ui = build

    def show(self):
        apply(self, QApplication.instance())
        super(window_cls, self).show()

    window_cls.show = show

    def move(self, event): 
        super(window_cls, self).moveEvent(event)
        self.centralWidget().update()

    window_cls.moveEvent = move


def apply(window, app) -> None:
    app.setStyleSheet(QSS.replace("@A", ACCENT.name()))



"""Строка меню и дополнительные функции CustomWindows."""
import ctypes
import json
import os
import re
import subprocess
import sys
import time
import urllib.error
import urllib.request
import winreg

from PyQt5.QtCore import QFileInfo, Qt, QThread, QTimer
from PyQt5.QtWidgets import (QAbstractButton, QAction, QCheckBox, QComboBox, QDialog, QFileDialog,
                             QFileIconProvider, QFormLayout, QFrame, QLabel, QListWidget,
                             QListWidgetItem, QMessageBox, QPushButton, QSlider, QVBoxLayout,
                             QWidget)




DATA = os.path.join(os.environ.get("LOCALAPPDATA", "."), "CustomWindows")
ORIGINAL = os.path.join(DATA, "original.json")
RUN = r"Software\Microsoft\Windows\CurrentVersion\Run"
APPROVED = r"Software\Microsoft\Windows\CurrentVersion\Explorer\StartupApproved\Run"
NO_WINDOW = 0x08000000


def ask(window, title, text) -> bool:
    return QMessageBox.question(window, title, text, QMessageBox.Yes | QMessageBox.No,
                                QMessageBox.No) == QMessageBox.Yes


def power(window, title, args, warning=""):
    if (window.config["confirm_power"] or "/f" in args) and not ask(
            window, title, f"{title}?\n{warning}"):
        return
    result = subprocess.run(["shutdown", *args, "/t", "0"], capture_output=True,
                            creationflags=NO_WINDOW)
    if result.returncode:
        error = result.stderr.decode("cp866", "replace").strip()
        QMessageBox.warning(window, title, error or "Команда не выполнена.")


def restore_point(window, app):
    if not app.is_admin():
        QMessageBox.information(window, "Нужны права", "Запустите программу от администратора.")
        return

    def create():
        code, out, err = app.run_powershell(
            "$ErrorActionPreference='Stop'; $w=$null; "
            "Checkpoint-Computer -Description 'CustomWindows' "
            "-RestorePointType MODIFY_SETTINGS -WarningVariable w; "
            "if ($w) { throw $w[0].Message }", timeout=300)
        if code:
            raise RuntimeError(err or out or "Проверьте, включена ли защита системы.")

    worker = app.TweakStepWorker([("Точка восстановления", create)], window)
    worker.finished_ok.connect(lambda: QMessageBox.information(window, "Готово", "Точка создана."))
    worker.failed.connect(lambda e: QMessageBox.warning(window, "Не создана", str(e)))
    window._set_status("Создаётся точка восстановления...")
    worker.start()


def states(window) -> dict:
    result = {}
    for card in window.cards:
        try:
            result[card.tweak.id] = bool(card.tweak.getter())
        except Exception:
            pass
    return result


def save(path, data):
    os.makedirs(os.path.dirname(path) or ".", exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=2)


def load_profile(window, path):
    """Применяет только простые переключатели. Безопасность из файла не меняется никогда."""
    try:
        with open(path, encoding="utf-8") as f:
            data = json.load(f)
        current = states(window)
        changes = [
            (c, data[c.tweak.id]) for c in window.cards
            if isinstance(data.get(c.tweak.id), bool) and c.tweak.setter
            and c.tweak.category != "Безопасность" and c.switch.isEnabled()
            and data[c.tweak.id] != current.get(c.tweak.id)
        ]
    except Exception as exc:
        QMessageBox.warning(window, "Профиль", f"Не удалось прочитать файл: {exc}")
        return
    if not changes:
        QMessageBox.information(window, "Профиль", "Менять нечего.")
        return
    names = "\n".join(f"{'Вкл' if v else 'Выкл'}: {c.tweak.title}" for c, v in changes)
    if ask(window, "Применить изменения?", names):
        for card, value in changes:
            card.switch.setChecked(value)


def export_profile(window):
    path, _ = QFileDialog.getSaveFileName(window, "Сохранить профиль", "profile.json", "*.json")
    if path:
        save(path, states(window))


def import_profile(window):
    path, _ = QFileDialog.getOpenFileName(window, "Открыть профиль", "", "*.json")
    if path:
        load_profile(window, path)


def startup(window):
    dialog = QDialog(window)
    dialog.setWindowTitle("Автозагрузка")
    dialog.resize(520, 360)
    layout = QVBoxLayout(dialog)
    layout.addWidget(QLabel("Снимите галочку, чтобы отключить. Ничего не удаляется."))
    items = QListWidget()
    layout.addWidget(items)
    for root, label in ((winreg.HKEY_CURRENT_USER, "пользователь"),
                        (winreg.HKEY_LOCAL_MACHINE, "все")):
        try:
            with winreg.OpenKey(root, RUN, 0, winreg.KEY_READ | winreg.KEY_WOW64_64KEY) as key:
                for i in range(winreg.QueryInfoKey(key)[1]):
                    name = winreg.EnumValue(key, i)[0]
                    flag = window.app_module.reg_read(root, APPROVED, name, b"\x02")
                    item = QListWidgetItem(f"{name}  ({label})", items)
                    item.setData(Qt.UserRole, (root, name))
                    item.setCheckState(Qt.Unchecked if flag[0] & 1 else Qt.Checked)
        except OSError:
            pass

    def changed(item):
        root, name = item.data(Qt.UserRole)
        first = b"\x02" if item.checkState() == Qt.Checked else b"\x03"
        try:
            window.app_module.reg_write(root, APPROVED, name, first + bytes(11), winreg.REG_BINARY)
        except OSError:
            QMessageBox.warning(dialog, "Нужны права", "Запустите от администратора.")

    items.itemChanged.connect(changed)
    dialog.exec_()


def temp_files():
    """Файлы старше суток во временных папках. Ссылки и junction пропускаются."""
    windows = os.environ.get("SystemRoot", r"C:\Windows")
    stack = [os.environ.get("TEMP", ""), os.path.join(windows, "Temp")]
    limit = time.time() - 86400
    while stack:
        try:
            with os.scandir(stack.pop()) as entries:
                for entry in entries:
                    info = entry.stat(follow_symlinks=False)
                    if getattr(info, "st_file_attributes", 0) & 0x400:
                        continue
                    if entry.is_dir(follow_symlinks=False):
                        stack.append(entry.path)
                    elif info.st_mtime < limit:
                        yield entry.path, info.st_size
        except OSError:
            continue


def cleanup(window):
    files = list(temp_files())
    size = sum(s for _, s in files) / 1048576
    if not ask(window, "Очистка", f"Удалить временные файлы: {len(files)} шт., {size:.0f} МБ?"):
        return
    removed = 0
    for path, _ in files:
        try:
            os.remove(path)
            removed += 1
        except OSError:
            pass  
    window._set_status(f"Удалено файлов: {removed} из {len(files)}.")


def guard(window, app, card):
    """Подтверждение для опасных переключателей и подсказка для старых сборок."""
    original = card.on_toggle

    def confirm_defender_policy():
        en = window.config.get("lang") == "en"
        box = QMessageBox(window)
        box.setIcon(QMessageBox.Warning)
        box.setWindowTitle("Defender protection warning" if en else "Предупреждение Windows Defender")
        box.setText(
            "This reversible switch writes Defender policy values; it does not remove Windows components. "
            "Protection will be reduced, and a restart may be needed. Windows can ignore these legacy "
            "policies, especially while Tamper Protection is on. Turn the switch off to remove the "
            "policy values again. Continue?"
            if en else
            "Этот обратимый переключатель записывает политики Defender, но не удаляет компоненты Windows. "
            "Защита будет снижена, может потребоваться перезагрузка. Windows может игнорировать эти "
            "устаревшие политики, особенно если включена «Защита от подделки». Переключите тумблер "
            "обратно, чтобы удалить записанные значения политик. Продолжить?"
        )
        continue_button = box.addButton("Continue" if en else "Продолжить", QMessageBox.AcceptRole)
        cancel_button = box.addButton("Cancel" if en else "Отмена", QMessageBox.RejectRole)
        box.setDefaultButton(cancel_button)
        box.exec_()
        return box.clickedButton() is continue_button

    def toggle(tweak, enabled, widget):
        if enabled and tweak.id == "defender_disable_policy":
            confirmed = confirm_defender_policy()
        elif enabled and tweak.category == "Безопасность":
            confirmed = ask(
                window, "Снижение защиты",
                f"«{tweak.title}»\n\nКомпьютер станет менее защищён. Продолжить?"
            )
        else:
            confirmed = True

        if not confirmed:
            widget.switch.setCheckedInstant(False)
            return

        original(tweak, enabled, widget)
        if enabled and tweak.id == "minimal_start_win10" and sys.getwindowsversion().build < 17083:
            if ask(window, "Старая сборка", "На этой сборке «Недавно добавленные» не "
                   "скрываются политикой. Открыть параметры «Пуска»?"):
                os.startfile("ms-settings:personalization-start")

    card.on_toggle = toggle


CONFIG = os.path.join(DATA, "settings.json")
DEFAULTS = {"glass": True, "tint": 165, "opacity": 100, "lang": "ru",
            "confirm_power": True, "remember": False, "last": 0, "updates": True}
TABS_EN = ["All settings", "Power & system", "Customization", "Language & region",
           "File Explorer", "Privacy", "Security", "Games & speed", "Windows Update", "Settings"]
MENU_EN = dict(zip(
    "Питание|Завершить работу|Перезагрузить|Перезагрузить в среду восстановления (WinRE)|Перезагрузить в BIOS/UEFI|Экстренное завершение работы|Экстренная перезагрузка|Восстановление|Создать точку восстановления|Восстановление системы...|Вернуть переключатели как при первом запуске|Сохранить профиль...|Загрузить профиль...|Инструменты|Автозагрузка...|Очистить временные файлы...|Диспетчер задач|Диспетчер устройств|Службы|Параметры меню «Пуск»|Обновить|Перезапустить Проводник".split("|"),
    "Power|Shut down|Restart|Restart to recovery (WinRE)|Restart to BIOS/UEFI|Force shutdown|Force restart|Recovery|Create restore point|System Restore...|Restore switches to first launch|Save profile...|Load profile...|Tools|Startup apps...|Clean temporary files...|Task Manager|Device Manager|Services|Start menu settings|Refresh|Restart Explorer".split("|")))
TITLES_EN = dict(line.split("=", 1) for line in """mct_0x20000_fix=Media Creation Tool 0x20000 fix
fast_startup=Fast Startup
hibernation=Hibernation (hiberfil.sys)
verbose_status=Verbose boot and shutdown messages
auto_end_tasks=Close hung apps on shutdown
long_paths=Win32 long paths (over 260 characters)
disable_sticky_keys=Disable Sticky Keys prompt
instant_menus=Instant menus
minimal_start_win10=Minimal Start menu
classic_context_menu=Classic context menu
dark_apps=Dark theme for apps
dark_system=Dark taskbar and Start
transparency=Transparency effects
taskbar_left=Align taskbar to the left
hide_widgets=Hide Widgets button
hide_chat=Hide Chat / Teams icon
taskbar_end_task=End task in taskbar menu
hide_task_view=Hide Task View button
clock_seconds=Seconds in taskbar clock
no_shortcut_suffix=No “shortcut” suffix
show_file_ext=Show file extensions
show_hidden=Show hidden files
launch_this_pc=Open Explorer to This PC
this_pc_desktop=This PC icon on desktop
compact_explorer=Compact view in Explorer
hide_gallery=Hide Gallery
disable_aero_shake=Disable Aero Shake
disable_telemetry=Disable telemetry
disable_bing_search=Disable Bing search in Start
disable_ad_id=Disable advertising ID
disable_start_ads=Disable Start suggestions
disable_activity_history=Disable Activity History
disable_copilot=Disable Windows Copilot
defender_disable_rt=Disable Defender real-time protection
defender_disable_cloud=Disable Defender cloud protection
defender_disable_policy=Disable Defender antivirus (reversible policy)
disable_smartscreen=Disable SmartScreen
disable_defender_notif=Disable Windows Security notifications
game_mode=Game Mode
disable_gamedvr=Disable Xbox Game DVR
disable_mouse_accel=Disable mouse acceleration
hags=Hardware GPU scheduling (HAGS)
disable_win_anim=Disable minimize animation""".splitlines())


def load_config() -> dict:
    try:
        with open(CONFIG, encoding="utf-8") as f:
            data = json.load(f)
        return {k: data[k] if type(data.get(k)) is type(v) else v for k, v in DEFAULTS.items()}
    except (OSError, ValueError, AttributeError):
        return dict(DEFAULTS)


DESC_EN = """Works around setup error 0xC1900500 - 0x20000: temporarily takes Component Based Servicing from TrustedInstaller, sets CountryCode and Geo to US (with backup), enables TLS 1.2, cleans C:\\$Windows.~WS, then restores the owner.
Controls the “Turn on fast startup” power option.
Turns hibernation on or off; turning it off frees space on drive C:.
Shows which services start or stop on the boot and shutdown screens.
Ends unresponsive processes automatically to speed up shutdown.
Removes the 260-character limit on file and folder paths.
Removes the pop-up shown after pressing Shift five times.
Removes the 400 ms delay before submenus open.
Removes tiles, suggestions, recently added and most used apps, then restarts the shell. Older and Home editions may ignore part of it.
Brings back the full right-click menu.
Switches File Explorer, Settings and Store apps between dark and light.
Changes the look of the taskbar, Start and notification center.
Turns translucency of windows, Start and the taskbar on or off.
Moves Start and taskbar icons to the left, as in Windows 10.
Removes the weather and news icon from the taskbar.
Removes the built-in chat button from the taskbar.
Adds a quick way to force-close apps from the taskbar.
Removes the virtual desktops button from the taskbar.
Shows the time with seconds in the system tray.
New shortcuts get no “shortcut” suffix. The button cleans existing desktop shortcuts.
Stops hiding extensions of known file types.
Shows hidden items such as AppData.
Opens File Explorer on your drives instead of Quick access.
Adds the classic This PC icon to the desktop.
Reduces vertical spacing between files and folders.
Removes Gallery from the navigation pane.
Stops other windows minimizing when you shake a title bar.
Minimizes diagnostic data sent to Microsoft.
Start search looks only for local files and apps.
Stops apps using the advertising ID for personalized ads.
Removes app promotions and Windows tips.
Stops collecting and syncing your activity history.
Turns off the built-in Copilot and hides its button.
Turns off real-time and behavior monitoring. Tamper Protection must be off.
Stops cloud reporting and automatic sample submission.
Reversibly writes Defender policy values; it does not remove Windows components. Tamper Protection must be off and a restart may be needed. Newer Windows builds may ignore these legacy policies.
Removes the warning shown when running downloaded programs.
Hides Security Center alerts about disabled protection.
Optimizes resource use while games are running.
Lowers GPU load and may reduce stutter in games.
Turns off “Enhance pointer precision”.
Lets the GPU manage its own memory scheduling.
Windows open and minimize instantly."""

UI_EN = dict(line.split("~", 1) for line in """Раскладки клавиатуры~Keyboard layouts
Регион системы (Страна и формат)~System region (country and format)
Основной язык интерфейса Windows~Windows display language
Основной цвет Windows (Акцент)~Windows accent color
Цвет выделения Windows (Рамка и текст)~Selection color (frame and text)
Обои рабочего стола~Desktop wallpaper
Изменение курсора Windows~Mouse cursor
Перезаход~Sign out
Перезагрузка~Restart
+ Добавить~+ Add
Удалить выбранную~Remove selected
Удалить~Delete
Обновить~Refresh
Применить регион~Apply region
Применить~Apply
Применить режим~Apply fit
Сделать основным~Set as default
Параметры языков Windows~Windows language settings
Палитра...~Palette...
Сбросить~Reset
Выбрать файл...~Choose file...
+ Папка~+ Folder
+ Файл~+ File
Очистить старые~Clean old
Проверить~Check
Открыть Безопасность Windows~Open Windows Security
Запустить от Админа~Run as admin
Перезапустить Проводник~Restart Explorer
Также поменять региональный формат (даты, время, валюта)~Also change regional format (date, time, currency)
Окрашивать заголовки и границы окон~Color title bars and window borders
Окрашивать «Пуск» и панель задач~Color Start and taskbar
Режим ОС:~OS mode:
Режим Windows 10~Windows 10 mode
Режим Windows 11~Windows 11 mode
Заполнение~Fill
По размеру~Fit
Растянуть~Stretch
Замостить~Tile
По центру~Center
Расширить~Span
По умолчанию Windows (Без схемы)~Windows default (no scheme)
Стандартные системные курсоры~Standard system cursors
Загрузка...~Loading...
Обновление...~Refreshing...
Нет превью~No preview
Обои не заданы~No wallpaper set
Готово. Актуальные значения загружены из реестра.~Ready. Current values loaded from the registry.
Статусы настроек обновлены из реестра.~Settings state refreshed from the registry.""".splitlines())


START_EN = dict(line.split("~", 1) for line in """Добавляйте новые~Add or remove keyboard layouts. Changes apply at once (Win + Space).
Меняет страну/регион~Changes the Windows country and, optionally, the date, time and currency format.
Выбирайте основной язык~Choose the display language from installed language packs.
Меняет системный цвет~Changes the system accent color. Pick a preset or any shade.
Меняет цвет заливки~Changes the selection color. Restart Explorer to update the desktop frame.
Выберите системную~Choose a cursor scheme, or add a folder or file with .cur/.ani cursors.
Пока Tamper Protection~While Tamper Protection is on, Windows blocks changes to Defender.
Сначала откройте~Open Windows Security, turn off Tamper Protection, then press Check.
Можно управлять~Defender settings can be changed with administrator rights.
Служба Defender~The Defender service is stopped or unavailable. Check manually if needed.""".splitlines())

PARTS_EN = [line.split("~", 1) for line in """Защита от подделки (Tamper Protection): проверка...~Tamper Protection: checking...
Защита от подделки (Tamper Protection): ВКЛЮЧЕНА~Tamper Protection: ON
Защита от подделки (Tamper Protection): ОТКЛЮЧЕНА~Tamper Protection: OFF
Защита от подделки (Tamper Protection): не удалось определить~Tamper Protection: unknown
Права: Администратор~Rights: Administrator
Права: Обычный пользователь~Rights: Standard user
Авто (~Auto (
Сейчас: ~Current: 
- формат: ~ • format: 
- сейчас: ~ • current: 
Установлено: ~Installed: 
Добавленная • файлов: ~Added • files: 
Системная • файлов: ~System • files: 
[Добавлен]~[Added]
[Система]~[System]
Показано: ~Shown: 
[Вкл]~[On]
[Выкл]~[Off]
 — нажмите «Перезапустить Проводник» для применения.~ — press “Restart Explorer” to apply.
 — вступит в силу после перезагрузки ПК.~ — takes effect after a restart.
Выполняется ~Working on 
Выполнено ~Done 
Шаг ~Step 
Готово~Done""".splitlines()]

REGIONS_EN = "Russia|USA|United Kingdom|Belarus|Kazakhstan|Ukraine|Germany|Poland|France|Turkey|Netherlands|Spain|Italy|Canada|Australia|Japan|China|South Korea|Brazil|UAE|Serbia|Georgia|Armenia|Uzbekistan".split("|")
LAYOUTS_EN = "Russian|Russian (Typewriter)|English (US)|English (UK)|Ukrainian (Enhanced)|Ukrainian|Belarusian|Kazakh|German|French|Spanish|Italian|Polish (Programmers)|Turkish (Q)|Czech|Portuguese (Brazil)|Japanese IME|Chinese Pinyin|Korean IME|Arabic (101)".split("|")


def english(text):
    if text in UI_EN:
        return UI_EN[text]
    for start, result in START_EN.items():
        if text.startswith(start):
            return result
    for ru, en in PARTS_EN:
        text = text.replace(ru, en)
    return text


def translate(window):
    for card, description in zip(window.cards, DESC_EN.splitlines()):
       
        card.tweak.title = TITLES_EN.get(card.tweak.id, card.tweak.title)
        card.tweak.description = description
        card.title_label.setText(card.tweak.title)
        card.desc_label.setText(description)
    for cls in (QLabel, QAbstractButton):
        original = cls.setText
        cls.setText = lambda self, text, f=original: f(self, english(text))
        for widget in window.findChildren(cls):
            widget.setText(widget.text())
    for combo in window.findChildren(QComboBox):
        for i in range(combo.count()):
            text = combo.itemText(i)
            if "GeoID" in text and i < len(REGIONS_EN):
                text = REGIONS_EN[i] + text[text.index(" ("):]
            elif text.endswith("]") and i < len(LAYOUTS_EN):
                text = LAYOUTS_EN[i] + text[text.rindex(" ["):]
            combo.setItemText(i, english(text))
    for name in ("information", "warning", "question"):
        show = getattr(QMessageBox, name)
        setattr(QMessageBox, name, staticmethod(
            lambda parent, title, text, *rest, f=show: f(parent, english(title), english(text), *rest)))


VERSION = "1.1"
REPO = "WInCommada/CustomWindows"
RELEASES = f"https://github.com/{REPO}/releases"


def version_key(tag):
    """1.0vBeta < 1.0v < 1.0.1 < 1.1"""
    found = re.search(r"\d+(\.\d+)*", tag)
    if not found:
        return (0, 0, 0), 0
    numbers = [int(n) for n in found.group().split(".")] + [0, 0]
    return tuple(numbers[:3]), 0 if re.search("alpha|beta|rc", tag, re.I) else 1


def latest_tag():
    url = f"https://api.github.com/repos/{REPO}/releases/latest"
    try:
        with urllib.request.urlopen(url, timeout=6) as response:
            return json.load(response)["tag_name"]
    except urllib.error.HTTPError as error:
        if error.code == 404:
            return "" 
        raise


def check_updates(window, silent):
    """silent=True: молчать, если обновлений нет или нет интернета."""
    en = window.config["lang"] == "en"
    result = {}

    def work():
        try:
            result["tag"] = latest_tag()
        except Exception as error:
            result["error"] = str(error)

    def done():
        tag = result.get("tag", "")
        if "error" not in result and version_key(tag) > version_key(VERSION):
            if ask(window, "CustomWindows", f"New version {tag}. Open the download page?" if en
                   else f"Вышла версия {tag}. Открыть страницу загрузки?"):
                os.startfile(RELEASES)
        elif not silent:
            if "error" in result:
                text = ("Check failed: " if en else "Не удалось проверить: ") + result["error"]
            else:
                text = ("You have the latest version: " if en
                        else "У вас последняя версия: ") + VERSION
            QMessageBox.information(window, "CustomWindows", text)
        window.update_thread = None

    if getattr(window, "update_thread", None):
        return
    thread = QThread(window)
    thread.run = work
    thread.finished.connect(done)
    window.update_thread = thread
    thread.start()


def settings_page(window):
    config = window.config
    en = config["lang"] == "en"

    def tr(ru, eng):
        return eng if en else ru

    def apply_look():
        window.glass, window.tint = config["glass"], config["tint"]
        window.setWindowOpacity(max(70, min(100, config["opacity"])) / 100)
        window.centralWidget().update()

    def change(key, value):
        config[key] = value
        apply_look()
        try:
            save(CONFIG, config)
        except OSError:
            window._set_status(tr("Настройки не сохранены.", "Settings not saved."))

    card = QFrame()
    card.setObjectName("TweakCard")
    form = QFormLayout(card)
    form.setSpacing(14)

    def check(key, ru, eng):
        box = QCheckBox(tr(ru, eng))
        box.setChecked(config[key])
        box.toggled.connect(lambda v: change(key, v))
        form.addRow(box)

    def slider(key, low, high, ru, eng):
        bar = QSlider(Qt.Horizontal)
        bar.setRange(low, high)
        bar.setValue(config[key])
        bar.valueChanged.connect(lambda v: change(key, v))
        form.addRow(tr(ru, eng), bar)

    check("glass", "Размытое стекло", "Blurred glass")
    slider("tint", 60, 240, "Затемнение стекла", "Glass darkness")
    slider("opacity", 70, 100, "Непрозрачность окна", "Window opacity")
    lang = QComboBox()
    lang.addItems(["Русский", "English"])
    lang.setCurrentIndex(1 if en else 0)

    def set_lang(index):
        change("lang", "en" if index else "ru")
        QMessageBox.information(window, "CustomWindows",
                                "Перезапустите программу. / Restart the app.")

    lang.currentIndexChanged.connect(set_lang)
    form.addRow(tr("Язык программы", "App language"), lang)
    check("confirm_power", "Спрашивать перед выключением и перезагрузкой",
          "Confirm shutdown and restart")
    check("remember", "Открывать последнюю вкладку", "Open the last tab")
    check("updates", "Проверять обновления при запуске", "Check for updates at startup")
    update = QPushButton(tr(f"Проверить обновления (версия {VERSION})",
                            f"Check for updates (version {VERSION})"))
    update.clicked.connect(lambda: check_updates(window, False))
    form.addRow(update)
    folder = QPushButton(tr("Открыть папку с данными", "Open data folder"))
    folder.clicked.connect(lambda: (os.makedirs(DATA, exist_ok=True), os.startfile(DATA)))
    form.addRow(folder)

    sidebar = window.sidebar
    item = QListWidgetItem("Настройки", sidebar)
    item.setIcon(QFileIconProvider().icon(QFileInfo(os.path.join(
        os.environ.get("SystemRoot", "C:/Windows"), "System32", "control.exe"))))
    names = [sidebar.item(i).text() for i in range(sidebar.count())]
    window.cards_layout.insertWidget(0, card)
    card.hide()
    title = window.findChild(QLabel, "PageTitle")

    def select(row):
        window._on_category_changed(names[row])
        card.setVisible(row == len(names) - 1)
        window.search_input.setVisible(row != len(names) - 1)
        window.count_label.setVisible(row != len(names) - 1)
        if title:
            title.setText(TABS_EN[row] if en else names[row])
        if config["remember"]:
            change("last", row)

    try:
        sidebar.currentTextChanged.disconnect()
    except TypeError:
        pass  
    sidebar.currentRowChanged.connect(select)
    if en:
        for i, text in enumerate(TABS_EN):
            sidebar.item(i).setText(text)
        for c in window.cards:
            c.title_label.setText(TITLES_EN.get(c.tweak.id, c.tweak.title))
        for action in window.menuBar().findChildren(QAction):
            action.setText(MENU_EN.get(action.text(), action.text()))
        for button in window.findChildren(QPushButton):
            button.setText(MENU_EN.get(button.text(), button.text()))
        window.search_input.setPlaceholderText("Search settings...")
        translate(window)
    apply_look()
    start = config["last"] if config["remember"] and 0 <= config["last"] < len(names) else 0
    sidebar.setCurrentRow(start)
    select(start)
    if config["updates"]:
        QTimer.singleShot(2000, lambda: check_updates(window, True))


DESK = r"Control Panel\Desktop"
ACCESS = r"Control Panel\Accessibility"
ADVANCED = r"Software\Microsoft\Windows\CurrentVersion\Explorer\Advanced"
CDM = r"Software\Microsoft\Windows\CurrentVersion\ContentDeliveryManager"

OPTIONS = {
    "instant_menus": [("Задержка меню, мс", "Menu delay, ms", DESK, "MenuShowDelay", "400", 0, 1000, 0x6B)],
    "disable_mouse_accel": [("Скорость указателя", "Pointer speed", r"Control Panel\Mouse",
                             "MouseSensitivity", "10", 1, 20, 0x71)],
    "auto_end_tasks": [
        ("Считать зависшей через, мс", "Treat as hung after, ms", DESK, "HungAppTimeout", "5000", 1000, 20000, None),
        ("Ждать закрытия, мс", "Wait before closing, ms", DESK, "WaitToKillAppTimeout", "20000", 2000, 30000, None)],
    "disable_sticky_keys": [
        ("Отключить окно фильтрации ввода", "Disable Filter Keys prompt",
         ACCESS + r"\Keyboard Response", "Flags", "126", "122"),
        ("Отключить окно переключения клавиш", "Disable Toggle Keys prompt",
         ACCESS + r"\ToggleKeys", "Flags", "62", "58")],
    "show_hidden": [("Показывать защищённые системные файлы", "Show protected system files",
                     ADVANCED, "ShowSuperHidden", 0, 1)],
    "disable_start_ads": [
        ("Не устанавливать предлагаемые приложения", "No auto-installed apps", CDM, "SilentInstalledAppsEnabled", 1, 0),
        ("Убрать советы Windows", "No Windows tips", CDM, "SoftLandingEnabled", 1, 0),
        ("Убрать подсказки на экране блокировки", "No lock screen tips", CDM, "RotatingLockScreenOverlayEnabled", 1, 0)],
}


def write_option(window, card, option, value):
    path, name, default = option[2:5]
    hkcu = winreg.HKEY_CURRENT_USER
    try:
        kind = winreg.REG_SZ if isinstance(default, str) else winreg.REG_DWORD
        window.app_module.reg_write(hkcu, path, name, type(default)(value), kind)
        code = option[7] if len(option) == 8 else None
        if code == 0x6B: 
            ctypes.windll.user32.SystemParametersInfoW(code, int(value), None, 3)
        elif code == 0x71:
            ctypes.windll.user32.SystemParametersInfoW(code, 0, ctypes.c_void_p(int(value)), 3)
        card.refresh_from_registry()
    except Exception as exc:
        window._set_status(f"Ошибка: {exc}")


def fill_panel(window, card, layout):
    while layout.count():
        layout.takeAt(0).widget().deleteLater()
    en = window.config["lang"] == "en"
    resets = []
    for option in OPTIONS[card.tweak.id]:
        ru, eng, path, name, default = option[:5]
        value = window.app_module.reg_read(winreg.HKEY_CURRENT_USER, path, name, default)
        title = eng if en else ru
        if len(option) == 6:
            control = QCheckBox(title)
            control.setObjectName("SmallCheck")
            control.setChecked(str(value) == str(option[5]))
            control.toggled.connect(lambda on, o=option: write_option(
                window, card, o, o[5] if on else o[4]))
            resets.append(lambda c=control: c.setChecked(False))
            layout.addWidget(control)
            continue
        label = QLabel()
        bar = QSlider(Qt.Horizontal)
        bar.setRange(option[5], option[6])
        bar.setValue(int(value) if str(value).isdigit() else int(default))
        bar.setTracking(False)

        def show(v, lab=label, text=title):
            lab.setText(f"{text}: {v}")

        show(bar.value())
        bar.sliderMoved.connect(show)
        bar.valueChanged.connect(lambda v, o=option, f=show: (f(v), write_option(window, card, o, v)))
        resets.append(lambda b=bar, d=default: b.setValue(int(d)))
        layout.addWidget(label)
        layout.addWidget(bar)
    reset = QPushButton("Reset to default" if en else "Сбросить по умолчанию")
    reset.clicked.connect(lambda: [f() for f in resets])
    layout.addWidget(reset, 0, Qt.AlignLeft)


def add_options(window):
    for card in window.cards:
        if card.tweak.id not in OPTIONS:
            continue
        arrow = QPushButton("\uE76C") 
        arrow.setFixedSize(30, 30)
        arrow.setCursor(Qt.PointingHandCursor)
        arrow.setStyleSheet("QPushButton{background:transparent;border:none;padding:0;"
                            "font-family:'Segoe MDL2 Assets';font-size:11px;}"
                            "QPushButton:hover{background:rgba(255,255,255,25);}")
        card.layout().itemAt(0).layout().addWidget(arrow, 0, Qt.AlignVCenter)

        outer = QWidget()
        indent = QVBoxLayout(outer)
        indent.setContentsMargins(28, 0, 0, 0) 
        box = QFrame()
        box.setObjectName("OptionsBox")
        box.setStyleSheet("#OptionsBox{border:none;border-left:2px solid #4cc2ff;}")
        layout = QVBoxLayout(box)
        layout.setContentsMargins(14, 4, 0, 4)
        indent.addWidget(box)
        card.layout().addWidget(outer)
        outer.hide()

        def toggle(_=False, c=card, a=arrow, o=outer, inner=layout):
            opening = o.isHidden()
            if opening:
                fill_panel(window, c, inner)
                o.setEnabled(c.switch.isEnabled())
            o.setVisible(opening)
            a.setText("\uE70D" if opening else "\uE76C")

        arrow.clicked.connect(toggle)


DEFENDER_IDS = ("defender_disable_rt", "defender_disable_cloud", "defender_disable_policy")
NOISY_STEP = ("powershell", "set-mppreference", "mapsreporting")


def harden_defender(window, app):
    """Убирает запуск PowerShell/Set-MpPreference из твиков Defender.
    Антивирусы особенно часто ругаются на эту связку, а групповые политики
    в реестре работают и без неё; gpupdate только ускоряет их применение."""
    for card in window.cards:
        if card.tweak.id not in DEFENDER_IDS or card.tweak.steps_builder is None:
            continue
        original = card.tweak.steps_builder

        def wrapped(enabled, original=original):
            steps = [(label, fn) for label, fn in original(enabled)
                     if not any(word in label.lower() for word in NOISY_STEP)]

            def refresh():
                try:
                    import subprocess
                    subprocess.run(["gpupdate", "/force"], capture_output=True,
                                   timeout=25, creationflags=app.CREATE_NO_WINDOW)
                except Exception:
                    pass 

            steps.append((tr_gpupdate(window), refresh))
            return steps

        card.tweak.steps_builder = wrapped


def tr_gpupdate(window):
    return ("Refreshing group policy (gpupdate)..." if window.config["lang"] == "en"
            else "Обновление групповых политик (gpupdate)...")


def activate_windows(window):
    en = window.config["lang"] == "en"
    title = "Activate Windows" if en else "Активировать Windows"

    if getattr(sys, "frozen", False):
        app_dir = os.path.dirname(sys.executable)
    else:
        app_dir = os.path.dirname(os.path.abspath(__file__))

    cmd_path = os.path.join(app_dir, "Windows.cmd")
    if not os.path.isfile(cmd_path):
        QMessageBox.warning(
            window, title,
            "Windows.cmd not found in the program folder." if en
            else "Файл Windows.cmd не найден в папке с программой."
        )
        return

    text = "Activate Windows?" if en else "Активировать Windows?"
    if not ask(window, title, text):
        return

    try:
        subprocess.Popen(
            ["cmd.exe", "/c", "call Windows.cmd"],
            cwd=app_dir,
            creationflags=subprocess.CREATE_NEW_CONSOLE
        )
        window._set_status(
            "Windows.cmd запущен. Следуйте инструкциям в окне консоли."
            if not en else "Windows.cmd is running. Follow the console prompts."
        )
    except Exception as exc:
        window._set_status(
            f"Не удалось запустить Windows.cmd: {exc}" if not en
            else f"Could not start Windows.cmd: {exc}"
        )
        QMessageBox.warning(window, title, str(exc))


def install(window, app):
    window.config = load_config()
    window.app_module = app
    window.update_page.set_language(window.config["lang"] == "en")
    for card in window.cards:
        guard(window, app, card)
    if not os.path.exists(ORIGINAL):
        try:
            save(ORIGINAL, states(window))
        except OSError:
            pass

    bar = window.menuBar()
    bar.setStyleSheet(
        "QMenuBar{background:#202020;} QMenuBar::item{padding:6px 12px;}"
        "QMenuBar::item:selected{background:#383838;} QMenu{background:#2b2b2b;"
        "border:1px solid #454545;} QMenu::item{padding:7px 28px;}"
        "QMenu::item:selected{background:#404040;}")

    def menu(title, *entries):
        m = bar.addMenu(title)
        for entry in entries:
            if entry is None:
                m.addSeparator()
            else:
                m.addAction(entry[0]).triggered.connect(lambda _=False, f=entry[1]: f())

    def off(title, args, warning=""):
        return title, lambda: power(window, title, args, warning)

    def run(*command):
        return lambda: os.startfile(command[0], *command[1:])

    lost = "Несохранённые данные будут потеряны."
    menu("Питание",
         off("Завершить работу", ["/s"]),
         off("Перезагрузить", ["/r"]),
         off("Перезагрузить в среду восстановления (WinRE)", ["/r", "/o"]),
         off("Перезагрузить в BIOS/UEFI", ["/r", "/fw"], "Работает только на UEFI."),
         None,
         off("Экстренное завершение работы", ["/s", "/f"], lost),
         off("Экстренная перезагрузка", ["/r", "/f"], lost))
    menu("Восстановление",
         ("Создать точку восстановления", lambda: restore_point(window, app)),
         ("Восстановление системы...", run("rstrui.exe")),
         None,
         ("Вернуть переключатели как при первом запуске",
          lambda: load_profile(window, ORIGINAL)),
         ("Сохранить профиль...", lambda: export_profile(window)),
         ("Загрузить профиль...", lambda: import_profile(window)))
    menu("Инструменты",
         ("Активировать Windows", lambda: activate_windows(window)),
         None,
         ("Автозагрузка...", lambda: startup(window)),
         ("Очистить временные файлы...", lambda: cleanup(window)),
         None,
         ("Диспетчер задач", run("taskmgr.exe")),
         ("Диспетчер устройств", run("devmgmt.msc")),
         ("Службы", run("services.msc")),
         ("Параметры меню «Пуск»", run("ms-settings:personalization-start")))
    settings_page(window)
    add_options(window)
    harden_defender(window, app)


def main() -> None:
    set_app_user_model_id(APP_USER_MODEL_ID)
    QApplication.setAttribute(Qt.AA_EnableHighDpiScaling, True)
    QApplication.setAttribute(Qt.AA_UseHighDpiPixmaps, True)

    app = QApplication(sys.argv)
    app_icon = load_app_icon()
    if not app_icon.isNull():
        app.setWindowIcon(app_icon)

    app.setStyleSheet(DARK_STYLESHEET)
    patch(sys.modules[__name__])
    window = WindowsTweakerWindow(app_icon)
    window.show()
    sys.exit(app.exec_())


if __name__ == "__main__":
    main()
