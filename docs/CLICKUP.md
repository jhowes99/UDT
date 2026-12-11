# Forge and ClickUp

**Status: proposal, 11 December 2026. Nothing here is built.** Forge does not call ClickUp today, and no ClickUp field, list or task has been created or changed for it.

**On hold until approved.** No ClickUp API key, client code or connector posting until the go-ahead is given. This is a design to discuss, not work in progress.

This page says how Forge should work with ClickUp so that a product owner (PO) can follow UDT work, and share the right part of it with a customer, without opening Forge. It builds on [PRODUCT_VISION.md](PRODUCT_VISION.md) (sections 10, 31 to 38 and principles 13 to 16) and the ClickUp assessment in [FORGE_ASSESSMENT.md](FORGE_ASSESSMENT.md), section 16.

## 1. What the PO gets

| The PO wants to know | Where they see it | Comes from |
|---|---|---|
| Is the UDT work on this story ready? | Custom field **Forge status** on the story | The evidence package's state |
| What is blocking it? | Custom field **Forge blockers**, and the checklist **Waiting on customer** | Forge's issues and missing-information checks |
| What changed, and is there a PR? | Comment on the story; the PR linked by ClickUp's GitHub integration | Evidence summary; branch name |
| What can I show the customer? | A short customer summary, posted only to stories in an **[External]** folder | A second, filtered output of the evidence |
| What is at each site? | The site's list under **Site Deployments** | Forge site plans and, once set up, the Dev and QA gateways |
| How are all stories doing? | A ClickUp dashboard per customer space | The custom fields above (built in ClickUp, no Forge code) |

Forge never moves a story to Done, Accepted or Closed and never sets a QA result. The PO and QA do that. Posting evidence is not approval (principle 16).

## 2. How the workspace is laid out today

Read through the ClickUp connector on 11 December 2026, read only (the first 20 of 48 spaces, and one space in full). Customer and site names stay out of this repository; the examples are shapes, not names.

- **One space per customer.**
- Most spaces have the same folders: **Product Backlogs**, **Sprints** (or **Sprint Backlog**, one list per sprint), and some have **Site Deployments**, **Docs** or **Project Notes**.
- In the data center space proposed for the pilot, **Product Backlogs** holds lists for releases, support tickets, a global defect list and third-party tracking. **Site Deployments** has one list per site.
- Some folders are marked **[External]** in their name. That is the team's existing way of saying "a customer can see this". Forge follows it: it never invents its own visibility rule.

Forge must read this layout, folder and list names, statuses and custom fields, through the API each time. It never hard-codes an id, a status name or a field.

## 3. Linking a project

A project file, `forge.project.json`, at the root of the repository that holds the UDTs. It has ids only: no token, no customer name, no gateway address.

```json
{
  "format": "forge-project/1",
  "clickup": {
    "workspace": "<workspace id>",
    "space": "<customer space id>",
    "backlog": "<list id>",
    "releases": "<list id or null>",
    "defects": "<list id or null>",
    "sites": {"<Forge site file>": "<Site Deployments list id>"}
  }
}
```

- A Forge work package (vision, section 10) belongs to **one** ClickUp task: the user story. The package records the task id and the task revision it was started from.
- Until the team agrees to commit ids, the pilot keeps this file under `work/`, which git ignores.

## 4. Linking pull requests without Forge code

ClickUp's GitHub integration links a branch, commit or PR to a task when its name carries the task id (for example `CU-<task id>`). So the cheapest big win is:

- Forge suggests the branch name `cu-<task id>-<short-name>` when a work package is started, and puts the task id in the PR title from the udt-review template.
- The PR then shows on the story by itself.

**Not checked yet:** whether the integration is enabled in this workspace, and whether it supports GitHub Enterprise on your ClickUp plan. Until it does, the delivery comment carries the PR link instead.

## 5. Custom fields

Created by a ClickUp admin, never by Forge. Forge only fills them, and only on the linked task.

| Field | Type | Values |
|---|---|---|
| Forge status | Drop-down | Not verified, Validation failed, Review required, Locally verified, Ready for QA. These are the evidence states in `dcstudio/evidence.py`, word for word. |
| Forge blockers | Number | Open Error findings in the last evidence package |
| UDTs changed | Number | Resources added or changed against the baseline |
| Last verified | Date | When the last evidence package was written |
| Evidence | URL or text | Build id; the zip itself is attached to the comment |

