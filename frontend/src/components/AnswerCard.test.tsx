import { cleanup, render, screen, within } from "@testing-library/react";
import { afterEach, expect, test } from "vitest";

import type { ChatResponse } from "../api/chat";
import AnswerCard from "./AnswerCard";

afterEach(cleanup);

function answer(overrides: Partial<ChatResponse> = {}): ChatResponse {
  return {
    status: "answered",
    answer: "Open **Settings** [1]. See https://evil.example for more.",
    sources: [
      { title: "Reset your password", url: "https://example.invalid/reset" },
      { title: "Email on your phone", url: "https://example.invalid/email" },
    ],
    support_url: null,
    request_id: "req-1",
    ...overrides,
  };
}

test("shows the answer through the safe renderer", () => {
  render(<AnswerCard response={answer()} />);
  expect(screen.getByText("Settings").tagName).toBe("STRONG");
  // The URL in the answer text is not a link.
  expect(screen.queryByRole("link", { name: /evil\.example/ })).toBeNull();
});

test("lists sources in order as links from their metadata URLs", () => {
  render(<AnswerCard response={answer()} />);
  const sources = screen.getByRole("region", { name: "Sources" });
  const links = within(sources).getAllByRole("link");
  expect(links.map((link) => link.textContent)).toEqual([
    "Reset your password",
    "Email on your phone",
  ]);
  expect(links[0]?.getAttribute("href")).toBe("https://example.invalid/reset");
  for (const link of links) {
    expect(link.getAttribute("target")).toBe("_blank");
    expect(link.getAttribute("rel")).toBe("noopener noreferrer");
  }
  expect(sources.querySelector("ol")).not.toBeNull();
});

test("shows the title as text when the URL is null or not http(s)", () => {
  render(
    <AnswerCard
      response={answer({
        sources: [
          { title: "No link", url: null },
          { title: "Bad link", url: "javascript:alert(1)" },
        ],
      })}
    />,
  );
  const sources = screen.getByRole("region", { name: "Sources" });
  expect(within(sources).queryAllByRole("link")).toHaveLength(0);
  expect(within(sources).getByText("No link")).toBeDefined();
  expect(within(sources).getByText("Bad link")).toBeDefined();
});

test("the only links on the card are the Sources links", () => {
  const { container } = render(<AnswerCard response={answer()} />);
  const sources = screen.getByRole("region", { name: "Sources" });
  expect(container.querySelectorAll("a")).toHaveLength(
    sources.querySelectorAll("a").length,
  );
});

test("hides the Sources section when there are no sources", () => {
  render(<AnswerCard response={answer({ sources: [] })} />);
  expect(screen.queryByRole("region", { name: "Sources" })).toBeNull();
  expect(screen.queryByText("Sources")).toBeNull();
});

test("shows the AI-generated notice", () => {
  render(<AnswerCard response={answer()} />);
  expect(
    screen.getByText(
      "AI-generated. Check important information with the official source.",
    ),
  ).toBeDefined();
});
