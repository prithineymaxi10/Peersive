"""Sign-in and encryption at rest."""
from __future__ import annotations

import base64
import hashlib
import hmac
import json
import os
import re
import secrets
import tempfile
import threading
import time
import unicodedata
from pathlib import Path

from cryptography.exceptions import InvalidTag
from cryptography.hazmat.primitives.ciphers.aead import AESGCM

from . import config, db

FILE_VERSION = 1
SCRYPT = {"n": 2 ** 15, "r": 8, "p": 1}
COOKIE = "peersive_session"
MAX_FAILS_BEFORE_DELAY = 5
COMMON = {"password", "password1", "12345678", "123456789", "1234567890", "qwertyuiop", "qwerty123", "iloveyou", "11111111", "00000000", "abcd1234", "letmein1", "welcome1", "peersive", "peersive1"}

_lock = threading.RLock()
_sessions: dict[str, dict] = {}
_fails = 0
_locked_until = 0.0
_unlock_hooks: list = []
_idle_cache = {"at": 0.0, "minutes": 60}


class AuthError(Exception):
    def __init__(self, message: str, status: int = 400, retry_after: int | None = None):
        super().__init__(message)
        self.message, self.status, self.retry_after = message, status, retry_after


def auth_path() -> Path:
    return config.DATA_DIR / "auth.json"


def configured() -> bool:
    return auth_path().exists()


def _b64(b: bytes) -> str:
    return base64.b64encode(b).decode("ascii")


def _unb64(s: str) -> bytes:
    return base64.b64decode(s.encode("ascii"))


def _norm_secret(s: str) -> bytes:
    return unicodedata.normalize("NFKC", s).encode("utf-8")


def _norm_user(u: str) -> str:
    return unicodedata.normalize("NFKC", u).strip().casefold()


def _kdf(secret: bytes, salt: bytes, params: dict) -> bytes:
    n, r, p = params["n"], params["r"], params["p"]
    return hashlib.scrypt(secret, salt=salt, n=n, r=r, p=p, maxmem=256 * n * r, dklen=32)


def _wrap(kek: bytes, dek: bytes, aad: bytes) -> dict:
    nonce = secrets.token_bytes(12)
    return {"nonce": _b64(nonce), "ct": _b64(AESGCM(kek).encrypt(nonce, dek, aad))}


def _unwrap(kek: bytes, blob: dict, aad: bytes) -> bytes:
    return AESGCM(kek).decrypt(_unb64(blob["nonce"]), _unb64(blob["ct"]), aad)


def _aad(username_norm: str) -> bytes:
    return b"peersive:v1:user:" + username_norm.encode("utf-8")


RECOVERY_AAD = b"peersive:v1:recovery"


def new_recovery_code() -> str:
    raw = base64.b32encode(secrets.token_bytes(15)).decode("ascii")
    return "-".join(raw[i:i + 4] for i in range(0, 24, 4))


def _norm_recovery(code: str) -> bytes:
    return re.sub(r"[^A-Z2-7]", "", (code or "").upper()).encode("ascii")


def _read() -> dict:
    return json.loads(auth_path().read_text(encoding="utf-8"))


def _write(data: dict) -> None:
    config.ensure_dirs()
    tmp = auth_path().with_suffix(".tmp")
    tmp.write_text(json.dumps(data, indent=1), encoding="utf-8")
    try:
        os.chmod(tmp, 0o600)
    except OSError:
        pass
    os.replace(tmp, auth_path())


def check_username(u: str) -> str:
    u = unicodedata.normalize("NFKC", u or "").strip()
    if not 3 <= len(u) <= 32:
        raise AuthError("Pick a username of 3 to 32 characters.")
    if not re.fullmatch(r"[\w][\w .@\-]*[\w]", u):
        raise AuthError("Use letters, numbers, spaces and . _ - @ in your username.")
    return u


def check_password(pw: str, username: str = "") -> None:
    if not isinstance(pw, str) or len(pw) < 8:
        raise AuthError("Use at least 8 characters for the password.")
    if len(pw) > 256:
        raise AuthError("That password is too long (256 characters at most).")
    if pw.casefold() in COMMON or (username and pw.casefold() == username.casefold()):
        raise AuthError("That password is too easy to guess. Pick something less common.")
    if len(set(pw)) < 4:
        raise AuthError("Mix in more different characters.")


def strength(pw: str) -> int:
    """0..4, used only for the on-screen meter."""
    score = 0
    classes = sum(bool(re.search(p, pw)) for p in (r"[a-z]", r"[A-Z]", r"\d", r"[^\w\s]"))
    score += 1 if len(pw) >= 8 else 0
    score += 1 if len(pw) >= 12 else 0
    score += 1 if classes >= 3 else 0
    score += 1 if len(pw) >= 16 and classes >= 2 else 0
    return min(score, 4)


