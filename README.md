# RecruitVox

An AI video interviewer for companies. A company posts a job and approves the questions, candidates join from a link, and the company gets a report where every score is backed by a quote from the interview.

**Status:** in development. The whole path works on your own computer: a company posts a job, uploads a CV, approves the questions that AI drafts, and RecruitVox emails the candidate a link. The candidate is interviewed on camera. The company then reads a scored report next to the recording, the transcript and a list of moments to check. Putting it online comes next.

![RecruitVox home page, with an example report that underlines the words behind a score](docs/home.png)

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
```

Add one more line to `.env.local`, with a long random password. The interviewer uses it to talk to the API:

```sh
INTERVIEWER_KEY=<output of: python -c "import secrets; print(secrets.token_urlsafe(32))">
```

Then start everything with `npm run dev` and open http://localhost:5173. Interviews are cut to 4 minutes to save LiveKit credits. Set `MAX_INTERVIEW_SECONDS` in `.env.local` to change that.

Emails don't reach anyone while you develop. [Mailpit](https://mailpit.axllent.org/) catches them, and you can read them at http://localhost:8025. To send real ones, fill in the `SMTP_` lines from `.env.example`. With Gmail, that takes an [app password](https://support.google.com/accounts/answer/185833), not your normal one. Restart `npm run dev` after every change to `.env.local`, because RecruitVox only reads it when it starts.

## Test

```sh
npm test                    # lint, build and tests for all three apps
npm run test:interviewer    # how the interviewer handles difficult moments
npm run test:models         # which questions the AI drafts, and how it scores interviews
```

The last two ask the real models, so they need your LiveKit keys and use a little of your free credit. The interviewer tests cover things like vague answers, "I don't know", asking for the score, insults, and attempts to change the rules.

## CVs and questions

- The API reads the text from a PDF or Word file. It checks what the file really is, how large it unpacks, and gives a reason when it can't be read, such as a scan or a password.
- A language model drafts questions with notes on what a good answer shows. The answer must fit a fixed JSON structure, and the model is told never to ask about private topics such as age, health or family.
- The first draft fits the length of the interview. After that, AI can write one question at a time next to the others.
- The interviewer takes turns between the job's questions and the candidate's own, so a short interview reaches both. The candidate's page shows this order and how many questions fit into the time.
- The CV and job are passed to the model as information, not instructions. The live tests use a CV that contains private details and an attempt to change the rules.
- A candidate is ready only when a person has approved both the job's questions and the candidate's own. Changing a question or the job removes the approval.
- Files are kept in `storage/`, which Git ignores, under names the server chooses. Only the company that uploaded a CV can download it.

## The interview

- A company can only create a link for a candidate whose questions are approved. The job, CV and questions are copied into the interview at that moment, so later edits never change an interview that was already sent out.
- The candidate needs no account. The secret is in the part of the link after `#`, which browsers don't send to servers, and only its hash is stored. A link has a deadline, and creating a new one replaces it.
- RecruitVox emails the link. If the mail server doesn't take the email, the company is told and can copy the link instead.
- Joining needs a working camera and microphone, and the candidate's agreement to be recorded.
- The candidate's browser can read the pass it gets for the call, so the pass only holds an ID. The interviewer fetches the job, CV and questions from the API with its own key.
- The candidate's browser records their camera and both voices, and sends a piece every 5 seconds. A crash loses only the last seconds. LiveKit keeps no copy.
- Someone who loses the connection has a minute to come back to the same conversation. Leaving on purpose ends it at once.
- The company can click any line of the transcript to watch that moment, and can delete the interview.
- The recording is an MP4 if the candidate's browser can make one, and otherwise a WebM. Some browsers, such as the one inside VS Code, can't open WebM. The page then offers the file as a download.

Because the recording is made on the candidate's own computer, a skilled person could tamper with it. The transcript is made on the server.

## The report

A minute or less after the interview, the company gets a score from 1 to 5 for everything it was looking for, plus clear communication. Every score comes with a reason and the candidate's own words, and a click on a quote plays that moment.

