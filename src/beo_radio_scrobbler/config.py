import os
import sys
import re
from dotenv import load_dotenv
from loguru import logger
from pathlib import Path

#.env file
load_dotenv(Path(Path.cwd() / "appdata" / "config" / ".env"), override=True)

# variables
LASTFM_API_KEY = os.getenv("LASTFM_API_KEY", default='abcd1234')
LASTFM_API_SECRET=os.getenv("LASTFM_API_SECRET", default='1234abcd')
LASTFM_USERNAME=os.getenv("LASTFM_USERNAME", default='your_username')
LASTFM_PASSWORD=os.getenv("LASTFM_PASSWORD", default='your_password')
LASTFM_TIER=os.getenv("LASTFM_TIER", default='free')
LISTENBRAINZ_TOKEN=os.getenv("LISTENBRAINZ_TOKEN", default='abcd1234')
LOCAL_TIMEZONE=os.getenv("LOCAL_TIMEZONE", default='UTC')
RUN_MODE=os.getenv("RUN_MODE", default='detect')
BEO_IP=os.getenv("BEO_IP", default='192.168.1.100')
LOGLEVEL=os.getenv("LOGLEVEL", default='INFO').upper()
WORKINGHOURS_START=os.getenv("WORKINGHOURS_START", default='06:00')
WORKINGHOURS_END=os.getenv("WORKINGHOURS_END", default='23:00')
SCROBBLE_DELAY=int(os.getenv("SCROBBLE_DELAY", default='60')) # seconds

# Robustness
## working hours format validation
if bool(re.match(r'^\d{2}:\d{2}$', WORKINGHOURS_START)):
    pass
else:
    WORKINGHOURS_START = '06:00'

if bool(re.match(r'^\d{2}:\d{2}$', WORKINGHOURS_END)):
    pass
else:
    WORKINGHOURS_END = '23:00'


# logging
logger.remove()
logger.level("SCROBBLE", no=25, color="<yellow>", icon="🎵")
logger.level("STATION", no=26, color="<green>", icon="📻")
logger.level("NOTIFICATION", no=27, color="<blue>", icon="🔔")

# ensure valid log level
if LOGLEVEL in ['DEBUG', 'INFO', 'WARNING', 'ERROR', 'CRITICAL']:
    pass
else:
    LOGLEVEL = 'INFO'

# add standard output logger
logger.add(
    sys.stdout,
    level="DEBUG",
    format="<green>{time:YYYY-MM-DD HH:mm:ss}</green> | {level} | {message}"
    )


logger.add(
    Path(Path.cwd() / "appdata" / "logs" / "log_radio_scrobbler.log"),
    rotation="00:00",
    retention="7 days",
    format="{time:YYYY-MM-DD HH:mm:ss} | {level} | {message}",
    level=LOGLEVEL,
)
if RUN_MODE == 'production':
    logger.add(
        Path(Path.cwd() / "appdata" / "logs" / "log_scrobbles.log"),
        rotation="w1",
        retention="5 years",
        format="{time:YYYY-MM-DD HH:mm:ss} | {message}",
        filter=lambda record: record["level"].no == 25,
    )
elif RUN_MODE in ['detect',]:
    logger.add(
        Path(Path.cwd() / "appdata" / "logs" / "log_detections.log"),
        rotation="00:00",
        retention="1 week",
        format="{time:YYYY-MM-DD HH:mm:ss} | {message}",
        filter=lambda record: record["level"].no == 26,
    )
elif RUN_MODE == 'notify_me':
    logger.add(
        Path(Path.cwd() / "appdata" / "logs" / "log_notifications.log"),
        rotation="00:00",
        retention="7 days",
        format="{time:YYYY-MM-DD HH:mm:ss} | {message}",
        filter=lambda record: record["level"].no == 27,
    )
else:
    pass
