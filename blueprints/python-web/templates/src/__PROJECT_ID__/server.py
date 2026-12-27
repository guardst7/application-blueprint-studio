"""Configure Waitress and start the browser after the local server answers."""

import argparse
import logging
from pathlib import Path
import signal
import sys
from threading import Event, Thread
from urllib.error import HTTPError, URLError
from urllib.request import ProxyHandler, build_opener
import webbrowser

from waitress import create_server

from . import config
from .config import Settings
from .database import DatabaseError
from .web import create_app


def _launch_browser(url: str, stopped: Event) -> None:
    opener = build_opener(ProxyHandler({}))
    for _ in range(40):
        if stopped.wait(0.15):
            return
        try:
            with opener.open(url, timeout=0.5):
                if not webbrowser.open(url, new=2):
                    print(f"Open {url} in your browser.", file=sys.stderr)
                return
        except HTTPError:
            break
        except (OSError, URLError):
            continue
        except webbrowser.Error:
            break
    if not stopped.is_set():
        print(f"Open {url} in your browser.", file=sys.stderr)


def main(argv: list[str] | None = None) -> int:
    """Start serving, report startup errors, and stop workers on Ctrl+C or SIGTERM."""
    parser = argparse.ArgumentParser(description=config.DESCRIPTION)
    parser.add_argument("--host", help="IP address to bind; default 127.0.0.1")
    parser.add_argument("--port", type=int, help=f"TCP port; default {config.DEFAULT_PORT}")
    parser.add_argument("--data-dir", type=Path)
    parser.add_argument("--no-browser", action="store_true", help="Start without opening a browser")
    parser.add_argument("--allow-network", action="store_true", help="Permit a deliberate non-loopback bind")
    args = parser.parse_args(argv)
    try:
        settings = Settings.load(data_dir=args.data_dir, host=args.host, port=args.port, allow_network=args.allow_network)
        app = create_app(settings)
    except (ValueError, DatabaseError, OSError) as error:
        print(f"Startup failed: {error}", file=sys.stderr)
        return 1
    try:
        server = create_server(app, host=settings.host, port=settings.port, threads=4,
                               max_request_body_size=64 * 1024, max_request_header_size=32 * 1024,
                               ident="waitress", clear_untrusted_proxy_headers=True, asyncore_loop_timeout=1)
    except OSError as error:
        print(f"Cannot listen on {settings.host}:{settings.port}: {error}. Check the address or choose another port.", file=sys.stderr)
        return 1

    stopped = Event()

    def interrupt(_signal: int, _frame: object) -> None:
        raise KeyboardInterrupt

    signals = [signal.SIGTERM]
    if hasattr(signal, "SIGBREAK"):
        signals.append(signal.SIGBREAK)
    previous = {event: signal.signal(event, interrupt) for event in signals}
    try:
        app.logger.info("Serving on %s:%d with Waitress", settings.host, settings.port)
        print(f"{config.NAME} is ready at {settings.url} (Waitress). Press Ctrl+C to stop.", flush=True)
        if not args.no_browser:
            Thread(target=_launch_browser, args=(settings.url, stopped), daemon=True).start()
        server.run()
    except KeyboardInterrupt:
        pass
    finally:
        stopped.set()
        server.close()
        server.task_dispatcher.shutdown()
        for event, handler in previous.items():
            signal.signal(event, handler)
        logging.shutdown()
    return 0
