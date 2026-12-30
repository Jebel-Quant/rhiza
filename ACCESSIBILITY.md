# Accessibility

Rhiza is a set of configuration templates, so most of it is plain text used through a terminal, an
editor or a code host. The parts with an interface of their own are the
[documentation site](https://jebel-quant.github.io/rhiza/), the paper and the notebooks. This page
says what we know about them, what does not work yet, and how to report a problem.

We use the [Web Content Accessibility Guidelines (WCAG) 2.2](https://www.w3.org/TR/WCAG22/), level
AA, as a guide. We do not claim conformance: nobody has audited the project or tested it
systematically with assistive technology.

## What is in place

Checked on the 46 pages of the published site on 30 December 2026:

- Every page declares its language and has a link to skip to the content.
- Every image has an `alt` attribute. We checked that it is present, not how well it describes
  the image.
- The site has a light and a dark theme, with a labelled button to switch between them.

The template also turns off linked line numbers in code blocks, because they put an empty link on
every line. Projects that use the `book` bundle inherit these settings from
`docs/mkdocs-base.yml`.

## Known limitations

- **Diagrams.** The [architecture](docs/reference/ARCHITECTURE.md) and
  [glossary](docs/reference/GLOSSARY.md) pages contain ten Mermaid diagrams without a dedicated
  text alternative. Their source is readable text in the Markdown files.
- **The paper.** The PDF has no accessibility tags, so a screen reader gets no headings or reading
  order from it. The LaTeX source is in `docs/paper/`.
- **Headings.** The home page and the Presentation page have more than one top-level heading.
- **Not tested.** We have not checked colour contrast, keyboard use, the exported notebooks or the
  slides.

## Report a problem

Open an [issue](https://github.com/Jebel-Quant/rhiza/issues) and tell us:

- the page or file, and what you were trying to do
- what happened instead
- the browser and any assistive technology you use, if you are happy to share that

If you need some content in another format, ask for it in the same way.

## When you contribute

`make fmt` and CI run markdownlint, which reports images without a text alternative, skipped
heading levels, extra top-level headings and link text such as "here". It cannot judge the rest,
so please check that:

- each text alternative says what the image shows
- link text makes sense on its own
- a diagram is described in the text next to it
- colour is not the only thing that carries meaning
