#!/usr/bin/env python3
"""Run the Recipe & Meal Intelligence Apify Actor and build a meal plan plus shopping list.

Standard library only. Used by the GitHub Action and usable as a CLI.
"""
from __future__ import annotations

import argparse
import csv
import json
import os
import pathlib
import re
import sys
import time
import urllib.error
import urllib.request

DEFAULT_ENDPOINT = (
    "https://api.apify.com/v2/acts/"
    "benthepythondev~recipe-intelligence/run-sync-get-dataset-items"
)
ACTOR_URL = "https://apify.com/benthepythondev/recipe-intelligence"
SEARCH_TYPES = ("name", "ingredient", "category", "area", "random")
CATEGORIES = (
    "Beef",
    "Chicken",
    "Dessert",
    "Lamb",
    "Miscellaneous",
    "Pasta",
    "Pork",
    "Seafood",
    "Side",
    "Starter",
    "Vegan",
    "Vegetarian",
    "Breakfast",
    "Goat",
)
AREAS = (
    "American",
    "British",
    "Canadian",
    "Chinese",
    "Croatian",
    "Dutch",
    "Egyptian",
    "Filipino",
    "French",
    "Greek",
    "Indian",
    "Irish",
    "Italian",
    "Jamaican",
    "Japanese",
    "Kenyan",
    "Malaysian",
    "Mexican",
    "Moroccan",
    "Polish",
    "Portuguese",
    "Russian",
    "Spanish",
    "Thai",
    "Tunisian",
    "Turkish",
    "Ukrainian",
    "Vietnamese",
)
MAX_LIST_ITEMS = 10
MAX_ITEM_LENGTH = 100
MAX_PLAN_SIZE = 30
CSV_FIELDS = (
    "recipe_key",
    "recipe_id",
    "plan_day",
    "name",
    "category",
    "area",
    "ingredients_count",
    "ingredients_text",
    "ingredients_list",
    "tags",
    "youtube_url",
    "source_url",
    "image",
    "extracted_at",
    "source",
)
SHOPPING_CSV_FIELDS = ("ingredient", "recipe_count", "recipes", "measures")


def env_int(name: str, default: int) -> int:
    raw = os.environ.get(name)
    if raw is None or raw.strip() == "":
        return default
    try:
        return int(raw)
    except ValueError as exc:
        raise SystemExit(f"{name} must be an integer, got {raw!r}") from exc


def env_bool(name: str, default: bool = False) -> bool:
    raw = os.environ.get(name)
    if raw is None or raw.strip() == "":
        return default
    return raw.strip().lower() in ("1", "true", "yes", "on")


def clean(value: object) -> str:
    if value is None:
        return ""
    return re.sub(r"\s+", " ", str(value)).strip()


def text(value: object) -> str:
    if value is None:
        return ""
    return str(value).strip()


def parse_search_type(value: object) -> str:
    raw = clean(value).lower()
    if raw not in SEARCH_TYPES:
        raise ValueError(f"search_type must be one of {', '.join(SEARCH_TYPES)}, got {value!r}")
    return raw


def parse_list(value: object) -> list[str]:
    if isinstance(value, (list, tuple)):
        items = [str(item) for item in value]
    else:
        items = re.split(r"[\r\n,]+", str(value or ""))
    out: list[str] = []
    for item in items:
        word = clean(item)
        if not word:
            continue
        if len(word) > MAX_ITEM_LENGTH:
            raise ValueError(f"list value exceeds {MAX_ITEM_LENGTH} characters: {word[:40]!r}")
        if word not in out:
            out.append(word)
    if len(out) > MAX_LIST_ITEMS:
        raise ValueError(f"at most {MAX_LIST_ITEMS} values are accepted")
    return out


def parse_category(value: object) -> str:
    raw = clean(value)
    if not raw:
        return ""
    for category in CATEGORIES:
        if category.lower() == raw.lower():
            return category
    raise ValueError(f"category must be one of {', '.join(CATEGORIES)}, got {value!r}")


