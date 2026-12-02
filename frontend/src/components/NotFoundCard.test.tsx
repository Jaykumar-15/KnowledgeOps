import { cleanup, render, screen } from "@testing-library/react";
import { afterEach, expect, test } from "vitest";

import type { ChatResponse } from "../api/chat";
import NotFoundCard from "./NotFoundCard";

afterEach(cleanup);

const MESSAGE =
  "I couldn't find this in the approved university documentation. Please check " +
  "the official university resources or contact the relevant support team.";

function notFound(support_url: string | null): ChatResponse {
  return {
    status: "not_found",
    answer: MESSAGE,
    sources: [],
    support_url,
    request_id: "req-2",
  };
}

test("shows the server's message", () => {
  render(<NotFoundCard response={notFound(null)} />);
  expect(screen.getByText(MESSAGE)).toBeDefined();
});

test("shows no link when support_url is not set", () => {
  render(<NotFoundCard response={notFound(null)} />);
  expect(screen.queryByRole("link")).toBeNull();
});

test("shows a support link when support_url is set", () => {
  render(<NotFoundCard response={notFound("https://example.invalid/help")} />);
  const link = screen.getByRole("link", { name: "Contact support" });
  expect(link.getAttribute("href")).toBe("https://example.invalid/help");
  expect(link.getAttribute("rel")).toBe("noopener noreferrer");
});

test("shows no link when support_url is not http(s)", () => {
  render(<NotFoundCard response={notFound("javascript:alert(1)")} />);
  expect(screen.queryByRole("link")).toBeNull();
});

test("shows the message as text, not Markdown or HTML", () => {
  const { container } = render(
    <NotFoundCard response={{ ...notFound(null), answer: "**not bold** <b>x</b>" }} />,
  );
  expect(container.querySelector("strong, b")).toBeNull();
  expect(container.textContent).toBe("**not bold** <b>x</b>");
});
