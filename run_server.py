import os
import asyncio

from hypercorn.asyncio import serve
from hypercorn.config import Config

from hive.server import app

config = Config()
config.bind = [f"{os.environ.get('HOST', '0.0.0.0')}:{os.environ.get('PORT', 5000)}"]
config.workers = 1

asyncio.run(serve(app, config))
