import os
import logging
from flask import Flask
from .db import init_pool
from .routes import api

def create_app():
    logging.basicConfig(
        level=os.getenv("LOG_LEVEL", "INFO"),
        format="%(asctime)s %(levelname)s %(name)s %(message)s",
    )
    app = Flask(__name__)
    init_pool()
    app.register_blueprint(api)
    return app
