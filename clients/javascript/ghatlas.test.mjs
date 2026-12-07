import test from "node:test";
import assert from "node:assert/strict";
import { GlobalHealthAtlas, AtlasApiError } from "./ghatlas.mjs";

test("GET helpers encode query values and attach API key", async () => {
  let captured;
  const atlas = new GlobalHealthAtlas({
    baseUrl: "https://api.example.test/",
    apiKey: "gha_test",
    fetchImpl: async (url, options) => {
      captured = { url: String(url), options };
      return new Response(JSON.stringify([{ iso3: "DEU" }]), {
        status: 200, headers: { "Content-Type": "application/json" },
      });
    },
  });
  const result = await atlas.countries({ q: "Germany", lang: "en" });
  assert.equal(result[0].iso3, "DEU");
  assert.match(captured.url, /\/api\/countries\?q=Germany&lang=en$/);
  assert.equal(captured.options.headers["X-API-Key"], "gha_test");
});

test("POST helper sends JSON payload", async () => {
  let captured;
  const atlas = new GlobalHealthAtlas({
    baseUrl: "https://api.example.test",
    fetchImpl: async (_url, options) => {
      captured = options;
      return new Response(JSON.stringify({ status: "pending" }), { status: 201 });
    },
  });
  const response = await atlas.applyForResearchAccess({ email: "r@example.org" });
  assert.equal(response.status, "pending");
  assert.equal(captured.method, "POST");
  assert.equal(captured.headers["Content-Type"], "application/json");
  assert.deepEqual(JSON.parse(captured.body), { email: "r@example.org" });
});

test("429 errors expose status and Retry-After", async () => {
  const atlas = new GlobalHealthAtlas({
    baseUrl: "https://api.example.test",
    fetchImpl: async () => new Response(JSON.stringify({ detail: "Slow down" }), {
      status: 429, headers: { "Retry-After": "30" },
    }),
  });
  await assert.rejects(
    atlas.meta(),
    (error) => error instanceof AtlasApiError && error.status === 429 && error.retryAfter === "30",
  );
});

test("dataFreshness helper calls the source freshness endpoint", async () => {
  let requested;
  const atlas = new GlobalHealthAtlas({
    baseUrl: "https://api.example.test",
    fetchImpl: async (url) => {
      requested = String(url);
      return new Response(JSON.stringify({ summary: { fresh: 2 } }), { status: 200 });
    },
  });
  const result = await atlas.dataFreshness();
  assert.match(requested, /\/api\/data-freshness$/);
  assert.equal(result.summary.fresh, 2);
});


test("dataQuality helper calls the quality screening endpoint with scan limit", async () => {
  let requested;
  const atlas = new GlobalHealthAtlas({
    baseUrl: "https://api.example.test",
    fetchImpl: async (url) => {
      requested = String(url);
      return new Response(JSON.stringify({ summary: { total_flagged: 3 } }), { status: 200 });
    },
  });
  const result = await atlas.dataQuality({ limit: 1000 });
  assert.match(requested, /\/api\/data-quality\?limit=1000$/);
  assert.equal(result.summary.total_flagged, 3);
});


test("concordanceCandidates helper forwards country and scan limit", async () => {
  let requested;
  const atlas = new GlobalHealthAtlas({
    baseUrl: "https://api.example.test",
    fetchImpl: async (url) => {
      requested = String(url);
      return new Response(JSON.stringify({ candidate_groups: 1 }), { status: 200 });
    },
  });
  const result = await atlas.concordanceCandidates({ country: "DEU", limit: 500 });
  assert.match(requested, /\/api\/concordance\/candidates\?country=DEU&limit=500$/);
  assert.equal(result.candidate_groups, 1);
});
