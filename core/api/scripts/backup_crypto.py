"""Streaming encryption for the separate, mounted backup store."""

import hashlib
import os
import re
import subprocess
from contextlib import contextmanager
from pathlib import Path

from cryptography.exceptions import InvalidTag
from cryptography.hazmat.primitives.ciphers import Cipher, algorithms, modes
from cryptography.hazmat.primitives.ciphers.aead import AESGCM

MAGIC = b"MDHAPS-AES256GCM-1\n"
EXTENSION = ".enc"
CHUNK = 1024 * 1024


@contextmanager
def private_file(path: Path):
    """Restrict access before writing the first byte, even for a custom --dir."""
    fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL | getattr(os, "O_BINARY", 0), 0o600)
    try:
        with os.fdopen(fd, "wb") as stream:
            if os.name == "nt":
                identity = subprocess.run(["whoami.exe", "/user", "/fo", "csv", "/nh"],
                                          capture_output=True)
                sid = re.search(rb"S-1-[0-9-]+", identity.stdout)
                if not sid or subprocess.run(
                    ["icacls.exe", str(path), "/inheritance:r", "/grant:r",
                     f"*{sid[0].decode('ascii')}:F", "*S-1-5-32-544:F", "*S-1-5-18:F"],
                    capture_output=True,
                ).returncode:
                    raise OSError("Cannot restrict access to the local file")
            yield stream
            stream.flush()
            os.fsync(stream.fileno())
    except BaseException:
        path.unlink(missing_ok=True)
        raise


def keygen(path: Path) -> None:
    with private_file(path) as stream:
        stream.write(AESGCM.generate_key(bit_length=256))


def read_key(path: Path) -> bytes:
    if not path.is_file() or path.stat().st_size != 32:
        raise ValueError("Expected a 32-byte backup key file created by keygen")
    if os.name != "nt" and path.stat().st_mode & 0o077:
        raise ValueError("The backup key must be private (chmod 600)")
    return path.read_bytes()


def encrypt(source: Path, target: Path, key: bytes) -> str:
    nonce = os.urandom(12)
    ctx = Cipher(algorithms.AES(key), modes.GCM(nonce)).encryptor()
    ctx.authenticate_additional_data(MAGIC)
    digest = hashlib.sha256()
    with source.open("rb") as src, target.open("xb") as dst:
        dst.write(MAGIC + nonce)
        while block := src.read(CHUNK):
            digest.update(block)
            dst.write(ctx.update(block))
        dst.write(ctx.finalize())
        dst.write(ctx.tag)
        dst.flush()
        os.fsync(dst.fileno())
    return digest.hexdigest()


def decrypt(source: Path, target: Path, key: bytes) -> str:
    """Only return a readable plaintext archive after authentication."""
    digest = hashlib.sha256()
    with source.open("rb") as src, private_file(target) as dst:
        if src.read(len(MAGIC)) != MAGIC:
            raise ValueError("Unrecognized encrypted backup")
        nonce = src.read(12)
        remaining = os.fstat(src.fileno()).st_size - len(MAGIC) - 12 - 16
        if remaining <= 0:
            raise ValueError("Truncated encrypted backup")
        ctx = Cipher(algorithms.AES(key), modes.GCM(nonce)).decryptor()
        ctx.authenticate_additional_data(MAGIC)
        while remaining:
            block = src.read(min(CHUNK, remaining))
            if not block:
                raise ValueError("Truncated encrypted backup")
            remaining -= len(block)
            plain = ctx.update(block)
            dst.write(plain)
            digest.update(plain)
        try:
            dst.write(ctx.finalize_with_tag(src.read(16)))
        except InvalidTag as exc:
            raise ValueError("Backup authentication failed (wrong key or damaged copy)") from exc
    return digest.hexdigest()
