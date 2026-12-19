# Recipe Meal Plan & Shopping List: n8n Workflow and GitHub Action

An importable **n8n workflow** and matching **GitHub Action** that run the [Recipe & Meal Intelligence](https://apify.com/benthepythondev/recipe-intelligence) Apify Actor on a schedule, keep recipes you have not planned in the last 30 days, cap the plan to the number of days you want, merge every ingredient into one shopping list, send a digest to Slack and append recipe rows and shopping list rows to Google Sheets. It is built for meal-planning and grocery-list automators, developers prototyping cooking apps, nutrition and meal-prep planners, and n8n users who want structured recipes without running a self-hosted recipe manager.

The workflow calls the Apify Actor with one API token. It needs no recipe API key, no login, no cookie, no LLM provider key and no database. If no recipe is new, the Code node returns no items and the Slack and Sheets nodes are skipped.

## What is in this repository

- `workflows/recipe-meal-plan.json`: importable n8n workflow with sticky notes, a Set node for every plan setting, an HTTP Request to the Actor run-sync endpoint, a Code node that normalizes recipes, filters by ingredient and ingredient count, drops recipe IDs seen in the last 30 days, caps the plan to `planSize`, assigns `Day 1` to `Day N`, merges ingredients into one shopping list, builds a digest, a Slack digest node and two Google Sheets append branches.
- `action.yml` and `scripts/run_recipe_plan.py`: composite GitHub Action and standard-library Python CLI that run the same Actor, apply the same filters and dedupe, and write a recipe JSON array, recipe CSV, shopping list JSON and shopping list CSV plus a digest.
- `examples/raw-run.json`: five raw rows returned by the Actor on 19 December 2026 for the Vegetarian category, maxResults 5.
- `examples/real-run.json`, `examples/shopping-list.json` and `examples/shopping-list.csv`: the five normalized meal plan rows and 33 merged shopping list items built from that run.
- `examples/input-real-run.json`: the Actor input used for that run.
- `data/actor.json`: snapshot of the public Apify Store metadata, current pricing and input schema, checked by `scripts/generate_snapshot.py --check`.
- `tests/`: offline tests for the workflow JSON, the Code node logic, the runner CLI, the mock Apify endpoint, the real-run fixtures and the published bundle.
- `docs/listing-research.md` and `docs/launch-plan.md`: listing research and launch notes.

## Quick start in n8n

1. Create an n8n **HTTP Request** credential of type **Header Auth**. Set the header name to `Authorization` and the value to `Bearer YOUR_APIFY_TOKEN` (the full header looks like `Authorization: Bearer YOUR_APIFY_TOKEN`). Never paste a token into the workflow JSON.
2. In n8n, create a new workflow, choose **Import from File** and select `workflows/recipe-meal-plan.json`.
3. Open **Set plan settings** and edit the values. The defaults pick random recipes, request up to 10 recipes, keep 5 for the week, skip recipes planned in the last 30 days and leave a Slack webhook placeholder.
4. Select your Header Auth credential on **Run Recipe & Meal Intelligence**.
5. Replace the Slack webhook URL in **Set plan settings** and the Google Sheet ID on both Google Sheets nodes. Create two tabs named `Recipe Meal Plan` and `Shopping List`, or change the tab names on the nodes. Disable either destination if you only need one.
6. Click **Execute workflow** once to confirm rows, then activate the **Every Friday 16:00** schedule.

If no recipes are returned, or every recipe was planned within `dedupeDays`, the Code node returns no items and the Slack and Sheets nodes are skipped.

## Plan settings

| Setting | Default | What it does |
|---|---|---|
| `searchType` | `random` | Actor search mode: `name`, `ingredient`, `category`, `area` or `random`. Random returns up to 10 recipes per run. |
| `searchQuery` | `chicken` | Recipe name or ingredient for `name` and `ingredient` searches, for example `pasta` or `garlic`. |
| `category` | empty | Meal category for `category` searches or an extra filter: `Beef`, `Chicken`, `Dessert`, `Lamb`, `Miscellaneous`, `Pasta`, `Pork`, `Seafood`, `Side`, `Starter`, `Vegan`, `Vegetarian`, `Breakfast` or `Goat`. |
| `area` | empty | Cuisine for `area` searches or an extra filter, for example `Italian`, `Mexican`, `Indian`, `Spanish` or `Japanese`. |
| `maxResults` | `10` | Maximum recipe rows the Actor returns, 1 to 200. This is the per-run result cap for billing. |
| `planSize` | `5` | Maximum recipes kept for the meal plan and used to build the shopping list, 1 to 30. |
| `includeIngredient` | empty | Keep only recipes whose ingredient list contains this text, for example `garlic`. |
| `excludeIngredients` | empty | Comma-separated ingredients to avoid, for example `mushrooms, olives`. Any match drops the recipe. |
| `minIngredients` | `0` | Minimum ingredient count per recipe, 0 to 50. `0` keeps all. |
| `maxIngredients` | `0` | Maximum ingredient count per recipe, 0 to 50. `0` means no upper limit. |
| `dedupeDays` | `30` | Days a planned recipe ID stays in n8n workflow static data before it may enter a plan again. |
| `slackWebhookUrl` | placeholder | Slack incoming webhook used by **Send Slack digest**. |

For `category` and `area` searches the `category` and `area` fields take precedence; the Actor falls back to `searchQuery` when the matching field is empty. The workflow sends `searchType`, `searchQuery`, `maxResults` and, when set, `category` and `area` to the Actor input schema. The Code node repeats the include, exclude and ingredient count filters after the Actor saves rows, so local filters cannot produce stale or unwanted recipes.

## Output fields

Each selected recipe becomes one flat row for Google Sheets, JSON and CSV. The JSON and the n8n Code node payload also keep the paired ingredient data until it is merged.

| Field | Example from `examples/real-run.json` |
|---|---|
| `recipe_key` | `53158` |
| `recipe_id` | `53158` |
| `plan_day` | `Day 1` |
| `name` | `Air fryer patatas bravas` |
| `category` | `Vegetarian` |
| `area` | `Spanish` |
| `ingredients_count` | `8` |
| `ingredients_text` | `Potatoes (900g); Olive Oil (3 tablespoons); Onion (1 chopped); ...` |
| `ingredients_list` | `Potatoes; Olive Oil; Onion; Garlic; ...` |
| `tags` | empty for the example rows, or `Meat; Casserole` when the Actor returns tags |
| `youtube_url` | `https://www.youtube.com/watch?v=kzLaw6PG2UY` |
| `source_url` | `https://www.bbcgoodfood.com/recipes/air-fryer-patatas-bravas` |
| `image` | `https://www.themealdb.com/images/media/meals/3m8yae1763257951.jpg` |
| `instructions` | full step text in JSON; omitted from the CSV |
| `extracted_at` | `2026-12-19T08:33:24.000000` |
| `source` | `recipe-intelligence` |

Each merged shopping item has four fields:

| Field | Example from `examples/shopping-list.json` |
|---|---|
| `ingredient` | `Olive Oil` |
| `recipe_count` | `4` |
| `recipes` | `Air fryer patatas bravas; Algerian Flafla (Bell Pepper Salad); Aubergine & hummus grills; Aubergine couscous salad` |
| `measures` | `3 tablespoons; 1 tablespoon; 2 tablespoons` |

## Shopping list aggregation

The Code node and the Python runner merge ingredients across the selected recipes by ingredient name, ignoring case and trailing punctuation. `Olive Oil` in one recipe and `olive oil.` in another become one `Olive Oil` item. Every distinct measure is kept in order, and `recipe_count` plus `recipes` shows which planned recipes need that item. Items are sorted alphabetically by ingredient for a shop-ready list. The n8n workflow writes merged items to the `Shopping List` tab; the CLI and Action write `shopping-list.json` and `shopping-list.csv`.

## Deduplication

Each recipe gets a `recipe_key` from its `id`, with a `name:category:area` fallback when the id is missing. The n8n Code node keeps planned keys in workflow static data for `dedupeDays` (30 by default). The GitHub Action and CLI keep planned keys in `state_path` and prune entries older than `dedupe_days`.

Only recipes that enter the plan are recorded as seen, so recipes dropped by `planSize`, filters or duplicates stay available on the next run. A failed Apify request leaves the state file untouched, and the n8n workflow stops at the failed HTTP node instead of sending an empty digest. Use `--include-seen` in the CLI or change `dedupeDays` in n8n to plan from the full catalog again.

## GitHub Action

```yaml
name: Weekly recipe meal plan
on:
  schedule:
    - cron: "0 16 * * 5"
  workflow_dispatch:

jobs:
  meal-plan:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
      - uses: actions/cache@v4
        with:
          path: recipe-plan-seen.json
          key: recipe-plan-seen
      - uses: benthepythondev00/recipe-intelligence-n8n-workflow@v1.0.0
        id: plan
        with:
          apify_token: ${{ secrets.APIFY_TOKEN }}
          search_type: category
          category: Vegetarian
          max_results: "10"
          plan_size: "5"
          dedupe_days: "30"
          only_new: "true"
      - run: echo "${{ steps.plan.outputs.digest }}"
```

The Action exposes `count`, `shopping_count`, `digest`, `output_path`, `csv_path`, `shopping_output` and `shopping_csv` outputs. It accepts `search_type`, `search_query`, `category`, `area`, `max_results`, `plan_size`, `include_ingredient`, `exclude_ingredients`, `min_ingredients`, `max_ingredients`, `only_new`, `state_path`, `dedupe_days`, `output_path`, `csv_path`, `shopping_output` and `shopping_csv` inputs.

The runner also works on its own:

```bash
APIFY_TOKEN=your_token python3 scripts/run_recipe_plan.py \
  --search-type category --category Vegetarian --max-results 10 --plan-size 5 \
  --output recipe-meal-plan.json --csv-output recipe-meal-plan.csv \
  --shopping-output shopping-list.json --shopping-csv shopping-list.csv
```

Use `--dry-run` to print the Actor input and filters without a request, and `--probe` to add the `X-IE-Probe: 1` header on a live QA call.

## Cost and data source

The Actor uses Apify pay-per-event pricing. On 19 December 2026 the Free plan charged `$0.00005` per run start and `$0.005` per saved recipe (`$5.00` per 1,000 results). Bronze charged `$0.0045` per recipe (`$4.50` per 1,000), Silver `$0.00425` (`$4.25` per 1,000) and Gold `$0.004` (`$4.00` per 1,000); the Apify Store page listed from `$4.00` per 1,000 results on that date. Check the [Actor page](https://apify.com/benthepythondev/recipe-intelligence) for current rates.

Dated examples on the Free plan: 5 saved recipes cost about `$0.02505`, 10 saved recipes about `$0.05005`. Local filters and `planSize` run after the Actor saves rows, so a run is billed for the rows `maxResults` returns, not for how many recipes enter the week's plan. The default workflow requests up to 10 recipes; setting `maxResults` to 5 halves the default result cost.

The Actor reads TheMealDB public data through its official API endpoints, so this workflow needs no recipe API key of its own. TheMealDB's [terms of use](https://www.themealdb.com/terms_of_use.php) (read 19 December 2026) say: "You can scrape, copy and modify any content returned from the API, as long as you use the official end points." They also say "You cannot publish apps to an appstore unless you are a paid subscriber" for free API usage and "You cannot resell our API in any way without specific permission." The workflow calls the Apify Actor, not TheMealDB directly, and links back to TheMealDB and the original recipe source where that data is present. This repository is not affiliated with or endorsed by TheMealDB. It is also not affiliated with or endorsed by Apify.

## How it compares

Prices, user counts and view counts checked 19 December 2026.

| Alternative | Price | What it does | What this bundle adds |
|---|---|---|---|
| [Mealie weekly dinner meal plan template](https://n8n.io/workflows/2586-weekly-dinner-meal-plan-using-recipes-from-mealie/) | Free n8n template, 3,026 views | Random recipes from a self-hosted Mealie instance into a Mealie meal plan | No Mealie requirement; merged shopping list, ingredient filters, 30-day seen state, Slack digest and Google Sheets rows |
| [Mealie weekly meal plans and shopping lists template](https://n8n.io/workflows/13815-generate-weekly-dinner-meal-plans-and-shopping-lists-using-mealie/) | Free n8n template, 180 views | Calls Mealie for seven dinners and creates a Mealie shopping list; its description says the normalized JSON can be extended to aggregate ingredients | Aggregation is included: ingredients merge by name across selected recipes, with every measure kept; no Mealie instance |
| [Notion weekly grocery list template](https://n8n.io/workflows/7427-generate-weekly-grocery-lists-in-notion-with-automated-email-notifications/) | Free n8n template, 193 views | Notion rows and an email from grocery items listed in the workflow's Code node; needs Notion and SMTP | Recipes come from live Actor rows, not static Code node text; no Notion or SMTP account needed |
| [AI meal planner with grocery price comparison](https://n8n.io/workflows/8241-weekly-meal-planner-ai-generated-grocery-lists-with-price-comparison-to-whatsapp/) | Free n8n template, 186 views | Five services: Fillout, FluentC AI, Scrappey, PDF4me and WhatsAble | One Apify token; no LLM, form, scraper or WhatsApp accounts |
| [web.harvester Recipe Scraper](https://apify.com/web.harvester/recipes-scraper) | From `$4.00` per 1,000 recipes; 339 total users, 7,918 runs, 5/5 from 2 ratings | Scrapes recipes from URLs you supply | Works from TheMealDB search without a list of URLs, and ships the meal plan, shopping list, Slack digest and GitHub Action |
| [vulnv Recipe Data Scraper](https://apify.com/vulnv/recipe-scraper) | From `$4.00` per 1,000 recipes; 125 total users, 4,859 runs, 5/5 from 1 rating | Scrapes 500+ cooking websites by URL with nutrition and ratings | No URL input needed, plus one-week planning, measured ingredient merge and cross-run dedupe |
| [lulzasaur MealDB Scraper](https://apify.com/lulzasaur/mealdb-scraper) | From `$10.00` per 1,000 results; 2 total users, 155 runs, no ratings | TheMealDB search by name, category or cuisine | Same public recipe source at a lower listed rate, wrapped with a meal planner and shopping list |

## FAQ

**Is there an n8n workflow that creates a weekly meal plan and shopping list?** Yes. `workflows/recipe-meal-plan.json` runs the Recipe & Meal Intelligence Actor on a weekly schedule, keeps up to `planSize` unseen recipes, assigns Day 1 to Day N, merges ingredients into one shopping list, sends a Slack digest and appends recipe rows and shopping list rows to Google Sheets.

**How do I merge ingredients from several recipes into one shopping list in n8n?** The Code node groups ingredients by cleaned lowercase name across the selected recipes, keeps every distinct measure, counts how many planned recipes need each item and outputs a `shoppingList` array that the second Google Sheets branch appends.

**Does the Recipe & Meal Intelligence Actor need an API key?** No recipe API key. The Actor reads TheMealDB public data, so the workflow only needs an Apify API token in a Header Auth credential.

**How much does the Recipe & Meal Intelligence Actor cost per run?** On 19 December 2026 the Apify Free plan charged `$0.00005` per run start plus `$0.005` per saved recipe. Ten saved recipes cost about `$0.05005`; the Store page listed from `$4.00` per 1,000 results on higher plans. Check the Actor page for current pricing.

**Which n8n recipe meal planner works without Mealie?** This bundle. The Mealie templates need a running Mealie instance and API token; this workflow needs only an Apify token, a Slack webhook placeholder you replace, and a Google Sheet ID if you use the Sheets branches.

**Can I run a recipe meal planner from GitHub Actions without n8n?** Yes. `action.yml` and `scripts/run_recipe_plan.py` run the same Actor and filters, write recipe JSON, recipe CSV, shopping list JSON and shopping list CSV plus a digest, and read and write a state file for cross-run dedupe.

**What happens if no recipe is new or the Actor returns no rows?** The CLI exits 0, writes empty JSON arrays and header-only CSVs, and prints `Recipe meal plan: 0 new recipes`. The n8n Code node returns no items, so Slack and Google Sheets are skipped.

**Is the recipe data legal to reuse?** TheMealDB's terms allow copying and modifying content returned from its official endpoints but reject reselling its API without permission and reject publishing free-API apps to app stores without a paid subscription. Review those terms and keep the TheMealDB and original recipe links when you publish recipes. This bundle is not affiliated with or endorsed by TheMealDB or Apify.

## License

MIT. See `LICENSE`.
