import asyncio
from collections import deque
from .config import logger

class LoveState:
    _love_detection_deque = deque(maxlen=15)
    _base_volume = None
    _love_detection_task = None

love_state = LoveState()


class CurrentOnAir:
    current_artist = None
    current_title = None
    current_timestamp = None
    current_task = None

cur_on_air = CurrentOnAir()



class LoveState2:
    def __init__(self, scrobbler):
        self.scrobbler = scrobbler
        self._love_detection_deque: deque[int] = deque(maxlen=15)
        self._base_volume: int | None = None
        self._love_detection_task: asyncio.Task | None = None

    async def save_volume(self, volume: int):
        # 1. Set base volume WITHOUT appending it to the deque
        if self._base_volume is None:
            self._base_volume = volume
            logger.info(f"Setting base volume to {self._base_volume}")
            return

        # 2. Ignore duplicate consecutive volume events
        last_vol = (
            self._love_detection_deque[-1]
            if self._love_detection_deque
            else self._base_volume
        )
        if volume == last_vol:
            return

        self._love_detection_deque.append(volume)
        logger.debug(
            f"Appended volume: {volume}, base: {self._base_volume}, "
            f"deque: {list(self._love_detection_deque)}"
        )

        if self._love_detection_task and not self._love_detection_task.done():
            self._love_detection_task.cancel()
            try:
                await self._love_detection_task
            except asyncio.CancelledError:
                pass

        self._love_detection_task = asyncio.create_task(self.love_detection())

    def _is_love_gesture(self, base: int, volumes: list[int]) -> bool:
        """True if volume goes strictly up from base to one peak, then strictly down,
        ending within ±2 of base."""
        seq = [base, *volumes]
        if len(seq) < 3:
            return False

        peak_idx = seq.index(max(seq))
        if not (0 < peak_idx < len(seq) - 1):
            return False

        went_up = all(seq[i] < seq[i + 1] for i in range(peak_idx))
        went_down = all(seq[i] > seq[i + 1] for i in range(peak_idx, len(seq) - 1))
        back_near_base = abs(base - seq[-1]) <= 2

        return went_up and went_down and back_near_base

    async def love_detection(self) -> None:
        try:
            await asyncio.sleep(1)  # wait to see if more volume events come in
            volumes = list(self._love_detection_deque)
            logger.info(f"Start LOVE detection: base={self._base_volume}, volumes={volumes}")

            if volumes and self._is_love_gesture(self._base_volume, volumes):
                logger.info("LOVE gesture detected! Calling love_schedule().")
                self.scrobbler.love_schedule()

            if volumes:
                self._base_volume = volumes[-1]
            self._love_detection_deque.clear()

        except asyncio.CancelledError:
            logger.debug("LOVE wait interrupted by new volume event.")
            raise
        except Exception as e:
            logger.error(f"Error in love_detection: {e}")

