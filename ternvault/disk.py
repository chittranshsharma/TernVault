"""Opt-in, loopback-only WebDAV subset for streaming file managers."""

import asyncio
import time
import xml.etree.ElementTree as ET
from email.utils import formatdate
from urllib.parse import quote, unquote, urlsplit

from aiohttp import web

from .store import BLOCK, digest, now, safe, uid


def tree(v):
    result = {"": None}
    for path, row in [*v.current().items(), *((name, None) for name in v.catalog["folders"])]:
        result[path] = row
        while "/" in path:
            path = path.rsplit("/", 1)[0]
            result[path] = None
    return result


def listing(nodes, path, prefix, depth):
    body = ET.Element("{DAV:}multistatus")
    for name, r in nodes.items():
        if name != path and (not depth or nodes[path] is not None or name.rpartition("/")[0] != path):
            continue
        response = ET.SubElement(body, "{DAV:}response")
        ET.SubElement(response, "{DAV:}href").text = (
            prefix + quote(name) + ("/" if name and r is None else "")
        )
        ps = ET.SubElement(response, "{DAV:}propstat")
        prop = ET.SubElement(ps, "{DAV:}prop")
        kind = ET.SubElement(prop, "{DAV:}resourcetype")
        if r is None:
            ET.SubElement(kind, "{DAV:}collection")
        else:
            ET.SubElement(prop, "{DAV:}getcontentlength").text = str(r["size"])
            ET.SubElement(prop, "{DAV:}getetag").text = '"' + r["id"] + '"'
            ET.SubElement(prop, "{DAV:}getlastmodified").text = formatdate(r["time"] / 1000, usegmt=True)
        ET.SubElement(ps, "{DAV:}status").text = "HTTP/1.1 200 OK"
    return web.Response(
        status=207,
        body=ET.tostring(body, encoding="utf-8", xml_declaration=True),
        headers={"Cache-Control": "no-store"},
        content_type="application/xml",
    )


async def handle(app, req):
    async with app.gate:
        v = app.v
        if not v or not app.drive or req.match_info["key"] != app.drive:
            raise web.HTTPNotFound()
        app.last = time.monotonic()
        path = req.match_info["path"].strip("/")
        prefix = "/drive/" + app.drive + "/"
        method = req.method
        if method == "OPTIONS":
            return web.Response(
                headers={"DAV": "1", "Allow": "OPTIONS, PROPFIND, GET, HEAD, PUT, DELETE, MKCOL, MOVE"}
            )
        if path:
            safe(path)
        nodes = tree(v)
        if method == "PROPFIND":
            if path not in nodes:
                raise web.HTTPNotFound()
            return listing(nodes, path, prefix, req.headers.get("Depth", "1") != "0")
        if not path:
            raise web.HTTPForbidden()
        old = nodes.get(path)
        if method == "MKCOL":
            if path in nodes:
                raise web.HTTPMethodNotAllowed(method, ["PROPFIND"])
            v.folder(path)
            return web.Response(status=201)
        if method == "PUT":
            if path in nodes and not old:
                raise web.HTTPConflict()
            if old and req.headers.get("If-None-Match") == "*":
                raise web.HTTPPreconditionFailed()
            length = req.content_length
            if length is None:
                raise web.HTTPLengthRequired()
            received = 0
            hashes = []
            while received < length:
                block = await req.content.readexactly(min(length - received, BLOCK))
                sha = digest(block)
                await asyncio.to_thread(v.stage, block, sha)
                hashes.append(sha)
                received += len(block)
            await asyncio.to_thread(v.finish, path, hashes, length, old and old["id"])
            return web.Response(status=204 if old else 201)
        if not old:
            raise web.HTTPNotFound()
        if method in ("HEAD", "GET"):
            return await app.stream(req, old)
        if method == "DELETE":
            v.change(old["id"], "trash")
            return web.Response(status=204)
        if method == "MOVE":
            dest = urlsplit(req.headers["Destination"])
            if dest.netloc not in ("", app.host) or not dest.path.startswith(prefix):
                raise web.HTTPForbidden()
            target = safe(unquote(dest.path[len(prefix) :]))
            if target in nodes:
                raise web.HTTPPreconditionFailed()
            v._available(target)
            clock = v.next_clock()
            rows = [
                *v.catalog["records"],
                dict(id=uid(), time=now(), path=path, deleted=True, clock=clock),
                old | dict(id=uid(), time=now(), path=target, clock=clock + 1),
            ]
            v.commit(v.catalog | dict(records=rows))
            return web.Response(status=201)
        raise web.HTTPNotImplemented()
