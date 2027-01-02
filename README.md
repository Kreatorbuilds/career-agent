# career-agent

A personal career agent that keeps your data on your own computer. It is under construction: the
safety foundation, career database, document import, and interview work today. Job search, matching,
and drafting are planned.

Personal data never belongs in this repo. All examples use an invented person, Alex Example.

## Try it
After setup, this uses made-up documents and saves nothing:

```bash
scripts/career import --practice
```

See `docs/interview.md` for the other commands.

## Set up for development
You need macOS or Linux, `uv`, and `gitleaks`.

```bash
make setup
```

| Command | What it does |
|---|---|
| `make test` | Runs the tests |
| `make lint` | Checks style and types |
| `make security` | Checks the code and its dependencies for known problems |
| `make leakcheck` | Looks for secrets and personal details in files and past commits |
| `make phase-gate PHASE=0` | Runs everything and saves a bundle for outside review |

Each command is refused while the private data volume is mounted.

## Learn more
Start with `docs/phase-plan.md` and `docs/architecture.md`. To report a security problem, see
`SECURITY.md`.
