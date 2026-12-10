# Changelog

All notable changes to chromokit. Versions follow [semver](https://semver.org):
a changed token value is a minor release; a renamed or removed `.cx-*` class,
token or kit file is a major one.

## [0.3.1] - 2026-12-10

### Added

- **Dependency review** (`dependency-review.yml`, CONVENTIONS.md § 19): on
  each pull request, `actions/dependency-review-action` compares the
  dependencies of the base and the head, as GitHub's dependency graph reads
  `pyproject.toml` and `uv.lock`, and fails when a version that the pull
  request adds has a known vulnerability. It needs the repository's
  dependency graph (Settings, Advanced Security), free for a public
  repository: without it, GitHub's API answers 403 and the check fails, so
  turn it on before updating.

### Fixed

- **Dependabot keeps the floors.** With no `versioning-strategy`, Dependabot's
  uv updater raises the floor of each dependency it updates to the new
  release whenever the description in `pyproject.toml` differs from the
  summary of the latest release on PyPI, which it takes for an application's.
  When they match, it widens, which leaves a floor alone. That raised
  metacooler's floors on 30 November 2026, when its description had lost a
  prefix that 0.4.0's summary still had, and tinymapper's on 6 December.
  `dependabot.yml` now sets `versioning-strategy: increase-if-necessary`: the
  lock moves, and a requirement changes only when a release falls outside it.
- **Auto-merge waits for a ruleset's checks.** `gh pr merge --auto` merges at
  once a pull request that nothing blocks, so in a repository without a
  ruleset, Dependabot's grouped pull request merged before CI ran
  (tinymapper's #7, 18 seconds after it opened), and the workflow's comment
  said the opposite. `dependabot-automerge.yml` now asks GitHub's rules API
  whether a ruleset requires checks on the pull request's base branch, and
  turns auto-merge on only then. Otherwise the pull request waits for a
  review, and the job says so in a notice. The template's tests run the step
  against the API's answers.

To bring a repository to 0.3.1, run `uvx copier update --vcs-ref v0.3.1`. It
changes `.github/dependabot.yml` and `.github/workflows/dependabot-automerge.yml`,
adds `.github/workflows/dependency-review.yml`, and, from 0.2.2, brings what
0.3.0 changes.

## [0.3.0] - 2026-12-06

### Added

- **The template cuts release candidates.** bump-my-version read X.Y.Z alone:
  `bump --new-version X.Y.Zrc1` dropped the `rc1` and made the release itself.
  And a candidate tagged by hand needed a changelog section of its own, which
  left its release's empty, so the release failed its changelog check. It also
  made a GitHub release that was not marked as a pre-release, and pushed its
  image as `latest`. Now:
  - `[tool.bumpversion]` reads X.Y.ZrcN (PEP 440). `bump --new-version
    X.Y.Zrc1` makes a candidate, `bump pre_n` the next one and `bump pre_l`
    the release; `bump minor`, `patch` and `major` make a release as before. A
    candidate sets the version wherever a release does, but leaves
    `## Unreleased` to its release.
  - `release.yml` tells a pre-release by its version (a, b, rc or dev). Its
    changelog check reads `## Unreleased`, and it goes to PyPI, where pip and
    uv install it only when asked. It makes no GitHub release, because Zenodo
    archives every published release, pre-releases included (invenio-github
    skips only drafts), and its records can't be deleted. Its image is tagged
    with its version, never `latest`. The image tags read versions as PEP 440
    (`type=pep440`), which gives a release the same tags as before; the
    `vX.Y.Z` tags of `image_v_tags` are a `prefix`, which a pre-release keeps.
  - `docs/contributing.md` says how.

To bring a repository to 0.3.0, run `uvx copier update --vcs-ref v0.3.0`. It
changes `[tool.bumpversion]` in `pyproject.toml` and `release.yml`.
`docs/contributing.md` belongs to the repository: copy the template's
paragraph on candidates into its *Releasing* section by hand.

## [0.2.2] - 2026-12-05

### Fixed

- **The template's `release.yml` no longer runs CI on the tag.** It called
  `ci.yml` and waited for it, macOS jobs included, and an organization's macOS
  runners can fail to come for hours: a job that gets none is cancelled, the
  release stopped with it, and re-running it ran the `release.yml` of the same
  tagged commit again (hicstuff 4.1.0 was published nowhere for hours on 1
  December). A release is cut from a default branch whose CI is green, and the
  tagged tree differs from it by the version alone. With nothing calling it,
  `ci.yml` loses its `workflow_call` trigger, and its concurrency group and
  `cancel-in-progress` the expressions that existed for that call.
- **The template's pre-commit runs the ruff of `uv.lock`.** Its ruff hooks were
  astral-sh/ruff-pre-commit's, pinned to a `rev` that a lint step of CI
  checked against `uv.lock`: every Dependabot bump of ruff then failed Lint
  until someone edited `.pre-commit-config.yaml` too. The hooks are `local`
  ones that run `uv run --locked ruff`, on the files the ruff-pre-commit hooks
  take (`ruff check --force-exclude --fix` on Python and notebooks,
  `ruff format --force-exclude` on those and Markdown), and the lint step is
  gone. `ruff_version` stays: it is the floor of ruff in the dev group.
- **The Hugo theme builds on Hugo 0.156.0 and later.** Its icon partial read
  `site.Data`, which Hugo 0.156.0 deprecated for `hugo.Data` and a later
  release removed: the starter failed to build on Hugo 0.171.0 (`Example (hugo)`
  in CI installs the latest). The partial reads `hugo.Data` from 0.156.0 and
  `site.Data` before it, so `min_version` stays 0.120.0. The starter builds
  and renders its 8 icons on Hugo 0.147.8, 0.155.3, 0.156.0 and 0.171.0. Two
  deprecation warnings stay, for `languageCode` (Hugo 0.158.0): the replacement
  does not exist before it, so the theme keeps the old one until its minimum
  moves.

To bring a repository to 0.2.2, `uvx copier update --vcs-ref v0.2.2`: it
removes the pin check, the `ci` job of `release.yml` and `workflow_call`,
and swaps the ruff hooks. A repository that already dropped CI from its
release (hicstuff, metaTOR) takes no change from the first.

## [0.2.1] - 2026-11-26

### Fixed

- **The template wrote metacooler's format page under another name, and dated
  every repository's version the day it was applied.** Two questions fix it:
  `formats_page`, the page on the files a package reads and writes
  (`formats.md` by default; metacooler's `format.md` keeps its name and URL,
  CONVENTIONS.md § 8), which names the page the template writes and its entry
  in the nav; and `released`, the date of the version in the answers, which
  `CITATION.cff`'s `date-released` now gives rather than the day the template
  was applied. An answers file quotes the date: YAML reads a bare one as a
  date, which copier refuses.
- **The template's `tests/test_docs.py` reads `docs/cli.md` as its headings
  nest.** It took a comment of a bash example for a heading, and the tables of
  a command's sub-section (`#### Examples`) for tables outside every
  command's section, whose options count for every command. It now skips
  fenced code, and a section runs to the next heading of its level or above.
  A heading may name several commands that share their options
  (`` #### `normalize normcc` and `normalize hiczin` ``), and a hidden command,
  an alias, needs no section, as a hidden option needs none.
- **The `ty` line of the template's `AGENTS.md` and contributing page** had its
  comment one column off the others'.
- **The template's `.gitignore` ignores zensical's `.cache/`**, which a local
  docs build left at the root and `uv build` then put in the sdist: the
  `.gitignore` zensical writes inside it hides it from git, not from hatchling.

## [0.2.0] - 2026-11-26

### Added

- **The report kit**, a tool's report of a run for one sample: metaTOR's
  report (koszullab/metaTOR's `report.py` and `report.html.j2`), generalised.
  - `chromokit add report` copies it into `src/<package>/_report/` and records
    it in `chromokit.json`, beside the site; `sync` updates it, and `check`
    refuses an edit. It names no package and imports none of the one that
    holds it.
  - The writers `report_files`, `write_txt`, `read_txt`, `write_mqc`,
    `write_html` and `write_report` take the tool (`Tool`: its name, its
    version, its `FORMAT_VERSION`, its MultiQC General Statistics columns,
    its page's template). `report.txt` and `report_mqc.yaml` are metaTOR's,
    byte for byte, for metaTOR's report.
  - The page's base template (`_report/base.html.j2`) and its macros, in
    chromokit's look, light and dark: the header, the navigation, the
    overview's cards, sortable and filterable tables with *Download CSV*,
    plots drawn by plotly.js from its CDN at a pinned version (2.35.2), their
    chrome in the page's palette, and the footer. A tool's template extends
    it with its own sections.
  - The sample, `test/fixtures/report/metator/`: a run's report from
    metaTOR's own code, and its page ported to the kit. The site shows it
    under `examples/report/`.
- **The copier template of a Python repository** (`copier.yml` at the root,
  `template/`), from koszullab/.github's conventions: the `pyproject.toml`
  blocks; pre-commit, `.editorconfig`, `.gitattributes`; the CI, changelog,
  docs, release, Dependabot and retry workflows, `dependabot.yml`,
  `codecov.yml` and `zizmor.yml`; the docs' skeleton and `tests/test_docs.py`;
  `CITATION.cff` and `AGENTS.md`. Its versions are chromokit's tags.
  Tested with the answers of metacooler, hicstuff, metaTOR, instaGRAAL,
  chromosight and tinymapper, and on three sample packages.
- `chromokit kits` lists the kits `add` takes.

- **Sphinx**, a seventh kind of site:
  - `chromokit init sphinx` writes a Sphinx site on the Furo theme, with MyST
    Markdown pages;
  - `docs/_static/chromokit.css` maps Furo's variables to the tokens;
  - a sidebar brand shows the mark, name, kicker and release;
  - the CI builds the starter (with warnings as errors) and screenshots it.
- **From chromomap:**
  - `--cx-family-*`: one colour for each kind of genomics data, with
    `[data-family]`, `.cx-dot`, `.cx-dot--many` and `.cx-family`.
  - `--cx-state-*`: one colour for each state of a job, with a running violet
    of its own, `[data-state]`, `.cx-ring` and `.cx-state`.
  - `.cx-num`, `.cx-focus-ring` and a focusable `.cx-splitter`.
  - `dist/js/format.mjs`: one formatter, with numbers joined to their units by
    a no-break space and input read with `.` or `,` as the decimal separator.
  - `lib/colour.mjs`: chromomap's colour science (WCAG contrast, ΔE, Machado
    colour-blindness simulation).
- **Hugo, for a personal or small site** (first used by jserizay.com):
  - The sidebar and the previous/next links follow the site's `menu.main` when
    there is one, Home first. A PDF or another site in the menu opens in a new
    tab and is marked with an arrow.
  - `params.links` puts icon links in the header (Scholar, ORCID, email…);
    on narrow screens they move into the drawer.
  - A page's `class` front matter is added to its layout, e.g. to widen it.
  - `params.header = false`: no bar across the top. The sidebar carries the
    mark, name and kicker at its top, and the button, links and theme toggle
    at its foot (`.cx-page--no-header`, `.cx-sidebar__brand`,
    `.cx-sidebar__actions`). On narrow screens a floating `.cx-drawer-button`
    opens it.
  - `chromokit/theme-toggle.html`: the toggle as a partial, for a site's own
    layouts.
  - `params.palette = 'light'` (or `'dark'`): one palette whatever the
    reader's system, with no toggle and no theme.js.
  - "On this page" for content a shortcode draws: Hugo's contents list only
    sees Markdown headings, so a shortcode can set the page's list itself
    (`.Page.Store.Set "chromokit.toc"`, a list of `id` and `title`). The
    content is rendered before the layout decides on the column.
  - `params.showDescription = false`: a page's description stays in `<head>`
    and is not shown under its title.
  - `single.html` and `list.html` are one partial, `chromokit/page.html`.
  - A menu item stays marked in the sidebar on the pages below it (Papers on
    /papers/one-paper/), with `aria-current="true"`.
  - `chromokit/extend-head.html` and `chromokit/extend-body.html` are empty
    partials for a site to fill from its own `layouts/`.
- **Icons:** book, calendar, graduation-cap, mail, map-pin, newspaper,
  presentation and user; brand marks for Bioconductor, Bluesky, Google
  Scholar, Mastodon, ORCID, PyPI and TypeScript.
- `.cx-narrow`: shown on narrow screens only, the reverse of the header's
  `__wide` items.
- **Tests:**
  - `test/colours.test.mjs` holds the families, the states and the plot series
    to chromomap's thresholds;
  - `test/sizes.test.mjs` fails on any font size under 11 px;
  - `test/format.test.mjs` runs chromomap's cases against the formatter.

### Changed

- **`chromokit.json`** records each kit added beside the site under its name
  (`report: { package, dir, files }`); a manifest without one, as 0.1.0 wrote
  them all, reads and checks as before. `check` names every kit it checked.

- **Hugo: the theme's files are at `/assets/chromokit/`** (were `/chromokit/`),
  where the plain-HTML starter keeps them. On a GitHub Pages domain, every
  repository with a Pages site takes the path of its name, so on the domain
  of chromokit's own site (`<user>.github.io/chromokit/`) a user site's
  `/chromokit/` folder was never served and the site went unstyled.
  `chromokit sync` moves them.

- **The plot series:**
  - They are now the accent plus six family colours (seven in all, was six).
  - The old set failed under simulated protanopia.
  - The matplotlib, ECharts, Plotly and ggplot2 themes follow them.
- **Bold text in a prose link** keeps the link's colour (it was painted as
  plain text).
- **The header's menu button** is hidden on a page with no sidebar, where it
  had no drawer to open.
- **The smallest text is 11 px** (was 10.9 px): the kicker, the table headers
  and the sidebar groups, in every adapter.
- **`data-theme` on `<body>`** now switches the palette too, as Furo writes it.
- **`keys.js`** also follows Furo's `a.prev-page` and `a.next-page`.

## [0.1.0] - 2026-11-13

First release: chromosomix's look, for six kinds of site.

### Added

- **Tokens** snapshotted from chromosomix's `src/ui/styles.css` (70e566a): both
  palettes, shadows, type scale, radius and fonts. The syntax colours are
  Vitesse's, as metacooler's docs use them. The page measures are chromokit's
  own. They are available as CSS custom properties (`--cx-*`, declared on every
  host's light/dark switch), Sass, JSON/ESM and brand.yml.
- **Core components** (`.cx-*`):
  - controls and calls to action;
  - fields, the search well and keys;
  - kickers, chips, counts and badges;
  - cards, tiles, collapsible panels, key–value lists, facts and the drop zone;
  - the landing masthead, tagline and actions;
  - callouts, tables and framed code with a terminal bar;
  - the header, previous/next cards and the build line;
  - the status bar, tabs, the segmented control, toasts and progress bars;
  - `.cx-paper` and `.cx-dark` scopes.
- **A standalone page layout** (`chromokit-page.css`): a header, a sidebar
  (a drawer on narrow screens), prose and "On this page".
- **Behaviours:**
  - `theme.js`: light, dark or system, with no flash;
  - `keys.js`: ← and → turn the page, Ctrl+K and / open search;
  - `behaviours.js`: copy buttons, heading anchors, tabs and the contents
    highlight.
- **Adapters and starters:**
  - plain HTML;
  - Hugo (a theme, shortcodes, Chroma colours);
  - Zensical (metacooler's header and footer, generalised);
  - Astro Starlight (doc.chromosomix.app's look as a plugin over Rapide);
  - pkgdown (the kit compiled into Bootstrap by `pkgdown/extra.scss`);
  - Quarto (an extension with `chromokit-html` and `chromokit-revealjs`).
- **The R package** (`r/`): a pkgdown template package, plus
  `theme_chromokit()`, `scale_colour_chromokit()`, `scale_fill_chromokit()`,
  `chromokit_colours()` and `chromokit_palette()`.
- **Plot themes:** matplotlib styles, ECharts themes and Plotly templates,
  light and dark.
- **Logo marks:** a generator that draws a small contact map from a project's
  name, in three styles.
- **The command line:** `init`, `sync`, `check`, `mark` and `targets`. It runs
  from GitHub with `npx github:js2264/chromokit`.
- **Workflows:**
  - CI;
  - every starter built with its own tool and screenshotted, light and dark;
  - Pages;
  - releases with starter zips, and npm;
  - a weekly drift check against chromosomix.
