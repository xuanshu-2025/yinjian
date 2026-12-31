# SPDX-License-Identifier: LicenseRef-Yinjian-Personal-1.0
"""Three local seal slots protected by Windows current-user DPAPI."""
from __future__ import annotations

import ctypes
import os
from pathlib import Path
import tempfile


SLOTS = {"company": "公章", "legal": "法人章", "finance": "财务章"}
CRYPTPROTECT_UI_FORBIDDEN = 0x1


class _Blob(ctypes.Structure):
    _fields_ = [("size", ctypes.c_uint32), ("data", ctypes.c_void_p)]


def _dpapi(data: bytes, *, decrypt: bool) -> bytes:
    """Use current-user scope. Never fall back to writing unprotected data."""
    if os.name != "nt":
        raise OSError("本地印鉴库需要 Windows 用户数据保护功能。")
    crypt32 = ctypes.WinDLL("crypt32.dll", use_last_error=True)
    local_free = ctypes.WinDLL("kernel32.dll").LocalFree
    local_free.argtypes = [ctypes.c_void_p]
    local_free.restype = ctypes.c_void_p
    call = crypt32.CryptUnprotectData if decrypt else crypt32.CryptProtectData
    ptr = ctypes.POINTER(_Blob)
    call.argtypes = [ptr, ctypes.c_void_p, ptr, ctypes.c_void_p, ctypes.c_void_p,
                     ctypes.c_uint32, ptr]
    call.restype = ctypes.c_int
    # The explicit length includes embedded NUL bytes. Keep data alive for the call.
    source = _Blob(len(data), ctypes.cast(ctypes.c_char_p(data), ctypes.c_void_p))
    result = _Blob()
    if not call(ctypes.byref(source), None, None, None, None,
                CRYPTPROTECT_UI_FORBIDDEN, ctypes.byref(result)):
        raise ctypes.WinError(ctypes.get_last_error())
    try:
        return ctypes.string_at(result.data, result.size)
    finally:
        if decrypt:
            ctypes.memset(result.data, 0, result.size)
        local_free(result.data)


class SealStore:
    def __init__(self, root: Path | None = None):
        if root is None:
            local = os.environ.get("LOCALAPPDATA")
            base = Path(local) if local else Path.home() / "AppData" / "Local"
            root = base / "Yinjian" / "seals"
        self.root = Path(root)

    def _path(self, slot: str) -> Path:
        if slot not in SLOTS:
            raise ValueError("请选择公章、法人章或财务章。")
        return self.root / f"{slot}.dpapi"

    @staticmethod
    def _header(slot: str) -> bytes:
        # Bind the encrypted record to the selected slot and format version.
        return b"YJS1:" + slot.encode("ascii") + b"\x00"

    def exists(self, slot: str) -> bool:
        path = self._path(slot)
        try:
            path.stat()
            return True
        except FileNotFoundError:
            return False
        except OSError as exc:
            raise OSError("无法访问印鉴库，请检查当前账户的目录权限。") from exc

    def save(self, slot: str, data: bytes, remove_white: bool) -> None:
        path = self._path(slot)
        if not isinstance(data, bytes) or not data:
            raise ValueError("请先导入有效的印章图片。")
        record = self._header(slot) + bytes([bool(remove_white)]) + data
        try:
            encrypted = _dpapi(record, decrypt=False)
        except OSError as exc:
            raise OSError("Windows 无法保护印章数据，未保存。请检查当前用户账户。") from exc

        temp_path = None
        try:
            self.root.mkdir(parents=True, exist_ok=True)
            with tempfile.NamedTemporaryFile(dir=self.root, delete=False) as tmp:
                temp_path = Path(tmp.name)
                tmp.write(encrypted)
                tmp.flush()
                os.fsync(tmp.fileno())
            os.replace(temp_path, path)
        except OSError as exc:
            if temp_path is not None:
                try:
                    temp_path.unlink(missing_ok=True)
                except OSError:
                    # The original is untouched and the temp file holds ciphertext only.
                    pass
            raise OSError(f"未能保存{SLOTS[slot]}，请检查目录权限和磁盘空间。") from exc

    def load(self, slot: str) -> tuple[bytes, bool]:
        path = self._path(slot)
        try:
            ciphertext = path.read_bytes()
        except FileNotFoundError as exc:
            raise FileNotFoundError(f"尚未保存{SLOTS[slot]}。") from exc
        except OSError as exc:
            raise OSError(f"无法读取{SLOTS[slot]}，请检查文件权限。") from exc
        try:
            record = _dpapi(ciphertext, decrypt=True)
        except OSError as exc:
            raise OSError(f"无法解密{SLOTS[slot]}，请检查 Windows 账户或重新导入印章。") from exc
        header = self._header(slot)
        i = len(header)
        if not record.startswith(header) or len(record) <= i+1 or record[i] not in (0, 1):
            raise OSError(f"{SLOTS[slot]}数据损坏或类型不符，请重新导入。")
        return record[i+1:], bool(record[i])

    def delete(self, slot: str) -> None:
        path = self._path(slot)
        try:
            path.unlink(missing_ok=True)
        except OSError as exc:
            raise OSError(f"无法删除{SLOTS[slot]}，请检查文件权限或占用情况。") from exc
