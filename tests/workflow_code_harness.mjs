import assert from 'node:assert/strict';
import fs from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';

const root = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '..');
const workflow = JSON.parse(
  fs.readFileSync(path.join(root, 'workflows', 'recipe-meal-plan.json'), 'utf8')
);
const node = workflow.nodes.find((item) => item.name === 'Keep new recipes and build shopping list');
assert.ok(node, 'workflow must contain the Code node');
const code = node.parameters.jsCode;

const settings = {
  searchType: 'random',
  searchQuery: 'chicken',
  category: '',
  area: '',
  maxResults: 10,
  planSize: 5,
  includeIngredient: '',
  excludeIngredients: '',
  minIngredients: 0,
  maxIngredients: 0,
  dedupeDays: 30,
  slackWebhookUrl: 'https://hooks.slack.com/services/REPLACE/WITH/YOUR/WEBHOOK',
};

function runCode(input, staticData, config = settings) {
  const $input = { all: () => input.map((json) => ({ json })) };
  const $getWorkflowStaticData = (scope) => {
    assert.equal(scope, 'global');
    return staticData;
  };
  const $ = (name) => {
    assert.equal(name, 'Set plan settings');
    return { first: () => ({ json: config }) };
  };
  const fn = new Function('$input', '$getWorkflowStaticData', '$', code);
  return fn($input, $getWorkflowStaticData, $);
}

const patatas = {
  id: '53158',
  name: 'Air fryer patatas bravas',
  category: 'Vegetarian',
  area: 'Spanish',
  instructions: 'step 1\r\nSoak the potatoes in just-boiled water for 30 mins, then drain.',
  image: 'https://www.themealdb.com/images/media/meals/3m8yae1763257951.jpg',
  tags: ['Bravas', 'Air fryer'],
  youtube_url: 'https://www.youtube.com/watch?v=kzLaw6PG2UY',
  source_url: 'https://www.bbcgoodfood.com/recipes/air-fryer-patatas-bravas',
  ingredients: [
    { ingredient: 'Potatoes', measure: '900g' },
    { ingredient: 'Olive Oil', measure: '3 tablespoons' },
    { ingredient: 'Garlic', measure: '1 clove peeled crushed' },
    { ingredient: 'Paprika', measure: '1 tblsp' },
  ],
  ingredients_count: 4,
  extracted_at: '2026-12-19T08:33:24.000000',
};
const salad = {
  id: '53288',
  name: 'Algerian Flafla (Bell Pepper Salad)',
  category: 'Vegetarian',
  area: 'Algerian',
  instructions: 'Preheat an oven to 450 degrees F.',
  image: 'https://www.themealdb.com/images/media/meals/tbj1bs1764118062.jpg',
  tags: [],
  youtube_url: '',
  source_url: 'https://www.allrecipes.com/recipe/153802/algerian-flafla-bell-pepper-salad/',
  ingredients: [
    { ingredient: 'Olive Oil', measure: '1 tablespoon' },
    { ingredient: 'Green Pepper', measure: '3' },
    { ingredient: 'Red Onions', measure: '1 tablespoon chopped' },
    { ingredient: 'Salt', measure: 'To taste' },
    { ingredient: 'Pepper', measure: 'To taste' },
  ],
  ingredients_count: 5,
  extracted_at: '2026-12-19T08:33:24.000000',
};

