# Listing research: Recipe Meal Plan & Shopping List with n8n, Slack, Google Sheets and a GitHub Action (github)

Date: 2026-12-19
Store: github

## Search terms

- `recipe n8n`: rank before: not found of 208 (GitHub repository search 2026-12-19)
- `recipe meal plan n8n`: rank before: not found of 2 (GitHub repository search 2026-12-19)
- `grocery list n8n`: rank before: not found of 4 (GitHub repository search 2026-12-19)
- `meal plan github action`: rank before: not found of 11 (GitHub repository search 2026-12-19)
- `themealdb n8n`: rank before: not found of 0 (GitHub repository search 2026-12-19)
- `recipe scraper github action`: rank before: not found of 0 (GitHub repository search 2026-12-19)
- Apify Store searches for our Actor `benthepythondev/recipe-intelligence` on 2026-12-19: `recipe` #89 of 100; `meal planner` #35 of 100; `themealdb` #13 of 15; `recipe api`, `recipe scraper`, `recipe intelligence` and `meal plan` not found in the top 100 (Store API return limits were 100, 99 and 15 rows for those queries)
- `recipe-intelligence-n8n-workflow`: target repository `benthepythondev00/recipe-intelligence-n8n-workflow` was free on 2026-12-19 (`gh api repos/benthepythondev00/recipe-intelligence-n8n-workflow` answered 404)

## Rivals

