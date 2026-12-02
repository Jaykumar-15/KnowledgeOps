// Safe answer renderer (T-050, T-063, D-030, DESIGN §10.3).
//
// Supports a small Markdown subset: paragraphs, bullet and numbered lists (one nested
// level), **bold**, and `inline code`. Everything else is plain text, which React escapes: HTML tags
// are shown as text, image and link syntax is not interpreted, URLs are not clickable,
// and citation markers like [1] stay as text. Never add dangerouslySetInnerHTML,
// <a>, or <img> here: answers are model output (ARCHITECTURE §7.4).
import type { ReactNode } from "react";

interface List {
  ordered: boolean;
  start: number;
  items: ListItem[];
  // The most recent item, kept so later lines can attach to it without index checks.
  last: ListItem;
}

interface ListItem {
  lines: string[];
  children: List[];
}

type Block = { kind: "paragraph"; lines: string[] } | { kind: "list"; list: List };

interface ListLine {
  indent: number;
  ordered: boolean;
  number: number;
  text: string;
}

// Indent of 2 or more columns makes an item nested; tabs count as 4 columns.
const NESTED_INDENT = 2;
const ORDERED_ITEM = /^([ \t]*)(\d{1,9})[.)][ \t]+(.*)$/;
const BULLET_ITEM = /^([ \t]*)[-*+][ \t]+(.*)$/;
const BOLD = /\*\*(?=\S)(.+?)(?<=\S)\*\*/g;
// One backtick on each side, not part of a `` or ``` run, on one line.
const CODE = /(?<!`)`([^`\n]+)`(?!`)/g;

function indentWidth(whitespace: string): number {
  let width = 0;
  for (const char of whitespace) width += char === "\t" ? 4 : 1;
  return width;
}

function parseListLine(line: string): ListLine | null {
  const ordered = ORDERED_ITEM.exec(line);
  if (ordered) {
    return {
      indent: indentWidth(ordered[1] ?? ""),
      ordered: true,
      number: Number(ordered[2] ?? "1"),
      text: ordered[3] ?? "",
    };
  }
  const bullet = BULLET_ITEM.exec(line);
  if (bullet) {
    return {
      indent: indentWidth(bullet[1] ?? ""),
      ordered: false,
      number: 1,
      text: bullet[2] ?? "",
    };
  }
  return null;
}

function newList(item: ListLine): List {
  const first: ListItem = { lines: [item.text], children: [] };
  return { ordered: item.ordered, start: item.number, items: [first], last: first };
}

function pushItem(list: List, text: string): void {
  list.last = { lines: [text], children: [] };
  list.items.push(list.last);
}

function addNestedItem(parent: ListItem, item: ListLine): void {
  const last = parent.children.at(-1);
  if (last && last.ordered === item.ordered) {
    pushItem(last, item.text);
  } else {
    parent.children.push(newList(item));
  }
}

function deepestItem(list: List): ListItem {
  const nested = list.last.children.at(-1);
  return nested ? nested.last : list.last;
}

function parseAnswer(text: string): Block[] {
  const blocks: Block[] = [];
  let paragraph: string[] | null = null;
  let list: List | null = null;
  let afterBlank = false;

  for (const rawLine of text.replace(/\r\n?/g, "\n").split("\n")) {
    const line = rawLine.trimEnd();

    if (line.trim() === "") {
      paragraph = null;
      afterBlank = true;
      continue;
    }

    const item = parseListLine(line);
    if (item) {
      paragraph = null;
      const nested = item.indent >= NESTED_INDENT;
      if (list && nested) {
        addNestedItem(list.last, item);
      } else if (list && list.ordered === item.ordered) {
        pushItem(list, item.text);
      } else {
        list = newList(item);
        blocks.push({ kind: "list", list });
      }
      afterBlank = false;
      continue;
    }

    // An indented line right after a list item continues that item.
    if (list && !afterBlank && indentWidth(/^[ \t]*/.exec(line)?.[0] ?? "") > 0) {
      deepestItem(list).lines.push(line.trim());
      continue;
    }

    list = null;
    if (paragraph) {
      paragraph.push(line.trim());
    } else {
      paragraph = [line.trim()];
      blocks.push({ kind: "paragraph", lines: paragraph });
    }
    afterBlank = false;
  }
  return blocks;
}

function renderBold(text: string, keyPrefix: string): ReactNode[] {
  const parts: ReactNode[] = [];
  let last = 0;
  for (const match of text.matchAll(BOLD)) {
    if (match.index > last) parts.push(text.slice(last, match.index));
    parts.push(<strong key={`${keyPrefix}b${match.index}`}>{match[1]}</strong>);
    last = match.index + match[0].length;
  }
  if (last < text.length) parts.push(text.slice(last));
  return parts;
}

// Code spans first, so ** inside code stays literal; bold applies to the rest.
function renderInline(text: string): ReactNode[] {
  const parts: ReactNode[] = [];
  let last = 0;
  for (const match of text.matchAll(CODE)) {
    if (match.index > last) {
      parts.push(...renderBold(text.slice(last, match.index), `t${last}`));
    }
    parts.push(
      <code
        key={`c${match.index}`}
        className="rounded bg-gray-100 px-1 font-mono text-[0.9em] text-gray-900"
      >
        {match[1]}
      </code>,
    );
    last = match.index + match[0].length;
  }
  if (last < text.length) parts.push(...renderBold(text.slice(last), `t${last}`));
  return parts;
}

function renderLines(lines: string[]): ReactNode[] {
  return lines.flatMap((line, index) => {
    const content = <span key={`l${index}`}>{renderInline(line)}</span>;
    return index === 0 ? [content] : [<br key={`b${index}`} />, content];
  });
}

function ListElement({ list, nested }: { list: List; nested: boolean }) {
  const items = list.items.map((item, index) => (
    <li key={index}>
      {renderLines(item.lines)}
      {item.children.map((child, childIndex) => (
        <ListElement key={childIndex} list={child} nested />
      ))}
    </li>
  ));
  const spacing = nested ? "mt-1 space-y-1" : "space-y-1";
  return list.ordered ? (
    <ol
      className={`list-decimal pl-6 ${spacing}`}
      start={list.start === 1 ? undefined : list.start}
    >
      {items}
    </ol>
  ) : (
    <ul className={`list-disc pl-6 ${spacing}`}>{items}</ul>
  );
}

export default function AnswerText({ text }: { text: string }) {
  return (
    <div className="space-y-3 break-words">
      {parseAnswer(text).map((block, index) =>
        block.kind === "paragraph" ? (
          <p key={index}>{renderLines(block.lines)}</p>
        ) : (
          <ListElement key={index} list={block.list} nested={false} />
        ),
      )}
    </div>
  );
}
