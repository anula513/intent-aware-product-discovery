"""Phase 3, Step 2: build the synthetic search eval set (stage 1: intents + relevance).

Each eval query starts as a structured INTENT, e.g.
    {"product_type_name": "Dress", "colour_group_name": None,
     "index_group_name": "Ladieswear", "graphical_appearance_name": "Solid",
     "exclude_colour": "Black"}
A product is RELEVANT if it matches every filter in the intent (and not the excluded colour).

Relevance is computed by code from the catalog at eval time, so the eval files only store
intents + my own query text, never H&M product data (license rule 7B).

Stage 2 (separate script, later) turns each intent into natural shopper language with an LLM.

Run from the project root:
    python src/eval_queries.py               (300 queries, seed 42)
"""

import argparse
import json
import random
from pathlib import Path

import pandas as pd

PROJECT_ROOT = Path(__file__).resolve().parents[1]
PROCESSED = PROJECT_ROOT / "data" / "processed"
EVAL = PROJECT_ROOT / "eval"

OPTIONAL_FILTERS = ["colour_group_name", "index_group_name", "graphical_appearance_name"]
MIN_RELEVANT, MAX_RELEVANT = 3, 200        # skip intents that are too vague or too narrow


def relevant_ids(intent: dict, articles: pd.DataFrame) -> set:
    """All article_ids matching every filter in the intent."""
    mask = articles["product_type_name"] == intent["product_type_name"]
    for col in OPTIONAL_FILTERS:
        if intent.get(col):
            mask &= articles[col] == intent[col]
    if intent.get("exclude_colour"):
        mask &= articles["colour_group_name"] != intent["exclude_colour"]
    return set(articles.loc[mask, "article_id"])


def template_query(intent: dict) -> str:
    """Plain keyword version of the intent, e.g. 'solid dress ladieswear not black'.

    Uses H&M's own attribute words, so it favours keyword search. Kept only as a reference;
    the fair comparison uses the stage-2 shopper-language queries.
    """
    words = [intent.get("colour_group_name"), intent.get("graphical_appearance_name"),
             intent["product_type_name"], intent.get("index_group_name")]
    text = " ".join(w for w in words if w)
    if intent.get("exclude_colour"):
        text += f" not {intent['exclude_colour']}"
    return text.lower()


def sample_intent(seed_product: pd.Series, articles: pd.DataFrame, rng: random.Random) -> dict:
    """Build an intent from a real product, so it always describes something that exists."""
    intent = {"product_type_name": seed_product["product_type_name"]}
    for col in rng.sample(OPTIONAL_FILTERS, k=rng.randint(1, 2)):
        intent[col] = seed_product[col]

    # ~30% of queries get an exclusion ("not black") on a colour that exists for this type
    if rng.random() < 0.3 and not intent.get("colour_group_name"):
        same_type = articles[articles["product_type_name"] == intent["product_type_name"]]
        other_colours = sorted(set(same_type["colour_group_name"]) - {seed_product["colour_group_name"]})
        if other_colours:
            intent["exclude_colour"] = rng.choice(other_colours)
    return intent


def build(n_queries: int, seed: int) -> list[dict]:
    articles = pd.read_parquet(PROCESSED / "articles_clean.parquet")
    rng = random.Random(seed)
    seen, queries = set(), []

    attempts = 0
    while len(queries) < n_queries and attempts < n_queries * 50:
        attempts += 1
        seed_product = articles.iloc[rng.randrange(len(articles))]
        intent = sample_intent(seed_product, articles, rng)
        key = json.dumps(intent, sort_keys=True)
        if key in seen:
            continue
        n_rel = len(relevant_ids(intent, articles))
        if not MIN_RELEVANT <= n_rel <= MAX_RELEVANT:
            continue
        seen.add(key)
        queries.append({
            "query_id": f"q{len(queries) + 1:03d}",
            "intent": intent,
            "template_query": template_query(intent),
            "shopper_query": None,          # filled in stage 2 (LLM)
            "n_relevant": n_rel,
            "synthetic": True,
        })
    return queries


def save_jsonl(rows: list[dict], path: Path) -> None:
    with open(path, "w", encoding="utf-8") as f:
        for row in rows:
            f.write(json.dumps(row) + "\n")


def main(n_queries: int, seed: int) -> None:
    EVAL.mkdir(exist_ok=True)
    queries = build(n_queries, seed)

    random.Random(seed).shuffle(queries)
    half = len(queries) // 2
    dev, test = queries[:half], queries[half:]
    save_jsonl(dev, EVAL / "queries_dev.jsonl")
    save_jsonl(test, EVAL / "queries_test.jsonl")

    n_rel = pd.Series([q["n_relevant"] for q in queries])
    n_excl = sum(1 for q in queries if q["intent"].get("exclude_colour"))
    print(f"built {len(queries)} queries → dev {len(dev)} | test {len(test)} (test is locked until the final eval)")
    print(f"relevant products per query: median {n_rel.median():.0f}, min {n_rel.min()}, max {n_rel.max()}")
    print(f"queries with an exclusion ('not ...'): {n_excl}")
    print("examples:", [q["template_query"] for q in dev[:5]])


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Build the synthetic search eval set (stage 1).")
    parser.add_argument("--n", type=int, default=300, help="number of queries")
    parser.add_argument("--seed", type=int, default=42, help="random seed (same seed = same queries)")
    args = parser.parse_args()
    main(args.n, args.seed)