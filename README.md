# FrontDesk Agent

FrontDesk is an open-source AI voice receptionist for the fictional Maple Grove Family Dental clinic. A caller talks to it in the browser, through the built-in call page or the LiveKit Agents Playground. The agent verifies the caller, checks the schedule, books, reschedules, or cancels appointments, and can hand the call to a human. Every outcome is stored in Postgres, and every call is traced in Langfuse.

## Architecture

```mermaid
flowchart TD
    browser["Browser: Agents Playground"] -->|WebRTC| livekit[LiveKit Cloud]
    livekit --> agent[agent container]
    agent --> gpt["GPT-Live 1 on OpenAI"]
    agent --> clinicApi["connectors/clinic_api"]
    clinicApi -->|"HTTP + bearer token"| backend[backend container]
    agent -->|OTLP| langfuse[Langfuse Cloud]
    backend --> services[services]
    services --> writer["db/writer.write"]
    writer --> postgres[postgres container]
```

The agent never opens a database connection. `agent/connectors/clinic_api.py` is its only path to clinic data. The backend checks `Authorization: Bearer <CLINIC_API_TOKEN>`. Every database write goes through `backend/clinic/db/writer.py`.

GPT-Live listens, decides when to speak, and handles interruptions itself. Playback stops when the caller barges in, which needs the Silero VAD the GPT-Live plugin docs require. The voice model does not see tools. Tool choice runs on a backend Responses model named by `GPT_LIVE_BACKEND_MODEL` (default `gpt-5.6-luna`). `agent/prompts/front_desk.md` is split into a Voice section and a Backend section for that reason.

## Quick start

1. Clone the repo.
2. Run `make init-env`. This creates `.env` from `.env.example` and generates `DJANGO_SECRET_KEY`, `CLINIC_API_TOKEN`, and `POSTGRES_PASSWORD`. It does not overwrite an existing `.env`.
3. Fill the four external keys in `.env`: `LIVEKIT_URL`, `LIVEKIT_API_KEY`, `LIVEKIT_API_SECRET`, and `OPENAI_API_KEY`. GPT-Live needs an OpenAI key on a paid usage tier. Langfuse keys are optional; leave the placeholders to run without tracing. Leave `POSTGRES_HOST=db`. That hostname is for containers. pgAdmin on your machine uses `localhost` and port `5433`.
4. Run `make up`.
5. Run `make seed`.
6. Open `http://127.0.0.1:8080`, press **Call**, and allow the microphone. The agent container serves this call page and issues a short-lived LiveKit token for a fresh room. The LiveKit Agents Playground for your Cloud project works too, because the worker joins rooms automatically.

Django admin is at `http://127.0.0.1:8000/admin/` with `DJANGO_SUPERUSER_USERNAME` and `DJANGO_SUPERUSER_PASSWORD` from `.env`.

In pgAdmin, add a server with host `localhost`, port `5433`, and the database name, user, and password from `.env`.

## Environment reference

| Variable | Used by | Description |
|---|---|---|
| `LIVEKIT_URL` | agent | LiveKit Cloud WebSocket URL |
| `LIVEKIT_API_KEY` | agent | LiveKit transport key |
| `LIVEKIT_API_SECRET` | agent | LiveKit transport secret |
| `OPENAI_API_KEY` | agent, evals | OpenAI key for GPT-Live and the eval text model |
| `GPT_LIVE_MODEL` | agent | Voice model slug, default `gpt-live-1` |
| `GPT_LIVE_VOICE` | agent | Speech voice, default `marin` |
| `GPT_LIVE_BACKEND_MODEL` | agent | Responses model for reasoning and tool calls, default `gpt-5.6-luna` |
| `RUNTIME` | agent | Runtime registry key, default `gpt_live` |
| `LANGFUSE_PUBLIC_KEY` | agent | Optional. Blank or `pk-lf-changeme` turns tracing off |
| `LANGFUSE_SECRET_KEY` | agent | Optional. Blank or `sk-lf-changeme` turns tracing off |
| `LANGFUSE_HOST` | agent, backend | Optional Langfuse base URL, default `https://cloud.langfuse.com` |
| `DJANGO_SECRET_KEY` | backend | Django secret key |
| `DJANGO_DEBUG` | backend | Debug flag, keep `false` |
| `DJANGO_ALLOWED_HOSTS` | backend | Comma-separated hosts |
| `DJANGO_SUPERUSER_USERNAME` | backend | Admin user created by `make seed` |
| `DJANGO_SUPERUSER_EMAIL` | backend | Admin email |
| `DJANGO_SUPERUSER_PASSWORD` | backend | Admin password |
| `CLINIC_API_URL` | agent | Clinic API base URL, including `/api` |
| `CLINIC_API_TOKEN` | agent, backend | Shared bearer token |
| `POSTGRES_DB` | backend, db | Database name |
| `POSTGRES_USER` | backend, db | Database user |
| `POSTGRES_PASSWORD` | backend, db | Database password |
| `POSTGRES_HOST` | backend | Database host inside Compose (`db`) |
| `POSTGRES_PORT` | backend | Database port inside Compose (`5432`) |
| `CLINIC_NAME` | agent | Spoken clinic name |
| `CLINIC_TIMEZONE` | agent, backend | IANA timezone for slots and dates |
| `EVAL_LLM_MODEL` | evals | Small OpenAI text model. GPT-Live has no text-only mode |

