"""Private Chromium CDP bridge inside Sentinel's Linux computer."""
import asyncio
import os
import subprocess
import urllib.request

async def relay(reader, writer):
    try:
        upstream_reader, upstream_writer = await asyncio.open_connection('127.0.0.1', 9222)
        async def copy(source, destination):
            try:
                while data := await source.read(65536):
                    destination.write(data)
                    await destination.drain()
            finally:
                destination.close()
        await asyncio.gather(copy(reader, upstream_writer), copy(upstream_reader, writer))
    except (OSError, asyncio.CancelledError):
        writer.close()

async def main():
    try:
        urllib.request.urlopen('http://127.0.0.1:9222/json/version', timeout=1)
    except OSError:
        with open('/tmp/sentinel-browser.log', 'a') as log:
            subprocess.Popen([
                '/usr/bin/chromium', '--remote-debugging-port=9222',
                '--user-data-dir=/home/cua/.sentinel-browser', '--no-first-run',
                '--no-default-browser-check', '--disable-dev-shm-usage',
                '--password-store=basic', 'about:blank',
            ], env={**os.environ, 'DISPLAY': ':1', 'HOME': '/home/cua', 'XDG_CACHE_HOME': '/home/cua/.cache'}, stdout=log, stderr=log,
                start_new_session=True)
    server = await asyncio.start_server(relay, '0.0.0.0', 9223)
    async with server:
        await server.serve_forever()

asyncio.run(main())
