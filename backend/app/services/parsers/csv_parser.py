import csv

from app.services.parsers.base_parser import BaseDatasetParser, ParsedDataset
from app.utils.exceptions import InvalidFileFormatError


class CSVDatasetParser(BaseDatasetParser):
    supported_extensions = (".csv",)

    def parse(self, file_path: str) -> ParsedDataset:
        try:
            with open(file_path, "r", encoding="utf-8-sig", newline="") as f:
                sample = f.read(4096)
                f.seek(0)
                try:
                    dialect = csv.Sniffer().sniff(sample)
                except csv.Error:
                    dialect = csv.excel

                reader = csv.DictReader(f, dialect=dialect)
                if not reader.fieldnames:
                    raise InvalidFileFormatError("CSV file is missing a header row.")

                records = [
                    {
                        (k.strip() if k else f"column_{idx}"): (
                            v.strip() if isinstance(v, str) else v
                        )
                        for idx, (k, v) in enumerate(row.items())
                    }
                    for row in reader
                ]
        except InvalidFileFormatError:
            raise
        except Exception as exc:
            raise InvalidFileFormatError(f"Failed to parse CSV file: {exc}") from exc

        if not records:
            raise InvalidFileFormatError("CSV file contains no data rows.")

        columns, sample_values = self._build_metadata(records)
        return ParsedDataset(
            records=records,
            columns=columns,
            sample_values=sample_values,
            total_rows=len(records),
        )