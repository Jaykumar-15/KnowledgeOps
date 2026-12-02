import { cleanup, render } from "@testing-library/react";
import { afterEach, describe, expect, test } from "vitest";

import AnswerText from "./AnswerText";

afterEach(cleanup);

function renderAnswer(text: string): HTMLElement {
  return render(<AnswerText text={text} />).container;
}

function expectNoActiveElements(container: HTMLElement): void {
  expect(container.querySelector("a, img, script, iframe, [href], [src]")).toBeNull();
  for (const element of container.querySelectorAll("*")) {
    for (const attribute of element.attributes) {
      expect(attribute.name.startsWith("on")).toBe(false);
    }
  }
}

describe("formatting", () => {
  test("splits paragraphs at blank lines and keeps single line breaks", () => {
    const container = renderAnswer("First line\nsecond line\n\nNext paragraph");
    const paragraphs = container.querySelectorAll("p");
    expect(paragraphs).toHaveLength(2);
    expect(paragraphs[0]?.textContent).toBe("First linesecond line");
    expect(paragraphs[0]?.querySelectorAll("br")).toHaveLength(1);
    expect(paragraphs[1]?.textContent).toBe("Next paragraph");
  });

  test("renders numbered lists", () => {
    const container = renderAnswer("1. Open the portal.\n2. Sign in.\n3. Click Save.");
    const items = container.querySelectorAll("ol > li");
    expect([...items].map((li) => li.textContent)).toEqual([
      "Open the portal.",
      "Sign in.",
      "Click Save.",
    ]);
    expect(container.querySelector("ol")?.hasAttribute("start")).toBe(false);
  });

  test("keeps the start number of a numbered list that does not start at 1", () => {
    const container = renderAnswer("4. Fourth step.\n5. Fifth step.");
    expect(container.querySelector("ol")?.getAttribute("start")).toBe("4");
  });

  test("renders bullet lists with - and *", () => {
    const container = renderAnswer("- One\n- Two\n\n* Three");
    const items = container.querySelectorAll("ul > li");
    expect([...items].map((li) => li.textContent)).toEqual(["One", "Two", "Three"]);
    expect(container.querySelectorAll("ul")).toHaveLength(1);
  });

  test("renders one nested level, and deeper indents stay at that level", () => {
    const container = renderAnswer(
      "1. Install the app.\n   - iPhone: App Store\n      - very deep\n2. Sign in.",
    );
    const top = container.querySelectorAll(":scope > div > ol > li");
    expect(top).toHaveLength(2);
    const nested = top[0]?.querySelectorAll("ul > li");
    expect([...(nested ?? [])].map((li) => li.textContent)).toEqual([
      "iPhone: App Store",
      "very deep",
    ]);
    expect(container.querySelectorAll("ul ul")).toHaveLength(0);
  });

  test("an indented line after a list item continues that item", () => {
    const container = renderAnswer("1. Open Settings.\n   Then tap Mail.\n2. Done.");
    const items = container.querySelectorAll("ol > li");
    expect(items).toHaveLength(2);
    expect(items[0]?.textContent).toBe("Open Settings.Then tap Mail.");
  });

  test("text after a list starts a new paragraph", () => {
    const container = renderAnswer("- One\nAfter the list");
    expect(container.querySelector("ul")?.textContent).toBe("One");
    expect(container.querySelector("p")?.textContent).toBe("After the list");
  });

  test("renders **bold** and leaves an unclosed ** as text", () => {
    const container = renderAnswer("Go to **Settings** and **Mail**. Then ** this");
    const bold = container.querySelectorAll("strong");
    expect([...bold].map((b) => b.textContent)).toEqual(["Settings", "Mail"]);
    expect(container.textContent).toBe("Go to Settings and Mail. Then ** this");
  });

  test("a line starting with **bold** is a paragraph, not a bullet", () => {
    const container = renderAnswer("**Note:** this is important.");
    expect(container.querySelector("ul")).toBeNull();
    expect(container.querySelector("p strong")?.textContent).toBe("Note:");
  });

  test("keeps citation markers as text", () => {
    const container = renderAnswer("Reset it in the portal [1][2].");
    expect(container.textContent).toBe("Reset it in the portal [1][2].");
  });

  test("other Markdown (headings, code blocks) stays plain text", () => {
    const container = renderAnswer("## Heading\n\n```\ncode\n```");
    expect(container.querySelector("h2, code, pre")).toBeNull();
    expect(container.textContent).toBe("## Heading```code```");
  });

  test("handles a realistic answer (T-043 style)", () => {
    const container = renderAnswer(
      [
        "To set up your university email on an iPhone, follow these steps [1]:",
        "",
        "1. Open **Settings** and tap **Mail**.",
        "2. Tap **Accounts**, then **Add Account**:",
        "    * Choose **Google**.",
        "    * Enter your university email address.",
        "3. Sign in with your university password [1].",
        "",
        "If you need help, contact the IT Service Desk [2].",
      ].join("\r\n"),
    );
    expect(container.querySelectorAll(":scope > div > p")).toHaveLength(2);
    expect(container.querySelectorAll(":scope > div > ol > li")).toHaveLength(3);
    expect(container.querySelectorAll("ol li ul > li")).toHaveLength(2);
    expect(container.querySelectorAll("strong")).toHaveLength(5);
    expect(container.textContent).toContain("[1]");
    expect(container.textContent).toContain("[2]");
  });

  test("renders nothing for an empty answer", () => {
    expect(renderAnswer("").querySelector("p, ul, ol")).toBeNull();
  });
});

