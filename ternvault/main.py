"""Launch the desktop workspace or restore a remote backup into a new vault."""

import argparse
import asyncio
import getpass
import os
import re
import sys
import tempfile
import webbrowser
from pathlib import Path

from filelock import FileLock, Timeout

from . import replica
from .service import Desktop, profile
from .store import write_atomic


async def restore(home, name):
    root = home / profile(name)
    if root.exists():
        raise SystemExit("Use a new vault name.")
    client = replica.session(
        dict(api=input("Telegram API ID > "), secret=getpass.getpass("API hash > "))
    )
    await client.start()
    try:
        remote = replica.SavedMessages(client)
        await remote.scan()
        choices = [key for key in remote.messages if key[1].startswith("index-")]
        if not choices:
            raise SystemExit("No backups found in Saved Messages.")
        for i, key in enumerate(choices):
            print(i, remote.messages[key].date, key[0])
        chosen = int(input("Snapshot number > "))
        if not 0 <= chosen < len(choices):
            raise SystemExit("Invalid selection.")
        await replica.recover(
            root, getpass.getpass("Original vault passphrase > "), remote, *choices[chosen]
        )
        print("Verified and restored", name)
    finally:
        await client.disconnect()


async def serve(home, demo, no_browser):
    desktop = Desktop(home, demo)
    url = await desktop.start()
    launch = home / "active.url.txt"
    if not demo:
        write_atomic(launch, url.encode("ascii"))
    if no_browser:
        print(url, flush=True)
    else:
        if not webbrowser.open(url):
            print(url, flush=True)
    try:
        await desktop.stop.wait()
    finally:
        launch.unlink(missing_ok=True)
        await desktop.close()


def main():
    parser = argparse.ArgumentParser(prog="ternvault")
    parser.add_argument(
        "--home",
        type=Path,
        default=Path(os.environ.get("LOCALAPPDATA", Path.home() / ".local/share")) / "Ternvault",
    )
    parser.add_argument("--demo", action="store_true")
    parser.add_argument("--no-browser", action="store_true")
    parser.add_argument("--restore", metavar="NEW_NAME")
    args = parser.parse_args()
    if args.demo or Path(sys.executable).stem.lower().endswith("-demo"):
        with tempfile.TemporaryDirectory(prefix="ternvault-") as temp:
            asyncio.run(serve(Path(temp), True, args.no_browser))
        return
    args.home.mkdir(parents=True, exist_ok=True)
    try:
        with FileLock(str(args.home / "owner.lock"), timeout=0):
            asyncio.run(
                restore(args.home, args.restore)
                if args.restore
                else serve(args.home, False, args.no_browser)
            )
    except Timeout:
        launch = args.home / "active.url.txt"
        if launch.exists() and not args.restore:
            url = launch.read_text(encoding="ascii")
            if re.fullmatch(r"http://localhost:[0-9]{1,5}/[a-zA-Z0-9_-]{43}/", url):
                if args.no_browser:
                    print(url, flush=True)
                else:
                    webbrowser.open(url)
                return
        raise SystemExit("Already open. Use Quit in the existing Ternvault window first.")


if __name__ == "__main__":
    main()
