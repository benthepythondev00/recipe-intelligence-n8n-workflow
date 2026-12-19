#!/usr/bin/env python3
"""Offline tests for the n8n workflow, GitHub Action runner and published bundle."""
from __future__ import annotations

import csv
import importlib.util
import json
import os
import pathlib
import subprocess
import sys
import tempfile
import threading
import unittest
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

ROOT = pathlib.Path(__file__).resolve().parent.parent
WORKFLOW_PATH = ROOT / "workflows" / "recipe-meal-plan.json"
ACTOR_URL = "https://apify.com/benthepythondev/recipe-intelligence"
RUNNER_PATH = ROOT / "scripts" / "run_recipe_plan.py"
PROHIBITED = (
    "github.io", "stripe.com", "gumroad.com", "rapidapi.com",
    "paypal.com", "lemonsqueezy", "apify_api_", "listingrail",
)


def load_runner():
    spec = importlib.util.spec_from_file_location("run_recipe_plan", RUNNER_PATH)
    module = importlib.util.module_from_spec(spec)
    assert spec and spec.loader
    spec.loader.exec_module(module)
    return module


class WorkflowBundleTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.workflow = json.loads(WORKFLOW_PATH.read_text(encoding="utf-8"))
        cls.nodes = {node["name"]: node for node in cls.workflow["nodes"]}
        cls.runner = load_runner()

    def test_workflow_shape(self):
        self.assertEqual(self.workflow["name"], "Build a weekly recipe meal plan and shopping list")
        self.assertFalse(self.workflow["active"])
        self.assertEqual(self.workflow["settings"]["executionOrder"], "v1")
        expected = {
            "Every Friday 16:00",
            "Set plan settings",
            "Run Recipe & Meal Intelligence",
            "Keep new recipes and build shopping list",
            "Send Slack digest",
            "Split recipe rows",
            "Append recipes to Google Sheets",
            "Split shopping items",
            "Append shopping list to Google Sheets",
        }
        self.assertTrue(expected.issubset(self.nodes))
        self.assertEqual(self.workflow["connections"]["Every Friday 16:00"]["main"][0][0]["node"], "Set plan settings")
        self.assertEqual(self.workflow["connections"]["Set plan settings"]["main"][0][0]["node"], "Run Recipe & Meal Intelligence")
        self.assertEqual(
            self.workflow["connections"]["Run Recipe & Meal Intelligence"]["main"][0][0]["node"],
            "Keep new recipes and build shopping list",
        )
        targets = [row["node"] for row in self.workflow["connections"]["Keep new recipes and build shopping list"]["main"][0]]
        self.assertEqual(targets, ["Send Slack digest", "Split recipe rows", "Split shopping items"])
        self.assertEqual(
            self.workflow["connections"]["Split recipe rows"]["main"][0][0]["node"],
            "Append recipes to Google Sheets",
        )
        self.assertEqual(
            self.workflow["connections"]["Split shopping items"]["main"][0][0]["node"],
            "Append shopping list to Google Sheets",
        )
        schedule = self.nodes["Every Friday 16:00"]["parameters"]["rule"]["interval"][0]
        self.assertEqual(schedule["field"], "weeks")
        self.assertEqual(schedule["weeksInterval"], 1)
        self.assertEqual(schedule["triggerAtDay"], [5])
        self.assertEqual(schedule["triggerAtHour"], 16)

    def test_notes_and_no_embedded_credentials(self):
        notes = [node for node in self.workflow["nodes"] if node["type"] == "n8n-nodes-base.stickyNote"]
        self.assertGreaterEqual(len(notes), 4)
        all_text = json.dumps(self.workflow)
        self.assertIn(ACTOR_URL, all_text)
        self.assertNotIn('"credentials"', all_text)
        self.assertNotIn("apify_api_", all_text)
        self.assertIn("Authorization: Bearer YOUR_APIFY_TOKEN", all_text)
        for node in self.workflow["nodes"]:
            self.assertIn("position", node)
            self.assertIn("typeVersion", node)

    def test_set_node_matches_actor_inputs(self):
        assignments = {
            row["name"]: row
            for row in self.nodes["Set plan settings"]["parameters"]["assignments"]["assignments"]
        }
        expected = {
            "searchType": "string",
            "searchQuery": "string",
            "category": "string",
            "area": "string",
            "maxResults": "number",
            "planSize": "number",
            "includeIngredient": "string",
            "excludeIngredients": "string",
            "minIngredients": "number",
            "maxIngredients": "number",
            "dedupeDays": "number",
            "slackWebhookUrl": "string",
        }
        for name, value_type in expected.items():
            self.assertIn(name, assignments)
            self.assertEqual(assignments[name]["type"], value_type)
        self.assertEqual(assignments["searchType"]["value"], "random")
        self.assertEqual(assignments["searchQuery"]["value"], "chicken")
        self.assertEqual(assignments["maxResults"]["value"], 10)
        self.assertEqual(assignments["planSize"]["value"], 5)
        self.assertEqual(assignments["dedupeDays"]["value"], 30)

    def test_http_node_maps_inputs_to_actor(self):
        params = self.nodes["Run Recipe & Meal Intelligence"]["parameters"]
        self.assertEqual(
            params["url"],
            "https://api.apify.com/v2/acts/benthepythondev~recipe-intelligence/run-sync-get-dataset-items?timeout=300&format=json&clean=true",
        )
        self.assertEqual(params["method"], "POST")
        self.assertEqual(params["authentication"], "genericCredentialType")
        self.assertEqual(params["genericAuthType"], "httpHeaderAuth")
        body = params["body"]
        self.assertTrue(body.startswith("={{ JSON.stringify("))
        for field in ("searchType", "searchQuery", "maxResults", "category", "area"):
            self.assertIn(field, body)

    def test_code_node_harness(self):
        proc = subprocess.run(
            ["node", str(ROOT / "tests" / "workflow_code_harness.mjs")],
            cwd=ROOT,
            text=True,
            capture_output=True,
            timeout=60,
        )
        self.assertEqual(proc.returncode, 0, proc.stderr or proc.stdout)
        self.assertIn("all checks passed", proc.stdout)

    def test_runner_build_input(self):
        payload = self.runner.build_input(
            search_type="Category",
            search_query="  vegetarian  ",
            category="vegetarian",
            area="italian",
            max_results=15,
        )
        self.assertEqual(
            payload,
            {
                "searchType": "category",
                "searchQuery": "vegetarian",
                "maxResults": 15,
                "category": "Vegetarian",
                "area": "Italian",
            },
        )
        defaults = self.runner.build_input()
        self.assertEqual(
            defaults,
            {"searchType": "random", "searchQuery": "chicken", "maxResults": 10},
        )
        self.assertNotIn("category", defaults)
        self.assertNotIn("area", defaults)
        self.assertEqual(
            self.runner.build_input(search_query="   "),
            {"searchType": "random", "searchQuery": "chicken", "maxResults": 10},
        )
        for bad in (
            {"search_type": "dinner"},
            {"category": "Soup"},
            {"area": "Mars"},
            {"max_results": 0},
            {"max_results": 201},
            {"max_results": "abc"},
        ):
            with self.assertRaises(ValueError):
                self.runner.build_input(**bad)
        for bad_size in (0, 31, "abc"):
            with self.assertRaises(ValueError):
                self.runner.parse_plan_size(bad_size)
        for bad_days in (0, 366, "abc"):
            with self.assertRaises(ValueError):
                self.runner.parse_dedupe_days(bad_days)
        for bad_count in (-1, 51, "abc"):
            with self.assertRaises(ValueError):
                self.runner.parse_min_ingredients(bad_count)
            with self.assertRaises(ValueError):
                self.runner.parse_max_ingredients(bad_count)
        with self.assertRaises(ValueError):
            self.runner.parse_list(",".join(f"item {i}" for i in range(11)))
        with self.assertRaises(ValueError):
            self.runner.parse_list("x" * 101)
        self.assertEqual(self.runner.parse_list("garlic, ginger\ngarlic"), ["garlic", "ginger"])

    def test_runner_parse_filters_and_normalization(self):
        raw = json.loads((ROOT / "examples" / "raw-run.json").read_text(encoding="utf-8"))
        rows = self.runner.parse_rows(raw)
        self.assertEqual(len(rows), 5)
        first = rows[0]
        self.assertEqual(first["recipe_id"], "53158")
        self.assertEqual(first["recipe_key"], "53158")
        self.assertEqual(first["name"], "Air fryer patatas bravas")
        self.assertEqual(first["category"], "Vegetarian")
        self.assertEqual(first["area"], "Spanish")
        self.assertEqual(first["ingredients_count"], 8)
        self.assertIn("Potatoes (900g)", first["ingredients_text"])
        self.assertIn("Olive Oil", first["ingredients_list"])
        self.assertEqual(first["ingredients"][0], {"ingredient": "Potatoes", "measure": "900g"})
        self.assertEqual(first["source"], "recipe-intelligence")
        self.assertEqual(first["tags"], "")
        self.assertIn("bbcgoodfood.com", first["source_url"])
        garlic_rows = self.runner.parse_rows(raw, include_ingredient="GARLIC")
        expected_garlic = [row for row in raw if "garlic" in "; ".join(row["ingredients_list"]).lower()]
        self.assertEqual(len(garlic_rows), len(expected_garlic))
        self.assertEqual(len(garlic_rows), 2)
        self.assertTrue(all("garlic" in row["ingredients_list"].lower() for row in garlic_rows))
        no_garlic = self.runner.parse_rows(raw, exclude_ingredients="garlic")
        self.assertLess(len(no_garlic), 5)
        self.assertTrue(all("garlic" not in row["ingredients_list"].lower() for row in no_garlic))
        self.assertEqual(
            len(self.runner.parse_rows(raw, min_ingredients=9)),
            len([row for row in rows if row["ingredients_count"] >= 9]),
        )
        self.assertEqual(
            len(self.runner.parse_rows(raw, max_ingredients=7)),
            len([row for row in rows if row["ingredients_count"] <= 7]),
        )
        self.assertEqual(self.runner.parse_rows(raw, max_ingredients=2), [])
        with self.assertRaises(ValueError):
            self.runner.parse_rows(raw, min_ingredients=8, max_ingredients=5)
        wrapped = self.runner.parse_rows({"data": [raw[0], {"status": "no_results"}, {"name": ""}]})
        self.assertEqual(len(wrapped), 1)
        duplicate = self.runner.parse_rows([raw[0], {**raw[0], "name": "Duplicate name"}])
        self.assertEqual(len(duplicate), 1)
        self.assertEqual(duplicate[0]["name"], "Air fryer patatas bravas")
        fallback = self.runner.parse_rows([{**raw[0], "id": ""}])
        self.assertEqual(fallback[0]["recipe_key"], "Air fryer patatas bravas:Vegetarian:Spanish")
        names_only = self.runner.parse_rows([
            {"id": "x1", "name": "Salt soup", "ingredients": None, "ingredients_list": ["Salt", "Water"]}
        ])
        self.assertEqual(names_only[0]["ingredients_count"], 2)
        self.assertEqual(names_only[0]["ingredients_text"], "Salt; Water")
        tags = self.runner.parse_rows([
            {"id": "x2", "name": "Tag soup", "tags": ["Meat", "Casserole"], "ingredients": []}
        ])
        self.assertEqual(tags[0]["tags"], "Meat; Casserole")
        self.assertEqual(self.runner.parse_rows([]), [])
        self.assertEqual(self.runner.parse_rows(None), [])

    def test_runner_apply_seen(self):
        recipes = [
            {"recipe_key": "A", "name": "Recipe A"},
            {"recipe_key": "B", "name": "Recipe B"},
            {"recipe_key": "C", "name": "Recipe C"},
        ]
        fresh, state = self.runner.apply_seen(recipes, {}, dedupe_days=30, only_new=True, plan_size=2, now=1_000_000.0)
        self.assertEqual([row["recipe_key"] for row in fresh], ["A", "B"])
        self.assertEqual(set(state), {"A", "B"})
        self.assertEqual(state["A"], {"seen_at": 1_000_000.0, "name": "Recipe A"})
        self.assertNotIn("C", state)
        fresh2, _ = self.runner.apply_seen(recipes, state, dedupe_days=30, only_new=True, plan_size=2, now=1_000_100.0)
        self.assertEqual([row["recipe_key"] for row in fresh2], ["C"])
        old_state = {
            "A": {"seen_at": 1_000_000.0 - 31 * 86400, "name": "Recipe A"},
            "legacy": 1234,
        }
        refreshed, pruned = self.runner.apply_seen(recipes, old_state, dedupe_days=30, only_new=True, plan_size=5, now=1_000_000.0)
        self.assertEqual([row["recipe_key"] for row in refreshed], ["A", "B", "C"])
        self.assertNotIn("legacy", pruned)
        self.assertEqual(pruned["A"]["seen_at"], 1_000_000.0)
        same, unchanged = self.runner.apply_seen(recipes, {}, dedupe_days=30, only_new=False, plan_size=2, now=1_000_000.0)
        self.assertEqual([row["recipe_key"] for row in same], ["A", "B"])
        self.assertEqual(unchanged, {})

    def test_runner_shopping_list(self):
        recipes = [
            {
                "name": "Recipe A",
                "recipe_id": "1",
                "ingredients": [
                    {"ingredient": "Olive Oil", "measure": "3 tablespoons"},
                    {"ingredient": "Olive Oil", "measure": "2 tablespoons"},
                    {"ingredient": "Garlic", "measure": "1 clove"},
                    {"ingredient": "Salt", "measure": ""},
                ],
            },
            {
                "name": "Recipe B",
                "recipe_id": "2",
                "ingredients": [
                    {"ingredient": "olive oil.", "measure": "1 tablespoon"},
                    {"ingredient": "Salt", "measure": "To taste"},
                ],
            },
        ]
        items = self.runner.build_shopping_list(recipes)
        self.assertEqual([item["ingredient"] for item in items], ["Garlic", "Olive Oil", "Salt"])
        oil = items[1]
        self.assertEqual(oil["recipe_count"], 2)
        self.assertEqual(oil["measures"], "3 tablespoons; 2 tablespoons; 1 tablespoon")
        self.assertEqual(oil["recipes"], "Recipe A; Recipe B")
        salt = items[2]
        self.assertEqual(salt["recipe_count"], 2)
        self.assertEqual(salt["measures"], "To taste")
        self.assertEqual(self.runner.build_shopping_list([]), [])
        self.assertEqual(self.runner.build_shopping_list([{"name": "Empty", "ingredients": []}]), [])

    def test_runner_format_digest(self):
        rows = json.loads((ROOT / "examples" / "real-run.json").read_text(encoding="utf-8"))
        shopping = json.loads((ROOT / "examples" / "shopping-list.json").read_text(encoding="utf-8"))
        digest = self.runner.format_digest(rows, shopping)
        self.assertIn("Recipe meal plan: 5 new recipes, 33 shopping items", digest)
        self.assertIn("1. Day 1: Air fryer patatas bravas (Vegetarian | Spanish) - 8 ingredients", digest)
        self.assertIn("2. Day 2: Algerian Flafla (Bell Pepper Salad) (Vegetarian | Algerian) - 7 ingredients", digest)
        self.assertIn("   Video: https://www.youtube.com/watch?v=kzLaw6PG2UY", digest)
        self.assertIn("   Recipe: https://www.bbcgoodfood.com/recipes/air-fryer-patatas-bravas", digest)
        self.assertIn("Shopping list (33 items):", digest)
        self.assertIn("- Olive Oil: 3 tablespoons; 1 tablespoon; 2 tablespoons; x4 recipes", digest)
        self.assertIn(f"Powered by {ACTOR_URL}", digest)
        single = self.runner.format_digest([rows[0]], self.runner.build_shopping_list([rows[0]]))
        self.assertIn("Recipe meal plan: 1 new recipe, 8 shopping items", single)
        empty = self.runner.format_digest([], [])
        self.assertIn("Recipe meal plan: 0 new recipes", empty)
        self.assertIn(ACTOR_URL, empty)
        no_items = self.runner.format_digest([{**rows[0], "ingredients": [], "ingredients_count": 0}], [])
        self.assertNotIn("Shopping list", no_items)
        self.assertIn("1. Day 1: Air fryer patatas bravas (Vegetarian | Spanish)", no_items)

    def test_cli_dry_run(self):
        proc = subprocess.run(
            [
                sys.executable, str(RUNNER_PATH), "--dry-run",
                "--search-type", "category",
                "--search-query", "vegetarian",
                "--category", "Vegetarian",
                "--area", "italian",
                "--max-results", "12",
                "--plan-size", "4",
                "--include-ingredient", "garlic",
                "--exclude-ingredients", "mushrooms, olives",
                "--min-ingredients", "3",
                "--max-ingredients", "12",
                "--dedupe-days", "14",
            ],
            cwd=ROOT,
            text=True,
            capture_output=True,
            timeout=60,
        )
        self.assertEqual(proc.returncode, 0, proc.stderr)
        data = json.loads(proc.stdout)
        self.assertEqual(
            data["input"],
            {
                "searchType": "category",
                "searchQuery": "vegetarian",
                "maxResults": 12,
                "category": "Vegetarian",
                "area": "Italian",
            },
        )
        self.assertEqual(
            data["filters"],
            {
                "includeIngredient": "garlic",
                "excludeIngredients": ["mushrooms", "olives"],
                "minIngredients": 3,
                "maxIngredients": 12,
                "planSize": 4,
                "onlyNew": True,
                "dedupeDays": 14,
            },
        )
        bad = subprocess.run(
            [sys.executable, str(RUNNER_PATH), "--dry-run", "--min-ingredients", "10", "--max-ingredients", "5"],
            cwd=ROOT, text=True, capture_output=True, timeout=60,
        )
        self.assertEqual(bad.returncode, 2)
        self.assertIn("max_ingredients must be 0 or at least min_ingredients", bad.stderr)
        bad_type = subprocess.run(
            [sys.executable, str(RUNNER_PATH), "--dry-run", "--search-type", "dinner"],
            cwd=ROOT, text=True, capture_output=True, timeout=60,
        )
        self.assertEqual(bad_type.returncode, 2)

    def _serve(self, handler_cls):
        server = ThreadingHTTPServer(("127.0.0.1", 0), handler_cls)
        thread = threading.Thread(target=server.serve_forever, daemon=True)
        thread.start()
        return server

    def test_cli_against_mock_apify_endpoint_with_state(self):
        captured = {}
        rows = json.loads((ROOT / "examples" / "raw-run.json").read_text(encoding="utf-8"))
        current = {"rows": rows}

        class Handler(BaseHTTPRequestHandler):
            def do_POST(self):
                length = int(self.headers.get("Content-Length", "0"))
                captured["path"] = self.path
                captured["auth"] = self.headers.get("Authorization")
                captured["probe"] = self.headers.get("X-IE-Probe")
                captured["user_agent"] = self.headers.get("User-Agent")
                captured["body"] = json.loads(self.rfile.read(length).decode("utf-8"))
                payload = json.dumps(current["rows"]).encode("utf-8")
                self.send_response(200)
                self.send_header("Content-Type", "application/json")
                self.send_header("Content-Length", str(len(payload)))
                self.end_headers()
                self.wfile.write(payload)

            def log_message(self, *args):
                pass

        server = self._serve(Handler)
        try:
            with tempfile.TemporaryDirectory() as tmp:
                out_path = pathlib.Path(tmp) / "recipe-meal-plan.json"
                csv_path = pathlib.Path(tmp) / "recipe-meal-plan.csv"
                shopping_path = pathlib.Path(tmp) / "shopping-list.json"
                shopping_csv = pathlib.Path(tmp) / "shopping-list.csv"
                state_path = pathlib.Path(tmp) / "recipe-plan-seen.json"
                gh_path = pathlib.Path(tmp) / "github-output.txt"
                env = {k: v for k, v in os.environ.items() if not k.startswith("RECIPE_PLAN_") and k != "APIFY_TOKEN"}
                args = [
                    sys.executable, str(RUNNER_PATH),
                    "--token", "test-token",
                    "--endpoint", f"http://127.0.0.1:{server.server_port}/run-sync-get-dataset-items",
                    "--search-type", "category",
                    "--search-query", "vegetarian",
                    "--category", "Vegetarian",
                    "--max-results", "5",
                    "--plan-size", "3",
                    "--only-new",
                    "--state-path", str(state_path),
                    "--output", str(out_path),
                    "--csv-output", str(csv_path),
                    "--shopping-output", str(shopping_path),
                    "--shopping-csv", str(shopping_csv),
                    "--github-output", str(gh_path),
                    "--probe",
                ]
                proc = subprocess.run(args, cwd=ROOT, text=True, capture_output=True, timeout=60, env=env)
                self.assertEqual(proc.returncode, 0, proc.stderr)
                self.assertEqual(captured["auth"], "Bearer test-token")
                self.assertEqual(captured["probe"], "1")
                self.assertIn("timeout=300", captured["path"])
                self.assertIn("format=json", captured["path"])
                self.assertIn("clean=true", captured["path"])
                self.assertIn("recipe-intelligence-n8n-workflow", captured["user_agent"])
                self.assertEqual(
                    captured["body"],
                    {
                        "searchType": "category",
                        "searchQuery": "vegetarian",
                        "maxResults": 5,
                        "category": "Vegetarian",
                    },
                )
                written = json.loads(out_path.read_text(encoding="utf-8"))
                self.assertEqual(len(written), 3)
                self.assertEqual([row["plan_day"] for row in written], ["Day 1", "Day 2", "Day 3"])
                self.assertEqual(written[0]["name"], "Air fryer patatas bravas")
                with csv_path.open(encoding="utf-8", newline="") as handle:
                    reader = csv.DictReader(handle)
                    csv_rows = list(reader)
                self.assertEqual(len(csv_rows), 3)
                self.assertEqual(reader.fieldnames, list(self.runner.CSV_FIELDS))
                self.assertEqual(csv_rows[0]["name"], "Air fryer patatas bravas")
                self.assertNotIn("ingredients", csv_rows[0])
                shopping = json.loads(shopping_path.read_text(encoding="utf-8"))
                self.assertEqual(len(shopping), 22)
                with shopping_csv.open(encoding="utf-8", newline="") as handle:
                    reader = csv.DictReader(handle)
                    shopping_rows = list(reader)
                self.assertEqual(len(shopping_rows), 22)
                self.assertEqual(reader.fieldnames, list(self.runner.SHOPPING_CSV_FIELDS))
                gh_text = gh_path.read_text(encoding="utf-8")
                self.assertIn("count=3", gh_text)
                self.assertIn("shopping_count=22", gh_text)
                self.assertIn("output_path=", gh_text)
                self.assertIn("shopping_csv=", gh_text)
                self.assertIn("RECIPE_PLAN_EOF", gh_text)
                state = json.loads(state_path.read_text(encoding="utf-8"))
                self.assertEqual(set(state), {row["recipe_key"] for row in written})
                # Second run with the same state file returns the two remaining unseen recipes.
                second = subprocess.run(args, cwd=ROOT, text=True, capture_output=True, timeout=60, env=env)
                self.assertEqual(second.returncode, 0, second.stderr)
                second_rows = json.loads(out_path.read_text(encoding="utf-8"))
                self.assertEqual(len(second_rows), 2)
                self.assertEqual([row["plan_day"] for row in second_rows], ["Day 1", "Day 2"])
                full_state = json.loads(state_path.read_text(encoding="utf-8"))
                self.assertEqual(set(full_state), {row["recipe_key"] for row in written + second_rows})
                # Third run has seen every recipe in the feed and returns no new recipes.
                third = subprocess.run(args, cwd=ROOT, text=True, capture_output=True, timeout=60, env=env)
                self.assertEqual(third.returncode, 0, third.stderr)
                self.assertEqual(json.loads(out_path.read_text(encoding="utf-8")), [])
                self.assertEqual(json.loads(shopping_path.read_text(encoding="utf-8")), [])
                self.assertIn("Recipe meal plan: 0 new recipes", third.stdout)
        finally:
            server.shutdown()
            server.server_close()

    def test_cli_empty_result_and_filters(self):
        current = {"rows": []}

        class Handler(BaseHTTPRequestHandler):
            def do_POST(self):
                length = int(self.headers.get("Content-Length", "0"))
                self.rfile.read(length)
                payload = json.dumps(current["rows"]).encode("utf-8")
                self.send_response(201)
                self.send_header("Content-Type", "application/json")
                self.send_header("Content-Length", str(len(payload)))
                self.end_headers()
                self.wfile.write(payload)

            def log_message(self, *args):
                pass

        server = self._serve(Handler)
        try:
            with tempfile.TemporaryDirectory() as tmp:
                env = {k: v for k, v in os.environ.items() if not k.startswith("RECIPE_PLAN_") and k != "APIFY_TOKEN"}
                out_path = pathlib.Path(tmp) / "out.json"
                shopping_path = pathlib.Path(tmp) / "shopping.json"
                state_path = pathlib.Path(tmp) / "state.json"
                args = [
                    sys.executable, str(RUNNER_PATH),
                    "--token", "test-token",
                    "--endpoint", f"http://127.0.0.1:{server.server_port}/run",
                    "--search-type", "name",
                    "--search-query", "zzzznotarecipe",
                    "--state-path", str(state_path),
                    "--output", str(out_path),
                    "--csv-output", str(pathlib.Path(tmp) / "out.csv"),
                    "--shopping-output", str(shopping_path),
                    "--shopping-csv", str(pathlib.Path(tmp) / "shopping.csv"),
                ]
                empty = subprocess.run(args, cwd=ROOT, text=True, capture_output=True, timeout=60, env=env)
                self.assertEqual(empty.returncode, 0, empty.stderr)
                self.assertEqual(json.loads(out_path.read_text(encoding="utf-8")), [])
                self.assertEqual(json.loads(shopping_path.read_text(encoding="utf-8")), [])
                self.assertIn("0 new recipes", empty.stdout)
                self.assertEqual(json.loads(state_path.read_text(encoding="utf-8")), {})
                # Local filters drop rows after the Actor saved them.
                rows = json.loads((ROOT / "examples" / "raw-run.json").read_text(encoding="utf-8"))
                current["rows"] = rows
                filtered = subprocess.run(
                    args + ["--include-seen", "--include-ingredient", "goats cheese", "--min-ingredients", "8", "--max-ingredients", "8"],
                    cwd=ROOT, text=True, capture_output=True, timeout=60, env=env,
                )
                self.assertEqual(filtered.returncode, 0, filtered.stderr)
                kept = json.loads(out_path.read_text(encoding="utf-8"))
                self.assertEqual(len(kept), 1)
                self.assertEqual(kept[0]["name"], "Aubergine couscous salad")
                self.assertEqual(kept[0]["ingredients_count"], 8)
        finally:
            server.shutdown()
            server.server_close()

    def test_cli_reports_http_failure_and_preserves_state(self):
        class Handler(BaseHTTPRequestHandler):
            def do_POST(self):
                payload = b'{"error":{"message":"actor failed"}}'
                self.send_response(500)
                self.send_header("Content-Type", "application/json")
                self.send_header("Content-Length", str(len(payload)))
                self.end_headers()
                self.wfile.write(payload)

            def log_message(self, *args):
                pass

        server = self._serve(Handler)
        try:
            with tempfile.TemporaryDirectory() as tmp:
                state_path = pathlib.Path(tmp) / "recipe-plan-seen.json"
                original = '{"keep": {"seen_at": 1, "name": "Keep"}}\n'
                state_path.write_text(original, encoding="utf-8")
                proc = subprocess.run(
                    [
                        sys.executable, str(RUNNER_PATH),
                        "--token", "test-token",
                        "--endpoint", f"http://127.0.0.1:{server.server_port}/run-sync-get-dataset-items",
                        "--only-new",
                        "--state-path", str(state_path),
                        "--output", str(pathlib.Path(tmp) / "out.json"),
                        "--csv-output", str(pathlib.Path(tmp) / "out.csv"),
                    ],
                    cwd=ROOT, text=True, capture_output=True, timeout=60,
                )
                self.assertEqual(proc.returncode, 1)
                self.assertIn("HTTP 500", proc.stderr)
                self.assertEqual(state_path.read_text(encoding="utf-8"), original)
                self.assertFalse((pathlib.Path(tmp) / "out.json").exists())
        finally:
            server.shutdown()
            server.server_close()

    def test_committed_real_run_and_snapshot(self):
        raw = json.loads((ROOT / "examples" / "raw-run.json").read_text(encoding="utf-8"))
        self.assertEqual(len(raw), 5)
        required_raw = {
            "id", "name", "category", "area", "instructions", "image",
            "tags", "youtube_url", "source_url", "ingredients",
            "ingredients_count", "ingredients_list", "extracted_at",
        }
        for row in raw:
            self.assertTrue(required_raw.issubset(row), required_raw - set(row))
            self.assertEqual(row["category"], "Vegetarian")
            self.assertNotEqual(row.get("status"), "no_results")
        rows = json.loads((ROOT / "examples" / "real-run.json").read_text(encoding="utf-8"))
        self.assertEqual(len(rows), 5)
        required = set(self.runner.CSV_FIELDS) | {"ingredients", "instructions"}
        for row in rows:
            self.assertTrue(required.issubset(row), required - set(row))
            self.assertEqual(row["source"], "recipe-intelligence")
        self.assertEqual(rows[0]["name"], "Air fryer patatas bravas")
        self.assertEqual(rows[0]["plan_day"], "Day 1")
        self.assertEqual(rows[4]["plan_day"], "Day 5")
        self.assertEqual([row["recipe_id"] for row in rows], [item["id"] for item in raw])
        shopping = json.loads((ROOT / "examples" / "shopping-list.json").read_text(encoding="utf-8"))
        self.assertEqual(len(shopping), 33)
        self.assertEqual(len(self.runner.build_shopping_list(rows)), 33)
        olive = next(item for item in shopping if item["ingredient"] == "Olive Oil")
        self.assertEqual(olive["recipe_count"], 4)
        self.assertEqual(olive["measures"], "3 tablespoons; 1 tablespoon; 2 tablespoons")
        with (ROOT / "examples" / "shopping-list.csv").open(encoding="utf-8", newline="") as handle:
            csv_rows = list(csv.DictReader(handle))
        self.assertEqual(len(csv_rows), 33)
        input_data = json.loads((ROOT / "examples" / "input-real-run.json").read_text(encoding="utf-8"))
        self.assertEqual(input_data, {"searchType": "category", "category": "Vegetarian", "maxResults": 5})
        snapshot = json.loads((ROOT / "data" / "actor.json").read_text(encoding="utf-8"))
        self.assertEqual(snapshot["actor"], "benthepythondev/recipe-intelligence")
        self.assertEqual(snapshot["actor_id"], "n8tGgqXxQKLZGOWsU")
        self.assertEqual(snapshot["store_url"], ACTOR_URL)
        self.assertEqual(snapshot["pricing_model"], "PAY_PER_EVENT")
        prices = {event["event"]: event["price_usd"] for event in snapshot["pricing_events"]}
        self.assertEqual(prices["apify-actor-start"], 0.00005)
        self.assertEqual(prices["apify-default-dataset-item"], 0.005)
        tiers = {event["event"]: event["tiers_usd"] for event in snapshot["pricing_events"]}
        self.assertEqual(tiers["apify-default-dataset-item"]["FREE"], 0.005)
        self.assertEqual(tiers["apify-default-dataset-item"]["BRONZE"], 0.0045)
        self.assertEqual(tiers["apify-default-dataset-item"]["SILVER"], 0.00425)
        self.assertEqual(tiers["apify-default-dataset-item"]["GOLD"], 0.004)
        schema = snapshot["input_schema"]
        self.assertEqual(schema["search_types"], list(self.runner.SEARCH_TYPES))
        self.assertEqual(schema["categories"], list(self.runner.CATEGORIES))
        self.assertEqual(schema["areas"], list(self.runner.AREAS))
        self.assertEqual(schema["search_query_default"], "chicken")
        self.assertEqual(schema["max_results"], {"min": 1, "max": 200, "default": 50})

    def test_action_yaml_matches_runner(self):
        action = (ROOT / "action.yml").read_text(encoding="utf-8")
        for needle in (
            "using: composite",
            "apify_token",
            "github.action_path",
            "output_path",
            "csv_path",
            "shopping_output",
            "shopping_csv",
            "icon: calendar",
            "Run the Recipe & Meal Intelligence Apify Actor",
        ):
            self.assertIn(needle, action)
        name_line = next(line for line in action.splitlines() if line.startswith("name:"))
        description_line = next(line for line in action.splitlines() if line.startswith("description:"))
        self.assertLessEqual(len(description_line.split(":", 1)[1].strip()), 125, description_line)
        self.assertGreater(len(name_line.split(":", 1)[1].strip()), 0)
        runner_text = RUNNER_PATH.read_text(encoding="utf-8")
        env_names = [
            line.split(":", 1)[0].strip()
            for line in action.splitlines()
            if line.strip().startswith("RECIPE_PLAN_")
        ]
        self.assertEqual(len(env_names), 13)
        for env_name in env_names:
            self.assertIn(env_name, runner_text)
        ci = (ROOT / ".github" / "workflows" / "ci.yml").read_text(encoding="utf-8")
        self.assertIn("python3 -m unittest discover -s tests -v", ci)
        self.assertIn("node tests/workflow_code_harness.mjs", ci)
        gitignore = (ROOT / ".gitignore").read_text(encoding="utf-8")
        for name in ("recipe-meal-plan.json", "shopping-list.csv", "recipe-plan-seen.json"):
            self.assertIn(name, gitignore)

    def test_docs_and_metadata(self):
        readme = (ROOT / "README.md").read_text(encoding="utf-8")
        for needle in (
            "n8n",
            ACTOR_URL,
            "Import from File",
            "Authorization: Bearer",
            "GitHub Action",
            "FAQ",
            "TheMealDB",
            "not affiliated with or endorsed by TheMealDB",
            "not affiliated with or endorsed by Apify",
        ):
            self.assertIn(needle, readme)
        self.assertNotIn("OPENAI_API_KEY", readme)
        self.assertNotIn("ANTHROPIC_API_KEY", readme)
        llms = (ROOT / "llms.txt").read_text(encoding="utf-8")
        self.assertIn("n8n", llms)
        self.assertIn(ACTOR_URL, llms)
        self.assertIn("TheMealDB", llms)
        listing = (ROOT / "docs" / "listing-research.md").read_text(encoding="utf-8")
        for heading in (
            "# Listing research:", "## Search terms", "## Rivals", "## Applied",
            "## Feature baseline", "## AI search", "## Rank after live",
        ):
            self.assertIn(heading, listing)
        launch = (ROOT / "docs" / "launch-plan.md").read_text(encoding="utf-8")
        for heading in ("# Launch week:", "## Day 1", "## Day 2-3", "## Day 4-7", "## Measure"):
            self.assertIn(heading, launch)
        for path in ROOT.rglob("*"):
            if not path.is_file() or ".git" in path.parts or "tests" in path.parts:
                continue
            if "__pycache__" in path.parts:
                continue
            text = path.read_text(encoding="utf-8", errors="ignore")
            for bad in PROHIBITED:
                self.assertNotIn(bad, text.lower(), f"{bad} in {path.relative_to(ROOT)}")
            if path.suffix != ".json":
                self.assertNotIn("\u2014", text, f"em dash in {path.relative_to(ROOT)}")
                self.assertNotIn("\u2013", text, f"en dash in {path.relative_to(ROOT)}")


if __name__ == "__main__":
    unittest.main()
