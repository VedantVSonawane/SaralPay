"""New installs copy deploy/.env.example, and Docker refuses the whole file if one line is wrong."""

import re
from pathlib import Path


def test_every_line_is_a_setting_or_a_comment():
    lines = (Path(__file__).parents[1] / "deploy" / ".env.example").read_text(encoding="utf-8").splitlines()
    assert [line for line in lines if not re.fullmatch(r"#.*|[A-Z_]+=.*|", line)] == []
