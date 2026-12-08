from pathlib import Path

from app.services.parsers.base_parser import BaseDatasetParser
from app.services.parsers.csv_parser import CSVDatasetParser
from app.services.parsers.excel_parser import ExcelDatasetParser
from app.services.parsers.json_parser import JSONDatasetParser
from app.utils.exceptions import InvalidFileFormatError


class ParserFactory:
    _parsers: list[BaseDatasetParser] = [
        JSONDatasetParser(),
        CSVDatasetParser(),
        ExcelDatasetParser(),
    ]

    @classmethod
    def get_parser(cls, filename: str) -> BaseDatasetParser:
        ext = Path(filename).suffix.lower()
        for parser in cls._parsers:
            if ext in parser.supported_extensions:
                return parser

        supported = sorted(
            {ext for p in cls._parsers for ext in p.supported_extensions}
        )
        raise InvalidFileFormatError(
            f"Unsupported file extension '{ext}'. Supported types: {', '.join(supported)}"
        )