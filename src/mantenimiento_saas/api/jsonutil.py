# -*- coding: utf-8 -*-
from __future__ import annotations

import json
from typing import Any

import pandas as pd


def records_from_dataframe(df: pd.DataFrame) -> list[dict[str, Any]]:
    if df.empty:
        return []
    raw = df.to_json(orient="records", date_format="iso", default_handler=str)
    return json.loads(raw)
