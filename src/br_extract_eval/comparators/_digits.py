from __future__ import annotations

import re


def only_digits(value: object) -> str:
    return re.sub(r"\D", "", "" if value is None else str(value))
