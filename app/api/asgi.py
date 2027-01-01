import asyncio
import os

os.environ.setdefault("DJANGO_SETTINGS_MODULE", "api.settings")
from django.core.asgi import get_asgi_application

http = get_asgi_application()
from channels.routing import ProtocolTypeRouter, URLRouter
from channels.security.websocket import AllowedHostsOriginValidator
from channels.sessions import CookieMiddleware
from django.urls import path

from .live import Live, engine, shutdown_db


async def lifespan(scope, receive, send):
    await receive()
    worker = asyncio.create_task(engine())
    await send({"type": "lifespan.startup.complete"})
    await receive()
    worker.cancel()
    await asyncio.gather(worker, return_exceptions=True)
    await shutdown_db()
    await send({"type": "lifespan.shutdown.complete"})


application = ProtocolTypeRouter(
    {
        "http": http,
        "websocket": AllowedHostsOriginValidator(
            CookieMiddleware(URLRouter([path("ws/<uuid:gid>", Live.as_asgi())]))
        ),
        "lifespan": lifespan,
    }
)
