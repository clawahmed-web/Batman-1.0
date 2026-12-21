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

    def attach(self, stream, generation: int = 0) -> None:
        with self._lock:
            self._stream = stream
            self._stream_epoch += 1
            self._generation = max(self._generation, int(generation))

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

    def write(self, data: bytes, generation: int) -> bool:
        """Write only the current generation; restart a stream aborted earlier.

        Returns False when the write belongs to an interrupted generation.
        PortAudio errors unrelated to interruption are allowed to propagate.
        """
        generation = int(generation)
        with self._lock:
            stream = self._stream
            stream_epoch = self._stream_epoch
            if stream is None or generation < self._generation:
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

    def detach(self, stream=None) -> None:
        with self._lock:
            if stream is None or self._stream is stream:
                self._stream = None
                self._stream_epoch += 1
