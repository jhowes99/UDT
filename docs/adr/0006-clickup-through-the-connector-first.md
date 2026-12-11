# ADR 0006: ClickUp: post through the connector first, Forge's own client later

Status: Proposed, 11 December 2026. On hold: no ClickUp API key, client code or connector posting until the go-ahead is given.

## Problem

POs want UDT status and customer-safe summaries on ClickUp stories. A ClickUp client in Forge is Forge's first internet destination, and its posts can be visible to customers.

## Alternatives

- Build a ClickUp API client in Forge now.
- Have Forge write the delivery to a file, and post it through the ClickUp connector (or by hand) after a preview; build the client later if approved.

## Selected approach

Path A first: Forge writes `delivery.json` and the evidence zip; a person, or Claude through the connector, posts after a preview and confirmation. Path B, Forge's own client, only after approval. Details in [CLICKUP.md](../CLICKUP.md).

## Reasoning

It proves the fields, comment and customer summary on a pilot story without changing Forge's network boundary or storing a token.

## Consequences

Posting is a separate step from Complete & Deliver until Path B. Forge never moves a story to Done.

## Dependencies

A pilot space, custom fields created by a ClickUp admin.

## Security implications

No token in Forge; customer-visible posts only to [External] folders, after a preview.

## Migration

None.

## Rollback

Stop posting; nothing in Forge depends on ClickUp.
