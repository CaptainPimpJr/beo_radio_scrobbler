from typing import Tuple

from ..parser import parser
from ..config import logger

async def station_logic(station_name: str, live_description: str) -> Tuple[str, str] | None:
    # Implement your station-specific logic here

    artist, title = parser.parse(station_name, live_description)

    if artist and title:
        return artist, title
    elif artist or title:
        logger.error(f"NO RULES FOR: {station_name}: {live_description}")
        return None
    else:
        return  None # Skipped due to rules