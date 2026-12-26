import sys
from datetime import date
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from brandops import brief, cli, report, voice  # noqa: E402
from brandops.numbers import made_up  # noqa: E402

EX = ROOT / "examples"
BRAND = cli.read(EX / "brand.yml")


def why(text):
    return [f.why for f in voice.check(text, BRAND)]


@pytest.mark.parametrize("text", [
    "The cables are knitted in, not printed. Wear it untucked.",
    "Buy 2, Get 1 Free on everything.",
    "100% cotton, regular fit.",
    "Free shipping on prepaid orders.",
    "Meet the committee at eleven.",
    "A care-free weekend.",
])
def test_clean_copy_passes(text):
    assert why(text) == []


@pytest.mark.parametrize("text,part", [
    ("A soft tee for summer", "'t-shirt'"), ("Elevate your wardrobe", "not a word"),
    ("Selling fast", "scarcity"), ("India's best sweater", "ranking"), ("Guaranteed not to shrink", "guarantee"),
    ("Loved by 10,000+ customers", "social proof"), ("Just ₹1,549", "prices"), ("Flat 30% off", "prices"),
    ("Every third one is free", "approved offer"), ("Delivered in 2 days", "delivery"),
    ("Wow! So good! Buy!", "exclamation"), ("word " * 30, "30 words")])
def test_problems_are_found(text, part):
    assert any(part in w for w in why(text)), why(text)


def test_position_and_code_blocks():
    found = voice.check("fine\n```\nselling fast\n```\nIt is selling fast", BRAND)
    assert [(f.line, f.col) for f in found] == [(5, 7)]


def test_deep_drops_quotes_that_are_not_in_the_copy():
    model = lambda s, u: {"findings": [{"quote": "so good", "why": "hype", "rewrite": "soft"}, {"quote": "made up", "why": "x", "rewrite": "y"}]}
    found = voice.deep("line one\nthis is so good", BRAND, model)
    assert [(f.line, f.col, f.text) for f in found] == [(2, 9, "so good")]


def test_check_command_exit_codes(tmp_path, capsys):
    good, bad = tmp_path / "good.md", tmp_path / "bad.md"
    good.write_text("Three rope cables down the front.")
    bad.write_text("Selling fast")
    args = ["--brand", str(EX / "brand.yml")]
    assert cli.main(["check", str(good), *args]) == 0
    assert cli.main(["check", str(good), str(bad), *args, "--format", "github"]) == 1
    assert "::error file=" in capsys.readouterr().out


# --- brief ---

def data(**kw):
    return {**cli.read(EX / "brief.yml"), **kw}


def test_budget_adds_up_and_weeks_cover_the_dates():
    b = data(budget=50001, channels={"a": 33.3, "b": 33.3, "c": 33.4})
    rows, days = brief.split(b)
    assert sum(r[2] for r in rows) == 50001 and days == 24
    w = brief.weeks(b)
    assert w[0][0] == b["start"] and w[-1][1] == b["end"] and len(w) == 4


@pytest.mark.parametrize("change,part", [
    ({"channels": {"a": 50, "b": 40}}, "add up to 90"), ({"end": date(2026, 1, 1)}, "before start"),
    ({"facts": []}, "missing: facts"), ({"budget": "lots"}, "above zero"), ({"start": "soon"}, "must be a date")])
def test_bad_brief_input(change, part):
    with pytest.raises(ValueError, match=part):
        brief.validate(data(**change))


def answer(**kw):
    return {"idea": "Show the knit up close.", "message": "Knitted in, not printed.", "proof": ["100% cotton"],
            "channels": {c: {"role": "Reach", "post": "Three rope cables. Buy 2, Get 1 Free."} for c in data()["channels"]},
            "weeks": ["a", "b", "c", "d"], "risks": ["Stock runs out in M"], **kw}


def test_brief_is_corrected_then_written():
    asked = []

    def model(system, ask):
        asked.append(ask)
        return answer(message="80% sold already, selling fast") if len(asked) == 1 else answer()
    a, notes = brief.write(data(), BRAND, model)
    assert notes == [] and "figures that are not in the input: 80" in asked[1] and "scarcity" in asked[1]
    text = brief.render(data(), a, notes)
    assert "| Meta ads | 70% | 42,000 | 1,750 |" in text and "| 4 | 29 Jan to 31 Jan | d |" in text


def test_brief_that_stays_wrong_says_so():
    a, notes = brief.write(data(), BRAND, lambda s, u: answer(weeks=["one"]))
    assert "Fix before using this" in brief.render(data(), a, notes)


def test_broken_answer_does_not_crash():
    a, notes = brief.write(data(), BRAND, lambda s, u: {"channels": ["x"], "weeks": "soon"})
    assert notes and brief.render(data(), a, notes)


def test_outline_needs_no_key(tmp_path):
    out = tmp_path / "b.md"
    assert cli.main(["brief", str(EX / "brief.yml"), "--outline", "-o", str(out)]) == 0
    assert "_To write_" in out.read_text()


# --- report ---

def full():
    rows, cur, dates = report.read_ads(EX / "ads-this-week.csv")
    before = report.read_ads(EX / "ads-last-week.csv")[0]
    rules = cli.read(EX / "report.yml")
    orders = report.read_orders(EX / "orders.csv", rules["utm_campaigns"])
    return rows, cur, dates, before, orders, rules


def test_totals_skip_the_summary_row():
    rows, cur, dates, *_ = full()
    t = report.total(rows)
    assert (t.spend, t.purchases, t.value, cur) == (10340, 14, 27700, "INR")
    assert dates == ("2027-01-11", "2027-01-17")
    assert t.roas == pytest.approx(27700 / 10340)


def test_real_orders():
    *_, orders, _ = full()
    w = orders["Winter Sweaters"]
    assert (w["orders"], w["cancelled"], w["revenue"], w["cod"]) == (3, 1, 4600, 2)
    assert orders["(no UTM)"]["orders"] == 1


def test_report_text():
    rows, cur, dates, before, orders, rules = full()
    text = report.render(rows, cur, dates, before, orders, rules["thresholds"])
    assert "CABLE-02 giant word** (Winter Sweaters) spent 2,100 with no purchase" in text
    assert "1 of 4 ads got under 100 impressions" in text
    assert "**Winter Sweaters** ROAS fell from 4.63 to 2.51" in text
    assert "| Winter Sweaters | 3 | 1 | 67% | 4,600 | 0.63 |" in text


def test_missing_columns_are_named(tmp_path):
    p = tmp_path / "x.csv"
    p.write_text("Campaign name,Impressions\nA,1\n")
    with pytest.raises(ValueError, match="spend, clicks, purchases, value"):
        report.read_ads(p)


def test_made_up_figures():
    assert made_up("Spend was 10,300 and ROAS 2.7", "10,340 and 2.68") == []
    assert made_up("ROAS will reach 5", "10,340 and 2.68") == ["5"]


def test_summary_with_invented_figures_is_left_out(tmp_path, monkeypatch, capsys):
    monkeypatch.setattr(report, "summary", lambda text: ("Up 400%", ["400"]))
    out = tmp_path / "r.md"
    assert cli.main(["report", str(EX / "ads-this-week.csv"), "--summary", "-o", str(out)]) == 0
    assert "400" not in out.read_text() and "left out" in capsys.readouterr().err
