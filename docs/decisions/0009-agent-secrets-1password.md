# ADR 0009: Agent secrets from a dedicated 1Password vault

- **Status:** Accepted
- **Date:** 2026-11-14

## Context

The agent needs some of the owner's credentials. The first was the Rail Data Marketplace
login, which also needs a 6-digit code at every sign-in. Typing passwords and codes into
prompts one at a time was slow and error-prone. It also meant no script could sign in
without the owner, so the daily timetable download couldn't run on its own.

## Decision

The owner keeps a 1Password vault named **cutline agent**, holding only what the agent may
use. A 1Password service account can open that vault and nothing else. Its token is in
the macOS login Keychain (service `cutline-1password-service-account`), never in the
repo or a file.

`engine/scripts/secret ITEM/FIELD` reads one value, and `--list` shows item and field names
without values. Scripts read secrets when they run and don't copy them into files.

A login item that holds its one-time-password setup key gives the current code through
`scripts/secret ITEM/one-time-password`. That lets a script sign in without the owner.

## Consequences

- When a login's one-time-password setup key is in this vault, two-factor sign-in no longer
  protects that account from the agent, or from anyone holding the token. Only accounts
  that are low-stakes or exist for this project belong in the vault. Email, banking and
  Apple ID stay out.
- The 1Password command-line tool can't reach the network inside the agent's command
  sandbox. Run it with the sandbox off. launchd jobs aren't affected.
- Keys already in `engine/.env.local` (TfL, Google, Rail Data Marketplace stations, the
  reports webhook) can move into the vault over time. Until then, both are in use.
- To revoke access, delete the service account in 1Password, then remove the Keychain entry:
  `security delete-generic-password -s cutline-1password-service-account`.
