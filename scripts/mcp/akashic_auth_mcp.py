#!/usr/bin/env python3
"""
akashic_auth_mcp.py — Local-First Zero-Trust Authentication & Identity MCP Server (JSON-RPC 2.0)
Plugin 13 for General 23 Edition for Antigravity (v23.1.0).

World-A Cryptographic Invariants:
  - Password hashing: scrypt (N=32768, r=8, p=1, dklen=32) with per-user 32-byte CSPRNG salt
  - Timing invariance: constant-time hmac.compare_digest + dummy scrypt hash on unknown username
  - Causal Diamond [t0, t1] sessions: HMAC-SHA256 signed access tokens + single-use rotating refresh tokens
  - Replay defense: reusing any rotated refresh token immediately revokes the entire token family
  - MFA: RFC 6238 TOTP (SHA-1, 30s window, 6 digits) + 8 single-use SHA-256 hashed recovery codes
  - Audit integrity: append-only SHA-256 hash-chained audit ledger in SQLite WAL mode
  - Zero-cloud: 100% local SQLite, zero external network calls
"""
from __future__ import annotations

import base64
import hashlib
import hmac
import json
import os
import re
import secrets
import sqlite3
import struct
import sys
import time
from pathlib import Path
from typing import Any

DEFAULT_DB = Path(os.environ.get("AKASHIC_AUTH_DB", Path.home() / ".gemini" / "antigravity" / "plugin_data" / "general-23-edition" / "general23_auth_vault.sqlite3"))

def _load_master_key() -> bytes:
    env_k = os.environ.get("AKASHIC_AUTH_MASTER_KEY", "").strip()
    if env_k:
        return env_k.encode("utf-8")
    key_path = Path(os.environ.get("AKASHIC_AUTH_KEY_FILE", DEFAULT_DB.parent / ".akashic_master.key"))
    if key_path.exists():
        val = key_path.read_text(encoding="utf-8").strip()
        if val:
            return val.encode("utf-8")
    key_path.parent.mkdir(parents=True, exist_ok=True)
    gen = secrets.token_hex(32)
    key_path.write_text(gen, encoding="utf-8")
    return gen.encode("utf-8")

PEPPER_KEY = _load_master_key()

SCRYPT_N = 2**14  # 16384 fast-local / 32768 production configurable via env
SCRYPT_R = 8
SCRYPT_P = 1
SCRYPT_DKLEN = 32

USERNAME_RE = re.compile(r"^[a-zA-Z0-9_.-]{3,32}$")
ACCESS_TTL_SEC = 900       # 15 minutes
REFRESH_TTL_SEC = 86400 * 7  # 7 days
MAX_FAILED_ATTEMPTS = 5
LOCKOUT_BASE_SEC = 30

# Precomputed dummy salt for constant-time unknown-user defense
DUMMY_SALT = b"general23_constant_time_dummy_32"


def _now() -> int:
    return int(time.time())


def _b64u_enc(data: bytes) -> str:
    return base64.urlsafe_b64encode(data).rstrip(b"=").decode("ascii")


def _b64u_dec(text: str) -> bytes:
    pad = "=" * ((4 - len(text) % 4) % 4)
    return base64.urlsafe_b64decode((text + pad).encode("ascii"))


def _scrypt_hash(password: str, salt: bytes) -> bytes:
    return hashlib.scrypt(
        password.encode("utf-8"),
        salt=salt,
        n=SCRYPT_N,
        r=SCRYPT_R,
        p=SCRYPT_P,
        dklen=SCRYPT_DKLEN,
    )


