# brand-ops-toolkit

Three commands for running a brand's marketing week.

| Command | What it does | Needs a key |
|---|---|---|
| `check` | Flags off-brand words, claims without proof, unapproved offers and prices in any copy | No (`--deep` does) |
| `brief` | Turns a short YAML file into a campaign brief with budget, calendar and channel copy | Yes (`--outline` does not) |
| `report` | Weekly ad report from an Ads Manager export, with real ROAS from store orders | No (`--summary` does) |

## Setup

```bash
pip install -r requirements.txt
cp .env.example .env          # only for brief, --deep and --summary
set -a; . ./.env; set +a
```

`MODEL_PROVIDER` is `gemini`, `openai` or `anthropic`.

Copy `examples/brand.yml` and fill it in for your brand. The other files in `examples/` show what each command expects, with made-up data.

## check

```bash
python3 -m brandops check content/*.md --brand examples/brand.yml
echo "Selling fast! Flat 30% off" | python3 -m brandops check - --brand examples/brand.yml
```

It prints file, line and reason, and exits with 1 when there are errors. Scarcity, ranking, guarantee, health, green and social-proof claims are flagged by default. If a claim is true, add its exact wording to `proven`. That silences that wording and nothing else.

`--deep` asks a model about tone as well. Findings that do not quote the copy word for word are dropped.

Pull requests that change `content/` get the same check, with notes on the lines.

## brief

```bash
python3 -m brandops brief examples/brief.yml --brand examples/brand.yml -o brief.md
```

Dates, weeks and the budget split are calculated in code. The model writes the idea, the copy per channel, the weekly plan and the risks. Its text goes through `check`, and any figure that is not in your input is refused. It gets one correction. Whatever is still wrong is listed at the top of the brief.

## report

In Ads Manager, export at ad level with these columns: amount spent, impressions, reach, link clicks, adds to cart, checkouts initiated, purchases, purchases conversion value.

```bash
python3 -m brandops report ads.csv --previous last-week.csv --orders orders.csv --rules examples/report.yml -o report.md
```

`--orders` takes a Shopify order export. Cancelled, voided and refunded orders are left out, because Meta keeps counting cash-on-delivery orders after they are cancelled. Orders are tied to campaigns by `utm_campaign` in the order's note attributes, so this needs a checkout that saves UTMs there. Map them in `report.yml`.

Only order number, status, amounts, payment method and UTMs are read from the order file. `--summary` sends the finished report to the model, never the order file. CSV files outside `examples/` are git-ignored because exports hold customer details.

## Limits

- `check` matches wording. It does not know whether a claim is true, and it is not legal review.
- Frequency is impressions divided by reach. Reach is added up across rows, so export the period as one block and not day by day.
- Small numbers swing a lot. A campaign with 6 orders can double or halve its ROAS on one of them.
