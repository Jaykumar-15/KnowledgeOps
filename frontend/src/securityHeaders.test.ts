// Tests for the hosted frontend's security headers (T-077, D-048).
import { describe, expect, it } from "vitest";

import {
  LOCAL_API_BASE_URL,
  apiOrigin,
  headersFile,
  securityHeaders,
} from "../securityHeaders";
import { DEFAULT_API_BASE_URL } from "./api/chat";

const API = "https://knowledgeops-api-example.koyeb.app";

function csp(apiBaseUrl = API): string[] {
  return securityHeaders(apiBaseUrl)["Content-Security-Policy"].split("; ");
}

describe("apiOrigin", () => {
  it("keeps only the origin of an https address", () => {
    expect(apiOrigin(`${API}/some/path/`)).toBe(API);
    expect(apiOrigin(`  ${API}  `)).toBe(API);
  });

  it("allows http only on this machine", () => {
    expect(apiOrigin("http://localhost:8000")).toBe("http://localhost:8000");
    expect(apiOrigin("http://127.0.0.1:8000")).toBe("http://127.0.0.1:8000");
    expect(() => apiOrigin("http://knowledgeops.example")).toThrow(/https/);
  });

  it.each(["", "not a url", "ftp://host", "javascript:alert(1)", "https://u:p@host"])(
    "rejects %j",
    (value) => {
      expect(() => apiOrigin(value)).toThrow(/VITE_API_BASE_URL/);
    },
  );

  it("matches the API client's default address", () => {
    expect(LOCAL_API_BASE_URL).toBe(DEFAULT_API_BASE_URL);
  });
});

describe("securityHeaders", () => {
  it("lets the page connect only to the API", () => {
    expect(csp()).toContain(`connect-src ${API}`);
    expect(csp(`${API}/v1`)).toContain(`connect-src ${API}`);
  });

  it("allows no inline or eval'd code and no framing", () => {
    const policy = csp().join("; ");
    expect(policy).not.toContain("unsafe-inline");
    expect(policy).not.toContain("unsafe-eval");
    expect(policy).not.toContain("*");
    expect(csp()).toEqual(
      expect.arrayContaining([
        "default-src 'none'",
        "script-src 'self'",
        "style-src 'self'",
        "frame-ancestors 'none'",
        "base-uri 'none'",
        "form-action 'none'",
      ]),
    );
  });

  it("sets the other security headers", () => {
    const headers = securityHeaders(API);
    expect(headers["Strict-Transport-Security"]).toBe("max-age=31536000");
    expect(headers["X-Content-Type-Options"]).toBe("nosniff");
    expect(headers["Referrer-Policy"]).toBe("no-referrer");
    expect(headers["X-Frame-Options"]).toBe("DENY");
    expect(headers["Cross-Origin-Opener-Policy"]).toBe("same-origin");
    expect(headers["Permissions-Policy"]).toContain("camera=()");
  });
});

describe("headersFile", () => {
  it("writes one /* rule with indented Name: value lines", () => {
    const lines = headersFile(API).trimEnd().split("\n");
    expect(lines[0]).toMatch(/^# /);
    expect(lines[1]).toBe("/*");
    const rules = lines.slice(2);
    expect(rules).toHaveLength(Object.keys(securityHeaders(API)).length);
    for (const line of rules) {
      expect(line).toMatch(/^ {2}[A-Za-z-]+: \S/);
      expect(line.length).toBeLessThanOrEqual(2000); // Cloudflare's line limit
    }
  });
});
