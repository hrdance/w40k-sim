"""AWS Lambda entry point for the API: w40k.aws.api.handler

The FastAPI app runs behind a Lambda function URL. Set
W40K_REFRESH_ENABLED=false and W40K_DB_S3_URI, so it serves the database
built by the refresh job (w40k.aws.refresh.handler) instead of building its
own.

Mangum would run the app's startup and shutdown around every request, so
lifespan is off and the database is downloaded once here, when Lambda starts
a new instance (a cold start). That instance keeps the same database; new
data is picked up as Lambda replaces instances, usually within a few hours.
"""

import logging

from mangum import Mangum

from w40k.api.main import app
from w40k.data import remote

logging.getLogger().setLevel(logging.INFO)
log = logging.getLogger(__name__)

if app.state.settings.db_s3_uri:
    try:
        remote.pull(app.state.settings, app.state.db)
    except Exception:
        # Keep starting: requests get a 503 until the next cold start.
        log.exception("Couldn't download the unit database")

handler = Mangum(app, lifespan="off")
