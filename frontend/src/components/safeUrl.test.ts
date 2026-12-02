import { expect, test } from "vitest";

import { safeHref } from "./safeUrl";

test("allows absolute http and https URLs", () => {
  expect(safeHref("https://example.invalid/kb/1")).toBe("https://example.invalid/kb/1");
  expect(safeHref("http://example.invalid/")).toBe("http://example.invalid/");
});

test.each([
  null,
  "",
  "javascript:alert(1)",
  " JavaScript:alert(1)",
  "data:text/html,<script>alert(1)</script>",
  "vbscript:msgbox(1)",
  "mailto:someone@example.invalid",
  "/relative/path",
  "example.invalid/no-scheme",
])("rejects %j", (url) => {
  expect(safeHref(url)).toBeNull();
});