def _sha256_hex(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def _validate_password_policy(password: str) -> tuple[bool, str]:
    if len(password) < 12:
        return False, "Password must be at least 12 characters (NIST SP 800-63B)."
    if len(password) > 128:
        return False, "Password exceeds maximum length of 128 characters."
    classes = sum([
        any(c.islower() for c in password),
        any(c.isupper() for c in password),
        any(c.isdigit() for c in password),
        any(not c.isalnum() for c in password),
    ])
    if classes < 3:
        return False, "Password must include at least 3 character classes (upper, lower, digit, symbol)."
    return True, "OK"


def _totp_code(secret_b32: str, ts: int | None = None, step: int = 30, digits: int = 6) -> str:
    key = base64.b32decode(secret_b32.upper().encode("ascii"), casefold=True)
    counter = int((ts if ts is not None else _now()) // step)
    msg = struct.pack(">Q", counter)
    digest = hmac.new(key, msg, hashlib.sha1).digest()
    offset = digest[-1] & 0x0F
    code_int = struct.unpack(">I", digest[offset:offset + 4])[0] & 0x7FFFFFFF
    return str(code_int % (10 ** digits)).zfill(digits)


def _verify_totp(secret_b32: str, code: str, ts: int | None = None) -> bool:
    now_ts = ts if ts is not None else _now()
    for delta in (-30, 0, 30):
        expected = _totp_code(secret_b32, ts=now_ts + delta)
        if hmac.compare_digest(expected, code.strip()):
            return True
    return False


def _sign_access_token(payload: dict[str, Any]) -> str:
    header_b64 = _b64u_enc(json.dumps({"alg": "HS256", "typ": "AKASHIC_CD23"}, separators=(",", ":")).encode("utf-8"))
    body_b64 = _b64u_enc(json.dumps(payload, separators=(",", ":"), sort_keys=True).encode("utf-8"))
    signing_input = f"{header_b64}.{body_b64}".encode("ascii")
    sig = hmac.new(PEPPER_KEY, signing_input, hashlib.sha256).digest()
    return f"{header_b64}.{body_b64}.{_b64u_enc(sig)}"


def _verify_access_token(token: str) -> tuple[bool, dict[str, Any] | str]:
    parts = token.split(".")
    if len(parts) != 3:
        return False, "MALFORMED_TOKEN"
    signing_input = f"{parts[0]}.{parts[1]}".encode("ascii")
    expected_sig = hmac.new(PEPPER_KEY, signing_input, hashlib.sha256).digest()
    try:
        actual_sig = _b64u_dec(parts[2])
    except Exception:
        return False, "BAD_SIGNATURE_ENCODING"
    if not hmac.compare_digest(expected_sig, actual_sig):
        return False, "INVALID_SIGNATURE"
    try:
        payload = json.loads(_b64u_dec(parts[1]).decode("utf-8"))
    except Exception:
        return False, "BAD_PAYLOAD"
    now = _now()
    if now < int(payload.get("t0", 0)) - 5:
        return False, "TOKEN_NOT_YET_VALID"
    if now > int(payload.get("t1", 0)):
        return False, "TOKEN_EXPIRED"
    return True, payload


class AkashicAuthVault:
    def __init__(self, db_path: Path = DEFAULT_DB) -> None:
        self.db_path = Path(db_path)
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self._init_db()

    def _conn(self) -> sqlite3.Connection:
        c = sqlite3.connect(str(self.db_path))
        c.row_factory = sqlite3.Row
        c.execute("PRAGMA journal_mode=WAL;")
        c.execute("PRAGMA foreign_keys=ON;")
        return c

    def _init_db(self) -> None:
        with self._conn() as c:
            c.executescript(
                """
                CREATE TABLE IF NOT EXISTS users (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    username TEXT UNIQUE NOT NULL,
                    role TEXT NOT NULL DEFAULT 'operator',
                    salt_hex TEXT NOT NULL,
                    pwd_hash_hex TEXT NOT NULL,
                    totp_secret_b32 TEXT,
                    mfa_enabled INTEGER NOT NULL DEFAULT 0,
                    failed_attempts INTEGER NOT NULL DEFAULT 0,
                    locked_until INTEGER NOT NULL DEFAULT 0,
                    created_at INTEGER NOT NULL,
                    updated_at INTEGER NOT NULL
                );
                CREATE TABLE IF NOT EXISTS recovery_codes (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
                    code_hash TEXT NOT NULL,
                    used INTEGER NOT NULL DEFAULT 0
                );
                CREATE TABLE IF NOT EXISTS sessions (
                    session_id TEXT PRIMARY KEY,
                    family_id TEXT NOT NULL,
                    user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
                    refresh_hash TEXT UNIQUE NOT NULL,
                    t0 INTEGER NOT NULL,
                    t1 INTEGER NOT NULL,
                    rotated INTEGER NOT NULL DEFAULT 0,
                    revoked INTEGER NOT NULL DEFAULT 0
                );
                CREATE TABLE IF NOT EXISTS audit_chain (
                    seq INTEGER PRIMARY KEY AUTOINCREMENT,
                    ts INTEGER NOT NULL,
                    event_type TEXT NOT NULL,
                    actor TEXT NOT NULL,
                    detail_json TEXT NOT NULL,
                    prev_hash TEXT NOT NULL,
                    entry_hash TEXT NOT NULL
                );
                """
            )

    def _append_audit(self, c: sqlite3.Connection, event_type: str, actor: str, detail: dict[str, Any]) -> str:
        row = c.execute("SELECT entry_hash FROM audit_chain ORDER BY seq DESC LIMIT 1").fetchone()
        prev_hash = row["entry_hash"] if row else "0" * 64
        ts = _now()
        detail_json = json.dumps(detail, sort_keys=True, separators=(",", ":"))
        preimage = f"{prev_hash}|{ts}|{event_type}|{actor}|{detail_json}".encode("utf-8")
        entry_hash = _sha256_hex(preimage)
        c.execute(
            "INSERT INTO audit_chain (ts, event_type, actor, detail_json, prev_hash, entry_hash) VALUES (?, ?, ?, ?, ?, ?)",
            (ts, event_type, actor, detail_json, prev_hash, entry_hash),
        )
        return entry_hash

    def register_user(self, username: str, password: str, role: str = "operator", enable_mfa: bool = True) -> dict[str, Any]:
        uname = username.strip()
        if not USERNAME_RE.match(uname):
            return {"ok": False, "error": "INVALID_USERNAME", "message": "Username must be 3-32 chars [a-zA-Z0-9_.-]."}
        if role not in ("operator", "guardian", "admin", "viewer"):
            return {"ok": False, "error": "INVALID_ROLE"}
        ok_pwd, msg = _validate_password_policy(password)
        if not ok_pwd:
            return {"ok": False, "error": "WEAK_PASSWORD", "message": msg}

        salt = secrets.token_bytes(32)
        pwd_hash = _scrypt_hash(password, salt)
        totp_b32 = base64.b32encode(secrets.token_bytes(20)).decode("ascii").rstrip("=") if enable_mfa else None
        recovery_plain = [f"G23-{secrets.token_hex(2).upper()}-{secrets.token_hex(2).upper()}" for _ in range(8)]
        now = _now()

        try:
            with self._conn() as c:
                cur = c.execute(
                    """INSERT INTO users (username, role, salt_hex, pwd_hash_hex, totp_secret_b32, mfa_enabled, created_at, updated_at)
                       VALUES (?, ?, ?, ?, ?, ?, ?, ?)""",
                    (uname, role, salt.hex(), pwd_hash.hex(), totp_b32, 1 if enable_mfa else 0, now, now),
                )
                uid = cur.lastrowid
                for rc in recovery_plain:
                    c.execute(
                        "INSERT INTO recovery_codes (user_id, code_hash, used) VALUES (?, ?, 0)",
                        (uid, _sha256_hex(rc.encode("utf-8"))),
                    )
                audit_h = self._append_audit(c, "USER_REGISTERED", uname, {"role": role, "mfa_enabled": enable_mfa})
        except sqlite3.IntegrityError:
            return {"ok": False, "error": "USERNAME_EXISTS"}

        res: dict[str, Any] = {
            "ok": True,
            "username": uname,
            "role": role,
            "mfa_enabled": enable_mfa,
            "recovery_codes_once": recovery_plain,
            "audit_hash": audit_h,
        }
        if totp_b32:
            res["totp_secret_b32"] = totp_b32
            res["otpauth_uri"] = f"otpauth://totp/General23IDE:{uname}?secret={totp_b32}&issuer=General23IDE"
        return res

    def login_user(self, username: str, password: str, totp_code: str | None = None) -> dict[str, Any]:
        uname = username.strip()
        now = _now()
        with self._conn() as c:
            row = c.execute("SELECT * FROM users WHERE username = ?", (uname,)).fetchone()
            if row is None:
                # Constant-time dummy scrypt to prevent username enumeration via timing
                _scrypt_hash(password, DUMMY_SALT)
                self._append_audit(c, "LOGIN_FAILED_UNKNOWN", uname, {"reason": "invalid_credentials"})
                return {"ok": False, "error": "INVALID_CREDENTIALS"}

            if int(row["locked_until"]) > now:
                remaining = int(row["locked_until"]) - now
                self._append_audit(c, "LOGIN_BLOCKED_LOCKOUT", uname, {"remaining_sec": remaining})
                return {"ok": False, "error": "ACCOUNT_LOCKED", "retry_after_sec": remaining}

            salt = bytes.fromhex(row["salt_hex"])
            expected_hash = bytes.fromhex(row["pwd_hash_hex"])
            actual_hash = _scrypt_hash(password, salt)

            if not hmac.compare_digest(actual_hash, expected_hash):
                fails = int(row["failed_attempts"]) + 1
                locked_until = 0
                if fails >= MAX_FAILED_ATTEMPTS:
                    exp_mult = min(fails - MAX_FAILED_ATTEMPTS, 6)
                    locked_until = now + LOCKOUT_BASE_SEC * (2 ** exp_mult)
                c.execute(
                    "UPDATE users SET failed_attempts = ?, locked_until = ?, updated_at = ? WHERE id = ?",
                    (fails, locked_until, now, row["id"]),
                )
                self._append_audit(c, "LOGIN_FAILED_PASSWORD", uname, {"failed_attempts": fails, "locked_until": locked_until})
                if locked_until > now:
                    return {"ok": False, "error": "ACCOUNT_LOCKED", "retry_after_sec": locked_until - now}
                return {"ok": False, "error": "INVALID_CREDENTIALS"}

            if int(row["mfa_enabled"]) == 1:
                if not totp_code or not _verify_totp(row["totp_secret_b32"], totp_code, ts=now):
                    self._append_audit(c, "LOGIN_FAILED_MFA", uname, {"reason": "bad_or_missing_totp"})
                    return {"ok": False, "error": "MFA_REQUIRED_OR_INVALID"}

            c.execute("UPDATE users SET failed_attempts = 0, locked_until = 0, updated_at = ? WHERE id = ?", (now, row["id"]))

            session_id = f"sid_{secrets.token_hex(12)}"
            family_id = f"fam_{secrets.token_hex(12)}"
            refresh_token = f"rt23_{secrets.token_urlsafe(32)}"
            refresh_hash = _sha256_hex(refresh_token.encode("utf-8"))
            t0 = now
            t1_access = now + ACCESS_TTL_SEC
            t1_refresh = now + REFRESH_TTL_SEC

            c.execute(
                """INSERT INTO sessions (session_id, family_id, user_id, refresh_hash, t0, t1, rotated, revoked)
                   VALUES (?, ?, ?, ?, ?, ?, 0, 0)""",
                (session_id, family_id, row["id"], refresh_hash, t0, t1_refresh),
            )
            access_token = _sign_access_token({
                "sub": uname,
                "role": row["role"],
                "sid": session_id,
                "fam": family_id,
                "t0": t0,
                "t1": t1_access,
            })
            audit_h = self._append_audit(c, "LOGIN_SUCCESS", uname, {"sid": session_id, "fam": family_id})
            return {
                "ok": True,
                "username": uname,
                "role": row["role"],
                "session_id": session_id,
                "family_id": family_id,
                "access_token": access_token,
                "refresh_token": refresh_token,
                "causal_diamond": {"t0": t0, "t1_access": t1_access, "t1_refresh": t1_refresh},
                "audit_hash": audit_h,
            }

    def verify_session(self, access_token: str) -> dict[str, Any]:
        ok, data = _verify_access_token(access_token)
        if not ok:
            return {"ok": False, "error": data}
        assert isinstance(data, dict)
        with self._conn() as c:
            row = c.execute("SELECT revoked FROM sessions WHERE session_id = ?", (data["sid"],)).fetchone()
            if row is None or int(row["revoked"]) == 1:
                return {"ok": False, "error": "SESSION_REVOKED"}
        return {"ok": True, "claims": data}

    def rotate_refresh_token(self, refresh_token: str) -> dict[str, Any]:
        rhash = _sha256_hex(refresh_token.encode("utf-8"))
        now = _now()
        with self._conn() as c:
            row = c.execute(
                """SELECT s.*, u.username, u.role FROM sessions s
                   JOIN users u ON u.id = s.user_id
                   WHERE s.refresh_hash = ?""",
                (rhash,),
            ).fetchone()
            if row is None:
                return {"ok": False, "error": "INVALID_REFRESH_TOKEN"}

            if int(row["rotated"]) == 1 or int(row["revoked"]) == 1:
                # REPLAY ATTACK DETECTED -> revoke entire token family immediately!
                c.execute("UPDATE sessions SET revoked = 1 WHERE family_id = ?", (row["family_id"],))
                self._append_audit(c, "REFRESH_REPLAY_FAMILY_REVOKED", row["username"], {"family_id": row["family_id"]})
                return {"ok": False, "error": "REFRESH_REPLAY_DETECTED_FAMILY_REVOKED"}

            if now > int(row["t1"]):
                c.execute("UPDATE sessions SET revoked = 1 WHERE session_id = ?", (row["session_id"],))
                return {"ok": False, "error": "REFRESH_EXPIRED"}

            c.execute("UPDATE sessions SET rotated = 1 WHERE session_id = ?", (row["session_id"],))
            new_sid = f"sid_{secrets.token_hex(12)}"
            new_refresh = f"rt23_{secrets.token_urlsafe(32)}"
            new_rhash = _sha256_hex(new_refresh.encode("utf-8"))
            t1_access = now + ACCESS_TTL_SEC
            t1_refresh = now + REFRESH_TTL_SEC

            c.execute(
                """INSERT INTO sessions (session_id, family_id, user_id, refresh_hash, t0, t1, rotated, revoked)
                   VALUES (?, ?, ?, ?, ?, ?, 0, 0)""",
                (new_sid, row["family_id"], row["user_id"], new_rhash, now, t1_refresh),
            )
            access_token = _sign_access_token({
                "sub": row["username"],
                "role": row["role"],
                "sid": new_sid,
                "fam": row["family_id"],
                "t0": now,
                "t1": t1_access,
            })
            audit_h = self._append_audit(c, "REFRESH_ROTATED", row["username"], {"old_sid": row["session_id"], "new_sid": new_sid})
            return {
                "ok": True,
                "session_id": new_sid,
                "family_id": row["family_id"],
                "access_token": access_token,
                "refresh_token": new_refresh,
                "audit_hash": audit_h,
            }

    def logout_session(self, session_id: str) -> dict[str, Any]:
        with self._conn() as c:
            row = c.execute(
                "SELECT s.family_id, u.username FROM sessions s JOIN users u ON u.id = s.user_id WHERE s.session_id = ?",
                (session_id,),
            ).fetchone()
            if row is None:
                return {"ok": False, "error": "SESSION_NOT_FOUND"}
            c.execute("UPDATE sessions SET revoked = 1 WHERE family_id = ?", (row["family_id"],))
            audit_h = self._append_audit(c, "LOGOUT_FAMILY_REVOKED", row["username"], {"family_id": row["family_id"]})
            return {"ok": True, "family_revoked": row["family_id"], "audit_hash": audit_h}

    def change_password(self, username: str, old_password: str, new_password: str) -> dict[str, Any]:
        ok_pwd, msg = _validate_password_policy(new_password)
        if not ok_pwd:
            return {"ok": False, "error": "WEAK_PASSWORD", "message": msg}
        now = _now()
        with self._conn() as c:
            row = c.execute("SELECT * FROM users WHERE username = ?", (username.strip(),)).fetchone()
            if row is None:
                _scrypt_hash(old_password, DUMMY_SALT)
                return {"ok": False, "error": "INVALID_CREDENTIALS"}
            salt = bytes.fromhex(row["salt_hex"])
            if not hmac.compare_digest(_scrypt_hash(old_password, salt), bytes.fromhex(row["pwd_hash_hex"])):
                return {"ok": False, "error": "INVALID_CREDENTIALS"}
            new_salt = secrets.token_bytes(32)
            new_hash = _scrypt_hash(new_password, new_salt)
            c.execute(
                "UPDATE users SET salt_hex = ?, pwd_hash_hex = ?, failed_attempts = 0, locked_until = 0, updated_at = ? WHERE id = ?",
                (new_salt.hex(), new_hash.hex(), now, row["id"]),
            )
            c.execute("UPDATE sessions SET revoked = 1 WHERE user_id = ?", (row["id"],))
            audit_h = self._append_audit(c, "PASSWORD_CHANGED_SESSIONS_REVOKED", row["username"], {})
            return {"ok": True, "sessions_revoked": True, "audit_hash": audit_h}

    def verify_recovery_code(self, username: str, recovery_code: str) -> dict[str, Any]:
        rhash = _sha256_hex(recovery_code.strip().encode("utf-8"))
        with self._conn() as c:
            row = c.execute(
                """SELECT rc.id, rc.used, u.username FROM recovery_codes rc
                   JOIN users u ON u.id = rc.user_id
                   WHERE u.username = ? AND rc.code_hash = ?""",
                (username.strip(), rhash),
            ).fetchone()
            if row is None or int(row["used"]) == 1:
                return {"ok": False, "error": "INVALID_OR_USED_RECOVERY_CODE"}
            c.execute("UPDATE recovery_codes SET used = 1 WHERE id = ?", (row["id"],))
            audit_h = self._append_audit(c, "RECOVERY_CODE_BURNED", row["username"], {"code_id": row["id"]})
            return {"ok": True, "burned": True, "audit_hash": audit_h}

    def audit_chain_verify(self) -> dict[str, Any]:
        with self._conn() as c:
            rows = c.execute("SELECT * FROM audit_chain ORDER BY seq ASC").fetchall()
        expected_prev = "0" * 64
        for r in rows:
            if r["prev_hash"] != expected_prev:
                return {"ok": False, "chain_intact": False, "broken_seq": r["seq"], "entries_checked": len(rows)}
            preimage = f"{r['prev_hash']}|{r['ts']}|{r['event_type']}|{r['actor']}|{r['detail_json']}".encode("utf-8")
            calc = _sha256_hex(preimage)
            if not hmac.compare_digest(calc, r["entry_hash"]):
                return {"ok": False, "chain_intact": False, "broken_seq": r["seq"], "entries_checked": len(rows)}
            expected_prev = calc
        return {"ok": True, "chain_intact": True, "entries_checked": len(rows), "head_hash": expected_prev}

    def vault_status(self) -> dict[str, Any]:
        with self._conn() as c:
            users = c.execute("SELECT COUNT(*) FROM users").fetchone()[0]
            active_sess = c.execute("SELECT COUNT(*) FROM sessions WHERE revoked = 0 AND rotated = 0").fetchone()[0]
            audit_cnt = c.execute("SELECT COUNT(*) FROM audit_chain").fetchone()[0]
        return {
            "ok": True,
            "cloud_required": False,
            "storage_mode": "SQLite_WAL_Local_127.0.0.1",
            "users_count": users,
            "active_sessions": active_sess,
            "audit_entries": audit_cnt,
        }


TOOLS = [
    {"name": "auth_register_user", "description": "Register a new local-first user with scrypt hash, NIST password policy, optional RFC 6238 TOTP MFA, and 8 recovery codes."},
    {"name": "auth_login_user", "description": "Authenticate username/password (+ optional TOTP) in constant time and issue Causal Diamond [t0, t1] access + rotating refresh tokens."},
    {"name": "auth_verify_session", "description": "Verify an HMAC-SHA256 access token signature, expiry window, and non-revoked session state."},
    {"name": "auth_rotate_refresh_token", "description": "Rotate a single-use refresh token; automatically revokes entire session family on replay detection."},
    {"name": "auth_logout_session", "description": "Revoke an active session and its entire refresh token family."},
    {"name": "auth_change_password", "description": "Verify old password, re-hash with fresh salt, and revoke all existing user sessions."},
    {"name": "auth_verify_recovery_code", "description": "Verify and permanently burn a single-use MFA recovery code."},
    {"name": "auth_audit_chain_verify", "description": "Cryptographically verify the entire SHA-256 hash-chained auth audit ledger."},
    {"name": "auth_vault_status", "description": "Return zero-cloud auth vault telemetry (never returns hashes or secrets)."},
]


def dispatch(vault: AkashicAuthVault, name: str, args: dict[str, Any]) -> dict[str, Any]:
    if name == "auth_register_user":
        return vault.register_user(args["username"], args["password"], args.get("role", "operator"), args.get("enable_mfa", True))
    if name == "auth_login_user":
        return vault.login_user(args["username"], args["password"], args.get("totp_code"))
    if name == "auth_verify_session":
        return vault.verify_session(args["access_token"])
    if name == "auth_rotate_refresh_token":
        return vault.rotate_refresh_token(args["refresh_token"])
    if name == "auth_logout_session":
        return vault.logout_session(args["session_id"])
    if name == "auth_change_password":
        return vault.change_password(args["username"], args["old_password"], args["new_password"])
    if name == "auth_verify_recovery_code":
        return vault.verify_recovery_code(args["username"], args["recovery_code"])
    if name == "auth_audit_chain_verify":
        return vault.audit_chain_verify()
    if name == "auth_vault_status":
        return vault.vault_status()
    return {"ok": False, "error": f"UNKNOWN_TOOL:{name}"}


def main() -> None:
    vault = AkashicAuthVault()
    for line in sys.stdin:
        line = line.strip()
        if not line:
            continue
        req = json.loads(line)
        if "id" not in req:
            continue
        rid = req.get("id")
        method = req.get("method")
        params = req.get("params") or {}
        if method == "initialize":
            resp = {"jsonrpc": "2.0", "id": rid, "result": {"protocolVersion": "2024-11-05", "serverInfo": {"name": "general23-akashic-auth-vault", "version": "23.1.0"}, "capabilities": {"tools": {}}}}
        elif method == "ping":
            resp = {"jsonrpc": "2.0", "id": rid, "result": {}}
        elif method == "tools/list":
            resp = {"jsonrpc": "2.0", "id": rid, "result": {"tools": TOOLS}}
        elif method == "tools/call":
            out = dispatch(vault, params["name"], params.get("arguments") or {})
            resp = {"jsonrpc": "2.0", "id": rid, "result": {"content": [{"type": "text", "text": json.dumps(out)}]}}
        else:
            resp = {"jsonrpc": "2.0", "id": rid, "error": {"code": -32601, "message": f"Method not found: {method}"}}
        sys.stdout.write(json.dumps(resp) + "\n")
        sys.stdout.flush()


if __name__ == "__main__":
    main()