def parse_area(value: object) -> str:
    raw = clean(value)
    if not raw:
        return ""
    for area in AREAS:
        if area.lower() == raw.lower():
            return area
    raise ValueError(f"area must be one of {', '.join(AREAS)}, got {value!r}")


def parse_max_results(value: object) -> int:
    try:
        limit = int(value)
    except (TypeError, ValueError) as exc:
        raise ValueError("max_results must be an integer between 1 and 200") from exc
    if not 1 <= limit <= 200:
        raise ValueError("max_results must be between 1 and 200")
    return limit


def parse_plan_size(value: object) -> int:
    try:
        size = int(value)
    except (TypeError, ValueError) as exc:
        raise ValueError(f"plan_size must be an integer between 1 and {MAX_PLAN_SIZE}") from exc
    if not 1 <= size <= MAX_PLAN_SIZE:
        raise ValueError(f"plan_size must be between 1 and {MAX_PLAN_SIZE}")
    return size


def parse_min_ingredients(value: object) -> int:
    if value is None or str(value).strip() == "":
        return 0
    try:
        count = int(str(value).strip())
    except ValueError as exc:
        raise ValueError("min_ingredients must be an integer from 0 to 50") from exc
    if not 0 <= count <= 50:
        raise ValueError("min_ingredients must be between 0 and 50")
    return count


def parse_max_ingredients(value: object) -> int:
    if value is None or str(value).strip() == "":
        return 0
    try:
        count = int(str(value).strip())
    except ValueError as exc:
        raise ValueError("max_ingredients must be an integer from 0 to 50") from exc
    if not 0 <= count <= 50:
        raise ValueError("max_ingredients must be between 0 and 50")
    return count


def parse_dedupe_days(value: object) -> int:
    try:
        days = int(value)
    except (TypeError, ValueError) as exc:
        raise ValueError("dedupe_days must be an integer between 1 and 365") from exc
    if not 1 <= days <= 365:
        raise ValueError("dedupe_days must be between 1 and 365")
    return days


def build_input(
    *,
    search_type: object = "random",
    search_query: object = "chicken",
    category: object = "",
    area: object = "",
    max_results: object = 10,
) -> dict:
    payload: dict = {
        "searchType": parse_search_type(search_type),
        "searchQuery": clean(search_query) or "chicken",
        "maxResults": parse_max_results(max_results),
    }
    category_value = parse_category(category)
    if category_value:
        payload["category"] = category_value
    area_value = parse_area(area)
    if area_value:
        payload["area"] = area_value
    return payload


def normalize_row(row: object) -> dict | None:
    if not isinstance(row, dict) or row.get("status") == "no_results":
        return None
    recipe_id = clean(row.get("id"))
    name = clean(row.get("name"))
    if not (recipe_id or name):
        return None
    category = clean(row.get("category"))
    area = clean(row.get("area"))

    ingredients: list[dict] = []
    raw_ingredients = row.get("ingredients")
    if isinstance(raw_ingredients, list):
        for entry in raw_ingredients:
            if isinstance(entry, dict):
                ingredient = clean(entry.get("ingredient"))
                measure = clean(entry.get("measure"))
            else:
                ingredient = clean(entry)
                measure = ""
            if ingredient:
                ingredients.append({"ingredient": ingredient, "measure": measure})
    if not ingredients:
        fallback = row.get("ingredients_list")
        if isinstance(fallback, str):
            fallback = fallback.split(";")
        if isinstance(fallback, list):
            for part in fallback:
                ingredient = clean(part)
                if ingredient:
                    ingredients.append({"ingredient": ingredient, "measure": ""})

    tags_value = row.get("tags")
    if isinstance(tags_value, list):
        tags = "; ".join(clean(tag) for tag in tags_value if clean(tag))
    else:
        tags = "; ".join(part for part in (clean(part) for part in str(tags_value or "").split(",")) if part)

    recipe_key = recipe_id or ":".join(part for part in (name, category, area) if part)
    return {
        "recipe_key": recipe_key,
        "recipe_id": recipe_id,
        "plan_day": "",
        "name": name,
        "category": category,
        "area": area,
        "ingredients_count": len(ingredients),
        "ingredients_text": "; ".join(
            f"{item['ingredient']} ({item['measure']})" if item["measure"] else item["ingredient"]
            for item in ingredients
        ),
        "ingredients_list": "; ".join(item["ingredient"] for item in ingredients),
        "ingredients": ingredients,
        "tags": tags,
        "youtube_url": clean(row.get("youtube_url")),
        "source_url": clean(row.get("source_url")),
        "image": clean(row.get("image")),
        "instructions": text(row.get("instructions")),
        "extracted_at": clean(row.get("extracted_at")),
        "source": "recipe-intelligence",
    }