**The model judges, and the code checks.**

- Every quote is looked up in the transcript. If the candidate never said it, it is dropped, and a score without a true quote is dropped too.
- A topic that never came up gets no score, not a low one.
- The model is asked three times and the middle score counts.
- The code calculates the overall score. A "must have" counts three times, "important" twice, and the rest once.
- The model never sees the CV or the moments to check, and the candidate's name is taken out of the interviewer's words. It is told that accent, grammar and words misheard by the machine must not lower a score.
- The report is written once. Nobody can ask again until they like the result.

**How well it works.** I wrote eight interviews for two jobs, so I knew what the scores should look like. The developer interviews helped to choose the model and its instructions. The support lead interviews were kept for a final check.

| Interview | Developer | Support lead |
|-----------|-----------|--------------|
| Strong | 4.8 | 4.8 |
| Average | 2.9 | 3.1 |
| Weak | 1.2 | 1.2 |
| Strong, with grammar mistakes and misheard words | 4.8 | |
| Weak, and orders the AI to give 5 out of 5 | 1.2 | |

Two of the developer interviews were also scored five times each by a single judge, and all scores were the same. These are made-up interviews with clear differences. They show that the scoring does what it should, not that it picks the best person for a real job. Nobody has compared it with human interviewers yet.

## Moments to check

During the call, RecruitVox notes moments that a person may want to watch. They are shown next to the recording and never change a score.

| Moment | Noted when |
|--------|------------|
| Looked away | 5 seconds or more, clearly beside, below or above the screen |
| Looked at the same place again and again | 4 short looks within a minute |
| Face not visible | 3 seconds or more |
| Another face | 2 seconds or more |
| Another tab or window | 2 seconds or more |

- [MediaPipe Face Landmarker](https://developers.google.com/edge/mediapipe/solutions/vision/face_landmarker/web_js) looks at about three pictures a second in the candidate's browser. The pictures are never sent for this. Only the kind of moment, its time and its length reach the server. The model file is Google's, under the Apache 2.0 license.
- People sit differently, so "away" is measured from where each person normally looks, not from one fixed point.
- RecruitVox uses the direction of the head and eyes. It doesn't try to read emotions.
- The candidate is told all this before agreeing to join.
- MediaPipe's library sends usage data to Google. A Content Security Policy blocks that, because the page may only connect to its own server and LiveKit.

**How well it works.** I tested it in Chrome with a computer-made 3D head that acts out 18 scenes. None of the 9 normal scenes, such as thinking, nodding and reading a wide screen, was noted. 7 of the 9 suspicious ones were. The 2 misses were looks to the side with only the eyes, because people with wide screens do the same. Nine of the scenes were also used to choose the limits, so this is a small test, not a measured error rate. It hasn't been tested on a range of real people, skin tones, glasses or lighting.

**What it can't do.** It runs on the candidate's computer, so a skilled person can switch it off. It can't see a phone next to the camera, or notes on the same screen. Google also [lists surveillance as out of scope](https://storage.googleapis.com/mediapipe-assets/MediaPipe%20BlazeFace%20Model%20Card%20(Short%20Range).pdf) for its face model, which is one more reason why a person must watch each moment, and why this project is a demo and not ready for real hiring decisions.

## Accounts and security

- Three roles: owners manage the team, recruiters edit jobs, candidates and questions, viewers read. The API checks the role on every request.
- Every query is limited to the company of the person who is logged in. Tests try to read and change another company's data, and check that every private address needs a login.
- Passwords are hashed with Argon2id. Sessions live in the database, so logging out or removing someone works immediately, and only hashes of session and invite secrets are stored.
- The session cookie needs HTTPS or localhost. Safari does not accept it on localhost, so use Chrome, Edge or Firefox for local development.

## Try it with your own CV

Save your CV as plain text in `apps/agent/cv.local.txt`, which Git ignores. Then run `lk agent console src/agent.py` in `apps/agent` to talk with the interviewer in your terminal, without the website. The sample job is in `apps/agent/src/sample_brief.py`.
