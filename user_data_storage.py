from __future__ import annotations

import json
from pathlib import Path


class Credentials:
    def __init__(self, username: str, password: str, is_admin: bool = False):
        self.username = username
        self.password = password
        self.is_admin = is_admin

    def to_dict(self) -> dict:
        return {
            "username": self.username,
            "password": self.password,
            "is_admin": self.is_admin,
        }


def read_credentials(file_path: Path) -> dict[str, Credentials]:
    try:
        with file_path.open("r", encoding="utf-8") as file:
            data = json.load(file)
            return {key: Credentials(**value) for key, value in data.items()}
    except (FileNotFoundError, json.JSONDecodeError):
        return {}


def write_credentials(file_path: Path, credentials_dict: dict[str, Credentials]) -> None:
    file_path.parent.mkdir(parents=True, exist_ok=True)
    data = {key: value.to_dict() for key, value in credentials_dict.items()}
    with file_path.open("w", encoding="utf-8") as file:
        json.dump(data, file, ensure_ascii=False, indent=4)


storage_folder = Path("tmp_data")
storage_file = storage_folder / "user_credentials.json"
storage_folder.mkdir(parents=True, exist_ok=True)

credentials = read_credentials(storage_file)

if not credentials:
    credentials["admin"] = Credentials("admin", "admin123", True)
    write_credentials(storage_file, credentials)