def _matches(
    item: dict,
    *,
    include_ingredient: str,
    exclude_ingredients: list[str],
    min_ingredients: int,
    max_ingredients: int,
) -> bool:
    names = str(item.get("ingredients_list") or "").lower()
    if include_ingredient and include_ingredient not in names:
        return False
    if exclude_ingredients and any(term in names for term in exclude_ingredients):
        return False
    count = int(item.get("ingredients_count") or 0)
    if min_ingredients and count < min_ingredients:
        return False
    if max_ingredients and count > max_ingredients:
        return False
    return True


def parse_rows(
    response: object,
    *,
    include_ingredient: object = "",
    exclude_ingredients: object = "",
    min_ingredients: object = 0,
    max_ingredients: object = 0,
) -> list[dict]:
    """Accept the dataset JSON array, a single item, or a wrapped data object."""
    rows: object = response
    if isinstance(response, dict) and isinstance(response.get("data"), list):
        rows = response["data"]
    if isinstance(rows, dict):
        rows = [rows]
    if not isinstance(rows, list):
        return []
    include = clean(include_ingredient).lower()
    excludes = [value.lower() for value in parse_list(exclude_ingredients)]
    min_count = parse_min_ingredients(min_ingredients)
    max_count = parse_max_ingredients(max_ingredients)
    if max_count and max_count < min_count:
        raise ValueError("max_ingredients must be 0 or at least min_ingredients")
    out: list[dict] = []
    seen: set[str] = set()
    for row in rows:
        item = normalize_row(row)
        if not item:
            continue
        if not _matches(
            item,
            include_ingredient=include,
            exclude_ingredients=excludes,
            min_ingredients=min_count,
            max_ingredients=max_count,
        ):
            continue
        key = item["recipe_key"]
        if key in seen:
            continue
        seen.add(key)
        out.append(item)
    return out


def apply_seen(
    recipes: list[dict],
    state: dict,
    *,
    dedupe_days: int = 30,
    only_new: bool = True,
    plan_size: int = 5,
    now: float | None = None,
) -> tuple[list[dict], dict]:
    if not only_new:
        return recipes[:plan_size], state
    stamp = time.time() if now is None else now
    cutoff = stamp - dedupe_days * 86400
    pruned: dict[str, dict] = {}
    for key, entry in (state or {}).items():
        if not isinstance(entry, dict):
            continue
        seen_at = entry.get("seen_at")
        if not isinstance(seen_at, (int, float)) or seen_at < cutoff:
            continue
        pruned[key] = {
            "seen_at": seen_at,
            "name": entry.get("name") if isinstance(entry.get("name"), str) else "",
        }
    fresh: list[dict] = []
    for recipe in recipes:
        key = str(recipe.get("recipe_key") or "")
        if not key or key in pruned:
            continue
        fresh.append(recipe)
        pruned[key] = {"seen_at": stamp, "name": str(recipe.get("name") or "")}
        if len(fresh) >= plan_size:
            break
    return fresh, pruned


def _ingredient_key(name: object) -> str:
    return clean(name).strip(" .,;:").lower()


