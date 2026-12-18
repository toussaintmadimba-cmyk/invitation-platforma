"use strict";

const assert = require("assert");
const generation = require("../platform_app/static/js/invitation-generation.js");

assert.strictEqual(generation.BATCH_SIZE, 1);
assert.strictEqual(generation.progressPercent(0, 0), 0);
assert.strictEqual(generation.progressPercent(1, 2), 50);
assert.strictEqual(generation.progressPercent(3, 2), 100);
assert.strictEqual(
  generation.resultSummary({ generated: 0, skipped: 2, errors: 0 }),
  "0 générée(s), 2 déjà disponible(s), 0 erreur(s)."
);
assert.strictEqual(
  generation.resultSummary({ generated: 3, skipped: 0, errors: 1 }),
  "3 générée(s), 0 déjà disponible(s), 1 erreur(s)."
);

console.log("6 invitation generation assertions passed");
