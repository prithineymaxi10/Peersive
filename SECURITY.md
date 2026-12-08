# Security policy

Peersive keeps personal data (what you do on your computer, your notes, your health-related logs), so security reports are taken seriously.

## Supported versions

Only the latest release gets fixes.

| Version | Supported |
|---|---|
| 2.6.x | yes |
| 2.5.x | security fixes only |
| older | no, please update |

## Reporting a vulnerability

**Please do not open a public issue for a security problem.**

Use GitHub's private reporting: on the repository page choose **Security → Report a vulnerability**.
Include what you found, the steps to reproduce it, the version (Settings → About, or `python run.py` prints it), and your operating system.

You can expect an acknowledgement within a few days and a fix or a clear answer as soon as it can be done. This is a volunteer project, so these are
good-faith targets, not guarantees. You will be credited in the changelog unless you prefer not to be.

## What Peersive protects, and what it does not

The full design is in the README ("Sign-in and encryption"). In short:

**Protected**

- The database is encrypted at rest with SQLCipher (AES-256), including the write-ahead log. Uploaded pictures are encrypted with AES-256-GCM.
- The password is never stored. A random 256-bit data key is kept only wrapped (AES-256-GCM) by a key derived from the password with scrypt.
- A one-time recovery key is the only other way to unwrap the data key.
- Wrong sign-in attempts are rate limited, and a wrong username and a wrong password give the same answer.
- The server only listens on `127.0.0.1`, checks the `Host` and `Origin` headers (this blocks DNS rebinding and cross-site requests), and uses an HttpOnly, SameSite=Strict session cookie.
- Nothing is uploaded anywhere. There is no telemetry and no cloud account.

**Not protected (by design or for now)**

- `spool.dat` holds encrypted activity from before you sign in. Anyone can see that it exists and how large it is, but not what is in it, until you sign in.
- Malware or another person who can already run code as you on an unlocked computer can reach the data key in memory. Encryption protects files at rest: a copied folder, a stolen laptop, a backup.
- Exports, backups, the recovery-key file and the PDF reports are plain files and are **not** encrypted.
- Signing out locks the window, not tracking or blocking.
- One account per installation.

## Honest status

The design has been reviewed by its authors and covered by automated tests (`tests/test_auth.py`), **but it has not been independently audited**.
If you rely on it for something sensitive, have it reviewed first. Reports from people who do that are very welcome.

## Scope

In scope: authentication, encryption and key handling, the local HTTP API, the browser extension bridge, file handling (uploads, exports, reports), and the packaged program.
Out of scope: attacks that need physical access to an unlocked, signed-in computer; findings in third-party dependencies that are already public (please report those upstream; Dependabot watches them here).
