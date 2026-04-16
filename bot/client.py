# bot/client.py
# Responsibility: Low-level Binance Futures Testnet REST API wrapper.
#                 Handles authentication, HMAC-SHA256 signing, and HTTP transport.

import hashlib
import hmac
import time
from urllib.parse import urlencode
from time import sleep

import httpx
from dotenv import load_dotenv
import os
from typing import Any

from bot.logging_config import get_logger

load_dotenv()

logger = get_logger(__name__)

# ── Custom exceptions ──────────────────────────────────────────────────────────

class BinanceAPIError(Exception):
    """Raised when the Binance API returns a non-200 HTTP response."""

    def __init__(self, status_code: int, message: str):
        self.status_code = status_code
        self.message = message
        super().__init__(f"[HTTP {status_code}] {message}")


# ── Client ─────────────────────────────────────────────────────────────────────

class BinanceClient:
    """Wrapper around the Binance Futures Testnet REST API.

    Handles:
    - Loading credentials from environment variables
    - HMAC-SHA256 request signing
    - Attaching required headers
    - Raw HTTP requests via httpx
    - Structured error handling for API and network failures
    """

    BASE_URL = "https://testnet.binancefuture.com"
    ORDER_ENDPOINT = "/fapi/v1/order"
    MAX_NETWORK_RETRIES = 2
    RETRY_DELAY_SECONDS = 0.6

    def __init__(self) -> None:
        """Load credentials from .env and initialise the httpx client."""
        self.api_key = os.getenv("BINANCE_API_KEY", "").strip()
        self.api_secret = os.getenv("BINANCE_API_SECRET", "").strip()

        if not self.api_key:
            raise EnvironmentError(
                "BINANCE_API_KEY is not set. "
                "Copy .env.example to .env and add your Binance Testnet credentials."
            )
        if not self.api_secret:
            raise EnvironmentError(
                "BINANCE_API_SECRET is not set. "
                "Copy .env.example to .env and add your Binance Testnet credentials."
            )

        self._http = httpx.Client(
            base_url=self.BASE_URL,
            timeout=httpx.Timeout(10.0, connect=5.0),
        )
        self._time_offset_ms = self._compute_time_offset_ms()
        logger.debug("BinanceClient initialised — base URL: %s", self.BASE_URL)

    def _compute_time_offset_ms(self) -> int:
        """Estimate local-to-server clock offset in milliseconds.

        Returns 0 if the public server-time endpoint is unavailable.
        """
        try:
            response = self._http.get("/fapi/v1/time")
            if response.status_code != 200:
                return 0

            payload = response.json()
            server_time = int(payload.get("serverTime", 0) or 0)
            if server_time <= 0:
                return 0

            local_time = int(time.time() * 1000)
            offset = server_time - local_time
            logger.debug("Estimated Binance server time offset: %sms", offset)
            return offset
        except Exception:
            return 0

    # ── Signing ────────────────────────────────────────────────────────────────

    def _sign_params(self, params: dict[str, Any]) -> dict[str, Any]:
        """Add ``timestamp`` and HMAC-SHA256 ``signature`` to *params*.

        Args:
            params: Unsigned request parameters.

        Returns:
            A new dict containing all original params plus
            ``timestamp`` and ``signature``.
        """
        signed = dict(params)
        signed["timestamp"] = int(time.time() * 1000) + self._time_offset_ms
        signed.setdefault("recvWindow", 5000)

        query_string = urlencode(signed)
        signature = hmac.new(
            self.api_secret.encode("utf-8"),
            query_string.encode("utf-8"),
            hashlib.sha256,
        ).hexdigest()

        signed["signature"] = signature
        return signed

    # ── Headers ────────────────────────────────────────────────────────────────

    def _get_headers(self) -> dict[str, str]:
        """Return Binance required authentication headers."""
        return {"X-MBX-APIKEY": self.api_key}

    # ── Request ────────────────────────────────────────────────────────────────

    def place_order(self, params: dict[str, Any]) -> dict[str, Any]:
        """Sign and POST an order to ``/fapi/v1/order``.

        Logs the request params (with signature masked) and the full response.
        Raises :class:`BinanceAPIError` on non-200 responses and propagates
        ``httpx`` transport errors with clear messages.

        Args:
            params: Unsigned order parameters (symbol, side, type, qty, etc.).

        Returns:
            Parsed JSON response from Binance as a Python dict.

        Raises:
            BinanceAPIError: Non-200 HTTP response from Binance.
            httpx.TimeoutException: Request timed out before a response arrived.
            httpx.ConnectError: Could not reach the Binance Testnet endpoint.
        """
        signed_params = self._sign_params(params)

        # Log request — mask the signature for security
        loggable = {k: ("***" if k == "signature" else v) for k, v in signed_params.items()}
        logger.debug("Sending order request → %s", loggable)

        attempts = self.MAX_NETWORK_RETRIES + 1
        for attempt in range(1, attempts + 1):
            try:
                response = self._http.post(
                    self.ORDER_ENDPOINT,
                    params=signed_params,
                    headers=self._get_headers(),
                )
                break
            except httpx.TimeoutException as exc:
                is_last_attempt = attempt == attempts
                logger.warning(
                    "Timeout while contacting Binance Testnet (attempt %s/%s): %s",
                    attempt,
                    attempts,
                    exc,
                )
                if is_last_attempt:
                    raise httpx.TimeoutException(
                        "The request to Binance Testnet timed out after retries. "
                        "Check your internet connection and try again."
                    ) from exc
                sleep(self.RETRY_DELAY_SECONDS * attempt)
            except httpx.ConnectError as exc:
                is_last_attempt = attempt == attempts
                logger.warning(
                    "Connection error while contacting Binance Testnet (attempt %s/%s): %s",
                    attempt,
                    attempts,
                    exc,
                )
                if is_last_attempt:
                    raise httpx.ConnectError(
                        "Could not connect to Binance Testnet (testnet.binancefuture.com) after retries. "
                        "This can be caused by temporary DNS/network issues."
                    ) from exc
                sleep(self.RETRY_DELAY_SECONDS * attempt)

        logger.debug(
            "Received response [HTTP %s]: %s",
            response.status_code,
            response.text,
        )

        # Raise on any non-200 response
        if response.status_code != 200:
            try:
                error_body = response.json()
                error_msg = error_body.get("msg", response.text)
                error_code = error_body.get("code", response.status_code)
            except Exception:
                error_msg = response.text
                error_code = response.status_code

            logger.error(
                "Binance API error [HTTP %s | code %s]: %s",
                response.status_code,
                error_code,
                error_msg,
            )
            raise BinanceAPIError(response.status_code, f"(code {error_code}) {error_msg}")

        return response.json()

    def close(self) -> None:
        """Close the underlying httpx client."""
        self._http.close()
        logger.debug("BinanceClient HTTP session closed.")

    # ── Context manager support ────────────────────────────────────────────────

    def __enter__(self) -> "BinanceClient":
        return self

    def __exit__(self, exc_type: Any, exc_val: Any, exc_tb: Any) -> None:
        self.close()
