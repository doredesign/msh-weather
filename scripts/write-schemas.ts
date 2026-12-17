// Writes schemas/<part>.schema.json from the data contract (plan 11), formatted
// as the repo's Prettier config formats JSON, so the files match what a commit
// holds. Run with `npm run schemas` after changing src/lib/dataContract.ts or
// the contract* files beside it; src/lib/contractSchemas.test.ts fails until then.
import { writeFileSync } from "node:fs";
import { dirname, join, resolve } from "node:path";
import { fileURLToPath } from "node:url";

import * as prettier from "prettier";

import { partJsonSchema, SCHEMA_PARTS, schemaFile } from "../src/lib/contractSchemas.ts";

const root = resolve(dirname(fileURLToPath(import.meta.url)), "..");

for (const part of SCHEMA_PARTS) {
  const path = join(root, schemaFile(part));
  const options = (await prettier.resolveConfig(path)) ?? {};
  const text = await prettier.format(JSON.stringify(partJsonSchema(part)), {
    ...options,
    filepath: path,
  });
  writeFileSync(path, text);
  console.log(`Wrote ${schemaFile(part)}`);
}
