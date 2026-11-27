# Structure

| Folder | What it holds |
| --- | --- |
| `constitution/` | The Constitution of the Republic of Rwanda (from its 2015 revision; replaced as a whole by the 2023 revision) |
| `organic-laws/<year>/<NNN>-<slug>/` | Organic laws, by the year and number of the law |
| `laws/<year>/<NNN>-<slug>/` | Laws, by the year and number of the law: `laws/2018/068-determining-offences-and-penalties-in-general/` is Law n° 68/2018 (the Penal Code) |
| `decree-laws/<year>/<NNN>-<slug>/` | Decree-laws |
| `presidential-orders/<year>/<number>-<slug>/` | Presidential orders, by the year of the order and its number (`005-01`) |
| `prime-minister-orders/<year>/<number>-<slug>/` | Prime Minister's orders |
| `ministerial-orders/<year>/<number>-<slug>/` | Ministerial orders |
| `regulations/<year>/<number>-<slug>/` | Regulations and instructions |

Each folder holds one file per article (`art-066.md` is Article 66; `art-021-bis.md` is Article 21 bis),
`enacting-formula.md` (the title and the enacting words), `preamble.md` where one is printed, and a `README.md`
with the Gazette issue and the source file. No folder holds more than 1,000 entries. An article file is the
article's heading line, one paragraph per line, then its `Chapter:`, `Section:` and `Subsection:` lines.

Each law or order is filed as enacted; a law that amends another is its own folder (the first builds replayed the
amendments of the public servants statute, the criminal procedure law and the companies law into those acts).

## Dates

Each version is one commit dated 12:00 Africa/Kigali (UTC+2) on the day it took effect, repeated in its `In-force:`
trailer. `In-force-basis:` says where the day comes from, quoting the text's own commencement article:

- `publication`: the text comes into force on the day of its publication in the Official Gazette; the day is the one
  the Gazette's running head prints (`Published:`);
- `N days after publication`: that many days after the running head's day;
- `signature`: the day of the signature printed under the text ("Kigali, on ...");
- `stated day`: a day the article names.

A text with no commencement article, or one whose wording is not one of these, is held, not dated. A commit before
1970 (which git cannot store) is dated 1 January 1970, with the real day in its subject and `In-force:`. No date in
this repository is the day we downloaded anything.
