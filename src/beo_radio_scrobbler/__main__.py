import sys
import asyncio
import httpx
import json
import pylast
from .config import logger, RUN_MODE, LOCAL_TIMEZONE
from .config import LASTFM_TIER, LASTFM_API_KEY, LASTFM_API_SECRET, LASTFM_USERNAME, LASTFM_PASSWORD
from .config import LISTENBRAINZ_TOKEN
from .config import BEO_IP
from .scrobbler.scrobbler import Scrobbler, LastFmService, ListenBrainzService
from .scrobbler.processor import station_logic
from .utils.initialization import initialize_logging, initialize_config, validate_listenbrainz_token
from .state import LoveState2



async def main():

    await initialize_logging()
    await initialize_config()

    logger.info("Starting Radio Scrobbler...")
    logger.info(f"Run mode: {RUN_MODE}")
    services = []
    if LASTFM_API_KEY != 'abcd1234':
        logger.info(f"LAST.FM scrobbler enabled, running with {LASTFM_TIER} tier.")
        try:
            network = pylast.LastFMNetwork(
                api_key=LASTFM_API_KEY,
                api_secret=LASTFM_API_SECRET,
                username=LASTFM_USERNAME,
                password_hash=pylast.md5(LASTFM_PASSWORD),
            )
        except Exception as e:
            logger.error(f"Error connecting to Last.fm: {e}")
        else:
            services.append(LastFmService(network=network, tier=LASTFM_TIER, local_ts=LOCAL_TIMEZONE))

    if LISTENBRAINZ_TOKEN != 'abcd1234':
        
        auth_header = {
            "Authorization": f"Token {LISTENBRAINZ_TOKEN}"
            }

        # validate TOKEN:
        if await validate_listenbrainz_token(auth_header=auth_header):
            services.append(ListenBrainzService(auth_header=auth_header))
            logger.info("ListenBrainz scrobbler enabled.")
        else:
            logger.error("[LISTENBRAINZ] INVALID TOKEN. Service not enabled.")

    scrobbler = Scrobbler(
        services=services,
        delay=60,
    )

    love_state2 = LoveState2(scrobbler=scrobbler)


    try:
        while True:
            url = f"http://{BEO_IP}:8080/BeoNotify/Notifications"
            timeout = httpx.Timeout(connect=10.0, read=10.0, write=10.0, pool=10.0)
            try:
                async with httpx.AsyncClient(timeout=timeout) as client:
                    async with client.stream('GET', url, headers=None) as resp:
                        async for line in resp.aiter_lines():
                            if line:
                                try:
                                    l = json.loads(line)
                                except Exception as e:
                                    # it is not expected to receive non-json response in line
                                    logger.error(f"No JSON to decode: {e}")
                                try:
                                    notification = l.get('notification')
                                except Exception as e:
                                    # this should not apply since we are reading the notification stream
                                    logger.error("no 'notification' Block to get")

                                try:
                                    timestamp = notification.get('timestamp')
                                except Exception as e:
                                    logger.error(f'NO TIMESTAMP: {notification}')
                                    timestamp = 'NO TIMESTAMP'

                                if notification.get('type') == 'NOW_PLAYING_ENDED':
                                    # cancel scrobble 
                                    scrobbler.reset()
                                elif notification.get('type') == 'NOW_PLAYING_STORED_MUSIC':
                                    # cancel scrobble
                                    scrobbler.reset()
                                    logger.warning("Currently only NET RADIO is meant to be scrobbled.")
                                    logger.debug(f"NOW PLAYING STORED MUSIC: {notification.get('data').get('artist')} - {notification.get('data').get('name')}; duration: {notification.get('data').get('duration')}")
                                elif notification.get('type') == 'PROGRESS_INFORMATION':
                                    # during net radio, the progress infromation is populated every second (?) and does not need to be processed
                                    pass
                                elif notification.get('type') == 'NOW_PLAYING_NET_RADIO':
                                    try:
                                        station = notification.get('data').get('name')
                                    except Exception as e:
                                        # should never happen, because a station name is part of the notification message
                                        logger.error(f"no station name: {e}")
                                        station = ''
                                    try:
                                        live_description = notification.get('data').get('liveDescription')
                                    except Exception as e:
                                        # should never happen, since live_description is part of the notification message
                                        logger.error(f"no live_description: {e}")
                                        live_description = ''
                                    logger.debug(notification)
                                    return_obj = await station_logic(station_name=station,
                                                                     live_description=live_description)

                                    try:
                                        artist, title = return_obj
                                        logger.info(f"NOW PLAYING NET RADIO: {station}: {artist} - {title}")
                                    except TypeError:
                                        continue
                                    except Exception as e:
                                        logger.error(f"return_obj error: {e}")
                                    
                                    if artist and title and RUN_MODE not in ['detect',]:
                                        scrobbler.schedule(artist, title, timestamp=timestamp)
                                    
                                elif notification.get('type') == 'VOLUME':
                                    logger.debug(f"VOLUME: {notification.get('data').get('speaker').get('level')}")
                                    logger.debug(notification)
                                    try:
                                        vol_level = notification.get('data').get('speaker').get('level')
                                    except Exception as e:
                                        # should never happen, since level and speaker are part of VOLUME notification
                                        logger.error(f"missing volume level: {e}")
                                    if RUN_MODE not in ['detect', ]:
                                        await love_state2.save_volume(vol_level)   
                                else:
                                    logger.debug(f'[{timestamp}] ELSE:  {notification}')
            except Exception as e:
                logger.error(f"BEO API exception: {e}")
    except Exception as e:
        logger.error(f"Outer Exception: {e}")
    finally:
        scrobbler.cancel()

def cli():
    """Entry point for the command-line interface."""
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        logger.info("Radio Scrobbler stopped by user.")


if __name__ == "__main__":
    cli()
