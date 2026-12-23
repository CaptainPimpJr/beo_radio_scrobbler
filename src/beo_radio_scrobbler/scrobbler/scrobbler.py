'Scrobble Services and Scrobbler class for managing scrobbling tasks.'
import asyncio
from typing import Protocol, Tuple, Dict
import pylast
import httpx
import arrow
from ..config import logger


class ScrobbleService(Protocol):
    async def scrobble(self, artist: str, title: str, timestamp: str) -> None: ...
    
    async def love_track(self, artist: str, title: str) -> None: ...


class LastFmService:
    def __init__(
        self,
        network: pylast.LastFMNetwork,
        tier: str = "free",
        local_ts: str = "UTC",
    ):
        self.network = network
        self.tier = tier
        self.local_ts = local_ts
    
    async def scrobble(self, artist: str, title: str, timestamp: str) -> None:
        timestamp = arrow.get(
                        timestamp,
                        'YYYY-MM-DDTHH:mm:ss.SSSSSS'
                    ).to(self.local_ts).timestamp()
        
        # start scrobbling
        try:
            await asyncio.to_thread(
                self.network.scrobble,
                artist,
                title,
                timestamp,
                chosen_by_user=False
            )
            logger.log("SCROBBLE", f"[LAST.FM] Scrobbling: {artist} - {title} at {arrow.get(timestamp).format('YYYY-MM-DD HH:mm:ss')}")
        except Exception as e:
            logger.error(f"[LAST.FM] Error scrobbling track: {e}")

            logger.log("SCROBBLE", f"[LAST.FM] Scrobble not confirmed: {artist} - {title} at {timestamp}")


    async def love_track(self, artist: str, title: str) -> None:
        logger.debug(f"[LAST.FM] Loving: {artist} - {title}")
        if self.tier == 'free':
            logger.info("[LAST.FM] Love track feature is only available for Last.fm Pro users.")
            logger.info(f"[LAST.FM] Can't love track: {artist} - {title}")
            return
        
        try:
            await asyncio.to_thread(
                self.network.get_track(artist, title).love()
            )
            logger.log("SCROBBLE", f"[LAST.FM] Loved track: {artist} - {title}")
        except Exception as e:
            logger.error(f"[LAST.FM] Error loving track: {e}")
            logger.log("SCROBBLE", f"[LAST.FM] Love not confirmed: {artist} - {title}")



