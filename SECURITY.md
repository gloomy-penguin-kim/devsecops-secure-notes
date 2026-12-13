# Security Policy

## Reporting a vulnerability

Please do not open a public issue for security problems in SecureNotes.

Report them privately through GitHub's **Report a vulnerability** button on the
repository's **Security** tab (GitHub private vulnerability reporting).

Include the affected endpoint or component, steps to reproduce, and the commit
or image digest you tested, if known.

## What to expect

- Acknowledgement within 3 days.
- Triage and a severity rating within 7 days, following
  `documents/readme/NIST-SSDF/vulnerability-response.md`.
- Coordinated disclosure after a fix is released.

## Scope

In scope: the SecureNotes API, its container image, and the GitHub Actions
workflows in this repository.

Out of scope: the local Kubernetes and Falco lab environments, and third-party
services (Neon, AWS, GitHub) themselves.

This is a solo academic project; response times are best effort.