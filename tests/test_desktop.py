import asyncio
import xml.etree.ElementTree as ET

import aiohttp
import pytest

from ternvault.service import Desktop, byte_range
from ternvault.store import digest


@pytest.mark.parametrize(
    "header,expected",
    [
        ("bytes=3-5", (3, 6)),
        ("bytes=1-", (1, 10)),
        ("bytes=-3", (7, 10)),
        ("bytes=0-20", (0, 10)),
        ("bytes=-99", (0, 10)),
        (None, (0, 10)),
    ],
)
def test_ranges(header, expected):
    assert byte_range(header, 10) == expected


@pytest.mark.parametrize(
    "header", ["bytes=0-3,5-7", "bytes=4-2", "bytes=-0", "bytes=10-", "bad", "bytes=-"]
)
def test_unsatisfiable(header):
    with pytest.raises(ValueError):
        byte_range(header, 10)


def test_desktop_api(tmp_path):
    async def scenario():
        app = Desktop(tmp_path)
        url = await app.start()
        try:
            async with aiohttp.ClientSession() as http:
                headers = {"X-Tern": "1"}

                async def request(op, status=200, **data):
                    async with http.post(url + "do/" + op, json=data, headers=headers) as res:
                        payload = await res.json()
                        assert res.status == status, payload
                        return payload

                assert (await http.get(url, headers={"Host": "invalid.test"})).status == 403
                assert (await http.post(url + "do/state", json={})).status == 403
                assert (await http.get(url, headers={"Origin": "https://invalid.test"})).status == 403
                assert not (await request("state"))["open"]
                await request("audit", 400)
                creds = {"name": "Personal", "password": "sample vault test"}
                state = await request("create", **creds)
                headers["X-Generation"] = state["generation"]
                await request("folder", path="Files")
                data = b"example movie content"
                hashes = [digest(data)]
                assert (await request("plan", hashes=hashes))["missing"] == hashes
                async with http.post(
                    url + "do/block?sha=" + hashes[0], data=data, headers=headers
                ) as res:
                    assert res.status == 200
                assert not (await request("plan", hashes=hashes))["missing"]
                item = await request("finish", path="Files/demo.mp4", size=len(data), hashes=hashes)
                media = url + "file/" + item["id"] + "?g=" + state["generation"]
                async with http.get(media, headers={"Range": "bytes=1-5"}) as res:
                    assert res.status == 206 and await res.read() == data[1:6]
                    assert res.content_type == "video/mp4"
                    assert res.headers["Content-Range"] == f"bytes 1-5/{len(data)}"
                assert (await http.get(media, headers={"Range": "bytes=999-"})).status == 416
                assert (await request("audit"))["checked"] == 1
                await request("drive", enable=True)
                dav = (await request("state"))["drive"]
                assert (await http.request("MKCOL", dav + "Folder")).status == 201
                assert (await http.put(dav + "Folder/audio.wav", data=data)).status == 201
                assert (await http.get(dav + "Folder/audio.wav")).status == 200
                async with http.request("PROPFIND", dav + "Folder/", headers={"Depth": "1"}) as res:
                    assert res.status == 207
                    assert len(ET.fromstring(await res.read())) == 2
                assert (
                    await http.request(
                        "MOVE", dav + "Folder/audio.wav", headers={"Destination": dav + "test.wav"}
                    )
                ).status == 201
                assert (await http.delete(dav + "test.wav")).status == 204
                assert (await http.get(dav + "test.wav")).status == 404
                assert (await http.delete(dav)).status == 403
                await request("lock")
                assert (await http.get(media)).status == 403
                assert (await http.get(dav + "Files/demo.mp4")).status == 404
                assert "rows" not in await request("state")
                await request("open", 409, name="Personal", password="incorrect")
                state = await request("open", **creds)
                await request("audit", 400)
                headers["X-Generation"] = state["generation"]
                assert len([r for r in state["rows"] if r["active"]]) == 1
                assert (await request("audit"))["checked"] == 3
        finally:
            await app.close()

    asyncio.run(scenario())


def test_demo_has_no_account_actions(tmp_path):
    async def go():
        app = Desktop(tmp_path, True)
        await app.start()
        try:
            for op in ["watch", "backup", "connect", "drive", "passkey"]:
                with pytest.raises(ValueError, match="personal vault"):
                    await app.command(op, {})
            assert app.state()["duplicates"] == 1
            assert (await app.command("audit", {}))["checked"] == 11
        finally:
            await app.close()

    asyncio.run(go())
