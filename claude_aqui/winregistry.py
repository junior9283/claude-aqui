"""Acesso mínimo ao registro do Windows (HKCU). O dublê dos testes fica em tests/conftest.py."""
from __future__ import annotations

CLASSES_ROOT = r"Software\Classes"


class WinRegistry:
    """Chaves em HKEY_CURRENT_USER\\<root>: não precisa de administrador."""

    def __init__(self, root: str = CLASSES_ROOT):
        import winreg  # só existe no Windows

        self._winreg = winreg
        self.root = root

    def _path(self, key: str) -> str:
        return f"{self.root}\\{key}"

    def display(self, key: str) -> str:
        return f"HKEY_CURRENT_USER\\{self._path(key)}"

    def exists(self, key: str) -> bool:
        try:
            self._winreg.CloseKey(self._winreg.OpenKey(self._winreg.HKEY_CURRENT_USER, self._path(key)))
            return True
        except OSError:
            return False

    def get(self, key: str, name: str) -> str | None:
        """Valor de texto (name="" é o padrão); None se a chave ou o valor faltar."""
        try:
            with self._winreg.OpenKey(self._winreg.HKEY_CURRENT_USER, self._path(key)) as k:
                value, _type = self._winreg.QueryValueEx(k, name)
        except OSError:
            return None
        return value if isinstance(value, str) else None

    def set(self, key: str, name: str, value: str) -> None:
        with self._winreg.CreateKeyEx(self._winreg.HKEY_CURRENT_USER, self._path(key), 0,
                                      self._winreg.KEY_WRITE) as k:
            self._winreg.SetValueEx(k, name, 0, self._winreg.REG_SZ, value)

    def delete_tree(self, key: str) -> None:
        """Apaga a chave e as subchaves; ausente não é erro."""
        winreg = self._winreg
        try:
            k = winreg.OpenKey(winreg.HKEY_CURRENT_USER, self._path(key), 0,
                               winreg.KEY_READ | winreg.KEY_WRITE)
        except FileNotFoundError:
            return
        with k:
            while True:
                try:
                    child = winreg.EnumKey(k, 0)
                except OSError:
                    break
                self.delete_tree(f"{key}\\{child}")
        winreg.DeleteKey(winreg.HKEY_CURRENT_USER, self._path(key))

