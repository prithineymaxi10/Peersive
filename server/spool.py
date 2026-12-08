"""A small encrypted holding file for time counted while Peersive is still locked."""
from __future__ import annotations

import base64
import json
import logging
import os

from cryptography.exceptions import InvalidTag
from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives.asymmetric.x25519 import X25519PrivateKey, X25519PublicKey
from cryptography.hazmat.primitives.ciphers.aead import AESGCM
from cryptography.hazmat.primitives.kdf.hkdf import HKDF
from cryptography.hazmat.primitives.serialization import Encoding, PublicFormat

from . import config

log = logging.getLogger("peersive.spool")
MAX_BYTES = 8 * 1024 * 1024
AAD = b"peersive:spool:v1"


def _paths():
    return config.DATA_DIR / "spool.pub", config.DATA_DIR / "spool.dat", config.DATA_DIR / "spool.draining"


def _private(data_key: bytes) -> X25519PrivateKey:
    seed = HKDF(algorithm=hashes.SHA256(), length=32, salt=None, info=b"peersive:spool:key").derive(data_key)
    return X25519PrivateKey.from_private_bytes(seed)


def _raw_public(priv: X25519PrivateKey) -> bytes:
    return priv.public_key().public_bytes(Encoding.Raw, PublicFormat.Raw)


def ensure_key(data_key: bytes) -> None:
    """Called once the data is unlocked: publish the matching public key so later locked periods can be sealed."""
    pub_path, _, _ = _paths()
    pub = _raw_public(_private(data_key))
    try:
        if pub_path.exists() and pub_path.read_bytes() == pub:
            return
        pub_path.parent.mkdir(parents=True, exist_ok=True)
        pub_path.write_bytes(pub)
    except OSError as e:
        log.warning("could not write the spool key: %s", e)


def available() -> bool:
    return _paths()[0].exists()


def _kdf(shared: bytes, eph_pub: bytes, pub: bytes) -> bytes:
    return HKDF(algorithm=hashes.SHA256(), length=32, salt=eph_pub + pub, info=AAD).derive(shared)


def append(record: dict) -> bool:
    """Seal one finished stretch of activity and add it to the file. Returns False when it could not be saved."""
    pub_path, dat_path, _ = _paths()
    try:
        pub = pub_path.read_bytes()
        if dat_path.exists() and dat_path.stat().st_size > MAX_BYTES:
            return False
        eph = X25519PrivateKey.generate()
        eph_pub = _raw_public(eph)
        key = _kdf(eph.exchange(X25519PublicKey.from_public_bytes(pub)), eph_pub, pub)
        nonce = os.urandom(12)
        blob = eph_pub + nonce + AESGCM(key).encrypt(nonce, json.dumps(record, separators=(",", ":")).encode(), AAD)
        fresh = not dat_path.exists()
        with open(dat_path, "ab") as f:
            f.write(base64.b64encode(blob) + b"\n")
        if fresh:
            try:
                os.chmod(dat_path, 0o600)
            except OSError:
                pass
        return True
    except (OSError, ValueError) as e:
        log.warning("could not add to the spool: %s", e)
        return False


def read_all(data_key: bytes) -> tuple[list[dict], list]:
    """Open everything that was sealed while locked. Returns (records, files to delete once they are safely filed)."""
    _, dat_path, drain_path = _paths()
    if dat_path.exists():
        try:
            if drain_path.exists():
                drain_path.write_bytes(drain_path.read_bytes() + dat_path.read_bytes())
                dat_path.unlink()
            else:
                os.replace(dat_path, drain_path)
        except OSError as e:
            log.warning("could not read the spool: %s", e)
    if not drain_path.exists():
        return [], []
    priv = _private(data_key)
    pub = _raw_public(priv)
    out = []
    bad = 0
    try:
        lines = drain_path.read_bytes().splitlines()
    except OSError:
        return [], []
    for line in lines:
        try:
            blob = base64.b64decode(line)
            eph_pub, nonce, ct = blob[:32], blob[32:44], blob[44:]
            key = _kdf(priv.exchange(X25519PublicKey.from_public_bytes(eph_pub)), eph_pub, pub)
            out.append(json.loads(AESGCM(key).decrypt(nonce, ct, AAD)))
        except (InvalidTag, ValueError, KeyError):
            bad += 1
    if bad:
        log.warning("%d spooled entries could not be opened and were skipped", bad)
    return out, [drain_path]


def discard(files: list) -> None:
    for f in files:
        try:
            f.unlink()
        except OSError:
            pass
