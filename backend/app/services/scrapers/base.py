# Abstract BaseScraper — scrape() is error-safe and always returns [] on failure (Source: ARCH.md §3.6, cursorrules).
import logging
from abc import ABC, abstractmethod


class BaseScraper(ABC):
    source_name: str  # set on each subclass

    @abstractmethod
    async def fetch(self) -> list[dict]:
        """Fetch raw data from source. Return list of raw dicts."""
        ...

    async def scrape(self) -> list[dict]:
        """Call fetch(), catch ALL exceptions, return [] on error — never raise."""
        try:
            return await self.fetch()
        except Exception as e:
            logging.getLogger(__name__).error("[%s] Scrape failed: %s", self.source_name, e)
            return []
