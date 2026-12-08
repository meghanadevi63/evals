from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from typing import Any


@dataclass
class ParsedDataset:
    records: list[dict[str, Any]]
    columns: list[str]
    sample_values: dict[str, Any] = field(default_factory=dict)
    total_rows: int = 0


class BaseDatasetParser(ABC):
    supported_extensions: tuple[str, ...] = ()

    @abstractmethod
    def parse(self, file_path: str) -> ParsedDataset:
        """Parse a dataset file into normalized row dictionaries and column metadata."""

    @staticmethod
    def _build_metadata(records: list[dict[str, Any]]) -> tuple[list[str], dict[str, Any]]:
        columns: list[str] = []
        seen: set[str] = set()
        sample_values: dict[str, Any] = {}

        for row in records:
            for key, value in row.items():
                if key not in seen:
                    seen.add(key)
                    columns.append(key)
                if key not in sample_values and value is not None and value != "":
                    sample_values[key] = value

        return columns, sample_values