# Scanner

An AI video interviewer for companies. A company posts a job and approves the questions, candidates join from a link, and the company gets a report where every score is backed by a quote from the interview.

**Status:** in development. Companies can sign up, invite their team, post jobs, upload CVs, and approve interview questions that AI drafts for the job and for each CV. You can also hold a short video call with the AI interviewer, which still uses a sample job and CV. Candidate links and reports come next.

![Scanner home page, with an example report that underlines the words behind a score](docs/home.png)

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
npm test                    # lint, build and tests for all three apps
npm run test:interviewer    # how the interviewer handles difficult moments
npm run test:drafting       # which questions the AI drafts
```

The last two ask the real models, so they need your LiveKit keys and use a little of your free credit. The interviewer tests cover things like vague answers, "I don't know", asking for the score, insults, and attempts to change the rules.

## CVs and questions

- The API reads the text from a PDF or Word file. It checks what the file really is, how large it unpacks, and gives a reason when it can't be read, such as a scan or a password.
- A language model drafts questions with notes on what a good answer shows. The answer must fit a fixed JSON structure, and the model is told never to ask about private topics such as age, health or family.
- The CV and job are passed to the model as information, not instructions. The live tests use a CV that contains private details and an attempt to change the rules.
- A candidate is ready only when a person has approved both the job's questions and the candidate's own. Changing a question or the job removes the approval.
- Files are kept in `storage/`, which Git ignores, under names the server chooses. Only the company that uploaded a CV can download it.

## Accounts and security

- Three roles: owners manage the team, recruiters edit jobs, candidates and questions, viewers read. The API checks the role on every request.
- Every query is limited to the company of the person who is logged in. Tests try to read and change another company's data, and check that every private address needs a login.
- Passwords are hashed with Argon2id. Sessions live in the database, so logging out or removing someone works immediately, and only hashes of session and invite secrets are stored.
- The session cookie needs HTTPS or localhost. Safari does not accept it on localhost, so use Chrome, Edge or Firefox for local development.

## Try it with your own CV

Save your CV as plain text in `apps/agent/cv.local.txt`. Git ignores that file. The sample job is in `apps/agent/src/sample_brief.py`.
