import { act, cleanup, render, screen } from "@testing-library/react";
import { afterEach, expect, test, vi } from "vitest";

import ElapsedSeconds from "./ElapsedSeconds";
import { formatDuration, formatFullTime, formatMessageTime } from "./timeFormat";
import MessageTime from "./MessageTime";

afterEach(() => {
  cleanup();
  vi.useRealTimers();
});

// Local times, so the checks don't depend on the machine's time zone.
const NOW = new Date(2026, 11, 1, 15, 0);

test("today: time only", () => {
  expect(formatMessageTime(new Date(2026, 11, 1, 10, 42), NOW, "en-US")).toBe(
    "10:42 AM",
  );
});

test("an earlier day this year: date and time", () => {
  expect(formatMessageTime(new Date(2026, 10, 30, 22, 5), NOW, "en-US")).toBe(
    "Nov 30, 10:05 PM",
  );
});

test("an earlier year: includes the year", () => {
  expect(formatMessageTime(new Date(2025, 11, 31, 9, 0), NOW, "en-US")).toBe(
    "Dec 31, 2025, 9:00 AM",
  );
});

test("full time for the hover title", () => {
  expect(formatFullTime(new Date(2026, 11, 1, 10, 42, 15), "en-US")).toBe(
    "Tuesday, December 1, 2026 at 10:42:15 AM",
  );
});

test.each([
  [0, "0.0 s"],
  [840, "0.8 s"],
  [4249, "4.2 s"],
  [12_400, "12 s"],
  [59_400, "59 s"],
  [65_000, "1 min 5 s"],
  [-5, "0.0 s"],
])("duration %i ms → %s", (ms, text) => {
  expect(formatDuration(ms)).toBe(text);
});

test("renders a <time> with an ISO dateTime, a hover title, and the duration", () => {
  const at = new Date(2026, 11, 1, 10, 42).getTime();
  render(<MessageTime at={at} durationMs={4200} />);
  const time = document.querySelector("time");
  expect(time?.getAttribute("dateTime")).toBe(new Date(at).toISOString());
  expect(time?.getAttribute("title")).toBe(formatFullTime(new Date(at)));
  expect(screen.getByTitle("Response time").textContent).toBe(" · , answered in 4.2 s");
});

test("screen-reader-only words are left out when the text is copied", () => {
  render(<MessageTime at={Date.now()} durationMs={400} />);
  const hidden = document.querySelector(".sr-only");
  expect(hidden?.textContent).toBe(", answered in ");
  expect(hidden?.className).toContain("select-none");
});

test("the time is smaller and lighter than message text", () => {
  render(<MessageTime at={Date.now()} />);
  const wrapper = document.querySelector("time")?.parentElement;
  expect(wrapper?.className).toContain("text-xs");
  expect(wrapper?.className).toContain("text-gray-600");
});

test("elapsed seconds tick live and are hidden from screen readers", () => {
  vi.useFakeTimers();
  vi.setSystemTime(NOW);
  const { container } = render(<ElapsedSeconds since={NOW.getTime()} />);
  const counter = container.firstElementChild;
  expect(counter?.textContent).toBe("0.0 s");
  expect(counter?.getAttribute("aria-hidden")).toBe("true");
  act(() => {
    vi.advanceTimersByTime(300);
  });
  expect(counter?.textContent).toBe("0.3 s");
  act(() => {
    vi.advanceTimersByTime(2900);
  });
  expect(counter?.textContent).toBe("3.2 s");
});