class ListenBrainzService:
    def __init__(
        self,
        auth_header: Dict[str, str] = None,
        local_ts: str = "UTC",
        url: str = "https://api.listenbrainz.org/",
        
    ):
        self.auth_header = auth_header
        self.local_ts = local_ts
        self.url = url

    async def scrobble(self, artist: str, title: str, timestamp: str) -> None:
        timestamp = arrow.get(
                        timestamp,
                        'YYYY-MM-DDTHH:mm:ss.SSSSSS'
                    ).to(self.local_ts).timestamp()
        # start scrobbling
        payload = [{
            "listened_at": timestamp,
            "track_metadata": {
                "artist_name": artist,
                "track_name": title
            }
        }]
        json_payload = {
            "listen_type": 'single',
            "payload": payload,
        }
        try:
            async with httpx.AsyncClient() as client:
                resp = await client.request('POST', f'{self.url}1/submit-listens', headers=self.auth_header, json=json_payload)
                resp.raise_for_status()

            logger.log("SCROBBLE", f"[LISTENBRAINZ] Scrobbling: {artist} - {title} at {arrow.get(timestamp).format('YYYY-MM-DD HH:mm:ss')}")
            logger.debug(f"[LISTENBRAINZ response: {resp.text}]")
        except Exception as e:
            logger.error(f"[LISTENBRAINZ] Error scrobbling track: {e}")
            logger.log("SCROBBLE", f"[LISTENBRAINZ] Scrobble not confirmed: {artist} - {title} at {timestamp}")


    async def love_track(self, artist: str, title: str) -> None:
        logger.debug("[LISTENBRAINZ] Loving track...")
        # start scrobbling
        payload = [{
            "track_metadata": {
                "artist_name": artist,
                "track_name": title
            }
        }]
        json_payload = {
            "listen_type": 'playing_now',
            "payload": payload,
        }
        params = {"return_msid": "true"}
        try:
            async with httpx.AsyncClient() as client:
                resp = await client.request('POST', f'{self.url}1/submit-listens', headers=self.auth_header, json=json_payload, params=params)
                resp.raise_for_status()
                msid = resp.json().get('recording_msid')
                if msid:
                    logger.debug(f"[LISTENBRAINZ] Getting MSID: {artist} - {title} with MSID: {msid}")
                else:
                    raise ValueError("No recording_msid returned in response.")
        except Exception as e:
            logger.error(f"[LISTENBRAINZ] Error getting MSID: {e}")
            logger.log("SCROBBLE", f"[LISTENBRAINZ] Love not confirmed - MSID error: {artist} - {title}")

        try:
            async with httpx.AsyncClient() as client:
                if msid:
                    url=f"{self.url}1/feedback/recording-feedback"
                    json_payload={"recording_msid": msid, "score": "1"}
                    resp = await client.request('POST', url, headers=self.auth_header, json=json_payload)
                    resp.raise_for_status()
                    logger.log("SCROBBLE", f"[LISTENBRAINZ] Loved track: {artist} - {title} with MSID: {msid}")
                    logger.debug(f"[LISTENBRAINZ] Loving response: {resp.text}")
                else:
                    raise ValueError("Cannot love track without MSID")
        except Exception as e:
            logger.error(f"[LISTENBRAINZ] Error loving track: {e}")
            logger.log("SCROBBLE", f"[LISTENBRAINZ] Love not confirmed: {artist} - {title}")



class Scrobbler:
    def __init__(self, services: list[ScrobbleService], delay: int = 60,):
        self.services = services
        self.delay = delay
        self._current: Tuple[str, str] | None = None
        self._task: asyncio.Task | None = None
        self._love_task: asyncio.Task | None = None

    async def _delayed_scrobble(self, artist: str, title: str, timestamp: str):
        try:
            await asyncio.sleep(self.delay)
            # Call all services concurrently; return_exceptions=True isolates failures
            results = await asyncio.gather(
                *(service.scrobble(artist, title, timestamp) for service in self.services),
                return_exceptions=True,
            )
            for service, result in zip(self.services, results):
                if isinstance(result, Exception):
                    logger.error(f"{type(service).__name__} failed: {result}")
        except asyncio.CancelledError:
            logger.debug(f"Scrobbeling Cancelled: {artist} - {title} at {arrow.get(timestamp).format('YYYY-MM-DD HH:mm:ss')}")
            raise

    async def _instant_love(self, artist: str, title: str):
        try:
            # Call all services concurrently; return_exceptions=True isolates failures
            results = await asyncio.gather(
                *(service.love_track(artist, title) for service in self.services),
                return_exceptions=True,
            )
            for service, result in zip(self.services, results):
                if isinstance(result, Exception):
                    logger.error(f"{type(service).__name__} failed to love track: {result}")
        except asyncio.CancelledError:
            logger.debug(f"Loving Cancelled: {artist} - {title}")
            raise

    def schedule(self, artist: str, title: str, timestamp: str):
        if (artist, title) == self._current:
            return  # already queued/scrobbled

        self.cancel()
        self._current = (artist, title)
        # Storing self._task keeps a strong reference (prevents premature GC)
        self._task = asyncio.create_task(self._delayed_scrobble(artist, title, timestamp))

    def love_schedule(self):

        self.love_cancel()
        # Storing self._task keeps a strong reference (prevents premature GC)
        self._love_task = asyncio.create_task(self._instant_love(self._current[0], self._current[1]))

    def cancel(self):
        if self._task and not self._task.done():
            self._task.cancel()

    def love_cancel(self):
        if self._love_task and not self._love_task.done():
            self._love_task.cancel()

    def reset(self):
        self.cancel()
        self._current = None