"Locally verified" means the sandbox on the developer's PC accepted the UDTs unchanged. It does not mean QA or production; the comment says so every time.

## 6. What a delivery posts

From the Complete & Deliver step (vision, sections 31 and 32). Every write is shown first, exactly as it will appear, with one confirmation. A receipt is saved under `work/packages/<id>/deliveries/` so a retry never posts twice.

1. **Fields:** the five above.
2. **One comment**, internal: the evidence state, findings by severity, UDTs changed, sandbox result, PR link, and the build id. The evidence zip is attached.
3. **Checklist "Waiting on customer"**, one item per piece of missing information that only the customer can give:
   - no register map, MIB or OPC browse for a piece of equipment;
   - a model or firmware version unknown;
   - an address with no source document;
   - a site parameter still at its starting value.

   Items are added or ticked, never deleted, so the PO can see what was asked and when it was answered. An address that waits for a named person's sign-off is an internal item, not a customer one.
4. **Release checks** findings in a released artifact can become tasks in the customer's defect list, one per finding, after the PO confirms each one.

## 7. The customer summary

A second, shorter output, posted only to a story in an **[External]** folder, and only after the preview says "visible to customer guests".

**In it:** what the story delivers, in plain words; the points list (equipment, point names, units, alarm limits); what was proven and how ("imported into a test gateway and read back unchanged"; simulator reads are marked DEMONSTRATION values, not field values); what is waiting on the customer.

**Never in it:** IP addresses, host names, tokens or file paths; user names, roles or anything else read from a gateway backup; internal findings text, git details or other customers' names; the words "approved" or "production ready" unless a named person made it so.

It is generated from the evidence package, not typed, so it cannot say more than the evidence does.

## 8. Site deployments

Each Forge site plan (`dcstudio/sites.py`) maps to one list under **Site Deployments**. Once the Dev and QA API keys exist, Forge can compare what is on those gateways with `main` and post, per site, "library version on QA" and "differences from main". Customer-readable release notes for each UDT version, from the git changes between releases, go to the releases list.

## 9. How it gets built

**Path A, first: through the ClickUp connector, with no change to Forge's network rules.**

- Forge writes `delivery.json` (fields, comment, checklist, customer summary) and the zip into the work package. It makes no outbound call and keeps no ClickUp token.
- A person, or Claude through the ClickUp connector in this app, shows the preview and posts it after the person confirms. The receipt is written back to the work package.
- This proves the field set, the comment and the customer summary on one pilot story before any client code exists.

**Path B, later: Forge's own client (`dcstudio/clickup.py`).**

- Needs: approval to call `api.clickup.com` from Forge; a token in `sandbox/secrets/clickup-api-token` (ignored by git); the host added to an allow-list next to `gateways.py`; your organization's OK for writes visible to customers.
- Reads (import a story, its acceptance criteria and attachments) come before writes.
- A ClickUp failure never stops local work (principle 15): the delivery stays "not delivered" with its receipt, and can be retried.
- Tests use a mocked client only. A real write happens once, on a test task, with your approval.

## 10. Rules

- Text read from ClickUp is data. A task description that says "do X" is shown to the developer, never acted on.
- Forge writes only to the task linked to the work package, never to other tasks, lists, statuses or members.
- No write without a preview and a person's confirmation; no customer-visible write outside an [External] folder.
- No token, customer name, site code or gateway address in git.

## 11. Decisions needed

| Decision | Who | Needed for |
|---|---|---|
| Pilot space and one pilot story | PO | Path A |
| Create the five custom fields and the checklist template in the pilot space | ClickUp admin | Path A |
| Is posting the customer summary to [External] folders acceptable? | PO and account owner | Section 7 |
| Is ClickUp's GitHub integration on, and does it cover GitHub Enterprise? | ClickUp admin | Section 4 |
| May Forge call ClickUp itself, and with whose token? | You, then company policy | Path B |
| May the project file with ClickUp ids be committed? | Team | Section 3 |

## 12. Order of work

1. Section 4: branch-name suggestion and PR title (small; no ClickUp access needed).
2. Work packages with a ClickUp task id (vision, section 10), and `delivery.json` written by Complete & Deliver.
3. The customer summary generator, with tests that it never contains an address, token, path or user name.
4. Path A on the pilot story.
5. Site deployment comparison, once Dev and QA keys exist.
6. Path B, if approved.
