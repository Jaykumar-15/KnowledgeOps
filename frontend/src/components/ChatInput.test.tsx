import { cleanup, fireEvent, render, screen } from "@testing-library/react";
import { afterEach, expect, test, vi } from "vitest";

import ChatInput from "./ChatInput";

afterEach(cleanup);

const TOO_LONG_MESSAGE =
  "Your question is too long. Please shorten it to 1,000 characters or fewer.";

function setup(value: string, disabled = false) {
  const onChange = vi.fn<(value: string) => void>();
  const onSubmit = vi.fn<() => void>();
  render(
    <ChatInput
      value={value}
      onChange={onChange}
      onSubmit={onSubmit}
      disabled={disabled}
    />,
  );
  const box = screen.getByLabelText("Your question");
  const send = screen.getByRole("button", { name: "Send" });
  return { onChange, onSubmit, box, send };
}

test("has a labelled multi-line box and a Send button", () => {
  const { box } = setup("");
  expect(box.tagName).toBe("TEXTAREA");
});

test("reports typing through onChange", () => {
  const { box, onChange } = setup("");
  fireEvent.change(box, { target: { value: "How do I" } });
  expect(onChange).toHaveBeenCalledWith("How do I");
});

test("shows the counter in code points", () => {
  setup("héllo 👋");
  expect(screen.getByText("7 / 1,000")).toBeDefined();
});

test("Send button sends a question", () => {
  const { send, onSubmit } = setup("How do I reset my password?");
  fireEvent.click(send);
  expect(onSubmit).toHaveBeenCalledTimes(1);
});

test("Enter sends", () => {
  const { box, onSubmit } = setup("Question");
  fireEvent.keyDown(box, { key: "Enter" });
  expect(onSubmit).toHaveBeenCalledTimes(1);
});

test("Shift+Enter does not send", () => {
  const { box, onSubmit } = setup("Question");
  const notCancelled = fireEvent.keyDown(box, { key: "Enter", shiftKey: true });
  expect(onSubmit).not.toHaveBeenCalled();
  // The default (a new line) is left to the browser.
  expect(notCancelled).toBe(true);
});

test("Enter during IME composition does not send", () => {
  const { box, onSubmit } = setup("質問");
  fireEvent.keyDown(box, { key: "Enter", isComposing: true });
  expect(onSubmit).not.toHaveBeenCalled();
});

test("an empty or whitespace-only question cannot be sent", () => {
  const { box, send, onSubmit } = setup("   \n ");
  expect(send).toHaveProperty("disabled", true);
  fireEvent.keyDown(box, { key: "Enter" });
  expect(onSubmit).not.toHaveBeenCalled();
});

test("disabled blocks sending but typing still works", () => {
  const { box, send, onSubmit } = setup("Question", true);
  expect(send).toHaveProperty("disabled", true);
  expect(box).toHaveProperty("disabled", false);
  fireEvent.keyDown(box, { key: "Enter" });
  expect(onSubmit).not.toHaveBeenCalled();
});

test("exactly 1,000 characters can be sent", () => {
  const { send } = setup("a".repeat(1000));
  expect(send).toHaveProperty("disabled", false);
  expect(screen.queryByText(TOO_LONG_MESSAGE)).toBeNull();
});

test("over 1,000 characters is blocked with a message", () => {
  const { box, send, onSubmit } = setup("a".repeat(1001));
  expect(screen.getByText("1,001 / 1,000")).toBeDefined();
  const message = screen.getByRole("alert");
  expect(message.textContent).toBe(TOO_LONG_MESSAGE);
  expect(send).toHaveProperty("disabled", true);
  expect(box.getAttribute("aria-invalid")).toBe("true");
  expect(box.getAttribute("aria-describedby")).toContain(message.id);
  fireEvent.keyDown(box, { key: "Enter" });
  expect(onSubmit).not.toHaveBeenCalled();
});

test("the counter is linked to the box", () => {
  const { box } = setup("Hi");
  const counter = screen.getByText("2 / 1,000");
  expect(box.getAttribute("aria-describedby")).toBe(counter.id);
});
