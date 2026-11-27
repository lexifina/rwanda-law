# Rwanda: law history in git

<picture>
<source media="(prefers-color-scheme: dark)" srcset="data/effort-dark.svg">
<img alt="Rwandan law in this repository: what it holds, changes by the year they took effect, completeness against the official sources, and the correctness of what is held" src="data/effort-light.svg" width="880">
</picture>

The law of Rwanda as a git history: one file per article, one commit per version on the day it took effect, and the law that made each change as the commit's author. `git blame` names the law behind every paragraph; `git log` lists every change to an article; picking a date gives the text in force that day.

Part of [lexifina/global-law](https://github.com/lexifina/global-law), one git history for every country's law: this is Rwanda's national law, which global-law reads at `rwanda/national/acts/`.

**What is in it now:** the Constitution (its 2015 and 2023 revisions), the main codes (the Penal Code, criminal and civil procedure, labour, persons and family, land, companies, contracts, evidence) and the laws, organic laws, decree-laws and presidential, prime minister's and ministerial orders of the Official Gazette that the Rwanda Law Reform Commission publishes with a readable English text, each as enacted. [`STRUCTURE.md`](STRUCTURE.md) gives the layout; every commit names its Gazette file and SHA-256.

Each act is a folder by type, year and number with one file per article, one paragraph per line, plus `enacting-formula.md` (the title and enacting words): `laws/2020/017-establishing-the-general-statute-governing-public-servants/art-021-bis.md` is Article 21 bis of the public servants statute, on maternity and paternity leave; the Penal Code is `laws/2018/068-determining-offences-and-penalties-in-general/`; the Constitution is in `constitution/`, with its `preamble.md`.

The text is the English column of the trilingual Official Gazette (Kinyarwanda, English, French), read from each PDF's own text layer, with no OCR of ours; where that layer is the publisher's own OCR of a scan, the commit says so (`Text-source: publisher OCR`). The Kinyarwanda and French texts are not part of this record.

## Questions as git commands

| Question | Command |
| --- | --- |
| Every change to Article 21 bis of the public servants statute | `git log -p --word-diff --follow -- laws/2020/017-establishing-the-general-statute-governing-public-servants/art-021-bis.md` |
| Which law wrote each line of Article 21 bis? | `git blame laws/2020/017-establishing-the-general-statute-governing-public-servants/art-021-bis.md` |
| Every version of the public servants statute, with the day each took effect | `git log --format="%h %(trailers:key=In-force,valueonly,separator=) %an" -- laws/2020/017-establishing-the-general-statute-governing-public-servants` |
| Article 21 bis as in force on 1 January 2024 (in a global-law clone, below) | `python3 tools/law.py show 2024-01-01 rwanda/national/acts/laws/2020/017-establishing-the-general-statute-governing-public-servants/art-021-bis.md` |

**Outside git**, we also host this record publicly, for free:

- **[Ask Claude about Rwandan law](https://global-law.lexifina.com/v1/try_claude?country=rwanda)**: opens Claude with a first question ready.
- **[Ask ChatGPT](https://global-law.lexifina.com/v1/try_chatgpt?country=rwanda)**: the same question in ChatGPT.
- **[Search Rwandan law on our site](https://lexifina.com/law?country=rwanda&q=annual+leave)**: a search for "annual leave", with each provision's text and its versions, no account needed.
- **[Developer REST API](https://global-law.lexifina.com/v1/search_law?query=annual+leave&jurisdiction=rwanda)**: the same search as JSON, with no key. See the [documentation here](https://lexifina.com/api/global-law).

Both assistants read the record through the free Global law connector (MCP, `https://global-law.lexifina.com/mcp`); the first time, the chat gives you the link that adds it. Ask in English.

**Host it yourself easily.** All it takes is git and Python, and the tools run on your machine:

```sh
git clone --depth 1 https://github.com/lexifina/global-law && cd global-law
python3 tools/countries.py add rwanda/national/acts
python3 tools/law.py show 2026-01-01 rwanda/national/acts/laws/2020/017-establishing-the-general-statute-governing-public-servants/art-021-bis.md
```

Opened in Claude Code, Cursor, VS Code or Codex, the clone also starts a local MCP server with the same tools ([MCP.md](https://github.com/lexifina/global-law/blob/main/MCP.md)).

## Dates

Each commit is dated at noon, Africa/Kigali (UTC+2, no summer time), on the day the version took effect, and carries it in its `In-force:` trailer:

- the day is the one each text's own commencement article names: almost always the day of its publication in the Official Gazette (the Constitution on promulgation and publication), which the Gazette's running head prints ("Official Gazette n° Special of 24/04/2026"); otherwise the day of its signature, a stated day, or a number of days after publication. The commit records the article and the head (`Evidence:` or `In-force-basis:`, `Published:`), and a text whose commencement cannot be read is held, not dated;
- Law n° 019/2020 also says it "takes effects as of 8 October 2020", before it was published: its commit keeps the day it came into force, 20 November 2020, and records the earlier day in `Takes-effect:`;
- the six commits of the evidence, contracts, criminal procedure and companies laws were added after all the others: they carry the in-force day as author date, but their committer date, which `git log --before` reads, is 2026-10-28. The laws and orders added from 2026-11-27 carry the in-force day as both dates, and are appended after the earlier commits, not in date order. Ask for a date with global-law's `tools/law.py show`.

Each change is credited to the law that made it (`Law n° 052/2024`, at an address that cannot exist, `law-2024-052@amategeko.invalid`), and the first version of an act to the act as enacted. The Constitution's two versions are credited as wholes, to the 2015 revision and to the Revision of 2023, which restates and renumbers it: an `art-NNN.md` file can hold a different provision after 2023.

## How it is checked

- The laws and orders added from 2026-11-27 are built by the runner described in [`REPRODUCE.md`](REPRODUCE.md): an article sequence that is not 1 to N (after the two repairs it records: a misprinted number and a heading run into the article before), a missing commencement article or an unread layout holds the text; the folder `README.md` and the commit name the Gazette file and its SHA-256.
- `tools/check_repo.py` (written for the first builds, before the folders were renamed) rebuilds every version from the Gazette PDFs and compares each file, byte for byte, with the extraction of its official text; a word check compares each text with the words of the PDF column itself. It expects all 12 law commits, each with its recorded author, day and source SHA-256.
- An amending law is replayed only where its article is printed in one of three forms ("is amended as follows", "is inserted to read as follows", "is repealed"); any other wording stops the build, and articles the law does not name must stay byte-identical.
- Rebuilding from the cached sources gives the same commit hashes (`tools/build.py --verify-rebuild`), and `tools/test_repo.py` checks blame, the dated tool and `git log --follow` on amended articles (see [`REPRODUCE.md`](REPRODUCE.md)).
- [vulnerabilities/](vulnerabilities/): possible drafting mistakes in this law, found by global-law's detectors and checked by hand. Not run yet.

## What it does not show

- **Every law and order.** Texts printed one language after another (most before about 2010), scans without a text layer, texts in French or Kinyarwanda only (colonial and early texts), treaties, and texts whose article sequence or commencement could not be read are held; there is no case law here.
- **The Constitution before 2015.** The 2003 text and its amendments of 2003, 2005, 2008 and 2010 are on amategeko.gov.rw only as scans, with no checkable text layer.
- **Official consolidations.** The versions after an amending law are replayed from it, not checked against an official consolidation (none is published for the public servants statute); there, where an amending law restates only an article's body, the heading stays as enacted.
- **Consolidated texts.** Apart from the replayed amendments of the first builds (public servants statute, criminal procedure, companies), each amending law is its own folder as enacted: its changes are not applied to the law it amends. Laws the Commission lists as no longer in force are kept as enacted (their commit says so); the day of their repeal is not recorded.
- **Changes within a line.** Each paragraph is one line, so blame credits a whole paragraph; use `git log -p --word-diff` for the words.

## Sources

| Source | Kind | Past versions | Notes |
| --- | --- | --- | --- |
| [amategeko.gov.rw](https://amategeko.gov.rw) (Rwanda Law Reform Commission) | Official Gazette PDFs, served through the Commission's open API | each law as published in the Gazette | The English column of trilingual Gazette texts; each file's id and SHA-256 are in its commit and folder `README.md` (the first builds also in `REPRODUCE.md` and `data/depth-versions.json`) |

## Licence

See [`LICENSE`](LICENSE). Lexifina's work here is CC0. The law texts are official texts of a legislative and administrative nature, which Rwanda's copyright protection does not extend to (Law n° 055/2024 on the protection of intellectual property, Article 282(a)); amategeko.gov.rw's terms say the legislation on it is the property of the Rwanda Law Reform Commission (RLRC), and that its texts do not replace those published in the Official Gazette of the Republic of Rwanda, the authentic text.

No AI model wrote, translated or corrected legal text, and none runs when the history is built; the scripts and documentation were written with an AI model (see [`REPRODUCE.md`](REPRODUCE.md)).

## Visualisations

- [visualisations/](visualisations/): charts drawn from this repository. Not drawn yet.

## More

From [lexifina/global-law](https://github.com/lexifina/global-law):

- [FEATURES.md](https://github.com/lexifina/global-law/blob/main/FEATURES.md): every feature, and what every corpus must support (`git blame`, `law.py`, the MCP tools)
- [FAQ.md](https://github.com/lexifina/global-law/blob/main/FAQ.md): questions and answers · [CONTRIBUTING.md](https://github.com/lexifina/global-law/blob/main/CONTRIBUTING.md): proposing changes · [MCP.md](https://github.com/lexifina/global-law/blob/main/MCP.md): the MCP server · [REPRODUCE.md](https://github.com/lexifina/global-law/blob/main/REPRODUCE.md): how it was built · [CHANGELOG.md](https://github.com/lexifina/global-law/blob/main/CHANGELOG.md)
- [FRESHNESS.md](https://github.com/lexifina/global-law/blob/main/FRESHNESS.md): how current each corpus is · [Monitoring](https://github.com/lexifina/global-law/tree/main/monitoring): whether updates are running · [WATCHING.md](https://github.com/lexifina/global-law/blob/main/WATCHING.md): how each official source is watched for changes
- [performance/](https://github.com/lexifina/global-law/tree/main/performance): how fast the tools are, measured
- [visualisations/](https://github.com/lexifina/global-law/tree/main/visualisations): charts and bridges across the world's law
- [Vulnerabilities](https://github.com/lexifina/global-law/tree/main/vulnerabilities): mistakes in legislation as published
