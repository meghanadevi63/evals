import json
from typing import Any

from app.services.parsers.base_parser import BaseDatasetParser, ParsedDataset
from app.utils.exceptions import InvalidFileFormatError


class JSONDatasetParser(BaseDatasetParser):
    supported_extensions = (".json", ".jsonl")

    def parse(self, file_path: str) -> ParsedDataset:
        try:
            with open(file_path, "r", encoding="utf-8") as f:
                raw_text = f.read().strip()
        except OSError as exc:
            raise InvalidFileFormatError(f"Unable to read JSON file: {exc}") from exc

        if not raw_text:
            raise InvalidFileFormatError("JSON file is empty.")

        rows = self._extract_rows(raw_text, file_path)
        if not rows:
            raise InvalidFileFormatError("JSON file contains no records.")

        normalized_rows = [
            row if isinstance(row, dict) else {"value": row} for row in rows
        ]
        columns, sample_values = self._build_metadata(normalized_rows)
        return ParsedDataset(
            records=normalized_rows,
            columns=columns,
            sample_values=sample_values,
            total_rows=len(normalized_rows),
        )

    def _extract_rows(self, raw_text: str, file_path: str) -> list[Any]:
        if file_path.lower().endswith(".jsonl"):
            return self._parse_jsonl(raw_text)

        try:
            parsed = json.loads(raw_text)
        except json.JSONDecodeError:
            # Fallback to JSONL if standard JSON load fails
            return self._parse_jsonl(raw_text)

        if isinstance(parsed, list):
            return parsed
        if isinstance(parsed, dict):
            for key in ("data", "records", "items", "rows"):
                if isinstance(parsed.get(key), list):
                    return parsed[key]
            return [parsed]

        raise InvalidFileFormatError("Unsupported JSON root structure.")

    @staticmethod
    def _parse_jsonl(raw_text: str) -> list[dict[str, Any]]:
        records: list[dict[str, Any]] = []
        for line_num, line in enumerate(raw_text.splitlines(), start=1):
            stripped = line.strip()
            if not stripped:
                continue
            try:
                obj = json.loads(stripped)
            except json.JSONDecodeError as exc:
                raise InvalidFileFormatError(
                    f"Invalid JSON on line {line_num}: {exc}"
                ) from exc
            records.append(obj if isinstance(obj, dict) else {"value": obj})
        return records