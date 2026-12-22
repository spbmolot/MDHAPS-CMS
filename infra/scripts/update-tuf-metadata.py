#!/usr/bin/env python3
"""
Update TUF Metadata для MDHAPS Plugin Registry
Добавление новых плагинов в TUF targets
"""

import argparse
import json
import hashlib
from pathlib import Path
from datetime import datetime, timedelta
from typing import Dict, Any


def calculate_hashes(file_path: Path) -> Dict[str, str]:
    """Вычисление хешей файла"""
    hashes = {}

    # SHA256
    sha256_hash = hashlib.sha256()
    with open(file_path, "rb") as f:
        for byte_block in iter(lambda: f.read(4096), b""):
            sha256_hash.update(byte_block)
    hashes['sha256'] = sha256_hash.hexdigest()

    # SHA512
    sha512_hash = hashlib.sha512()
    with open(file_path, "rb") as f:
        for byte_block in iter(lambda: f.read(4096), b""):
            sha512_hash.update(byte_block)
    hashes['sha512'] = sha512_hash.hexdigest()

    return hashes


def update_targets(
    tuf_repo: Path,
    plugin_name: str,
    version: str,
    artifacts_dir: Path
) -> bool:
    """
    Обновление targets.json с новым плагином

    Args:
        tuf_repo: Путь к TUF репозиторию
        plugin_name: Имя плагина
        version: Версия плагина
        artifacts_dir: Директория с артефактами

    Returns:
        bool: Success
    """
    targets_path = tuf_repo / "metadata" / "targets.json"

    # Загружаем текущие targets
    if targets_path.exists():
        with open(targets_path, 'r') as f:
            targets_data = json.load(f)
    else:
        targets_data = {
            "signatures": [],
            "signed": {
                "_type": "targets",
                "spec_version": "1.0.0",
                "version": 1,
                "expires": (datetime.utcnow() + timedelta(days=365)).isoformat() + "Z",
                "targets": {}
            }
        }

    # Обрабатываем артефакты
    for artifact in artifacts_dir.glob("*.whl"):
        target_key = f"plugins/{plugin_name}/{version}/{artifact.name}"

        # Вычисляем хеши
        hashes = calculate_hashes(artifact)

        # Читаем signature manifest
        manifest_path = artifacts_dir / "signature-manifest.json"
        if manifest_path.exists():
            with open(manifest_path, 'r') as f:
                manifest = json.load(f)
        else:
            manifest = {}

        # Добавляем target
        targets_data["signed"]["targets"][target_key] = {
            "length": artifact.stat().st_size,
            "hashes": hashes,
            "custom": {
                "plugin_name": plugin_name,
                "version": version,
                "artifact_type": "wheel",
                "signature_manifest": manifest,
                "added": datetime.utcnow().isoformat() + "Z"
            }
        }

        print(f"✅ Added target: {target_key}")

    # Инкрементируем версию
    targets_data["signed"]["version"] += 1

    # Сохраняем
    targets_path.parent.mkdir(parents=True, exist_ok=True)
    with open(targets_path, 'w') as f:
        json.dump(targets_data, f, indent=2)

    print(f"✅ Updated targets.json (version {targets_data['signed']['version']})")

    return True


def update_snapshot(tuf_repo: Path) -> bool:
    """Обновление snapshot.json"""
    snapshot_path = tuf_repo / "metadata" / "snapshot.json"
    targets_path = tuf_repo / "metadata" / "targets.json"

    # Загружаем targets для получения версии
    with open(targets_path, 'r') as f:
        targets_data = json.load(f)

    targets_version = targets_data["signed"]["version"]

    # Вычисляем хеш targets.json
    hashes = calculate_hashes(targets_path)

    snapshot_data = {
        "signatures": [],
        "signed": {
            "_type": "snapshot",
            "spec_version": "1.0.0",
            "version": 1,
            "expires": (datetime.utcnow() + timedelta(days=7)).isoformat() + "Z",
            "meta": {
                "targets.json": {
                    "version": targets_version,
                    "hashes": hashes,
                    "length": targets_path.stat().st_size
                }
            }
        }
    }

    # Инкрементируем версию если файл существует
    if snapshot_path.exists():
        with open(snapshot_path, 'r') as f:
            old_snapshot = json.load(f)
        snapshot_data["signed"]["version"] = old_snapshot["signed"]["version"] + 1

    with open(snapshot_path, 'w') as f:
        json.dump(snapshot_data, f, indent=2)

    print(f"✅ Updated snapshot.json (version {snapshot_data['signed']['version']})")

    return True


