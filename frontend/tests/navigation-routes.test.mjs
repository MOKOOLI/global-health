import test from "node:test";
import assert from "node:assert/strict";
import { readFile } from "node:fs/promises";
import { access } from "node:fs/promises";
import { resolve } from "node:path";

const root = resolve(process.cwd(), "src/app/[locale]");

test("every primary navigation destination resolves to a localized page", async () => {
  const header = await readFile(resolve(process.cwd(), "src/components/Header.tsx"), "utf8");
  const destinations = [...header.matchAll(/\{ href: "([a-z0-9-]+)", label:/g)].map((match) => match[1]);
  assert.ok(destinations.length >= 30, `Expected full navigation map, found ${destinations.length} destinations`);
  assert.equal(new Set(destinations).size, destinations.length, "Navigation destinations should not be duplicated");

  const missing = [];
  for (const destination of destinations) {
    try {
      await access(resolve(root, destination, "page.tsx"));
    } catch {
      missing.push(destination);
    }
  }
  assert.deepEqual(missing, [], `Missing localized navigation pages: ${missing.join(", ")}`);
});

test("data gateway and service status pages are present", async () => {
  await access(resolve(root, "data/page.tsx"));
  await access(resolve(root, "status/page.tsx"));
});
