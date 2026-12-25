from collections.abc import Mapping
from dataclasses import dataclass, field


@dataclass(frozen=True)
class Sheet:
    values: Mapping[str, str]
    is_saved: bool = False
    offers_unsent: bool = False
    was_changed: bool = False
    is_chosen: bool = False
    mistakes: Mapping[str, str] = field(default_factory=dict)

    def has_mistake_on(self, machine: int) -> bool:
        return any(name.startswith(f"m{machine}_") for name in self.mistakes)
