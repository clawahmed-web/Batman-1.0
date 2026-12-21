"""Interruptible wrapper around the persistent sounddevice output stream.

The playback coroutine owns writes; the UI thread may abort the active PortAudio
stream to discard device-buffered audio during an explicit interruption.
"""

from __future__ import annotations

import threading


class InterruptibleOutput:
    """Serialize stream lifecycle while allowing abort to interrupt a blocking write."""

    def __init__(self) -> None:
        self._lock = threading.RLock()
        self._stream = None
        self._generation = 0
        self._stream_epoch = 0
        self._lifecycle_lock = threading.Lock()

    def attach(self, stream, generation: int = 0) -> None:
        """Attach an already-open stream, retiring any previous endpoint."""
        with self._lifecycle_lock:
            with self._lock:
                previous = self._stream
                self._stream = stream
                self._stream_epoch += 1
                self._generation = max(self._generation, int(generation))
            if previous is not None and previous is not stream:
                self._retire(previous)

    def open(self, factory, generation: int = 0):
        """Replace the current endpoint before opening the next one.

        Serializes competing reconnects, aborts and closes the old endpoint
        before calling the factory (important for exclusive audio devices),
        and rejects a newly opened stream if an interrupt advanced generation
        while the host API was opening it.
        """
        generation = int(generation)
        with self._lifecycle_lock:
            with self._lock:
                previous = self._stream
                self._stream = None
                self._stream_epoch += 1
                self._generation = max(self._generation, generation)
            if previous is not None:
                self._retire(previous)

            with self._lock:
                if generation < self._generation:
                    return None

            stream = factory()
            with self._lock:
                if generation < self._generation:
                    stale = True
                else:
                    self._stream = stream
                    self._stream_epoch += 1
                    self._generation = max(self._generation, generation)
                    stale = False
            if stale:
                self._retire(stream)
                return None
            return stream

    @staticmethod
    def _retire(stream) -> None:
        """Best-effort abort/close; retirement must never mask a new session."""
        try:
            stream.abort()
        except Exception:
            pass
        try:
            stream.stop()
        except Exception:
            pass
        try:
            stream.close()
        except Exception:
            pass

    def interrupt(self, generation: int) -> bool:
        """Invalidate older writes and ask PortAudio to discard queued output."""
        with self._lock:
            generation = int(generation)
            if generation < self._generation:
                return False
            self._generation = generation
            stream = self._stream
            if stream is None:
                return False
            try:
                stream.abort()
                return True
            except Exception:
                # An already-stopped/closing device must not break the UI's
                # interrupt path. The generation gate still rejects old audio.
                return False

    def write(self, data: bytes, generation: int, expected_stream=None) -> bool:
        """Write only the current generation; restart a stream aborted earlier.

        Returns False when the write belongs to an interrupted generation.
        PortAudio errors unrelated to interruption are allowed to propagate.
        """
        generation = int(generation)
        with self._lock:
            stream = self._stream
            stream_epoch = self._stream_epoch
            if (stream is None or generation < self._generation
                    or (expected_stream is not None and stream is not expected_stream)):
                return False
            if generation > self._generation:
                self._generation = generation
            try:
                active = bool(stream.active)
            except Exception:
                active = True
            if not active:
                stream.start()

        try:
            stream.write(data)
        except Exception:
            with self._lock:
                if (generation < self._generation or
                        stream is not self._stream or
                        stream_epoch != self._stream_epoch):
                    return False
            raise

        with self._lock:
            return (
                generation == self._generation
                and stream is self._stream
                and stream_epoch == self._stream_epoch
            )

    def retire(self, stream=None) -> bool:
        """Detach and close the owned endpoint before another open can begin."""
        with self._lifecycle_lock:
            with self._lock:
                if stream is not None and self._stream is not stream:
                    return False
                current = self._stream
                self._stream = None
                self._stream_epoch += 1
            if current is None:
                return False
            self._retire(current)
            return True

    def detach(self, stream=None) -> bool:
        """Detach only the currently-owned stream; return whether it was owned."""
        with self._lifecycle_lock:
            with self._lock:
                if stream is not None and self._stream is not stream:
                    return False
                current = self._stream
                self._stream = None
                self._stream_epoch += 1
                return current is not None
