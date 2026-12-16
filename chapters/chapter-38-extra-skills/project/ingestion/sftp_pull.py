"""Pull partner files over SFTP the way production jobs should.

  - authenticate with a key, and PIN the server's host key (known_hosts), never "accept anything"
  - list the remote folder; skip files already in the manifest with status ok and the same size
  - skip files still being written: size must be the same on two listings a few seconds apart
  - download to a .part file, verify the SHA-256 against the partner's .sha256 sidecar,
    then rename atomically, so no reader ever sees half a file
  - record every file in a manifest (SQLite here, a table in production)

The lab starts a real SFTP server in-process (asyncssh) on localhost with throwaway keys.
"""
from __future__ import annotations

import asyncio
import hashlib
import os
import sqlite3
import tempfile
import warnings
from pathlib import Path

warnings.filterwarnings("ignore", message="DSA is deprecated")  # asyncssh still imports DSA support
import asyncssh  # noqa: E402

MANIFEST_DDL = """CREATE TABLE IF NOT EXISTS manifest (
  name TEXT PRIMARY KEY, size INTEGER, sha256 TEXT, status TEXT, pulled_at TEXT DEFAULT CURRENT_TIMESTAMP)"""


def sha256(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


class LabServer(asyncssh.SSHServer):
    def begin_auth(self, username: str) -> bool:
        return True  # key auth below decides


async def start_server(root: Path, port: int, host_key, client_pub) -> asyncssh.SSHAcceptor:
    def sftp_factory(chan):
        return asyncssh.SFTPServer(chan, chroot=str(root).encode())
    return await asyncssh.listen("127.0.0.1", port, server_host_keys=[host_key], authorized_client_keys=client_pub,
                                 sftp_factory=sftp_factory, server_factory=LabServer)


async def pull(port: int, client_key, known_hosts, dest: Path, manifest: sqlite3.Connection,
               remote_dir: str = "outbox", settle_seconds: float = 0.5) -> dict:
    stats = {"pulled": [], "skipped_known": [], "skipped_unstable": [], "bad_checksum": []}
    async with asyncssh.connect("127.0.0.1", port, username="foodrun", client_keys=[client_key],
                                known_hosts=known_hosts) as conn:
        async with conn.start_sftp_client() as sftp:
            first = {e.filename: e.attrs.size for e in await sftp.readdir(remote_dir) if not e.filename.startswith(".")}
            await asyncio.sleep(settle_seconds)
            second = {e.filename: e.attrs.size for e in await sftp.readdir(remote_dir) if not e.filename.startswith(".")}
            for name in sorted(second):
                if name.endswith(".sha256"):
                    continue
                if first.get(name) != second[name]:
                    stats["skipped_unstable"].append(name)
                    continue
                row = manifest.execute("SELECT size FROM manifest WHERE name = ? AND status = 'ok'", (name,)).fetchone()
                if row and row[0] == second[name]:
                    stats["skipped_known"].append(name)
                    continue
                part = dest / (name + ".part")
                await sftp.get(f"{remote_dir}/{name}", str(part))
                digest = sha256(part)
                expected = None
                if f"{name}.sha256" in second:
                    async with sftp.open(f"{remote_dir}/{name}.sha256") as f:
                        expected = (await f.read()).split()[0]
                if expected and expected != digest:
                    part.unlink()
                    stats["bad_checksum"].append(name)
                    manifest.execute("INSERT OR REPLACE INTO manifest (name, size, sha256, status) VALUES (?,?,?,?)",
                                     (name, second[name], digest, "bad_checksum"))
                    continue
                os.replace(part, dest / name)  # atomic on the same filesystem
                manifest.execute("INSERT OR REPLACE INTO manifest (name, size, sha256, status) VALUES (?,?,?,?)",
                                 (name, second[name], digest, "ok"))
                stats["pulled"].append(name)
    manifest.commit()
    return stats


async def lab(inbox: Path) -> list[dict]:
    """Serve data/inbox over SFTP, pull twice, then simulate a file still uploading and a corrupted file."""
    with tempfile.TemporaryDirectory() as tmp:
        tmp = Path(tmp)
        root = tmp / "sftp_root"
        (root / "outbox").mkdir(parents=True)
        for f in inbox.iterdir():
            if f.is_file():
                (root / "outbox" / f.name).write_bytes(f.read_bytes())
                (root / "outbox" / f"{f.name}.sha256").write_text(f"{sha256(f)}  {f.name}\n")
        host_key = asyncssh.generate_private_key("ssh-ed25519")
        client_key = asyncssh.generate_private_key("ssh-ed25519")
        port = 22000 + os.getpid() % 1000
        known = asyncssh.import_known_hosts(f"[127.0.0.1]:{port} {host_key.export_public_key().decode().strip()}\n")
        server = await start_server(root, port, host_key, asyncssh.import_authorized_keys(
            client_key.export_public_key().decode()))
        dest = tmp / "landing"
        dest.mkdir()
        man = sqlite3.connect(tmp / "manifest.db")
        man.execute(MANIFEST_DDL)
        runs = []
        try:
            runs.append(await pull(port, client_key, known, dest, man))                  # 1. first pull
            runs.append(await pull(port, client_key, known, dest, man))                  # 2. nothing new
            # 3. a new file that is still being written, and a file whose content does not match its checksum
            growing = root / "outbox" / "partner_orders_2026-12-16.xlsx"
            growing.write_bytes(b"x" * 1000)

            async def keep_writing():
                for _ in range(5):
                    await asyncio.sleep(0.1)
                    with open(growing, "ab") as f:
                        f.write(b"x" * 1000)
            bad = root / "outbox" / "settlement_20261216.dat"
            bad.write_text("H...\n")
            (root / "outbox" / "settlement_20261216.dat.sha256").write_text("0" * 64 + "  settlement_20261216.dat\n")
            writer = asyncio.create_task(keep_writing())
            runs.append(await pull(port, client_key, known, dest, man))
            await writer
            # 4. a client that does not know the server's host key must refuse to connect
            try:
                await pull(port, client_key, asyncssh.import_known_hosts(""), dest, man)
                runs.append({"unknown_host_key": "connected (BAD)"})
            except (asyncssh.HostKeyNotVerifiable, asyncssh.DisconnectError, OSError) as e:
                runs.append({"unknown_host_key": f"refused ({type(e).__name__})"})
            landed = sorted(p.name for p in dest.iterdir())
            runs.append({"landing": landed, "manifest": man.execute("SELECT name, status FROM manifest ORDER BY name").fetchall()})
        finally:
            server.close()
            await server.wait_closed()
        return runs


if __name__ == "__main__":
    root = Path(__file__).resolve().parent.parent
    for r in asyncio.run(lab(root / "data" / "inbox")):
        print(r)