def build_shopping_list(recipes: list[dict]) -> list[dict]:
    items: dict[str, dict] = {}
    for recipe in recipes:
        label = str(recipe.get("name") or recipe.get("recipe_id") or "")
        for pair in recipe.get("ingredients") or []:
            if not isinstance(pair, dict):
                continue
            display = clean(pair.get("ingredient"))
            key = _ingredient_key(display)
            if not key:
                continue
            entry = items.get(key)
            if entry is None:
                entry = {"ingredient": display, "recipes": [], "measures": []}
                items[key] = entry
            if label and label not in entry["recipes"]:
                entry["recipes"].append(label)
            measure = clean(pair.get("measure"))
            if measure and measure not in entry["measures"]:
                entry["measures"].append(measure)
    out: list[dict] = []
    for key in sorted(items):
        entry = items[key]
        out.append(
            {
                "ingredient": entry["ingredient"],
                "recipe_count": len(entry["recipes"]),
                "recipes": "; ".join(entry["recipes"]),
                "measures": "; ".join(entry["measures"]),
            }
        )
    return out


def assign_plan_days(recipes: list[dict]) -> None:
    for index, recipe in enumerate(recipes, start=1):
        recipe["plan_day"] = f"Day {index}"


def format_digest(recipes: list[dict], shopping_list: list[dict]) -> str:
    count = len(recipes)
    if not count:
        return f"Recipe meal plan: 0 new recipes\n\nPowered by {ACTOR_URL}"
    plural = "recipe" if count == 1 else "recipes"
    lines = [f"Recipe meal plan: {count} new {plural}, {len(shopping_list)} shopping items", ""]
    for index, item in enumerate(recipes, start=1):
        day = item.get("plan_day") or f"Day {index}"
        meta = " | ".join(part for part in (item.get("category"), item.get("area")) if part)
        head = f"{index}. {day}: {item.get('name') or 'Recipe'}"
        if meta:
            head += f" ({meta})"
        if item.get("ingredients_count"):
            head += f" - {item['ingredients_count']} ingredients"
        lines.append(head)
        if item.get("youtube_url"):
            lines.append(f"   Video: {item['youtube_url']}")
        if item.get("source_url"):
            lines.append(f"   Recipe: {item['source_url']}")
    if shopping_list:
        lines.append("")
        lines.append(f"Shopping list ({len(shopping_list)} items):")
        for entry in shopping_list:
            detail = []
            if entry.get("measures"):
                detail.append(str(entry["measures"]))
            if int(entry.get("recipe_count") or 0) > 1:
                detail.append(f"x{entry['recipe_count']} recipes")
            suffix = f": {'; '.join(detail)}" if detail else ""
            lines.append(f"- {entry['ingredient']}{suffix}")
    lines.append("")
    lines.append(f"Powered by {ACTOR_URL}")
    return "\n".join(lines)


def request_rows(endpoint: str, payload: dict, token: str, *, probe: bool = False, timeout: int = 300) -> object:
    separator = "&" if "?" in endpoint else "?"
    url = f"{endpoint}{separator}timeout={timeout}&format=json&clean=true"
    headers = {
        "Authorization": f"Bearer {token}",
        "Content-Type": "application/json",
        "User-Agent": "recipe-intelligence-n8n-workflow/1.0",
    }
    if probe:
        headers["X-IE-Probe"] = "1"
    request = urllib.request.Request(
        url,
        data=json.dumps(payload).encode("utf-8"),
        headers=headers,
        method="POST",
    )
    try:
        with urllib.request.urlopen(request, timeout=timeout + 30) as response:
            body = response.read().decode("utf-8", "replace")
    except urllib.error.HTTPError as exc:
        detail = exc.read().decode("utf-8", "replace")[:500]
        raise RuntimeError(f"Apify Actor request failed with HTTP {exc.code}: {detail}") from exc
    except urllib.error.URLError as exc:
        raise RuntimeError(f"Apify Actor request failed: {exc.reason}") from exc
    try:
        return json.loads(body) if body.strip() else []
    except json.JSONDecodeError as exc:
        raise RuntimeError(f"Apify Actor returned non-JSON output: {body[:200]}") from exc


