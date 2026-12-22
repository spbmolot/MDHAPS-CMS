"""A queued editor request must not be closed by the HTTP idle timer."""
import asyncio
import socket

import uvicorn


def test_keepalive_does_not_interrupt_a_queued_request():
    async def application(scope, receive, send):
        if scope["path"] == "/second":
            await asyncio.sleep(0.25)
        await send({"type": "http.response.start", "status": 200, "headers": []})
        await send({"type": "http.response.body", "body": scope["path"].encode()})

    async def run():
        config = uvicorn.Config(
            application,
            lifespan="off",
            ws="none",
            http="httptools",
            log_config=None,
            access_log=False,
            timeout_keep_alive=0.05,
        )
        server = uvicorn.Server(config)
        with socket.socket() as listener:
            listener.bind(("127.0.0.1", 0))
            task = asyncio.create_task(server.serve(sockets=[listener]))
            try:
                async with asyncio.timeout(10):
                    while not server.started:
                        if task.done():
                            await task
                            raise AssertionError("Test server did not start")
                        await asyncio.sleep(0.01)
                    reader, writer = await asyncio.open_connection(*listener.getsockname())
                    try:
                        # Two ordinary GETs share a connection. The second is
                        # already queued when the first response completes.
                        writer.write(
                            b"GET /first HTTP/1.1\r\nHost: localhost\r\n\r\n"
                            b"GET /second HTTP/1.1\r\nHost: localhost\r\nConnection: close\r\n\r\n"
                        )
                        await writer.drain()
                        data = await reader.read()
                        assert b"/first" in data and b"/second" in data
                    finally:
                        writer.close()
                        await writer.wait_closed()
            finally:
                server.should_exit = True
                await task

    asyncio.run(run())