// First run: both recipes are new, plan days assigned, shopping list merged, digest built.
const state = {};
let out = runCode([patatas, salad], state);
assert.equal(out.length, 1);
assert.equal(out[0].json.count, 2);
assert.equal(out[0].json.shoppingCount, 8);
assert.equal(out[0].json.subject, 'Recipe meal plan: 2 new recipes, 8 shopping items');
assert.equal(out[0].json.slackWebhookUrl, settings.slackWebhookUrl);
assert.equal(out[0].json.recipes[0].plan_day, 'Day 1');
assert.equal(out[0].json.recipes[0].recipe_key, '53158');
assert.equal(out[0].json.recipes[0].name, 'Air fryer patatas bravas');
assert.equal(out[0].json.recipes[0].ingredients_count, 4);
assert.equal(out[0].json.recipes[0].ingredients_text, 'Potatoes (900g); Olive Oil (3 tablespoons); Garlic (1 clove peeled crushed); Paprika (1 tblsp)');
assert.equal(out[0].json.recipes[0].ingredients_list, 'Potatoes; Olive Oil; Garlic; Paprika');
assert.equal(out[0].json.recipes[0].tags, 'Bravas; Air fryer');
assert.equal(out[0].json.recipes[0].source, 'recipe-intelligence');
assert.equal('ingredients' in out[0].json.recipes[0], false);
assert.equal(out[0].json.recipes[1].plan_day, 'Day 2');
assert.equal(out[0].json.recipes[1].tags, '');
assert.equal(out[0].json.shoppingList[0].ingredient, 'Garlic');
assert.equal(out[0].json.shoppingList[0].recipe_count, 1);
assert.equal(out[0].json.shoppingList[0].measures, '1 clove peeled crushed');
const olive = out[0].json.shoppingList.find((item) => item.ingredient === 'Olive Oil');
assert.equal(olive.recipe_count, 2);
assert.equal(olive.measures, '3 tablespoons; 1 tablespoon');
assert.equal(olive.recipes, 'Air fryer patatas bravas; Algerian Flafla (Bell Pepper Salad)');
assert.deepEqual(
  out[0].json.shoppingList.map((item) => item.ingredient),
  ['Garlic', 'Green Pepper', 'Olive Oil', 'Paprika', 'Pepper', 'Potatoes', 'Red Onions', 'Salt']
);
assert.ok(out[0].json.digest.includes('Recipe meal plan: 2 new recipes, 8 shopping items'));
assert.ok(out[0].json.digest.includes('1. Day 1: Air fryer patatas bravas (Vegetarian | Spanish) - 4 ingredients'));
assert.ok(out[0].json.digest.includes('   Video: https://www.youtube.com/watch?v=kzLaw6PG2UY'));
assert.ok(out[0].json.digest.includes('   Recipe: https://www.bbcgoodfood.com/recipes/air-fryer-patatas-bravas'));
assert.ok(out[0].json.digest.includes('2. Day 2: Algerian Flafla (Bell Pepper Salad) (Vegetarian | Algerian) - 5 ingredients'));
assert.ok(out[0].json.digest.includes('Shopping list (8 items):'));
assert.ok(out[0].json.digest.includes('- Olive Oil: 3 tablespoons; 1 tablespoon; x2 recipes'));
assert.ok(out[0].json.digest.includes('Powered by https://apify.com/benthepythondev/recipe-intelligence'));
assert.ok(state.recipePlanSeen['53158'].seenAt > Date.now() - 60000);
assert.equal(state.recipePlanSeen['53158'].name, 'Air fryer patatas bravas');

// Second run with the same rows returns no items, so Slack and Sheets are skipped.
assert.deepEqual(runCode([patatas, salad], state), []);

// Seen entries older than dedupeDays are pruned and may enter a plan again.
const oldState = {
  recipePlanSeen: {
    '53158': { seenAt: Date.now() - 31 * 24 * 60 * 60 * 1000, name: 'Air fryer patatas bravas' },
    stale: { seenAt: Date.now() - 31 * 24 * 60 * 60 * 1000, name: 'Old recipe' },
  },
};
out = runCode([patatas], oldState);
assert.equal(out[0].json.count, 1);
assert.ok(!('stale' in oldState.recipePlanSeen));
assert.ok(oldState.recipePlanSeen['53158'].seenAt > Date.now() - 60000);

// planSize caps the plan and records only the selected recipe keys.
const cappedState = {};
out = runCode([patatas, salad], cappedState, { ...settings, planSize: 1 });
assert.equal(out[0].json.count, 1);
assert.equal(out[0].json.recipes[0].recipe_key, '53158');
assert.ok('53158' in cappedState.recipePlanSeen);
assert.ok(!('53288' in cappedState.recipePlanSeen));
assert.equal(out[0].json.shoppingCount, 4);

