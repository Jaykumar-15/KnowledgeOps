# Knowledge-base crawler fixtures (T-024)

Hand-written **fictional** pages that copy only the HTML *structure* of the
Services Portal (breadcrumb, category boxes, article lists, sidebar). They contain
no Westcliff text and no real names or contact details
([DATA_SOURCES §5](../../../../docs/DATA_SOURCES.md#5-sample-documents-for-development)).
Host used in tests: `https://kb.example.test`, KB path `/TDClient/1/Portal/KB/`.

- `home.html`, `category_*.html`, `article_10*.html`: crawler tests (T-024).
- `article_messy.html` (every kind of junk the cleaner removes) and
  `article_empty.html` (no text): cleaner tests (T-025).