describe("inline code (T-063)", () => {
  test("renders `text` in a monospace font without the backticks", () => {
    const container = renderAnswer("Open `Settings > General` and tap Done [1].");
    const code = container.querySelector("code");
    expect(code?.textContent).toBe("Settings > General");
    expect(code?.className).toContain("font-mono");
    expect(container.textContent).toBe("Open Settings > General and tap Done [1].");
  });

  test("unmatched, double, and triple backticks stay as text", () => {
    for (const text of ["Use the ` key", "A ``double`` span", "```three```"]) {
      const container = renderAnswer(text);
      expect(container.querySelector("code")).toBeNull();
      expect(container.textContent).toBe(text);
      cleanup();
    }
  });

  test("code does not span lines", () => {
    const container = renderAnswer("Start `here\nand` there");
    expect(container.querySelector("code")).toBeNull();
  });

  test("** inside code stays literal", () => {
    const container = renderAnswer("Type `a **b** c` exactly.");
    expect(container.querySelector("strong")).toBeNull();
    expect(container.querySelector("code")?.textContent).toBe("a **b** c");
  });

  test("<script> inside code is text", () => {
    const container = renderAnswer("Never paste `<script>alert(1)</script>` here.");
    expectNoActiveElements(container);
    expect(container.querySelector("code")?.textContent).toBe(
      "<script>alert(1)</script>",
    );
  });

  test("code and bold together, in a list item", () => {
    const container = renderAnswer("- **Email:** `forms@example.test` or `help`");
    const item = container.querySelector("li");
    expect(item?.querySelector("strong")?.textContent).toBe("Email:");
    expect(
      [...(item?.querySelectorAll("code") ?? [])].map((c) => c.textContent),
    ).toEqual(["forms@example.test", "help"]);
    expect(item?.textContent).toBe("Email: forms@example.test or help");
  });
});

describe("unsafe content is shown as text", () => {
  test("script tags", () => {
    const text = "Hello <script>alert('x')</script>";
    const container = renderAnswer(text);
    expectNoActiveElements(container);
    expect(container.textContent).toBe(text);
  });

  test("img with onerror", () => {
    const text = '<img src="x" onerror="alert(1)">';
    const container = renderAnswer(text);
    expectNoActiveElements(container);
    expect(container.textContent).toBe(text);
  });

  test("Markdown images are not loaded", () => {
    const text = "![tracker](https://evil.example/pixel.png)";
    const container = renderAnswer(text);
    expectNoActiveElements(container);
    expect(container.textContent).toBe(text);
  });

  test("javascript: links are not clickable", () => {
    const text = "[click me](javascript:alert(1))";
    const container = renderAnswer(text);
    expectNoActiveElements(container);
    expect(container.textContent).toBe(text);
  });

  test("Markdown links and bare URLs are not clickable", () => {
    const text = "Visit [the portal](https://evil.example) or https://evil.example";
    const container = renderAnswer(text);
    expectNoActiveElements(container);
    expect(container.textContent).toBe(text);
  });

  test("HTML inside bold and list items stays text", () => {
    const container = renderAnswer(
      "- **<b onclick=\"x()\">hi</b>**\n- <a href='x'>y</a>",
    );
    expectNoActiveElements(container);
    expect(container.querySelector("b")).toBeNull();
    expect(container.querySelector("strong")?.textContent).toBe(
      '<b onclick="x()">hi</b>',
    );
  });
});