// Include, exclude and ingredient count filters run in the Code node.
out = runCode([patatas, salad], {}, { ...settings, includeIngredient: 'garlic' });
assert.equal(out[0].json.count, 1);
assert.equal(out[0].json.recipes[0].recipe_key, '53158');
out = runCode([patatas, salad], {}, { ...settings, includeIngredient: 'saffron' });
assert.deepEqual(out, []);
out = runCode([patatas, salad], {}, { ...settings, excludeIngredients: 'mushrooms, pepper' });
assert.equal(out[0].json.count, 1);
assert.equal(out[0].json.recipes[0].recipe_key, '53158');
out = runCode([patatas, salad], {}, { ...settings, excludeIngredients: 'olive oil' });
assert.deepEqual(out, []);
out = runCode([patatas, salad], {}, { ...settings, minIngredients: 5 });
assert.equal(out[0].json.count, 1);
assert.equal(out[0].json.recipes[0].recipe_key, '53288');
out = runCode([patatas, salad], {}, { ...settings, maxIngredients: 4 });
assert.equal(out[0].json.count, 1);
assert.equal(out[0].json.recipes[0].recipe_key, '53158');
assert.deepEqual(runCode([patatas, salad], {}, { ...settings, minIngredients: 6 }), []);
assert.deepEqual(runCode([patatas, salad], {}, { ...settings, minIngredients: 5, maxIngredients: 4 }), []);

// The Actor empty-result marker, malformed rows, empty siblings and duplicates are ignored.
assert.deepEqual(runCode([{ status: 'no_results' }], {}), []);
assert.deepEqual(runCode([], {}), []);
assert.deepEqual(runCode([{ name: '' }, { id: '' }], {}), []);
out = runCode([patatas, { ...patatas }], {});
assert.equal(out[0].json.count, 1);
assert.equal(out[0].json.shoppingCount, 4);

// A single JSON array item from the HTTP Request node is unwrapped.
out = runCode([[{ ...patatas, id: 'wrapped-id' }]], {});
assert.equal(out[0].json.count, 1);
assert.equal(out[0].json.recipes[0].recipe_key, 'wrapped-id');

// A recipe without an id falls back to a stable key from name, category and area.
out = runCode([{ ...patatas, id: '' }], {});
assert.equal(out[0].json.recipes[0].recipe_key, 'Air fryer patatas bravas:Vegetarian:Spanish');

// Missing optional fields become empty values, and recipes without ingredients keep an empty list.
out = runCode([{ ...patatas, id: 'sparse', tags: null, youtube_url: null, source_url: null, image: null, ingredients: null, ingredients_list: null, instructions: null }], {});
assert.equal(out[0].json.recipes[0].tags, '');
assert.equal(out[0].json.recipes[0].youtube_url, '');
assert.equal(out[0].json.recipes[0].source_url, '');
assert.equal(out[0].json.recipes[0].image, '');
assert.equal(out[0].json.recipes[0].instructions, '');
assert.equal(out[0].json.recipes[0].ingredients_count, 0);
assert.equal(out[0].json.shoppingCount, 0);
assert.ok(!out[0].json.digest.includes('Shopping list'));
assert.ok(out[0].json.digest.includes('1. Day 1: Air fryer patatas bravas (Vegetarian | Spanish)'));

// ingredients_list fallback fills the shopping list when only names are returned.
out = runCode([{ ...patatas, id: 'names-only', ingredients: null, ingredients_list: ['Salt', 'Pepper'] }], {});
assert.equal(out[0].json.recipes[0].ingredients_count, 2);
assert.equal(out[0].json.recipes[0].ingredients_text, 'Salt; Pepper');
assert.equal(out[0].json.shoppingCount, 2);

// Legacy non-object seen entries are ignored safely.
out = runCode([patatas], { recipePlanSeen: { '53158': Date.now() } });
assert.equal(out[0].json.count, 1);

// Duplicate ingredient names in one recipe merge case-insensitively into one shopping item.
out = runCode([
  {
    ...patatas,
    id: 'dup-ing',
    ingredients: [
      { ingredient: 'Olive Oil', measure: '1 tbsp' },
      { ingredient: 'olive oil', measure: '2 tbsp' },
    ],
  },
], {});
assert.equal(out[0].json.shoppingCount, 1);
assert.equal(out[0].json.shoppingList[0].ingredient, 'Olive Oil');
assert.equal(out[0].json.shoppingList[0].measures, '1 tbsp; 2 tbsp');
assert.equal(out[0].json.shoppingList[0].recipe_count, 1);

console.log('workflow code harness: all checks passed');
