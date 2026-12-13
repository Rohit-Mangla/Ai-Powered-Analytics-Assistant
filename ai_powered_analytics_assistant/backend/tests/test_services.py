import pandas as pd
from app.services import overview, missing_analysis, clean_dataframe, quality

def test_overview():
    df = pd.DataFrame({"a":[1,2,2], "b":["x",None,"x"]})
    assert overview(df)["rows"] == 3
    assert overview(df)["duplicate_rows"] == 1

def test_missing():
    result = missing_analysis(pd.DataFrame({"a":[1,None]}))
    assert result[0]["missing"] == 1

def test_clean_preserves_input():
    df = pd.DataFrame({"a":[1,None,2]})
    cleaned, stats = clean_dataframe(df, missing_strategy="drop_rows")
    assert len(cleaned) == 2 and len(df) == 3
    assert stats["rows_removed"] == 1

def test_quality_range():
    score = quality(pd.DataFrame({"a":[1,2]}))["score"]
    assert 0 <= score <= 100
