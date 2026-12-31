# The Scanner

An AI video interviewer for companies. A company posts a job and approves the questions, candidates join from a link, and the company gets a report where every score is backed by a quote from the interview.

**Status:** early development. You can hold a short video call with the AI interviewer. Company accounts, question approval and reports are not built yet.

![The Scanner home page, with an example report that highlights the words behind a score](docs/home.png)

## Structure

| Folder | What it is |
|--------|------------|
| `apps/web` | Website: React, TypeScript, Vite |
| `apps/api` | HTTP API: Python, FastAPI, PostgreSQL |
| `apps/agent` | Voice interviewer: Python, LiveKit Agents |

## Run it locally

You need Node.js 22, [uv](https://docs.astral.sh/uv/), Docker, the [LiveKit CLI](https://docs.livekit.io/intro/basics/cli/) and a free [LiveKit Cloud](https://cloud.livekit.io/) project.

```sh
npm install
npm run setup                                  # install all three apps
lk cloud auth                                  # sign in to LiveKit once
lk app env -w                                  # save your LiveKit keys to .env.local
npm run dev                                    # start everything
```

Open http://localhost:5173.

## Test

```sh
npm test    # lint, build and tests for all three apps
```
