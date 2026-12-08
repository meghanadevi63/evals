from typing import Any

from openpyxl import load_workbook

from app.services.parsers.base_parser import BaseDatasetParser, ParsedDataset
from app.utils.exceptions import InvalidFileFormatError


class ExcelDatasetParser(BaseDatasetParser):
    supported_extensions = (".xlsx", ".xlsm")

    def parse(self, file_path: str) -> ParsedDataset:
        try:
            wb = load_workbook(filename=file_path, read_only=True, data_only=True)
            sheet = wb.active
            if sheet is None:
                raise InvalidFileFormatError("Excel workbook has no active sheet.")

            rows_iter = sheet.iter_rows(values_only=True)
            header_row = next(rows_iter, None)
            if not header_row:
                raise InvalidFileFormatError("Excel sheet is empty.")

            headers = [
                str(col).strip() if col is not None and str(col).strip() else f"column_{i}"
                for i, col in enumerate(header_row)
            ]

            records: list[dict[str, Any]] = []
            for row in rows_iter:
                if row is None or all(cell is None for cell in row):
                    continue
                record = {
                    headers[i]: (row[i] if i < len(row) else None)
                    for i in range(len(headers))
                }
                records.append(record)

            wb.close()
        except InvalidFileFormatError:
            raise
        except Exception as exc:
            raise InvalidFileFormatError(f"Failed to parse Excel file: {exc}") from exc

        if not records:
            raise InvalidFileFormatError("Excel sheet contains no data rows.")

        columns, sample_values = self._build_metadata(records)
        return ParsedDataset(
            records=records,
            columns=columns,
            sample_values=sample_values,
            total_rows=len(records),
        )