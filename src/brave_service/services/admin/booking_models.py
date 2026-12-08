from dataclasses import dataclass
from typing import Mapping


@dataclass(frozen=True)
class UpdateBookingCommand:
    changes: Mapping[str, object]
