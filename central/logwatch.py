"""Broker log watcher.

Tails broker/mosquitto.log to detect failed TLS handshakes and unauthorised attempts.
Generates UNKNOWN_DEVICE events with action 'refused_at_broker' for intrusion detection.
"""

import logging
import os
import re
import threading
import time
from typing import Callable, Optional

logger = logging.getLogger("central.logwatch")


class LogWatcher:
    """Tails Mosquitto broker log and detects security events."""

    MATCH_PATTERNS = [
        re.compile(r"not authori[sz]ed", re.IGNORECASE),
        re.compile(r"Connection refused", re.IGNORECASE),
        re.compile(r"Client connection from .* failed", re.IGNORECASE),
        re.compile(r"OpenSSL Error", re.IGNORECASE),
        re.compile(r"SSL routines.*alert", re.IGNORECASE),
        re.compile(r"bad certificate", re.IGNORECASE),
        re.compile(r"certificate unknown", re.IGNORECASE),
    ]

    def __init__(self, log_path: str, event_callback: Callable):
        self.log_path = log_path
        self.event_callback = event_callback
        self.running = False
        self._thread: Optional[threading.Thread] = None

    def start(self) -> None:
        self.running = True
        self._thread = threading.Thread(target=self._tail_loop, daemon=True)
        self._thread.start()
        logger.info("Broker log watcher started on %s", self.log_path)

    def stop(self) -> None:
        self.running = False

    def _tail_loop(self) -> None:
        file_obj = None
        while self.running:
            if file_obj is None:
                if os.path.exists(self.log_path):
                    try:
                        file_obj = open(self.log_path, "r", encoding="utf-8", errors="ignore")
                        file_obj.seek(0, os.SEEK_END)
                    except Exception as exc:
                        logger.debug("Could not open broker log: %s", exc)
                        time.sleep(2)
                        continue
                else:
                    time.sleep(2)
                    continue

            line = file_obj.readline()
            if not line:
                time.sleep(0.5)
                continue

            for pattern in self.MATCH_PATTERNS:
                if pattern.search(line):
                    logger.warning("Broker refused connection detected: %s", line.strip())
                    self.event_callback({
                        "ts_detect": time.time(),
                        "ts_msg": None,
                        "device": None,
                        "class": "UNKNOWN_DEVICE",
                        "action": "refused_at_broker",
                        "severity": 3,
                        "detail": f"Broker connection refused: {line.strip()}"
                    })
                    break