def _check_not_locked_out() -> None:
    wait = _locked_until - time.time()
    if wait > 0:
        raise AuthError(f"Too many attempts. Try again in {int(wait) + 1} seconds.", 429, int(wait) + 1)


def _fail() -> None:
    global _fails, _locked_until
    with _lock:
        _fails += 1
        if _fails >= MAX_FAILS_BEFORE_DELAY:
            _locked_until = time.time() + min(5 * 2 ** (_fails - MAX_FAILS_BEFORE_DELAY), 300)


def _ok() -> None:
    global _fails, _locked_until
    with _lock:
        _fails, _locked_until = 0, 0.0


def on_unlock(fn) -> None:
    _unlock_hooks.append(fn)


def _open(dek: bytes) -> None:
    """Put the data key in memory (this is what 'unlocked' means) and start whatever needs the database."""
    first = not db.is_unlocked()
    db.set_key(dek.hex())
    if first:
        for fn in list(_unlock_hooks):
            fn()


def data_key() -> bytes:
    if not db.is_unlocked():
        raise db.Locked("Locked")
    return bytes.fromhex(db._key)


def _file_key() -> bytes:
    """Sub-key for uploaded pictures, so the same key is never used for two different jobs."""
    return hmac.new(data_key(), b"peersive:uploads", hashlib.sha256).digest()


def status(token: str | None = None) -> dict:
    s = session(token)
    return {"configured": configured(), "unlocked": db.is_unlocked(), "signed_in": bool(s), "username": s["username"] if s else None,
            "encryption": db.ENCRYPTION, "version": config.VERSION,
            "retry_after": max(0, int(_locked_until - time.time()) + 1) if _locked_until > time.time() else 0,
            "idle_minutes": idle_minutes() if s else None}


def create_account(username: str, password: str) -> dict:
    """First run: make the data key, wrap it twice (password, recovery key), encrypt any existing data, and unlock."""
    if configured():
        raise AuthError("An account already exists. Sign in instead.", 409)
    if not db.ENCRYPTION:
        raise AuthError("The encryption library (sqlcipher3) is missing, so Peersive will not store your data unprotected. Run: pip install sqlcipher3", 500)
    username = check_username(username)
    check_password(password, username)
    un = _norm_user(username)
    dek = secrets.token_bytes(32)
    code = new_recovery_code()
    salt_p, salt_r = secrets.token_bytes(16), secrets.token_bytes(16)
    data = {"v": FILE_VERSION, "username": username, "created": time.strftime("%Y-%m-%dT%H:%M:%S"),
            "kdf": {"alg": "scrypt", **SCRYPT},
            "password": {"salt": _b64(salt_p), **_wrap(_kdf(_norm_secret(password), salt_p, SCRYPT), dek, _aad(un))},
            "recovery": {"salt": _b64(salt_r), **_wrap(_kdf(_norm_recovery(code), salt_r, SCRYPT), dek, RECOVERY_AAD)}}
    config.ensure_dirs()
    kind = db.file_kind()
    if kind == "encrypted":
        os.replace(config.DB_PATH, config.DB_PATH.with_name(f"peersive.orphaned-{int(time.time())}.db"))
        for ext in ("-wal", "-shm"):
            Path(str(config.DB_PATH) + ext).unlink(missing_ok=True)
    elif kind == "plain":
        db.encrypt_plain_database(dek.hex())
    _encrypt_old_uploads(dek)
    _write(data)
    _open(dek)
    return {"recovery_code": code, "username": username, "migrated": kind == "plain"}


def _login_check(username: str, password: str) -> tuple[bytes, dict]:
    _check_not_locked_out()
    if not configured():
        raise AuthError("No account yet.", 404)
    data = _read()
    try:
        salt = _unb64(data["password"]["salt"])
        dek = _unwrap(_kdf(_norm_secret(password or ""), salt, data["kdf"]), data["password"], _aad(_norm_user(username or "")))
    except (InvalidTag, KeyError, ValueError):
        _fail()
        raise AuthError("That username and password do not match.", 401)
    _ok()
    return dek, data


def login(username: str, password: str) -> tuple[str, dict]:
    dek, data = _login_check(username, password)
    _open(dek)
    tok = new_session(data["username"])
    return tok, status(tok)


def recover(recovery_code: str, new_password: str) -> tuple[str, dict]:
    """Forgot the password: the recovery key unwraps the data key, which is then wrapped again by the new password."""
    _check_not_locked_out()
    if not configured():
        raise AuthError("No account yet.", 404)
    data = _read()
    check_password(new_password, data["username"])
    try:
        dek = _unwrap(_kdf(_norm_recovery(recovery_code), _unb64(data["recovery"]["salt"]), data["kdf"]), data["recovery"], RECOVERY_AAD)
    except (InvalidTag, KeyError, ValueError):
        _fail()
        raise AuthError("That recovery key is not right. Check it and try again.", 401)
    _ok()
    _rewrap_password(data, dek, new_password)
    _open(dek)
    tok = new_session(data["username"])
    return tok, status(tok)


