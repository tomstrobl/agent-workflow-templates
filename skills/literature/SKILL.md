---
name: literature
description: Search the published literature on one topic of this project and carry it all the way through - find and verify the papers, add them to the author's Zotero collection with their PDFs, write what they offer into the topic's literature document, rebuild the linked Markdown vault (ZenNotes) whose graph shows how central each paper is, and turn what is worth building into new ideas, ranked by how often the vault cites their papers. Load before any literature search for this repo, before adding to Zotero or the vault, before writing a "what the literature offers" section, and before rebuilding the vault. Triggers - "search the literature on", "find papers about", "what does the literature say about", "literature review", "add to Zotero", "download the PDFs", "Find Available PDF", "update the vault", "rebuild the vault", "zotpdf", "new ideas from papers".
user-invocable: true
---

# Literature

One topic in, five things out: verified papers in Zotero with their PDFs, a section in the topic's literature document, a rebuilt literature vault, and new ideas in the `ideas` skill, ranked by the vault.
The chain is: **search** (agents find papers online) -> **Zotero** (PDFs land in the library) -> **Markdown** (PDFs become linked notes) -> **weight** (often-cited papers count more) -> **ideas** (what is worth building becomes ranked to-dos).

Settings are in `.claude/workflow.json` under `literature` (collection, vault, documents folder, topics), and `literature.enabled` must be `true`; `/agent-workflow:workflow-setup` sets them.
`.claude/workflow.md` says what the project is, which is what "worth building" is judged against.

## Where everything lives

| What | Where |
|---|---|
| The papers | the author's Zotero library, collection `literature.zotero_collection`; reads come from the database copy (`snapshot_zotero.py`) or Zotero's local API on port 23119, writes go through `zotero-cli` |
| `zotero-cli` | the command of the `zotero-mcp-server` package (`uv tool install zotero-mcp-server`); it writes through Zotero's local API with a key from `zotero-mcp authorize-local`, so it needs Zotero open and nothing in the cloud |
| The documents | `literature.docs_dir` in the repo, one `<topic>.md` per topic: what each paper shows and what it means for this code |
| The vault | `literature.vault`, a folder of Markdown notes (made for ZenNotes; Obsidian reads it too), on this machine only, like the Zotero library: one author, one machine. Every note in its topic folders and its hub folder is generated; the builder replaces those folders whole, and refuses to when a note was edited or when a first build finds notes already there |
| The vault's state | its `.generator/` folder: `topics.json` (which folder each Zotero item goes in, and regex rules for the rest), `repo_cited.json` (works the repo cites that are not in Zotero), `oa_cache.json`, `fulltext/<KEY>.md`, the last snapshot of Zotero. Not in git, and not to be deleted |
| The pipeline | `${CLAUDE_SKILL_DIR}/pipeline/`, written `<pipeline>` below; every script says what it reads and writes in its first lines, and `config.py` reads the settings |
| The PDF converter | a Python 3.11 to 3.13 venv at `~/.cache/claude-workflow/literature-venv`, made by `pipeline/setup_venv.sh`, shared by every project |

First run in a project: `python3 ${CLAUDE_SKILL_DIR}/pipeline/init_vault.py` (`rebuild.sh` does it by itself when the state is missing).

## What only the author can do

Batch these into as few asks as possible, and say exactly which click each is.

