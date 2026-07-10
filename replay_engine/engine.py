import asyncio
from dataclasses import dataclass
from datetime import datetime, timedelta
from typing import Any, List, Callable, Awaitable


# ==========================================
# 1. Models
# ==========================================
@dataclass
class Event:
    timestamp: datetime
    event_type: str
    payload: Any


# ==========================================
# 2. Store
# ==========================================
class EventStore:
    def __init__(self, events: List[Event]):
        # Enforce strict timestamp ordering for deterministic playback
        self.events = sorted(events, key=lambda e: e.timestamp)

    def get_events(self, start_time: datetime, end_time: datetime) -> List[Event]:
        """Replay custom time range."""
        return [e for e in self.events if start_time <= e.timestamp <= end_time]

    def get_one_day(self, date: datetime.date) -> List[Event]:
        """Replay one day of events."""
        start_time = datetime.combine(date, datetime.min.time())
        end_time = start_time + timedelta(days=1)
        return self.get_events(start_time, end_time)


# ==========================================
# 3. Engine
# ==========================================
class ReplayEngine:
    def __init__(self, events: List[Event], callback: Callable[[Event], Awaitable[None]]):
        self.events = events
        self.callback = callback

        self.speed = 1.0
        self.is_paused = False
        self.is_running = False

        # Locks for controlling the execution state
        self._pause_event = asyncio.Event()
        self._pause_event.set()  # Unblocked by default
        self._step_event = asyncio.Event()

    def set_speed(self, speed: float):
        """Adjustable replay speed (e.g., 2.0 plays twice as fast)."""
        self.speed = max(0.001, speed)

    def pause(self):
        """Pause the replay."""
        self.is_paused = True
        self._pause_event.clear()

    def resume(self):
        """Resume the replay."""
        self.is_paused = False
        self._pause_event.set()

    def step(self):
        """Step one event at a time. Only functions if currently paused."""
        if self.is_paused:
            self._step_event.set()

    async def _wait_for_time(self, time_diff: float):
        """Handles time passage while remaining responsive to speed changes and pauses."""
        elapsed = 0.0
        chunk = 0.05  # Evaluate state every 50ms

        while elapsed < time_diff:
            if self.is_paused:
                # Block until resumed or stepped
                wait_resume = asyncio.create_task(self._pause_event.wait())
                wait_step = asyncio.create_task(self._step_event.wait())

                done, pending = await asyncio.wait(
                    [wait_resume, wait_step],
                    return_when=asyncio.FIRST_COMPLETED
                )

                for p in pending:
                    p.cancel()

                # If stepped, skip the remaining time delay entirely
                if self._step_event.is_set():
                    self._step_event.clear()
                    return

            await asyncio.sleep(chunk)
            # Accumulate time relative to the current playback speed
            elapsed += chunk * self.speed

    async def start(self):
        """Begin producing the event stream."""
        self.is_running = True

        if not self.events:
            return

        last_timestamp = self.events[0].timestamp

        for event in self.events:
            if not self.is_running:
                break

            # 1. Enforce pause/step mechanics for events happening at the exact same timestamp
            if self.is_paused:
                wait_resume = asyncio.create_task(self._pause_event.wait())
                wait_step = asyncio.create_task(self._step_event.wait())

                done, pending = await asyncio.wait(
                    [wait_resume, wait_step],
                    return_when=asyncio.FIRST_COMPLETED
                )

                for p in pending:
                    p.cancel()

                if self._step_event.is_set():
                    self._step_event.clear()
                    last_timestamp = event.timestamp  # Synchronize so we don't double-wait

            # 2. Process chronological delay
            time_diff = (event.timestamp - last_timestamp).total_seconds()
            if time_diff > 0:
                await self._wait_for_time(time_diff)

            if not self.is_running:
                break

            # 3. Dispatch identically ordered event to the caller
            await self.callback(event)
            last_timestamp = event.timestamp

    def stop(self):
        """Gracefully terminate the engine."""
        self.is_running = False
        self.resume()
        self._step_event.set()


# ==========================================
# 4. Main Execution
# ==========================================
async def event_handler(event: Event):
    """The callback that receives deterministic events."""
    current_time = datetime.now().strftime('%H:%M:%S.%f')[:-3]
    print(f"[{current_time}] Replayed Event: {event.timestamp} | {event.event_type} | {event.payload}")


async def main():
    # 1. Generate mocked chronological data
    base_time = datetime(2023, 10, 1, 12, 0, 0)
    raw_events = [
        Event(base_time, "START", {"msg": "System init"}),
        Event(base_time + timedelta(seconds=2), "USER_LOGIN", {"user": "alice"}),
        Event(base_time + timedelta(seconds=5), "USER_ACTION", {"action": "click"}),
        Event(base_time + timedelta(seconds=6), "USER_LOGOUT", {"user": "alice"}),
    ]

    store = EventStore(raw_events)

    # Select events based on a custom time range (or swap to get_one_day())
    start_range = base_time
    end_range = base_time + timedelta(minutes=10)
    events_to_replay = store.get_events(start_range, end_range)

    engine = ReplayEngine(events_to_replay, event_handler)
    engine_task = asyncio.create_task(engine.start())

    print("--- Starting Replay (Speed: 1x) ---")
    await asyncio.sleep(1)

    print("\n--- Changing Speed to 5x ---")
    engine.set_speed(5.0)
    # The 3-second gap to 'USER_ACTION' will now pass in ~0.6 seconds
    await asyncio.sleep(1)

    print("\n--- Pausing Engine ---")
    engine.pause()
    await asyncio.sleep(1)

    print("--- Stepping 1 event ---")
    engine.step()
    await asyncio.sleep(0.5)

    print("\n--- Resuming Engine ---")
    engine.resume()

    # Await completion
    await engine_task
    print("\n--- Replay Complete ---")


if __name__ == "__main__":
    asyncio.run(main())