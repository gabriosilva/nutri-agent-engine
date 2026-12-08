from typing import Generic, TypeVar, List, Sequence

from pydantic import BaseModel

T = TypeVar('T', bound=BaseModel)