def write_github_output(path: str, outputs: dict[str, str]) -> None:
    with open(path, "a", encoding="utf-8") as handle:
        for key, value in outputs.items():
            if "\n" in value:
                handle.write(f"{key}<<RECIPE_PLAN_EOF\n{value}\nRECIPE_PLAN_EOF\n")
            else:
                handle.write(f"{key}={value}\n")


def _load_state(path: pathlib.Path) -> dict:
    if not path.is_file():
        return {}
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (json.JSONDecodeError, OSError):
        return {}
    return data if isinstance(data, dict) else {}


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Run the Recipe & Meal Intelligence Actor and build a meal plan plus shopping list.")
    parser.add_argument("--token", default=os.environ.get("APIFY_TOKEN") or os.environ.get("RECIPE_PLAN_APIFY_TOKEN"))
    parser.add_argument("--search-type", default=os.environ.get("RECIPE_PLAN_SEARCH_TYPE", "random"))
    parser.add_argument("--search-query", default=os.environ.get("RECIPE_PLAN_SEARCH_QUERY", "chicken"))
    parser.add_argument("--category", default=os.environ.get("RECIPE_PLAN_CATEGORY", ""))
    parser.add_argument("--area", default=os.environ.get("RECIPE_PLAN_AREA", ""))
    parser.add_argument("--max-results", type=int, default=env_int("RECIPE_PLAN_MAX_RESULTS", 10))
    parser.add_argument("--plan-size", type=int, default=env_int("RECIPE_PLAN_SIZE", 5))
    parser.add_argument("--include-ingredient", default=os.environ.get("RECIPE_PLAN_INCLUDE_INGREDIENT", ""))
    parser.add_argument("--exclude-ingredients", default=os.environ.get("RECIPE_PLAN_EXCLUDE_INGREDIENTS", ""))
    parser.add_argument("--min-ingredients", default=os.environ.get("RECIPE_PLAN_MIN_INGREDIENTS", "0"))
    parser.add_argument("--max-ingredients", default=os.environ.get("RECIPE_PLAN_MAX_INGREDIENTS", "0"))
    parser.add_argument(
        "--only-new",
        action="store_true",
        default=env_bool("RECIPE_PLAN_ONLY_NEW", True),
        help="Drop recipe keys already recorded in --state-path within --dedupe-days",
    )
    parser.add_argument(
        "--include-seen",
        action="store_true",
        help="Ignore the state file and keep previously planned recipes",
    )
    parser.add_argument("--state-path", default=os.environ.get("RECIPE_PLAN_STATE_PATH", "recipe-plan-seen.json"))
    parser.add_argument("--dedupe-days", type=int, default=env_int("RECIPE_PLAN_DEDUPE_DAYS", 30))
    parser.add_argument("--output", default=os.environ.get("RECIPE_PLAN_OUTPUT_PATH", "recipe-meal-plan.json"))
    parser.add_argument("--csv-output", default=os.environ.get("RECIPE_PLAN_CSV_PATH", "recipe-meal-plan.csv"))
    parser.add_argument("--shopping-output", default=os.environ.get("RECIPE_PLAN_SHOPPING_PATH", "shopping-list.json"))
    parser.add_argument("--shopping-csv", default=os.environ.get("RECIPE_PLAN_SHOPPING_CSV_PATH", "shopping-list.csv"))
    parser.add_argument("--github-output", default="")
    parser.add_argument("--endpoint", default=os.environ.get("RECIPE_PLAN_ENDPOINT", DEFAULT_ENDPOINT))
    parser.add_argument("--timeout", type=int, default=env_int("RECIPE_PLAN_TIMEOUT", 300))
    parser.add_argument("--probe", action="store_true", help="Add the X-IE-Probe header for live QA checks")
    parser.add_argument("--dry-run", action="store_true", help="Print the Actor input and filters without a request")
    args = parser.parse_args(argv)

    only_new = bool(args.only_new) and not bool(args.include_seen)
    try:
        payload = build_input(
            search_type=args.search_type,
            search_query=args.search_query,
            category=args.category,
            area=args.area,
            max_results=args.max_results,
        )
        plan_size = parse_plan_size(args.plan_size)
        min_ingredients = parse_min_ingredients(args.min_ingredients)
        max_ingredients = parse_max_ingredients(args.max_ingredients)
        if max_ingredients and max_ingredients < min_ingredients:
            raise ValueError("max_ingredients must be 0 or at least min_ingredients")
        exclude = parse_list(args.exclude_ingredients)
        include = clean(args.include_ingredient)
        dedupe_days = parse_dedupe_days(args.dedupe_days)
        if args.timeout < 1:
            raise ValueError("timeout must be at least 1 second")
    except ValueError as exc:
        print(f"Invalid input: {exc}", file=sys.stderr)
        return 2

    if args.dry_run:
        print(
            json.dumps(
                {
                    "endpoint": args.endpoint,
                    "input": payload,
                    "filters": {
                        "includeIngredient": include,
                        "excludeIngredients": exclude,
                        "minIngredients": min_ingredients,
                        "maxIngredients": max_ingredients,
                        "planSize": plan_size,
                        "onlyNew": only_new,
                        "dedupeDays": dedupe_days,
                    },
                },
                indent=2,
            )
        )
        return 0

    if not args.token:
        print("Set APIFY_TOKEN or pass --token", file=sys.stderr)
        return 2

    try:
        response = request_rows(args.endpoint, payload, args.token, probe=args.probe, timeout=args.timeout)
    except RuntimeError as exc:
        print(str(exc), file=sys.stderr)
        return 1

    recipes = parse_rows(
        response,
        include_ingredient=include,
        exclude_ingredients=args.exclude_ingredients,
        min_ingredients=min_ingredients,
        max_ingredients=max_ingredients,
    )
    state_path = pathlib.Path(args.state_path)
    new_state = None
    if only_new:
        state = _load_state(state_path)
        recipes, new_state = apply_seen(
            recipes,
            state,
            dedupe_days=dedupe_days,
            only_new=True,
            plan_size=plan_size,
        )
    else:
        recipes = recipes[:plan_size]
    assign_plan_days(recipes)
    shopping_list = build_shopping_list(recipes)
    digest = format_digest(recipes, shopping_list)

    output_path = pathlib.Path(args.output)
    if output_path.parent and not output_path.parent.exists():
        output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text(json.dumps(recipes, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")

    csv_path = pathlib.Path(args.csv_output)
    if csv_path.parent and not csv_path.parent.exists():
        csv_path.parent.mkdir(parents=True, exist_ok=True)
    with csv_path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=CSV_FIELDS, extrasaction="ignore")
        writer.writeheader()
        for row in recipes:
            writer.writerow(row)

    shopping_path = pathlib.Path(args.shopping_output)
    if shopping_path.parent and not shopping_path.parent.exists():
        shopping_path.parent.mkdir(parents=True, exist_ok=True)
    shopping_path.write_text(json.dumps(shopping_list, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")

    shopping_csv_path = pathlib.Path(args.shopping_csv)
    if shopping_csv_path.parent and not shopping_csv_path.parent.exists():
        shopping_csv_path.parent.mkdir(parents=True, exist_ok=True)
    with shopping_csv_path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=SHOPPING_CSV_FIELDS, extrasaction="ignore")
        writer.writeheader()
        for row in shopping_list:
            writer.writerow(row)

    if new_state is not None:
        state_path.parent.mkdir(parents=True, exist_ok=True)
        state_path.write_text(json.dumps(new_state, indent=2, sort_keys=True) + "\n", encoding="utf-8")

    print(digest)
    print(f"\nSaved {len(recipes)} recipes to {output_path} and {csv_path}")
    print(f"Saved {len(shopping_list)} shopping items to {shopping_path} and {shopping_csv_path}")
    if args.github_output:
        write_github_output(
            args.github_output,
            {
                "count": str(len(recipes)),
                "shopping_count": str(len(shopping_list)),
                "digest": digest,
                "output_path": str(output_path),
                "csv_path": str(csv_path),
                "shopping_output": str(shopping_path),
                "shopping_csv": str(shopping_csv_path),
            },
        )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
