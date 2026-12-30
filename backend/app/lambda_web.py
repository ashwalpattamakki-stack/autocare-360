"""Lets AWS Lambda run the FastAPI app behind API Gateway."""

from mangum import Mangum

from .main import app

handler = Mangum(app, lifespan="off")
