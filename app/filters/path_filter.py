import logging


class PathFilter(logging.Filter):
    def __init__(self, exclude_paths=None):
        super().__init__()
        self.exclude_paths = exclude_paths or []

    def filter(self, record):
        # Uvicorn's access log records typically have the path at args[2]
        if len(record.args) > 2 and isinstance(record.args[2], str):
            request_path = record.args[2].split("?")[0]  # Remove query parameters
            if request_path in self.exclude_paths:
                return False  # Exclude this record
        return True  # Include all other records
