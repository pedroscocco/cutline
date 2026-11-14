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

`scripts/secret ITEM/one-time-password` gives the current 6-digit code, so a script can
sign in without the owner. The service account can only read, so the agent can't add an
authenticator key to an item. When the agent sets one up itself, the key goes in the
Keychain as `cutline-totp-<item>`, and the script makes the code locally (standard TOTP,
30 s, SHA-1). Otherwise it asks 1Password for the item's one-time password.

The Rail Data Marketplace authenticator key was copied from the site's "Show QR code" page
on 2026-11-14 (`cutline-totp-raildata`). It is the same key as on the owner's phone, so
both work.

## Consequences

- When a login's one-time-password setup key is in this vault, two-factor sign-in no longer
  protects that account from the agent, or from anyone holding the token. Only accounts
  that are low-stakes or exist for this project belong in the vault. Email, banking and
  Apple ID stay out.
- The 1Password command-line tool can't reach the network inside the agent's command
  sandbox. Run it with the sandbox off. launchd jobs aren't affected. It also waits for
  input when stdin isn't a terminal, so `scripts/secret` closes stdin.
- Revoking access: also run `security delete-generic-password -s cutline-totp-raildata`.
- Keys already in `engine/.env.local` (TfL, Google, Rail Data Marketplace stations, the
  reports webhook) can move into the vault over time. Until then, both are in use.
- To revoke access, delete the service account in 1Password, then remove the Keychain entry:
  `security delete-generic-password -s cutline-1password-service-account`.
