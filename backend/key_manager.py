import os
import threading
import logging

logger = logging.getLogger(__name__)


class KeyManager:
    """
    Thread-safe singleton that round-robins through all Gemini API keys.

    .env / environment setup (add as many as you like, comma-separated):
        GEMINI_API_KEYS=AIza..key1,AIza..key2,AIza..key3

    Falls back to the single GEMINI_API_KEY value if GEMINI_API_KEYS is absent.

    Usage pattern in callers:
        km = KeyManager()
        for key in km.iter_keys():          # tries every key once in order
            try:
                result = call_gemini(key)
                km.mark_success(key)        # optional — keeps current pointer here
                break
            except RateLimitError:
                continue                    # KeyManager auto-advances on each iter
        else:
            raise RuntimeError("All Gemini API keys exhausted.")
    """

    _instance = None
    _lock = threading.Lock()

    def __new__(cls):
        if cls._instance is None:
            with cls._lock:
                if cls._instance is None:
                    instance = super(KeyManager, cls).__new__(cls)
                    instance._initialize()   # raises on error — _instance stays None
                    cls._instance = instance
        return cls._instance

    # ------------------------------------------------------------------
    # Initialisation
    # ------------------------------------------------------------------

    def _initialize(self):
        keys_str = os.environ.get("GEMINI_API_KEYS", "").strip()
        if keys_str:
            self.keys = [k.strip().strip('"').strip("'") for k in keys_str.split(",") if k.strip()]
        else:
            single = os.environ.get("GEMINI_API_KEY", "").strip()
            self.keys = [single] if single else []

        self._current_index = 0
        logger.info("[KeyManager] Initialised with %d key(s).", len(self.keys))
        print(f"--- [KeyManager] Initialised with {len(self.keys)} key(s) ---")

    # ------------------------------------------------------------------
    # Core API
    # ------------------------------------------------------------------

    def get_current_key(self) -> str | None:
        """Return whichever key is currently active."""
        if not self.keys:
            return None
        return self.keys[self._current_index]

    def rotate_key(self) -> bool:
        """
        Advance to the next key in the pool.
        Returns True if a new key is now active, False if the pool has only one entry
        (or is empty) and rotation is pointless.
        """
        if not self.keys or len(self.keys) <= 1:
            return False
        with self._lock:
            self._current_index = (self._current_index + 1) % len(self.keys)
        logger.warning("[KeyManager] Rotated to key index %d.", self._current_index)
        return True

    def iter_keys(self):
        """
        Yield every key in the pool exactly once, starting from the current key,
        wrapping around.  Advances the internal pointer on each step so that the
        last successfully-used key is remembered across calls.
        """
        if not self.keys:
            return
        n = len(self.keys)
        start = self._current_index
        for i in range(n):
            idx = (start + i) % n
            with self._lock:
                self._current_index = idx
            yield self.keys[idx]

    def mark_success(self, key: str) -> None:
        """Pin the current index to the key that just worked."""
        try:
            idx = self.keys.index(key)
            with self._lock:
                self._current_index = idx
        except ValueError:
            pass

    def get_all_keys(self) -> list:
        return list(self.keys)

    def key_count(self) -> int:
        return len(self.keys)
