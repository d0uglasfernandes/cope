"""Baixa offsets atuais do cs2-dumper (repositório público a2x/cs2-dumper) para offsets.json.

Rodar após cada patch do CS2:
    .venv/Scripts/python update_offsets.py
"""
import json
from pathlib import Path

import requests

BASE = "https://raw.githubusercontent.com/a2x/cs2-dumper/main/output/"


def get(name):
    r = requests.get(BASE + name, timeout=30)
    r.raise_for_status()
    return r.json()


def main():
    data = {
        "info": get("info.json"),
        "offsets": get("offsets.json"),
        "client_dll": get("client_dll.json")["client.dll"]["classes"],
    }
    Path(__file__).with_name("offsets.json").write_text(json.dumps(data, indent=1), encoding="utf-8")
    print(f"offsets.json atualizado — build {data['info']['build_number']} ({data['info']['timestamp'][:10]})")


if __name__ == "__main__":
    main()