def _rewrap_password(data: dict, dek: bytes, password: str) -> None:
    salt = secrets.token_bytes(16)
    data["password"] = {"salt": _b64(salt), **_wrap(_kdf(_norm_secret(password), salt, data["kdf"]), dek, _aad(_norm_user(data["username"])))}
    _write(data)


def change_password(current: str, new: str) -> None:
    dek, data = _login_check(_read()["username"], current)
    check_password(new, data["username"])
    _rewrap_password(data, dek, new)


def new_recovery_key(password: str) -> str:
    dek, data = _login_check(_read()["username"], password)
    code = new_recovery_code()
    salt = secrets.token_bytes(16)
    data["recovery"] = {"salt": _b64(salt), **_wrap(_kdf(_norm_recovery(code), salt, data["kdf"]), dek, RECOVERY_AAD)}
    _write(data)
    return code


def idle_minutes() -> int:
    now = time.time()
    if now - _idle_cache["at"] > 20 and db.is_unlocked():
        try:
            _idle_cache.update(at=now, minutes=int(db.get_setting("auto_lock_minutes", 60) or 0))
        except Exception:
            pass
    return _idle_cache["minutes"]


def new_session(username: str) -> str:
    tok = secrets.token_urlsafe(32)
    now = time.time()
    with _lock:
        _sessions[tok] = {"username": username, "created": now, "active": now}
    return tok


def session(token: str | None, touch: bool = False) -> dict | None:
    if not token or not db.is_unlocked():
        return None
    with _lock:
        s = _sessions.get(token)
        if not s:
            return None
        minutes = idle_minutes()
        if minutes and time.time() - s["active"] > minutes * 60:
            _sessions.pop(token, None)
            return None
        if touch:
            s["active"] = time.time()
        return s


def end_session(token: str | None) -> None:
    with _lock:
        _sessions.pop(token or "", None)


def end_all_sessions() -> None:
    with _lock:
        _sessions.clear()


def _upload_file(name: str) -> Path:
    return config.UPLOAD_DIR / (os.path.basename(name) + ".enc")


def save_upload(name: str, data: bytes) -> None:
    nonce = secrets.token_bytes(12)
    blob = nonce + AESGCM(_file_key()).encrypt(nonce, data, name.encode())
    _upload_file(name).write_bytes(blob)


def read_upload(name: str) -> bytes | None:
    f = _upload_file(name)
    if not f.exists() or not db.is_unlocked():
        return None
    blob = f.read_bytes()
    try:
        return AESGCM(_file_key()).decrypt(blob[:12], blob[12:], os.path.basename(name).encode())
    except InvalidTag:
        return None


def delete_upload(url_or_name: str) -> None:
    if url_or_name:
        db.shred(_upload_file(os.path.basename(url_or_name)))


def _encrypt_old_uploads(dek: bytes) -> None:
    """Pictures saved by older versions were plain files; encrypt them the first time the account is made."""
    if not config.UPLOAD_DIR.exists():
        return
    key = hmac.new(dek, b"peersive:uploads", hashlib.sha256).digest()
    for p in config.UPLOAD_DIR.iterdir():
        if p.is_file() and not p.name.endswith(".enc"):
            nonce = secrets.token_bytes(12)
            (config.UPLOAD_DIR / (p.name + ".enc")).write_bytes(nonce + AESGCM(key).encrypt(nonce, p.read_bytes(), p.name.encode()))
            db.shred(p)


_plain_dir: Path | None = None


def plain_upload_path(name: str) -> str:
    """The pop-up window is a separate process that needs a real file, so a short-lived decrypted copy goes in a private temp folder."""
    global _plain_dir
    data = read_upload(name)
    if data is None:
        return ""
    if _plain_dir is None:
        _plain_dir = Path(tempfile.mkdtemp(prefix="peersive-"))
        try:
            os.chmod(_plain_dir, 0o700)
        except OSError:
            pass
        import atexit
        atexit.register(_cleanup_plain)
    p = _plain_dir / os.path.basename(name)
    if not p.exists():
        p.write_bytes(data)
    return str(p)


def _cleanup_plain() -> None:
    if _plain_dir and _plain_dir.exists():
        for f in _plain_dir.iterdir():
            db.shred(f)
        try:
            _plain_dir.rmdir()
        except OSError:
            pass


def reset_for_tests() -> None:
    """Forget the key and every session (used by tests only)."""
    global _fails, _locked_until
    db.clear_key()
    end_all_sessions()
    _fails, _locked_until = 0, 0.0
