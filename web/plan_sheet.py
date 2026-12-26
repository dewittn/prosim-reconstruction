from collections.abc import Mapping
from dataclasses import dataclass, field

from web.saying import to_say

BOX_LABELS = {
    "parts": {
        "operator": to_say("Part machine {number} operator"),
        "training": to_say("Part machine {number} work or train"),
        "part_type": to_say("Part machine {number} part"),
        "hours": to_say("Part machine {number} hours"),
    },
    "assembly": {
        "operator": to_say("Assembly machine {number} operator"),
        "training": to_say("Assembly machine {number} work or train"),
        "part_type": to_say("Assembly machine {number} product"),
        "hours": to_say("Assembly machine {number} hours"),
    },
}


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
