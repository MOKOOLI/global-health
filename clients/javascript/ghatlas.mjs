/**
 * Dependency-free JavaScript client for Global Health Atlas.
 *
 * const atlas = new GlobalHealthAtlas({ baseUrl: "https://YOUR_API_HOST", apiKey: process.env.GHA_API_KEY });
 * const countries = await atlas.countries({ q: "Germany" });
 */
export class AtlasApiError extends Error {
  constructor(message, { status, retryAfter } = {}) {
    super(message);
    this.name = "AtlasApiError";
    this.status = status;
    this.retryAfter = retryAfter;
  }
}

export class GlobalHealthAtlas {
  constructor({ baseUrl, apiKey, fetchImpl = globalThis.fetch } = {}) {
    if (!baseUrl) throw new TypeError("baseUrl is required");
    if (typeof fetchImpl !== "function") throw new TypeError("A Fetch-compatible implementation is required");
    this.baseUrl = baseUrl.replace(/\/+$/, "");
    this.apiKey = apiKey;
    this.fetch = fetchImpl;
  }

  async request(path, { query, method = "GET", body, headers = {} } = {}) {
    const url = new URL(`${this.baseUrl}/api/${path.replace(/^\/+/, "")}`);
    for (const [key, value] of Object.entries(query || {})) {
      if (value !== undefined && value !== null && value !== "") url.searchParams.set(key, String(value));
    }
    const requestHeaders = { Accept: "application/json", ...headers };
    if (this.apiKey) requestHeaders["X-API-Key"] = this.apiKey;
    if (body !== undefined) requestHeaders["Content-Type"] = "application/json";
    const response = await this.fetch(url, {
      method,
      headers: requestHeaders,
      ...(body === undefined ? {} : { body: JSON.stringify(body) }),
    });
    if (!response.ok) {
      let detail = response.statusText || "API request failed";
      try {
        const payload = await response.json();
        detail = payload.detail || detail;
      } catch { /* non-JSON error body */ }
      throw new AtlasApiError(detail, {
        status: response.status,
        retryAfter: response.headers.get("Retry-After"),
      });
    }
    return response.json();
  }

  meta() { return this.request("meta"); }
  countries(query = {}) { return this.request("countries", { query }); }
  diseases(query = {}) { return this.request("diseases", { query }); }
  ask(question, lang = "en") { return this.request("ask", { query: { q: question, lang } }); }
  surveillanceStatus(disease, query = {}) {
    return this.request(`surveillance/${encodeURIComponent(disease)}/status`, { query });
  }
  ageStandardise(payload) {
    return this.request("tools/age-standardise", { method: "POST", body: payload });
  }
  dataFreshness() { return this.request("data-freshness"); }
  dataQuality(query = {}) { return this.request("data-quality", { query }); }
  concordanceCandidates(query = {}) { return this.request("concordance/candidates", { query }); }
  developerUsage() {
    if (!this.apiKey) throw new Error("developerUsage requires an API key");
    return this.request("developer/usage");
  }
  applyForResearchAccess(application) {
    return this.request("developer/access-requests", { method: "POST", body: application });
  }
}
