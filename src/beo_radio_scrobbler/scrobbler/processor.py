import asyncio

from ..parser import parser
from .lastfm import scrobbler_action, love_track
from ..config import logger, LASTFM_API_KEY, SCROBBLE_DELAY
from ..state import love_state, cur_on_air

async def station_logic(station_name: str, live_description: str, timestamp: str) -> None:
    # Implement your station-specific logic here
    
    
    artist, title = parser.parse(station_name, live_description)
    
    if artist and title:
        pass
    elif artist or title:
        logger.error(f"NO RULES FOR: {station_name}: {live_description}")
        return
    else:
        return  # Skipped due to rules
    
    await time_to_scrobble(artist.strip(), title.strip(), timestamp)
    
    return

async def love_detection() -> None:

    try:
        await asyncio.sleep(1) # wait to see if more data comes in

        # Analyze the deque for love detection logic:
        if len(love_state._love_detection_deque) < 2:
            # since we have waited for 1 second, deque will be cleared and base volume set again.
            love_state._base_volume = love_state._love_detection_deque.pop()
            love_state._love_detection_deque.clear()
            return
        elif len(love_state._love_detection_deque) == 2:
            # Its a match: Vol up, then down.
            if love_state._base_volume < love_state._love_detection_deque[0] > love_state._love_detection_deque[1] and \
                (-2 <= (love_state._base_volume - love_state._love_detection_deque[1]) <= 2):
                await love_track(cur_on_air.current_artist,          # ARTIST
                            cur_on_air.current_title)           # TITLE

            love_state._base_volume = love_state._love_detection_deque.pop()
            love_state._love_detection_deque.clear()
            return
            
        elif len(love_state._love_detection_deque) == 3:
            # Its a match: Vol up, up, down.
            # Or:          Vol up, down, down.
            # And:  the last vol is close to base vol.
            if (love_state._base_volume < love_state._love_detection_deque[0] < love_state._love_detection_deque[1] > love_state._love_detection_deque[2] or \
                love_state._base_volume < love_state._love_detection_deque[0] > love_state._love_detection_deque[1] > love_state._love_detection_deque[2]) and \
                (-2 <= (love_state._base_volume - love_state._love_detection_deque[2]) <= 2):
                await love_track(cur_on_air.current_artist,          # ARTIST
                            cur_on_air.current_title)           # TITLE

            love_state._base_volume = love_state._love_detection_deque.pop()
            love_state._love_detection_deque.clear()
            return
            
        elif len(love_state._love_detection_deque) == 4:
            # Its a match: Vol up, up, up, down.
            # Or:          Vol up, up, down, down.
            # Or:          Vol up, down, down, down.
            # And:  the last vol is close to base vol.
            if (love_state._base_volume < love_state._love_detection_deque[0] < love_state._love_detection_deque[1] < love_state._love_detection_deque[2] > love_state._love_detection_deque[3] or \
                love_state._base_volume < love_state._love_detection_deque[0] < love_state._love_detection_deque[1] > love_state._love_detection_deque[2] > love_state._love_detection_deque[3] or \
                love_state._base_volume < love_state._love_detection_deque[0] > love_state._love_detection_deque[1] > love_state._love_detection_deque[2] > love_state._love_detection_deque[3]) and \
                (-2 <= (love_state._base_volume - love_state._love_detection_deque[3]) <= 2):
                await love_track(cur_on_air.current_artist,          # ARTIST
                            cur_on_air.current_title)                # TITLE

            love_state._base_volume = love_state._love_detection_deque.pop()
            love_state._love_detection_deque.clear()
            return
        
        elif len(love_state._love_detection_deque) == 5:
            # Its a match: Vol up, up, up, up, down.
            # Or:          Vol up, up, up, down, down.
            # Or:          Vol up, up, down, down, down.
            # Or:          Vol up, down, down, down, down.
            # And:  the last vol is close to base vol.
            if (love_state._base_volume < love_state._love_detection_deque[0] < love_state._love_detection_deque[1] < love_state._love_detection_deque[2] < love_state._love_detection_deque[3] > love_state._love_detection_deque[4] or \
                love_state._base_volume < love_state._love_detection_deque[0] < love_state._love_detection_deque[1] < love_state._love_detection_deque[2] > love_state._love_detection_deque[3] > love_state._love_detection_deque[4] or \
                love_state._base_volume < love_state._love_detection_deque[0] < love_state._love_detection_deque[1] > love_state._love_detection_deque[2] > love_state._love_detection_deque[3] > love_state._love_detection_deque[4] or \
                love_state._base_volume < love_state._love_detection_deque[0] > love_state._love_detection_deque[1] > love_state._love_detection_deque[2] > love_state._love_detection_deque[3] > love_state._love_detection_deque[4]) and \
                (-2 <= (love_state._base_volume - love_state._love_detection_deque[4]) <= 2):
                await love_track(cur_on_air.current_artist,          # ARTIST
                            cur_on_air.current_title)           # TITLE

            love_state._base_volume = love_state._love_detection_deque.pop()
            love_state._love_detection_deque.clear()
            return
        
        else:
            # Too much data, reset.
            love_state._base_volume = love_state._love_detection_deque.pop()
            love_state._love_detection_deque.clear()
            return

    except asyncio.CancelledError:
        # This happens when the task is cancelled
        print("Wait was interrupted!")
        raise  # Re-raise to properly clean up


