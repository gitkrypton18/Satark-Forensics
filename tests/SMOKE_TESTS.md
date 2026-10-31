# Manual end-to-end smoke checklist

Run after a deployment or a significant change. Automated tests cover the logic; this checks the whole stack as a person would use it. Use a throw-away or freshly deployed instance.

## Stack
- [ ] `docker compose ps` shows `db`, `backend` and `frontend` as **healthy**.
- [ ] `GET /api/v1/health/ready` returns 200 with `database.ok` and `model_registry.ok` true ("10 classifiers loaded").
- [ ] From another machine, ports 3000, 8000 and 5432 are **not** reachable; only nginx (80/443) is.

## Sign-in
- [ ] Landing page: matrix intro, then the hero; "Analyse evidence" leads to the sign-in page.
- [ ] First account registered on a fresh install becomes **admin**; a second self-registration is refused.
- [ ] Wrong password shows one generic message; after repeated failures the account locks for a few minutes.
- [ ] After signing in, browser storage holds no token (`localStorage` empty, `document.cookie` does not show the session).
- [ ] Sign out returns to the sign-in page, and the Back button does not reveal protected pages.

## Evidence ingestion and result
- [ ] Paste a scam-style message with a link: a job is shown as queued/running, then a dossier with a risk level, reasons, the extracted URL, language and limitations. Nothing is labelled "safe".
- [ ] Upload a screenshot: the extracted text matches the image, and the original image previews in the dossier.
- [ ] Upload a PDF, an EML file and a short WAV or MP3: each completes; audio shows the transcript.
- [ ] Upload a file with the wrong extension or over 25 MB: a clear error, nothing stored.
- [ ] Double-clicking "Begin analysis" creates one job, not two.

## Access control
- [ ] An investigator cannot open another investigator's case or evidence (404).
- [ ] An investigator does not see "Investigators" or "Audit Log" in the menu; opening those URLs redirects away.
- [ ] Disabling an account ends that user's session immediately.
- [ ] Changing your password signs out your other browsers.

## Audit and housekeeping
- [ ] Audit Log (admin) lists the sign-ins, a failed sign-in, the submissions, and evidence views just performed, with the client address.
- [ ] `deploy/backup.sh` runs, and the database dump and uploads archive can be read back.
- [ ] Restarting the backend with a job queued: the job still completes.

## Layout and accessibility
- [ ] On a phone-width screen the menu is a drawer, Case History shows cards, and nothing scrolls sideways.
- [ ] The whole flow works with the keyboard alone; "Skip to content" appears on first Tab.
