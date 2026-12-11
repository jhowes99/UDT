# ADR 0002: Python standard library only, plain pages with no build step

Status: Accepted, 3 December 2026.

## Problem

Forge must run on any engineer's PC and in a locked-down container, and be maintainable by someone who is not its author. Every dependency is something to install, patch, licence-check and explain.

## Alternatives

- A web framework (Flask, FastAPI) and a front-end build (React, Vite).
- The Python standard library (`http.server`, `json`, `zipfile`) and plain HTML, CSS and JavaScript loaded with script tags.

## Selected approach

The standard library and plain pages. One script per feature under `static/js/`, one style sheet per page plus `theme.css`.

## Reasoning

UDT work is JSON in, JSON out, a few dozen routes and one user per PC. A framework would add more to learn than it saves. No build step means what is in git is what runs, and a change is visible on reload.

## Consequences

Routing is a table (`GET_ROUTES`, `POST_ROUTES`), not decorators. There are no browser tests yet, because every browser-test tool is a new dependency (`test_pages.py` checks markup without a browser). Images and PDFs are produced by other tools (OCR runs in its own container).

## Dependencies

Docker images for Ignition and the simulators, which are pinned (`sim/*/Dockerfile`). Tesseract and Poppler in the Forge image for OCR.

## Security implications

Fewer packages means fewer supply-chain and patching risks. Everything listens on 127.0.0.1 only.

## Migration

None.

## Rollback

Adding a dependency later is a new decision record: what it buys, what it costs to maintain, and how CI installs it.