- **Zotero open**: every write goes through it, and the scripts stop with a message when it is not.
- **`zotero-mcp authorize-local`**, once per machine, answered with Always Allow in Zotero; only when a write fails for want of a key.
- **The institution's VPN**, for publisher access by network address.
- **A yes to fetching from publishers**, once per run, before step 4's browser part: the author's licence must allow it. Publishers forbid systematic downloading and can block a whole institution for it, so the agent fetches only the papers of this run, one at a time with a pause between them, and stops at that publisher at the first refusal, human check or rate limit.
- **Find Available PDF** on the new items in Zotero (select them by the run's tag, right-click); with the VPN on it finds most.
- **Chrome's automatic downloads**, per site, under Settings, Privacy and security, Site settings, Additional permissions, Automatic downloads. Chrome lets a site download one file automatically and then silently blocks the rest.
- **A "confirm you are human" box**: never ticked by an agent.
- **Institutional sign-in**: never typed by an agent.
- **Review, and "commit this"**, as for every branch.

## The procedure

### 1. Scope before searching

Read the topic's literature document whole (if it exists), the backlog items and closed ideas it touches (nothing declined is re-proposed), and the `.claude/rules/` file for the code involved.
Write down, in the document's own terms and numbers, what is still open; the search is for those questions, not for the topic in general.
Cite papers, never copy code from a repository whose licence does not allow it.

### 2. Search, and verify every paper

Search with WebSearch for each open question, several queries in one turn, and follow the citations of the best hits; recent work (the last three years) and measured datasets are the two things a plain search misses.
**Every paper must be resolved to a real record before it is named anywhere**: by DOI in OpenAlex (`oa.by_doi`), else by title (`oa.by_title`, which accepts at a similarity of 0.8 and penalises a wrong year or a missing author; read every match under 0.9 by eye), else in Crossref (`oa.crossref_search`), else from the publisher's own page.
Conference papers are often in neither database: take their metadata from the proceedings page and say so.
Never write a DOI from memory.
Read the abstract of every candidate (OpenAlex carries most; `oa.inv_abstract` rebuilds it), and the full text of the few the document section will lean on; WebFetch saves a PDF as a file, so run `pdftotext` on it.
Keep a list of what was read in full and what only as an abstract, because the document section has to say which.

To use `oa.py` from a shell: `cd "<vault>/.generator" && python3 -c "import sys; sys.path.insert(0, '${CLAUDE_SKILL_DIR}/pipeline'); import oa; ..."` (its cache lives in the state folder).

### 3. Add them to Zotero

Write `candidates.json` in the state folder (the schema is at the top of `pipeline/zotero_add.py`): a DOI wherever there is one, a vault topic for each, the repo document that will cite it, and one tag for the run (the topic's slug).
From the state folder: `python3 <pipeline>/zotero_add.py candidates.json --dry-run`, read the list, then run it without `--dry-run`.
It adds each new work with `zotero-cli add doi` (or `add csl-json` for a work with no DOI) into the collection, with the run's tag; no collection has to be selected in Zotero's window.
A work already in the library is not duplicated: it is filed into the collection and given the tag.
It writes a note `Cited in <project>: <doc path>` on each item (the vault builder reads that path back as the "used in" link), and records each item's topic in `topics.json`.
Confirm afterwards that every item arrived with its note: `zotero-cli get collection-items <collection key>` and `zotero-cli get children <item key>`.

### 4. Get the PDFs

Step 3 attaches only the open-access PDFs it finds.
For the rest, the author first runs Find Available PDF; then `python3 <pipeline>/zotero_missing_pdfs.py > missing_pdfs.json` lists what is still missing, and the rest is fetched in Chrome through the author's VPN session, one publisher at a time (recipes below).
Every file is saved as `~/Downloads/zotpdf-<ZOTERO KEY>.pdf`, so it can be matched back to its item.
After each publisher, list `~/Downloads`: a blocked download fails silently.
Then `python3 <pipeline>/snapshot_zotero.py && python3 <pipeline>/verify_downloads.py` checks every file is a PDF whose first pages carry its item's title; then `python3 <pipeline>/attach_zotpdfs.py` attaches each one, and `zotero_missing_pdfs.py` again confirms the count.
Report what stayed out of reach, and why, by category: not subscribed, not digitised, a whole book, a dataset with no PDF.
Nothing is downloaded from a source that is not the publisher, the author's own repository or an open archive.
More than about twenty papers from one publisher in a run is the author's to fetch, not the agent's.

### 5. Write the document section

Append a section to the topic's literature document, titled "What the literature offers: <question>".
Its shape: what the document leaves open, in its own words and numbers; then one subsection per open problem, each paper stated as what it shows and what that means for this project's code, by name; then measured references and datasets; then "What to take, in order", ranked by the project's ranking rule.
Every claim from a paper read only as an abstract says so, and a number from a paper is quoted with its unit and condition.
One sentence per line, and the paper cited, never a repository.

### 6. Rebuild the vault

The vault comes before the ideas, because an idea's weight is read from it: a paper the vault does not hold has no weight, and `rank.py` refuses it.
`${CLAUDE_SKILL_DIR}/pipeline/rebuild.sh` (seconds when nothing new needs converting) snapshots Zotero, resolves new works in OpenAlex, converts new PDFs, finds citations in their reference sections, adds stubs for works two or more vault papers cite, writes the vault, checks it, and ranks the ideas again.
Its vault check must read 0 unresolved links and no tags but `missing` and `inferred`.
New Zotero items not in `topics.json` are placed by its rules and listed: assign them there.
A work the repo cites that is not in Zotero goes into `repo_cited.json` (fields: `authors`, `year`, `title`, `venue`, `doi`, `type`, `cited_in` (list of repo paths), `what_for`, `confidence`, and `topic`; `merge_doi` or `merge_zotero_key` when the repo names a work that is in Zotero under another title).
If the builder refuses because a note was edited, or because a first build found notes it did not write in a topic folder or the hub folder, tell the author which; `FORCE=1 rebuild.sh` deletes them only once they agree.
A lookup that got no answer (no network, a rate limit) is not cached and is said at the end of the step: run the rebuild again before trusting a "not in OpenAlex".
Topics stay within seven folders (the graph has eight colours and the hub folder takes one); widen an existing folder's name rather than add an eighth.

### 7. Write the ideas

Load the `ideas` skill: it holds the file format and the ranking rule.
One file in `.claude/ideas/items/` per proposal in the section's "What to take, in order", with `status: open`.
Each names only the papers it rests on, says what the papers measured, states the **ceiling to measure first** and what result would close it without building anything, and names the trap that would make a naive version wrong.
Read the closed ideas first: a declined one is not proposed again.
Then `python3 "${CLAUDE_SKILL_DIR}/../ideas/rank.py"`; it must end with 0 problems, and `ranking.md` goes on the branch with the ideas.

### 8. Hand over

Steps 5 and 7 go on one branch in a worktree (other sessions may share the checkout); merge only when the author says so.
The report says what was found, the five or six findings that bear on the code, what is in Zotero and what is not, the vault's new numbers, the new ideas with their weights and where they landed in the ranking, and what only the author can do next.

## How the vault and its graph work

Read from ZenNotes' own source, and the reason the vault is shaped as it is:

- **A dot's radius grows with the square root of its degree**, and degree is **undirected**: a wikilink adds 1 to both notes. So citing a paper and being cited count the same, which is why every note also states its counts separately, and why the read-me's rankings are plain text rather than links.
- **A colour region is a top-level folder**, eight colours.
- **A wikilink resolves by note title, which is the file name**; a link to a missing note is dropped, so the builder only links works that have a note.
- Three kinds of note: Zotero items (with full text), works the repo cites outside Zotero, and `#missing` stubs, works two or more vault works cite. A stub cited by many is a paper worth adding.
- `#` before a word in a note body becomes a tag and `[[` a link, so the builder escapes both in abstracts and PDF text.

## Publisher recipes

All in a Chrome tab of the agent's own, on the author's VPN; wait 2 to 3 s after a navigation that redirects before running script on the page.

| Publisher | How |
|---|---|
| AIP Publishing | From any `pubs.aip.org` page, fetch the article-lookup page by DOI and read the `article-pdf/...pdf` link out of the HTML (none means not subscribed). Navigate to it; on the watermark host, `fetch(location.href)`, check the first bytes are `%PDF-`, and save the blob with an `<a download="zotpdf-KEY.pdf">`. |
| Elsevier (ScienceDirect) | The author ticks the human check once. Resolve the DOI to `/science/article/pii/<PII>`; navigate to `/science/article/pii/<PII>/pdf`, which lands on `pdf.sciencedirectassets.com`; save as for AIP. |
| IEEE Xplore | Needs the author's institutional sign-in. Look up the article number by DOI (POST `/rest/search` with `queryText: "DOI":<doi>`) and fetch `/stampPDF/getPDF.jsp?tp=&arnumber=<n>` on the same origin; save the blob. |
| Springer, Wiley, Taylor & Francis | The DOI's landing page links the PDF when subscribed; fetch it on the same origin, check `%PDF-`, save the blob. |
| arXiv, open archives, university repositories | Open: `curl` the PDF. |

## Traps

- **Zotero locks its database.** A SQLite backup of the live file hangs, and a copy of `zotero.sqlite` alone misses recent writes in `zotero.sqlite-wal`: `snapshot_zotero.py` copies both.
- **`zotero-cli add doi` asks Crossref only**, so an arXiv DOI (`10.48550/...`, DataCite) is "not found"; `zotero_add.py` adds it by its arXiv URL, adds any other DataCite DOI by its `doi.org` URL, and sets the DOI afterwards.
- **`zotero-cli add csl-json` adds a second copy** of a work with no DOI on every run, whatever `--if-exists` says; `zotero_add.py` finds known works itself, by DOI and by title, and only files them.
- **`zotero-cli`'s own `--json` and `add csl-json --json`** are two flags with one name: the first, before the command, asks for the JSON envelope; the pipeline passes CSL records with `--file`, never inline.
- **The PDF converter must be the pinned venv.** On a newer system Python, pip once resolved `pymupdf4llm` to an empty package with no files.
- **The browser tools redact signed URLs.** Do not try to get round it to `curl` a signed link; save from the page instead.
- **`python3 -I` drops the script's own folder from the import path**, so the pipeline's scripts are run without it; they are this repo's code, not downloaded files.
- **zsh**: `echo =====` fails (`=cmd` expansion); write `echo '-----'`.
- **Privacy**: lookups go out with a generic User-Agent and nothing about the author; DOIs and titles only.
- **A count that moves on a rebuild of unchanged data is a bug.** `stubs.py` deduplicates by OpenAlex ID, because a paper that is both a Zotero item and a repo-cited entry was once counted twice.
- **Old papers and standards** are mostly not online; record them as out of reach rather than searching for long.
