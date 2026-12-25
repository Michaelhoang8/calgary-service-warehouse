# Take a number

You’ve told the city about a noisy neighbour. How long will it take? You could look at the ones that are finished and see how long they took. That’s the mistake: the slow ones aren’t finished yet, so nobody counts them.

![A ticket machine and a deli counter sign. The obvious way says 4 days, counting everyone in the line says 71, and it really took 91](docs/images/ticket.webp)

**Try it:** download [`ticket/index.html`](ticket/index.html) and open it. It’s one file and works offline.

Pick a kind of request and a date in 2025. It answers using only what you’d have known that morning, then shows you what really happened. These are how many days it took to get 8 in 10 done, asked on 1 July:

| | Only the finished ones | Counting everyone in the line | What really happened |
| --- | --- | --- | --- |
| A noisy neighbour | 17 | **21** | 21 |
| A worrying tree | 13 | **21** | 23 |
| A parking sign | 5 | **114** | 127 |
| A missing road sign | 109 | **“too soon to say”** | 390 |

It was asked 647 times, about every kind of request that takes over a week. The obvious way was right 406 times. Counting everyone was right 573 times, and another 50 times it said it was too soon to tell.

The same mistake turns up with deliveries, refunds, support tickets and how long customers stay.

## Calling 311

The other half takes all 485,719 requests from 2025 and six million phone calls, and turns them into something you can read.

![What people reported in 2025, month by month, with how many were done in 30 days](docs/images/reports.webp)

- **See what people ask for and what happens to it.** 502 kinds of request, by month, with how many were done in 30 days.
- **It keeps the odd ones and marks them.** 5,180 records don’t make sense, like being open with a closing date. They’re counted on their own, not quietly fixed.
- **A bad download can’t get in.** It has to be complete before it replaces the last one. Old news can’t undo new news.
- **You can follow every number back.** It’s built with Python, DuckDB and dbt, and the page draws the path from the download to the result.

## The phone line

![Calls each month, how many gave up waiting, and how many people it would take to answer them](docs/images/phones.webp)

Calls fell by about a quarter from 2016 to 2022, and the share of people who gave up waiting went from 9% to 25%. Set how long a call takes, and it works out how many people you’d need on each day of the week. It also guesses the next four weeks, and was off by about 12% when tested on past years.

## Run it

The pages are ready made: download the repo and open `web/index.html`. To build everything again you need Python 3.13:

```sh
python -m pip install -r requirements.txt
python -m pipeline build
python -m pipeline serve --port 8781
```

Then open http://127.0.0.1:8781/web/. The data is already here, so it doesn’t need the internet.

For the phone line: `python -m pipeline.phones`. For the tickets: `python -m ticket.waiting`, then `node ticket/build.mjs`.

<details>
<summary><b>Good to know</b></summary>

- “Done” means the City closed it, which isn’t always the same as fixed.
- Each morning in 2025 is rebuilt from the dates on the list. If a date was changed later, it can’t tell.
- Counting everyone assumes the ones still waiting will go like earlier ones did. That can fail when the season changes or a backlog gets cleared.
- “Right” means within a quarter of the real answer.
- The City doesn’t say how long calls take or which hours are busy, so the staffing numbers depend on what you put in.
- This is an independent project, not the City’s.
- More: [how it’s built](docs/ARCHITECTURE.md), [what each number means](docs/METRICS.md), [how to run it](docs/RUNBOOK.md), [where the data’s from](docs/DATA-SOURCES.md).

</details>

## Checking it

```sh
python -m unittest discover -s tests
node --test ticket/line.test.js
python scripts/verify_warehouse.py
python scripts/verify_public.py
```

The waiting times are worked out in Python and again in JavaScript, and both have to agree on every date.

Code: [MIT](LICENSE). Data: contains information licensed under the [City of Calgary’s Open Data Terms](https://data.calgary.ca/d/Open-Data-Terms/u45n-7awa). Fonts are under the SIL Open Font License.
