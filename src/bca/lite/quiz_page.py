"""Ephemeral loopback owned page, with a fresh host-scoped browser zoom setting."""

from __future__ import annotations

import asyncio
import uuid
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager


@asynccontextmanager
async def serve_quiz(html: str) -> AsyncIterator[str]:
    content = html.encode("utf-8")
    writers: set[asyncio.StreamWriter] = set()

    async def handle(reader: asyncio.StreamReader, writer: asyncio.StreamWriter) -> None:
        writers.add(writer)
        try:
            async with asyncio.timeout(3):
                header = await reader.readuntil(b"\r\n\r\n")
                ok = header.startswith(b"GET / HTTP/1.")
                body = content if ok else b"Not found"
                status = b"200 OK" if ok else b"404 Not Found"
                writer.write(
                    b"HTTP/1.1 "
                    + status
                    + b"\r\nContent-Type: text/html; charset=utf-8\r\nCache-Control: no-store"
                    + b"\r\nConnection: close\r\nContent-Length: "
                    + str(len(body)).encode()
                    + b"\r\n\r\n"
                    + body
                )
                await writer.drain()
        except (
            TimeoutError,
            ConnectionError,
            asyncio.IncompleteReadError,
            asyncio.LimitOverrunError,
        ):
            pass
        finally:
            writer.close()
            writers.discard(writer)

    server = await asyncio.start_server(handle, "127.0.0.1", 0, limit=8192)
    port = server.sockets[0].getsockname()[1]
    try:
        yield f"http://quiz-{uuid.uuid4().hex}.localhost:{port}/"
    finally:
        server.close()
        await server.wait_closed()
        for writer in tuple(writers):
            writer.close()