def update_timestamp(tuf_repo: Path) -> bool:
    """Обновление timestamp.json"""
    timestamp_path = tuf_repo / "metadata" / "timestamp.json"
    snapshot_path = tuf_repo / "metadata" / "snapshot.json"

    # Загружаем snapshot для получения версии
    with open(snapshot_path, 'r') as f:
        snapshot_data = json.load(f)

    snapshot_version = snapshot_data["signed"]["version"]

    # Вычисляем хеш snapshot.json
    hashes = calculate_hashes(snapshot_path)

    timestamp_data = {
        "signatures": [],
        "signed": {
            "_type": "timestamp",
            "spec_version": "1.0.0",
            "version": 1,
            "expires": (datetime.utcnow() + timedelta(days=1)).isoformat() + "Z",
            "meta": {
                "snapshot.json": {
                    "version": snapshot_version,
                    "hashes": hashes,
                    "length": snapshot_path.stat().st_size
                }
            }
        }
    }

    # Инкрементируем версию если файл существует
    if timestamp_path.exists():
        with open(timestamp_path, 'r') as f:
            old_timestamp = json.load(f)
        timestamp_data["signed"]["version"] = old_timestamp["signed"]["version"] + 1

    with open(timestamp_path, 'w') as f:
        json.dump(timestamp_data, f, indent=2)

    print(f"✅ Updated timestamp.json (version {timestamp_data['signed']['version']})")

    return True


def main():
    parser = argparse.ArgumentParser(
        description="Update TUF metadata for MDHAPS plugin registry"
    )
    parser.add_argument(
        "--plugin",
        required=True,
        help="Plugin name"
    )
    parser.add_argument(
        "--version",
        required=True,
        help="Plugin version"
    )
    parser.add_argument(
        "--artifacts",
        type=Path,
        required=True,
        help="Directory containing plugin artifacts"
    )
    parser.add_argument(
        "--tuf-repo",
        type=Path,
        required=True,
        help="Path to TUF repository"
    )

    args = parser.parse_args()

    print("=" * 60)
    print("TUF Metadata Update")
    print("=" * 60)
    print(f"Plugin: {args.plugin}")
    print(f"Version: {args.version}")
    print(f"Artifacts: {args.artifacts}")
    print(f"TUF Repo: {args.tuf_repo}")
    print()

    # Проверяем существование артефактов
    if not args.artifacts.exists():
        print(f"❌ Artifacts directory not found: {args.artifacts}")
        return 1

    # Обновляем targets
    if not update_targets(args.tuf_repo, args.plugin, args.version, args.artifacts):
        print("❌ Failed to update targets")
        return 1

    # Обновляем snapshot
    if not update_snapshot(args.tuf_repo):
        print("❌ Failed to update snapshot")
        return 1

    # Обновляем timestamp
    if not update_timestamp(args.tuf_repo):
        print("❌ Failed to update timestamp")
        return 1

    print()
    print("=" * 60)
    print("✅ TUF metadata updated successfully!")
    print("=" * 60)
    print()
    print("Next steps:")
    print("1. Review the changes in the TUF repository")
    print("2. Commit and push to the TUF repository")
    print("3. The updated metadata will be available to clients")

    return 0


if __name__ == "__main__":
    exit(main())
