"""Self-contained CSS for generated HTML papers (print-aware)."""

CSS = r"""
:root {
  --ink: #22303a;
  --muted: #69716f;
  --paper: #fffdf8;
  --bg: #f0ece3;
  --rule: #d9d1c2;
  --soft: #f8f3e9;
  --accent: #9c4a2a;
  --accent-2: #2f5679;
  --serif: "Noto Serif SC", "Source Han Serif SC", "Songti SC", "STSong", "SimSun", Georgia, "Times New Roman", serif;
  --sans: "Noto Sans SC", "Source Han Sans SC", "PingFang SC", "Microsoft YaHei", "Helvetica Neue", Arial, sans-serif;
  --mono: ui-monospace, SFMono-Regular, Menlo, Consolas, "Liberation Mono", monospace;
}
* { box-sizing: border-box; }
html { scroll-behavior: smooth; }
body {
  margin: 0;
  background: var(--bg);
  color: var(--ink);
  font-family: var(--serif);
  font-size: 17px;
  line-height: 1.86;
  -webkit-font-smoothing: antialiased;
  text-rendering: optimizeLegibility;
}
.page {
  position: relative;
  max-width: 980px;
  margin: 40px auto 72px;
  padding: 76px 90px 56px;
  background: var(--paper);
  border: 1px solid #e6dfd2;
  border-radius: 4px;
  box-shadow: 0 22px 68px rgba(54, 43, 22, 0.11);
}
.masthead { padding-bottom: 28px; margin-bottom: 32px; border-bottom: 2px solid var(--ink); }
.kicker {
  margin-bottom: 18px;
  font-family: var(--sans);
  font-size: 11.5px;
  font-weight: 700;
  letter-spacing: 0.16em;
  text-transform: uppercase;
  color: var(--accent);
}
h1 {
  margin: 0 0 14px;
  font-size: clamp(2.0rem, 3.8vw, 2.84rem);
  line-height: 1.27;
  font-weight: 700;
  letter-spacing: 0.005em;
  color: #1b2830;
}
body.lang-en h1 { text-wrap: balance; }
.subtitle {
  margin: 0 0 24px;
  font-size: 1.2rem;
  line-height: 1.6;
  font-style: italic;
  color: #4d5a5e;
  text-wrap: pretty;
}
.byline {
  display: flex;
  flex-wrap: wrap;
  align-items: baseline;
  gap: 6px 12px;
  font-family: var(--sans);
  font-size: 0.92rem;
  color: var(--muted);
}
.byline .authors { color: var(--ink); font-weight: 600; }
.byline .sep { color: #b4aa9a; }
.stats {
  display: flex;
  flex-wrap: wrap;
  margin-top: 26px;
  background: #fcf8f1;
  border-top: 1px solid var(--rule);
  border-bottom: 1px solid var(--rule);
}
.stat { flex: 1 1 130px; padding: 12px 18px; border-right: 1px solid var(--rule); }
.stat:last-child { border-right: 0; }
.stat .value {
  display: block;
  font-family: var(--sans);
  font-size: 1.25rem;
  font-weight: 700;
  line-height: 1.25;
  color: var(--accent-2);
  font-variant-numeric: tabular-nums;
}
.stat .label { display: block; margin-top: 4px; font-family: var(--sans); font-size: 0.72rem; letter-spacing: 0.06em; color: var(--muted); }
.abstract-card {
  margin: 0 0 24px;
  padding: 24px 30px 22px;
  background: var(--soft);
  border-left: 4px solid var(--accent);
  border-radius: 0 6px 6px 0;
}
.abstract-card h2 {
  margin: 0 0 10px;
  font-family: var(--sans);
  font-size: 0.98rem;
  letter-spacing: 0.1em;
  color: var(--accent);
}
.abstract-card p { margin: 0 0 10px; font-size: 0.98rem; line-height: 1.82; text-align: justify; }
.abstract-card p:last-of-type { margin-bottom: 0; }
.keywords {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 7px;
  margin-top: 16px;
  font-family: var(--sans);
  font-size: 0.8rem;
  color: var(--muted);
}
.keywords .kw-label { margin-right: 4px; font-weight: 700; letter-spacing: 0.08em; }
.keywords .kw {
  padding: 2px 10px;
  color: #2f5679;
  background: rgba(47, 86, 121, 0.075);
  border: 1px solid rgba(47, 86, 121, 0.17);
  border-radius: 999px;
}
.boundary {
  margin: 0 0 38px;
  padding: 17px 22px;
  font-family: var(--sans);
  font-size: 0.85rem;
  line-height: 1.78;
  color: #4e493f;
  background: #fff9ef;
  border: 1px solid #e5d8c4;
  border-radius: 6px;
}
.boundary strong { color: var(--accent); letter-spacing: 0.03em; }
main h2 {
  margin: 2.55em 0 0.75em;
  padding-bottom: 0.28em;
  font-size: 1.48rem;
  line-height: 1.4;
  letter-spacing: 0.01em;
  border-bottom: 1px solid var(--rule);
  break-after: avoid;
}
main h2:first-child { margin-top: 0; }
main h3 {
  margin: 1.9em 0 0.45em;
  font-size: 1.13rem;
  line-height: 1.5;
  color: #2c3d48;
  break-after: avoid;
}
main p { margin: 0 0 1.02em; text-align: justify; }
body.lang-zh main p { text-indent: 2em; }
body.lang-zh main p.no-indent { text-indent: 0; }
main ul, main ol { margin: 0.1em 0 1.15em; padding-left: 1.55em; }
main li { margin-bottom: 0.38em; }
strong { font-weight: 700; }
code {
  padding: 0.12em 0.36em;
  font-family: var(--mono);
  font-size: 0.87em;
  background: #f2ece1;
  border-radius: 3px;
  overflow-wrap: anywhere;
}
.formula-block {
  margin: 1.25em 0 1.4em;
  padding: 0.9em 1.2em;
  background: #fbf7ef;
  border-top: 1px solid var(--rule);
  border-bottom: 1px solid var(--rule);
  break-inside: avoid;
}
.formula {
  display: flex;
  align-items: baseline;
  justify-content: space-between;
  gap: 18px;
  padding: 0.22em 0;
  font-size: 1.01rem;
  line-height: 1.6;
}
.formula .eq-number { flex: 0 0 auto; font-family: var(--sans); font-size: 0.8rem; color: var(--muted); white-space: nowrap; }
.figure-block {
  margin: 2.1em 0 2.35em;
  padding: 16px 18px 6px;
  background: #fcf8f1;
  border: 1px solid #e5dccf;
  border-radius: 6px;
  break-inside: avoid;
}
.figure-block svg { display: block; width: 100%; height: auto; max-width: 100%; }
.figure-block figcaption {
  padding: 12px 4px 10px;
  font-family: var(--sans);
  font-size: 0.83rem;
  line-height: 1.7;
  color: var(--muted);
}
.figure-block figcaption .label { margin-right: 6px; font-weight: 700; color: var(--ink); }
.table-block { margin: 2em 0 2.25em; break-inside: avoid; }
.table-caption {
  margin: 0 0 9px;
  font-family: var(--sans);
  font-size: 0.85rem;
  line-height: 1.65;
  color: var(--muted);
}
.table-caption .label { margin-right: 6px; font-weight: 700; color: var(--ink); }
.table-scroll { overflow-x: auto; border-top: 1.5px solid var(--ink); border-bottom: 1.5px solid var(--ink); }
table {
  width: 100%;
  min-width: 540px;
  border-collapse: collapse;
  font-family: var(--sans);
  font-size: 0.81rem;
  line-height: 1.58;
  font-variant-numeric: tabular-nums;
}
th, td { padding: 9px 12px; vertical-align: top; border-bottom: 1px solid #e6dfd3; text-align: left; }
thead th { background: #f6f0e5; color: #33414a; font-weight: 700; border-bottom: 1px solid #cfc5b4; white-space: nowrap; }
tbody tr:nth-child(even) { background: rgba(246, 240, 229, 0.42); }
tbody tr:last-child td { border-bottom: 0; }
th.num, td.num { text-align: right; white-space: nowrap; }
th.center, td.center { text-align: center; }
.table-note { margin: 9px 0 0; font-family: var(--sans); font-size: 0.77rem; line-height: 1.68; color: var(--muted); }
blockquote {
  margin: 1.2em 0;
  padding: 0.8em 1.2em;
  border-left: 3px solid var(--rule);
  color: #4f5a5d;
  background: #faf6ee;
}
blockquote p { text-indent: 0 !important; margin: 0; }
.references { margin-top: 3em; padding-top: 0.4em; border-top: 2px solid var(--ink); }
.references h2 { margin: 0 0 1em; font-size: 1.38rem; }
.ref-list { margin: 0; padding-left: 1.65em; font-size: 0.89rem; line-height: 1.72; }
.ref-list li { margin-bottom: 0.75em; padding-left: 0.15em; overflow-wrap: anywhere; }
.ref-list a { overflow-wrap: anywhere; }
a { color: #2f5679; text-decoration-thickness: 0.06em; text-underline-offset: 0.16em; }
a:hover { color: #9c4a2a; }
.colophon {
  margin-top: 3.2em;
  padding-top: 18px;
  border-top: 1px solid var(--rule);
  font-family: var(--sans);
  font-size: 0.77rem;
  line-height: 1.78;
  color: var(--muted);
}
.colophon p { margin: 0 0 0.5em; text-indent: 0; }
.colophon code { font-size: 0.76rem; word-break: break-all; }
@media (max-width: 820px) {
  body { font-size: 16px; }
  .page { margin: 0; padding: 34px 22px 38px; border: 0; border-radius: 0; box-shadow: none; }
  h1 { font-size: clamp(1.85rem, 8vw, 2.4rem); }
  .subtitle { font-size: 1.05rem; }
  .stat { flex-basis: 45%; border-bottom: 1px solid var(--rule); }
  .stat:nth-child(2n) { border-right: 0; }
  .stat:nth-last-child(-n+2) { border-bottom: 0; }
  .abstract-card { padding: 20px 20px; }
  main h2 { font-size: 1.32rem; }
  main h3 { font-size: 1.06rem; }
  main p { text-indent: 0 !important; text-align: left; }
  .figure-block { padding: 10px 8px 4px; }
  .formula { flex-direction: column; gap: 2px; }
}
@media print {
  @page { size: A4; margin: 17mm 16mm 18mm; }
  html { background: #fff; }
  body { background: #fff; color: #111; font-size: 10.4pt; line-height: 1.72; }
  .page { max-width: none; margin: 0; padding: 0; border: 0; border-radius: 0; box-shadow: none; background: #fff; }
  .masthead { padding-bottom: 18px; margin-bottom: 22px; border-bottom-width: 1.2pt; }
  .kicker { font-size: 8pt; margin-bottom: 12px; color: #8a3d20; }
  h1 { font-size: 21pt; line-height: 1.3; }
  .subtitle { font-size: 12pt; margin-bottom: 16px; }
  .byline { font-size: 9pt; }
  .stats { -webkit-print-color-adjust: exact; print-color-adjust: exact; background: #fcf8f1 !important; margin-top: 18px; }
  .stat { padding: 8px 12px; }
  .stat .value { font-size: 12.5pt; }
  .stat .label { font-size: 7.5pt; }
  .abstract-card { background: #f8f3e9 !important; -webkit-print-color-adjust: exact; print-color-adjust: exact; padding: 16px 20px; margin-bottom: 16px; break-inside: avoid; }
  .abstract-card h2 { font-size: 9pt; }
  .abstract-card p { font-size: 9.6pt; line-height: 1.7; }
  .keywords { font-size: 8pt; }
  .keywords .kw { -webkit-print-color-adjust: exact; print-color-adjust: exact; }
  .boundary { background: #fff9ef !important; border-color: #dccdb8; -webkit-print-color-adjust: exact; print-color-adjust: exact; font-size: 8.2pt; line-height: 1.66; margin-bottom: 0; padding: 11px 14px; break-after: page; break-inside: avoid; }
  main h2 { font-size: 14pt; margin-top: 1.7em; }
  main h3 { font-size: 11.2pt; margin-top: 1.35em; }
  body.lang-zh main p { text-indent: 2em; orphans: 2; widows: 2; }
  main p { line-height: 1.72; }
  .figure-block { background: #fcf8f1 !important; border-color: #dcd2c1; -webkit-print-color-adjust: exact; print-color-adjust: exact; margin: 1.5em 0 1.7em; padding: 10px 12px 3px; }
  .figure-block figcaption { font-size: 8pt; padding: 8px 2px 5px; }
  .table-block { margin: 1.5em 0 1.6em; }
  .table-caption { font-size: 8pt; }
  .table-scroll { overflow: visible; }
  table { min-width: 0; font-size: 8pt; line-height: 1.45; }
  th, td { padding: 5px 6px; }
  .table-note { font-size: 7.4pt; }
  .formula-block { background: #fbf7ef !important; -webkit-print-color-adjust: exact; print-color-adjust: exact; }
  .references { break-before: page; border-top-width: 1.2pt; }
  .references h2 { font-size: 14pt; }
  .ref-list { font-size: 9pt; line-height: 1.6; }
  a { color: inherit; text-decoration: none; }
  .colophon { font-size: 7.4pt; break-inside: avoid; }
  main h2, main h3 { break-after: avoid; }
  .figure-block, .table-block, .formula-block { break-inside: avoid; }
  .page::after { content: none; }
}
"""