No real keys belong in this file. `.env.example` is the only env file that should be committed.

## How a booking moves through the code

1. The voice model delegates the request. The backend Responses model calls `book_appointment` in `agent/tools/booking.py`.
2. The tool checks that the caller is verified and that the slot timestamp and provider id came back from availability. It does not decide whether the slot is free.
3. `agent/connectors/clinic_api.py` sends `POST /api/appointments` with the bearer token.
4. `backend/clinic/api/views.py` validates the JSON and calls `services/scheduling.py`.
5. The service checks the patient, the provider, clinic hours, and that the time is still in the future.
6. The service calls `writer.write(WriteAction.BOOK, ...)`. Inside one transaction the writer locks the provider, rechecks the slot, inserts the appointment, and inserts an `AuditLog` row.
7. Postgres enforces one booked appointment per provider and start time. A conflicting write becomes `slot_taken`.
8. The tool returns a short JSON result. The voice model reads the weekday, date, and time back to the caller.

Reschedule cancels the old row and books the new one in that same transaction, linked by `rescheduled_from`. If either part fails, neither remains.

Reads, such as availability and patient lookup, query the models directly and do not go through the writer.

## Tests and evals

`make test` runs the backend unit tests and the agent unit tests. Backend tests cover double booking, reschedule rollback, hours and past-time checks, API auth, and a scan that fails if an ORM write appears outside `db/writer.py` and migrations. Agent tests cover tool validation, the runtime factory, config fail-fast, and log redaction.

`make evals` needs Postgres from `make up`, plus `OPENAI_API_KEY` and `EVAL_LLM_MODEL`. It creates a separate `frontdesk_eval` database, seeds it, and runs the 40 scenarios in `evals/scenarios.yaml` through LiveKit's text `AgentSession` helpers. The same prompt and tools are used. GPT-Live itself is not used, because it has no text mode. `evals/report.py` prints the pass rate for each category and saves it to `evals/output/summary.md`.

### Manual voice checklist

Run these five calls on the call page after `make seed`. Confirm each one in Django admin. When Langfuse keys are set, confirm the same call there too.

1. Book a cleaning for Drew Patel, born January 28, 1978.
2. Reschedule Avery Quinn, born April 12, 1990.
3. Cancel Blake Moreno, born November 3, 1985.
4. Ask for a person in the middle of a call and leave callback number `555-010-1991`.
5. Interrupt the agent while it is speaking and correct the time you asked for.

## Adding another runtime

Ultravox is not implemented. A new runtime is one module plus one registry line:

1. Add `agent/runtimes/ultravox.py` with a `build_ultravox(settings, backend_instructions)` function that returns a `VoiceRuntime` (`name`, `model`, and `vad` when that provider needs one).
2. Register it in `agent/runtimes/factory.py`: `"ultravox": build_ultravox`.
3. Set `RUNTIME=ultravox`.

No other file should import that provider's SDK. `agent/runtimes/gpt_live.py` is the only module that imports the OpenAI plugin, including the text model used by evals.

## Security

Keys live only in the root `.env`. `.env.example` has placeholders. Dockerfiles do not take secrets as build arguments. Compose gives each service only the variables it needs, and published ports are bound to `127.0.0.1`. The agent and Django settings load secrets as masked values and exit at startup if a required variable is missing, without printing the value. Logs pass through a redaction filter for `sk-`, `pk-lf-`, `sk-lf-`, bearer headers, and assignments that look like tokens or passwords. Langfuse spans carry tool names, arguments, results, and call metadata, not headers or env values. The clinic API compares the bearer token in constant time. Run `make scan-secrets` before every push.

## Commands

| Target | What it does |
|---|---|
| `make init-env` | Create `.env` and generate three secrets, unless `.env` already exists |
| `make up` / `make down` | Start or stop the agent, backend, and Postgres |
| `make logs` | Follow container logs |
| `make migrate` | Apply Django migrations |
| `make seed` | Create the admin user, 3 providers, 10 patients, weekday hours, and 3 appointments |
| `make reset-db` | Delete the Postgres volume, then migrate and seed again |
| `make test` | Run backend and agent unit tests |
| `make evals` | Run the 40 scenarios and print the pass rate by category |
| `make scan-secrets` | Run gitleaks over the working tree |

`make test` and `make evals` use [uv](https://docs.astral.sh/uv/) on the host. `make up` needs Docker.

## Roadmap

Phone calls through SIP, an Ultravox runtime behind the same registry, and a real practice-management integration are out of scope for this demo. So are insurance, payments, reminders, multiple clinics, a custom frontend, and cloud deployment of the Django app.

## License

MIT. See `LICENSE`. The clinic, providers, and patients are fictional.