async def _save_volume(vol: int) -> None:

    if love_state._base_volume is None:
        love_state._base_volume = vol
        print(f'Setting base volume to {love_state._base_volume}')
        return
    
    love_state._love_detection_deque.append(vol)    
    print(f'Appended volume: {vol}, deque: {love_state._love_detection_deque}')
    if love_state._love_detection_task and not love_state._love_detection_task.done():
        print('Cancelling existing love detection task...')
        love_state._love_detection_task.cancel()
        try:
            await love_state._love_detection_task  # Wait for cancellation to complete
        except asyncio.CancelledError:
            pass
    
    love_state._love_detection_task = asyncio.create_task(love_detection())


async def time_to_scrobble(artist: str, title: str, timestamp: str) -> None:
    '''
    Saves the current artist and title to a variable.
    If the variable was empty a procedure will be started to scrobble after a configured amount of time has passed. 
    If the variable was not empty AND the current artist and title are the same as the saved ones, nothing will happen.
    If the variable was not empty AND the current artist and title are different from the saved ones, 
    a currently running procedure will be cancelled and a new one will be started 
    to scrobble after a configured amount of time has passed.
    '''
    if cur_on_air.current_artist is None and cur_on_air.current_title is None:
        cur_on_air.current_artist = artist
        cur_on_air.current_title = title
        cur_on_air.current_timestamp = timestamp
    elif cur_on_air.current_artist == artist and cur_on_air.current_title == title:
        return
    elif cur_on_air.current_artist != artist or cur_on_air.current_title != title:
        cur_on_air.current_artist = artist
        cur_on_air.current_title = title
        cur_on_air.current_timestamp = timestamp
        if cur_on_air.current_task and not cur_on_air.current_task.done():
            cur_on_air.current_task.cancel()
            try:
                await cur_on_air.current_task  # Wait for cancellation to complete
            except asyncio.CancelledError:
                logger.info("Previous scrobble task cancelled due to new track detection.")
    else:
        logger.error("Unexpected condition in time_to_scrobble.")
        return

    async with asyncio.TaskGroup() as tg:
        cur_on_air.current_task = tg.create_task(scrobble_selector())

    return



async def scrobble_selector() -> None:
    '''
    This function waits for a configured amount of time and 
    will then decide based of configuration which services are called
    to scrobble the content. (Last.fm, MusicBrainz, etc.) 
    '''
    await asyncio.sleep(SCROBBLE_DELAY)
    if LASTFM_API_KEY != 'abcd1234':
        await scrobbler_action(
            cur_on_air.current_artist,          # ARTIST
            cur_on_air.current_title,           # TITLE
            cur_on_air.current_timestamp)       # TIMESTAMP
