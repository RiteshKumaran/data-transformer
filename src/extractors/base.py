import logging
from abc import ABC, abstractmethod
from typing import Any

from src.models import RawRecord

logger = logging.getLogger(__name__)

class BaseExtractor(ABC):
   
    SOURCE_NAME: str = "unknown"

    def safe_extract(self, source: Any) -> RawRecord:
        try:
            return self.extract(source)
        except Exception as exc: 
            logger.error(
                "[%s] Extraction failed for source %r: %s",
                self.SOURCE_NAME,
                source,
                exc,
                exc_info=True,
            )
            return RawRecord(source_name=self.SOURCE_NAME)

    @abstractmethod
    def extract(self, source: Any) -> RawRecord:
        ...