- [web.harvester/recipes-scraper](https://apify.com/web.harvester/recipes-scraper): "Recipe Scraper: Allrecipes, Tasty, Food Network"; from $4.00 per 1,000 recipes; 339 total users, 2 monthly, 7,918 runs, 5.00/5 from 2 ratings; leads with recipe URLs in and title, ingredients, instructions, cook time, cuisine, category, author and image out; no n8n workflow, meal plan, shopping list or GitHub Action.
- [vulnv/recipe-scraper](https://apify.com/vulnv/recipe-scraper): "Recipe Data Scraper - Extract from 500+ Cooking Websites"; from $4.00 per 1,000 recipes ($0.004 per recipe plus $0.00005 start live); 125 total users, 9 monthly, 4,859 runs, 5.00/5 from 1 rating; leads with URL scraping across 500+ sites plus nutrition, ratings and reviews; no meal plan, shopping list or workflow.
- [shahidirfan/food-recipe-scraper](https://apify.com/shahidirfan/food-recipe-scraper): "Food Recipe Scraper API"; free to use, paid per platform usage; 30 total users, 2 monthly, 405 runs, 5.00/5 from 1 rating; single recipe source URL input with `image_url` and `youtube_url` output; no workflow, meal plan or shopping list.
- [lulzasaur/mealdb-scraper](https://apify.com/lulzasaur/mealdb-scraper): "MealDB Scraper - Food Recipes & Ingredients"; from $10.00 per 1,000 results; 2 total users, 0 monthly, 155 runs, no ratings; same TheMealDB source; search by name, category or cuisine; no workflow, meal plan or shopping list.
- [n8n template 2586](https://n8n.io/workflows/2586-weekly-dinner-meal-plan-using-recipes-from-mealie/): "Weekly dinner meal plan using recipes from Mealie"; free; 3,026 views, 6 nodes, created 2024-11-29; requires a self-hosted Mealie instance and API token; fills a Mealie meal plan only.
- [n8n template 13815](https://n8n.io/workflows/13815-generate-weekly-dinner-meal-plans-and-shopping-lists-using-mealie/): "Generate weekly dinner meal plans and shopping lists using Mealie"; free; 180 views, 4 nodes, created 2026-03-02; requires Mealie; its description says the normalized JSON "can easily be extended to aggregate ingredients across recipes", so aggregation is not built in.
- [n8n template 7427](https://n8n.io/workflows/7427-generate-weekly-grocery-lists-in-notion-with-automated-email-notifications/): "Generate weekly grocery lists in Notion with automated email notifications"; free; 193 views, 8 nodes; requires Notion and SMTP; the customization notes say "Edit the recipe/grocery items in the Code node".
- [n8n template 8241](https://n8n.io/workflows/8241-weekly-meal-planner-ai-generated-grocery-lists-with-price-comparison-to-whatsapp/): "Weekly meal planner: AI-generated grocery lists with price comparison to WhatsApp"; free; 186 views, 4 nodes; requires Fillout, FluentC AI, Scrappey, PDF4me and WhatsAble accounts.
- [trevorfarthing/meal-planner](https://github.com/trevorfarthing/meal-planner): 0 GitHub stars; automated weekly meal planner using GitHub Actions, Claude and Telegram; no composite GitHub Action metadata and no recipe data source.
- [mastaan66/meal-bot](https://github.com/mastaan66/meal-bot): 0 GitHub stars; Indian meal plan bot with recipe cards run on GitHub Actions; personal plan lists instead of live Actor rows.

## Applied

- Title: `Recipe Meal Plan & Shopping List: n8n Workflow and GitHub Action`
- Repository: `benthepythondev00/recipe-intelligence-n8n-workflow` with tag `v1.0.0` so the GitHub Action is usable as `uses: benthepythondev00/recipe-intelligence-n8n-workflow@v1.0.0`
- Headline: Importable n8n workflow and GitHub Action that run the Recipe & Meal Intelligence Apify Actor on a schedule, keep recipes not planned in the last 30 days, cap the plan, merge every ingredient into one shopping list, send a digest to Slack and append recipe rows and shopping list rows to Google Sheets.
- Description: Leads with the concrete output (recipe rows with ingredients paired with measures, plan days, merged shopping list with recipe counts and measures), both delivery paths (n8n and GitHub Action), dated Apify cost facts, TheMealDB terms and the FAQ answering buyer questions in plain sentences.
- Why: The four recipe Actors read or scrape recipes but ship no n8n workflow, meal plan, merged shopping list or composite GitHub Action. The nearest n8n meal-plan templates require a self-hosted Mealie instance (2586, 13815), Notion and SMTP with static grocery items (7427) or five external services (8241). The template 13815 description names ingredient aggregation as an extension, not a feature. The target repository name was free on 2026-12-19.

## Feature baseline

- Structured recipe fields (ingredients with measures, instructions, category, area, image): baseline (4 of 8 rivals: the four recipe Actors; plus 4 of 8 workflow templates rely on an external source); ours: yes, tested by `test_runner_parse_filters_and_normalization` and `test_committed_real_run_and_snapshot`
- Recipe search by name, ingredient, category or cuisine: baseline (4 of 8 rivals: the four recipe Actors; 3 of 8 accept a search term or category); ours: yes, tested by `test_runner_build_input`, `test_http_node_maps_inputs_to_actor` and `test_code_node_harness`
- Scheduled weekly run: baseline (4 of 8 rivals: templates 2586, 13815, 7427 and 8241 ship a schedule or weekly trigger; the Actors can also be scheduled); ours: yes, tested by `test_workflow_shape` and the Action cron example in the README
- Automatic meal plan with day assignment: baseline (3 of 8 rivals: templates 2586, 13815 and 8241 generate a week of dinners); ours: yes, tested by `test_code_node_harness`, `test_cli_against_mock_apify_endpoint_with_state`
- Shopping list output: baseline (3 of 8 rivals: template 13815 in Mealie, 7427 in Notion, 8241 via PDF and WhatsApp); ours: yes, tested by `test_runner_shopping_list` and `test_cli_against_mock_apify_endpoint_with_state`
- Recipe URL scraping across arbitrary cooking sites: baseline (3 of 8 rivals: web.harvester, vulnv and shahidirfan accept recipe URLs); ours: missing (the Actor reads the 300+ meal TheMealDB catalog by search instead)
- Merge ingredients across planned recipes by name with every measure kept: differentiator (0 of 8 rivals; template 13815 explicitly lists aggregation as a future extension); ours: yes, tested by `test_runner_shopping_list`, `test_code_node_harness`
- Cross-run recipe dedupe with a 30-day seen state: differentiator (0 of 8 rivals; template 2586 only avoids repeats inside one plan); ours: yes, tested by `test_runner_apply_seen`, `test_cli_against_mock_apify_endpoint_with_state`, `test_code_node_harness`
- Ingredient include, exclude and min/max count filters: differentiator (0 of 8 rivals); ours: yes, tested by `test_runner_parse_filters_and_normalization`, `test_cli_empty_result_and_filters`, `test_code_node_harness`
- One-token setup without Mealie, Notion, Airtable, LLM or recipe API keys: differentiator (templates 2586 and 13815 need Mealie, 7427 needs Notion and SMTP, 8241 needs five services, 2586 uses a Mealie token and the recipe Actors need their own keys or plans); ours: yes, tested by `test_docs_and_metadata`, `test_http_node_maps_inputs_to_actor`
- Slack digest plus Google Sheets recipe and shopping list rows in one package: differentiator (7427 uses Notion and email, 8241 uses WhatsApp and PDF, 0 of 8 ship Slack and Sheets together); ours: yes, tested by `test_workflow_shape`, `test_code_node_harness`
- Composite GitHub Action with JSON, CSV and digest in the same package: differentiator (0 of 8 rivals ship a composite Action; the two GitHub rivals are standalone repos); ours: yes, tested by `test_action_yaml_matches_runner`, `test_cli_against_mock_apify_endpoint_with_state`

## AI search (GEO/AEO)

- "Is there an n8n workflow that creates a weekly meal plan and shopping list?": answered by the README title, intro and FAQ "Is there an n8n workflow that creates a weekly meal plan and shopping list?"
- "How do I merge ingredients from several recipes into one shopping list in n8n?": answered by the README "Shopping list aggregation" section and the Code node sticky note "How recipes and shopping items are built"
- "How much does the Recipe & Meal Intelligence Apify Actor cost?": answered by the README "Cost and data source" section and FAQ with dated Free, Bronze, Silver and Gold prices and the Actor page link
- "Does the Recipe & Meal Intelligence Actor need an API key?": answered by the README intro, "Cost and data source" and FAQ
- "Which n8n recipe meal planner works without Mealie?": answered by the README "How it compares" table and FAQ "Which n8n recipe meal planner works without Mealie?"
- "Can I run a recipe meal planner from GitHub Actions without n8n?": answered by the README "GitHub Action" section, `action.yml` and FAQ

## Rank after live

(day 7 and day 30 reads are appended here by the engine)
