# Forge product vision

This file preserves the Forge master directive exactly as it was given on 11 December 2026. It is the product vision, not a status report: what exists today is in [FORGE_ASSESSMENT.md](FORGE_ASSESSMENT.md) and [IMPLEMENTATION_TRACKER.md](IMPLEMENTATION_TRACKER.md). The original UDT Studio directive stays in [UDT Studio.md](UDT%20Studio.md) as history.

---

# FORGE — ENGINEERING WORKBENCH
## Master Product Vision, Architecture, Rebranding, Integration and Implementation Directive

---

**Product Name:** Forge

**Full Product Name:** Forge — Engineering Workbench

**Former Product Name:** UDT Studio

**Product Philosophy:** One Application. One Engineering Context. One Complete Deliverable.

**Mission:** ONE AND DONE.

---

# 1. Executive product vision

Forge is an all-in-one engineering workbench designed to drastically reduce the time, complexity, repetitive work, unnecessary communication, and administrative burden associated with industrial automation and data center engineering.

Forge should become the engineering execution layer connecting existing enterprise systems, engineering documentation, development environments, testing infrastructure, and project management platforms.

The fundamental product philosophy is:

**ONE WORKFLOW. ONE ENGINEERING CONTEXT. ONE COMPLETE DELIVERABLE.**

**ONE AND DONE.**

A developer should be able to enter Forge with an engineering requirement, complete the necessary engineering activities, validate the results, generate all required evidence, and deliver the completed engineering package back to the originating project management system.

The developer should not have to manually reconstruct their engineering work in another application.

Forge should drastically reduce:

- Repeated engineering work.
- Duplicate UDT development.
- Unnecessary customer clarification.
- Repeated requests for information.
- Manual engineering document comparison.
- Manual register map comparison.
- Inconsistent equipment implementations.
- Manual validation.
- Repetitive regression testing.
- Manual evidence collection.
- Manual ZIP packaging.
- Manual ClickUp updates.
- Manual GitHub pull request documentation.
- Incomplete QA handoffs.
- Unnecessary meetings.
- Defects discovered late in development.
- Dependency on individual developers' institutional knowledge.

Forge is not intended to become another administrative platform.

Forge is intended to give developers their time back.

The application should complement existing enterprise systems rather than unnecessarily replace them.

---

# 2. Mandatory repository-wide rebranding

Effective immediately, the application formerly known as UDT Studio shall be renamed:

**Forge — Engineering Workbench**

Forge is an evolution of the existing application, not a separate application, fork, or replacement project.

Perform a comprehensive repository-wide rebranding assessment.

Search the entire repository, including hidden configuration files and nested directories, for references to:

- UDT Studio
- UDTStudio
- UDT-Studio
- UDT_Studio
- udt-studio
- udt_studio
- udtstudio
- Other variations of the former application name.

Update applicable product identity references to Forge.

## Naming conventions

| Context | Naming |
|---|---|
| Product name | Forge |
| Full product name | Forge — Engineering Workbench |
| Application header | FORGE |
| Product subtitle | ENGINEERING WORKBENCH |
| Technical namespace, where appropriate | forge |
| Application workspace | Forge Workspace |
| Engineering packages | Forge Work Packages |
| Engineering evidence | Forge Evidence |
| Application diagnostics | Forge Diagnostics |
| Integration capabilities | Forge Connect |
| Application configuration | Forge Configuration |
| Completion workflow | Complete & Deliver |

## Repository-wide update requirements

Review and update applicable references within:

- Root directory naming.
- Nested application directories.
- Source code.
- Python modules.
- JavaScript files.
- HTML files.
- CSS files.
- Application titles.
- Browser tab titles.
- Page metadata.
- Navigation menus.
- Application headers.
- Application footers.
- Splash screens.
- Startup messages.
- Console output.
- Logging.
- Error messages.
- Configuration files.
- Environment variables.
- Dockerfiles.
- Docker Compose configurations.
- Container names.
- Container image names.
- Docker network names.
- Docker volume references.
- PowerShell scripts.
- Shell scripts.
- Installation scripts.
- Startup scripts.
- Shutdown scripts.
- Build scripts.
- Package metadata.
- Application manifests.
- GitHub workflows.
- GitHub issue templates.
- GitHub pull request templates.
- Release notes.
- README files.
- Architecture documentation.
- Developer documentation.
- User documentation.
- Operations documentation.
- Troubleshooting documentation.
- Training materials.
- Tutorials.
- Screenshots.
- Sample configurations.
- Example commands.
- Automated tests.
- Test fixtures.
- Evidence package metadata.
- Exported reports.
- Generated documentation.
- API documentation.
- Local workspace references.
- Application settings.
- Help menus.
- About pages.
- CLAUDE.md and other AI development instructions.

Do not perform a blind global replacement.

The technical term UDT, meaning User Defined Type, remains valid.

The following technical terminology must remain intact:

- UDT Editor.
- UDT Library.
- UDT Validation.
- UDT inheritance.
- UDT instances.
- UDT JSON.
- UDT parameters.
- Ignition UDT definitions.

Only references to the former product identity should be rebranded.

Preserve historical attribution where necessary, including historical changelog entries, third-party references, and migration documentation.

## Compatibility and migration

Before renaming technical identifiers, assess the impact on:

- Existing imports.
- API routes.
- Persisted workspaces.
- Existing configuration files.
- Docker volumes.
- Existing evidence packages.
- Existing user preferences.
- Environment variables.
- Startup scripts.
- GitHub workflows.
- External integrations.
- Automated tests.

Provide backward-compatible migration mechanisms where necessary.

Existing engineering work must remain accessible.

Do not delete existing Docker volumes, workspaces, evidence, or user configuration.

Support legacy configuration names temporarily where necessary.

Document migration procedures.

Prepare the application for an eventual repository name such as:

- forge
- forge-engineering-workbench

Do not rename the remote GitHub repository or currently active checkout directory without explicit authorization and a safe migration plan.

Preserve Git history.

Update remote URLs only after an authorized repository migration.

## Rebranding acceptance criteria

The rebranding is complete when:

- All current user-facing product references display Forge.
- All applicable documentation uses Forge.
- Application branding is consistent.
- Existing engineering functionality remains operational.
- Existing workspaces remain accessible.
- Existing evidence remains accessible.
- Startup and shutdown procedures work.
- Docker configurations work.
- Automated tests pass.
- GitHub workflows remain operational.
- No unintended legacy product references remain.
- Intentional legacy compatibility references are documented.
- Technical UDT terminology remains correct.

Generate a rebranding report identifying updated files, intentional legacy references, compatibility decisions, and migration blockers.

---

# 3. Forge brand identity

Use the supplied Forge logo reference as the authoritative visual branding direction.

The logo consists of:

- A strong black industrial anvil.
- Two orange sparks above the anvil.
- Bold uppercase FORGE typography.
- A smaller, widely spaced ENGINEERING WORKBENCH subtitle.
- A clean, professional industrial appearance.

The branding should communicate:

- Engineering.
- Precision.
- Reliability.
- Industrial strength.
- Professionalism.
- Practicality.
- Technical craftsmanship.

Avoid cartoon styling, unnecessary gradients, excessive animation, and generic AI-themed imagery.

## Brand color direction

Suggested starting design tokens:

| Purpose | Color |
|---|---|
| Forge black | #111111 |
| Forge orange | #E68A3A |
| Graphite | #25282C |
| Dark background | #17191C |
| Light background | #FAFAFA |
| Secondary text | #74787E |
| Verified | #23865D |
| Warning | #D69A32 |
| Error | #C74646 |
| Information | #3979BD |

Adjust these proposed design tokens where necessary to maintain accessible contrast.

Forge orange should primarily be used for:

- Primary actions.
- Active navigation indicators.
- Selected engineering tools.
- Brand accents.
- Focus states.
- Complete & Deliver.

Do not use branding colors in a manner that creates ambiguity with engineering status indicators.

## Brand assets

Create or organize reusable brand assets within the existing static asset structure.

Suggested structure:

```text
assets/
  branding/
    forge-logo.svg
    forge-logo-light.svg
    forge-logo-dark.svg
    forge-mark.svg
    forge-favicon.svg
    forge-favicon.ico
```

Provide:

- Full horizontal logo.
- Compact anvil-only mark.
- Light-background variant.
- Dark-background variant.
- Browser favicon.
- Application icon.
- Documentation header treatment.
- Report branding.

Use the supplied reference image when available.

If original vector artwork is unavailable, recreate the supplied visual direction as a scalable vector asset and identify it as a recreation.

Do not invent an unrelated logo.

---

# 4. Mandatory implementation approach

Before substantial implementation:

1. Audit the entire existing repository.
2. Read existing architecture, developer documentation, roadmap, and implementation notes.
3. Identify existing functionality.
4. Identify partially implemented functionality.
5. Identify missing functionality.
6. Identify duplicated functionality.
7. Establish a verified regression baseline.
8. Preserve working features.
9. Reuse existing components and services.
10. Respect existing security boundaries.
11. Establish measurable acceptance criteria.

Do not interpret this directive as permission to rebuild the application from scratch.

The existing application contains substantial engineering functionality.

The objective is to connect, improve, consolidate, and orchestrate that functionality under the Forge product identity.

Do not introduce new frameworks, databases, services, pages, or abstractions without a demonstrated technical need.

Do not introduce unnecessary infrastructure.

Do not implement placeholder functionality and present it as complete.

Do not invent customer-specific integration contracts.

Do not sacrifice engineering reliability for visual polish.

Maintain a working application throughout implementation.

Where implementation dependencies are unavailable, document the blocker and continue with independent functionality.

---

# 5. Forge product architecture

Treat the following diagram as the functional blueprint for Forge.

```text
+----------------------------------------------------------+
|                  ENGINEERING INPUTS                      |
|                                                          |
|  ClickUp User Stories      Customer Requirements         |
|  OEM Documentation         Existing UDT Definitions      |
|  Central Data              GitHub Repositories           |
|  Graph Models              Engineering Standards         |
|  Register Maps             Equipment Contracts           |
|  Dev / QA Exports          Acceptance Criteria           |
+-----------------------------+----------------------------+
                              |
                              v
+----------------------------------------------------------+
|                                                          |
|                         FORGE                            |
|                 ENGINEERING WORKBENCH                    |
|                                                          |
|  +------------------------+  +------------------------+  |
|  | DISCOVER & REUSE       |  | ANALYZE REQUIREMENTS   |  |
|  | Equipment discovery    |  | Requirement readiness  |  |
|  | Existing UDT matching  |  | Document intelligence   |  |
|  +------------------------+  +------------------------+  |
|                                                          |
|  +------------------------+  +------------------------+  |
|  | RECONCILE SOURCES      |  | ENGINEER & MODIFY      |  |
|  | Baseline comparison    |  | UDT creation/editing   |  |
|  | Discrepancy detection   |  | Parameters/instances   |  |
|  +------------------------+  +------------------------+  |
|                                                          |
|  +------------------------+  +------------------------+  |
|  | MODEL RELATIONSHIPS    |  | SIMULATE & TEST        |  |
|  | Graph models           |  | Protocol simulation    |  |
|  | Equipment dependencies |  | Automated testing      |  |
|  +------------------------+  +------------------------+  |
|                                                          |
|  +------------------------+  +------------------------+  |
|  | VALIDATE & REVIEW      |  | PACKAGE & DOCUMENT     |  |
|  | Engineering validation |  | Evidence generation    |  |
|  | Regression and impact  |  | PR and QA handoff      |  |
|  +------------------------+  +------------------------+  |
|                                                          |
|  +----------------------------------------------------+  |
|  |           SHARED ENGINEERING CONTEXT               |  |
|  |                                                    |  |
|  | Requirements | Revisions | Dependencies | Evidence |  |
|  | Exceptions   | Approvals | Work Packages | Tests   |  |
|  | ClickUp IDs  | Git Refs  | Delivery State | Sources|  |
|  +----------------------------------------------------+  |
|                                                          |
|  +----------------------------------------------------+  |
|  |               COMPLETE & DELIVER                   |  |
|  |                                                    |  |
|  | Readiness Check | ZIP Export | Evidence Publication|  |
|  | PR Preparation  | ClickUp Updates | Delivery Receipt| |
|  +----------------------------------------------------+  |
+-----------------------------+----------------------------+
                              |
                              v
+----------------------------------------------------------+
|             COMPLETE ENGINEERING DELIVERABLE             |
|                                                          |
|  Verified UDTs             Graph Models                  |
|  Test Evidence             Engineering Documentation     |
|  Pull Request Package      QA Acceptance Checklist       |
|  Impact Assessment         Source Traceability           |
|  Known Exceptions          Rollback Information          |
|  Engineering ZIP           Delivery Receipt              |
+-----------------------------+----------------------------+
                              |
              +---------------+---------------+
              |               |               |
              v               v               v
        LOCAL EXPORT       GITHUB          CLICKUP
        ZIP PACKAGE        PR / EVIDENCE   STORY UPDATE
              |               |               |
              +---------------+---------------+
                              |
                              v
                  AUTHORIZED QA / REVIEW
```

The engineering capabilities must operate against the same shared engineering context.

They must not become disconnected applications.

Changes made in one engineering capability should automatically become available to other relevant capabilities.

Examples:

- A ClickUp story populates a Forge Work Package.
- Imported register maps become available to the UDT Editor.
- UDT modifications trigger applicable impact analysis.
- Graph relationship changes identify affected equipment instances.
- Failed simulations populate the Exception Center.
- Completed tests populate the evidence package.
- Changed source documentation invalidates affected evidence.
- Engineering decisions follow the work package throughout its lifecycle.
- Completed engineering work generates ClickUp and GitHub deliverables.
- Successful publication updates delivery records automatically.

The developer should not manually move information between Forge capabilities.

---

# 6. Expandable Forge capability architecture

Forge must support future engineering capabilities without requiring another product rename.

| Capability | Responsibility |
|---|---|
| Forge UDT | UDT engineering and instance management |
| Forge Graph | Graph modeling and equipment relationships |
| Forge Verify | Validation and regression testing |
| Forge Simulate | Protocol and equipment simulation |
| Forge Connect | Authorized engineering integrations |
| Forge Evidence | Engineering documentation and QA evidence |
| Forge Discover | Equipment discovery and engineering reuse |
| Forge Reconcile | Source comparison and drift analysis |
| Forge Deliver | Engineering packaging and delivery orchestration |

These are conceptual capability boundaries.

Do not create separate applications, microservices, repositories, or duplicate navigation simply to implement these names.

Maintain one cohesive application.

Use concise functional names in navigation where that provides a better developer experience.

Maintain clear internal module boundaries to support future extension.

---

# 7. Target application layout

Implement a professional engineering workstation interface.

Forge should feel like a cohesive developer tool rather than a collection of unrelated web pages.

```text
+----------------------------------------------------------------------------+
| FORGE         Global Search...      Workspace       Environment     Health |
| ENGINEERING WORKBENCH                                                      |
+----------------------------------------------------------------------------+
| NAVIGATION     | ACTIVE ENGINEERING WORKSPACE           | CONTEXT PANEL    |
|                |                                        |                  |
| Home           | Work Package: Equipment Update         | Readiness        |
| My Work        | ClickUp: Linked User Story              | Requirements     |
|                | Site: Selected Site                    | Validation       |
| DISCOVER       | Branch: Current Engineering Branch     | Test Results     |
| Equipment      |                                        | Evidence         |
| UDT Library    | [Requirements] [Build] [Test] [Review] | Approvals        |
| Documents      |                                        |                  |
|                | +------------------------------------+ | EXCEPTIONS       |
| ENGINEER       | |                                    | | Missing Inputs   |
| UDT Editor     | |                                    | | Failed Tests     |
| Instances      | |      ACTIVE ENGINEERING TOOL       | | Conflicts        |
| Graph Models   | |                                    | | Stale Evidence   |
| Faceplates     | |      Editor / Comparison /         | |                  |
|                | |      Graph / Simulation /          | | DELIVERY         |
| VERIFY         | |      Engineering Data              | | ClickUp Linked   |
| Reconciliation | |                                    | | GitHub Branch    |
| Testbench      | +------------------------------------+ | ZIP Status       |
| Impact Analysis|                                        |                  |
| Regression     |                                        | NEXT ACTION      |
|                |                                        |                  |
| DELIVER        |                                        | Recommended      |
| Review         |                                        | Engineering      |
| Evidence       |                                        | Action           |
| GitHub         |                                        |                  |
| ClickUp        |         [ COMPLETE & DELIVER ]         |                  |
| QA Handoff     |                                        |                  |
+----------------+----------------------------------------+------------------+
| Environment | Gateway | Git Status | ClickUp | Active Jobs | Forge Version |
+----------------------------------------------------------------------------+
```

## Global header

Provide:

- Forge logo and identity.
- Global engineering search.
- Active work package selector.
- Active workspace.
- Environment selector.
- System health indicator.
- Notifications.
- Application settings.

The selected environment must always be visible.

Developers must never accidentally confuse Sandbox, Dev, QA, or production-related references.

## Left navigation

Organize existing functionality into four primary engineering categories.

### Discover

- Equipment discovery.
- UDT library.
- Engineering documents.
- Source references.

### Engineer

- UDT Editor.
- Instance management.
- Graph models.
- Faceplates.
- Engineering configuration.

### Verify

- Source reconciliation.
- Validation.
- Protocol simulation.
- Testbench.
- Regression testing.
- Impact analysis.

### Deliver

- Engineering review.
- Evidence.
- GitHub integration.
- ClickUp integration.
- QA handoff.
- Delivery history.

Provide Home and My Work above these categories.

Provide System Health, Settings, Documentation, and Learning resources without cluttering routine engineering navigation.

## Central workspace

Display the active engineering tool.

Retain the current work package context when navigating between tools.

Support:

- Resizable panels.
- Collapsible navigation.
- Tabbed engineering views.
- Full-width editor mode.
- Full-screen graph mode.
- Side-by-side comparison mode.
- Persistent workspace state.
- Keyboard shortcuts.
- Contextual actions.
- Undo and redo where applicable.

Do not require developers to repeatedly select the same equipment, site, source files, ClickUp task, or work package.

## Right context panel

Provide a collapsible engineering context panel.

Display:

- Current work package.
- Linked ClickUp story.
- Engineering readiness.
- Missing requirements.
- Validation results.
- Test coverage.
- Evidence freshness.
- Outstanding approvals.
- Unresolved exceptions.
- GitHub status.
- Delivery status.
- Recommended next action.

Update automatically when engineering state changes.

A developer should always know what is preventing completion.

## Bottom status bar

Display relevant operational information:

- Active environment.
- Gateway connectivity.
- Git branch.
- Git workspace status.
- ClickUp connectivity.
- Background jobs.
- Application version.
- Active simulator status.
- Relevant notifications.

Avoid presenting misleading healthy states when a system has not been checked.

---

# 8. Visual design direction

Forge should look and behave like a professional engineering application.

Use established developer-tool design patterns similar to modern IDEs, Git clients, engineering workstations, and industrial configuration tools.

Design principles:

- Clean and functional.
- Industrial and professional.
- Information-dense without being overwhelming.
- Consistent typography.
- Consistent spacing.
- Predictable navigation.
- Accessible contrast.
- Clear engineering status indicators.
- Minimal decorative elements.
- Responsive layouts.
- Light and dark themes where practical.
- Preserve existing user theme preferences.

Use consistent engineering status indicators:

- Green: verified or passed.
- Amber: warning, incomplete, or review required.
- Red: failed or blocked.
- Blue: informational or active processing.
- Gray: unknown, unsupported, not applicable, or not evaluated, with explicit labels.

Do not rely exclusively on color.

Do not use arbitrary readiness percentages.

Use meaningful engineering states.

Do not introduce decorative dashboards that do not help developers complete work.

---

# 9. Forge Engineering Command Center

The Home page should serve as the Forge Engineering Command Center.

Its purpose is to help developers immediately identify what they need to do.

```text
+--------------------------------------------------------------------+
| FORGE                                                              |
| ENGINEERING COMMAND CENTER                                         |
|                                                                    |
| [Import ClickUp Story] [New Work Package] [Open Existing]          |
| [Quick Validate]       [Import Engineering Documents]              |
+--------------------------------------------------------------------+
| MY ACTIVE WORK                                                     |
|                                                                    |
| Work Package       ClickUp       Status          Next Action       |
| ------------------------------------------------------------------ |
| Package A          Linked        Review Needed   Resolve           |
| Package B          Linked        Testing         Run Tests         |
| Package C          Linked        Ready for QA    Complete & Deliver|
+--------------------------------------------------------------------+
| ENGINEERING CAPABILITIES                                           |
|                                                                    |
| [Discover & Reuse]       [Analyze Requirements]                   |
| [Reconcile Sources]      [Engineer & Modify]                      |
| [Model Relationships]    [Simulate & Test]                        |
| [Validate & Review]      [Package & Document]                     |
+--------------------------------------------------------------------+
| EXCEPTIONS REQUIRING ATTENTION                                     |
|                                                                    |
| Missing Inputs | Failed Tests | Conflicts | Stale Evidence         |
+--------------------------------------------------------------------+
| RECENT DELIVERIES                                                  |
|                                                                    |
| Package | ClickUp Story | ZIP | GitHub | Delivery Result           |
+--------------------------------------------------------------------+
| RECENT WORK | RECENT IMPORTS | SYSTEM HEALTH | ACTIVE JOBS         |
+--------------------------------------------------------------------+
```

All capability tiles must open functional tools or consolidated workflows.

They must not be decorative placeholders.

Prioritize actionable information over vanity metrics.

Provide quick access to standalone tools without requiring a work package for every minor operation.

When ClickUp connectivity is available, allow developers to view and import applicable assigned engineering stories.

Do not attempt to replicate ClickUp's entire project management interface.

---

# 10. Shared engineering work packages

Introduce a persistent Forge Work Package concept.

A work package represents an engineering assignment, user story, equipment implementation, or change request.

It is the central mechanism connecting Forge engineering capabilities.

Each work package should contain applicable:

- Unique identifier.
- Title.
- Engineering requirement.
- ClickUp task identifier.
- ClickUp task URL.
- User story reference.
- Acceptance criteria.
- Project identifier.
- Site identifier.
- Equipment class.
- Manufacturer.
- Equipment model.
- Equipment revision.
- Assigned developer.
- Sprint reference.
- Story points.
- Source documentation.
- Applicable engineering standards.
- Existing UDT references.
- Proposed UDT changes.
- Equipment instances.
- Graph model relationships.
- Test requirements.
- Validation results.
- Engineering exceptions.
- Outstanding questions.
- Approval records.
- Git repository.
- Git branch.
- Commit references.
- Pull request references.
- Evidence inventory.
- Evidence checksums.
- QA handoff status.
- Delivery preferences.
- Delivery history.
- Delivery receipts.
- External publication identifiers.

Information should be entered once and reused throughout Forge.

Support:

- Creating work packages.
- Saving work packages.
- Reopening work packages.
- Cloning work packages.
- Archiving work packages.
- Importing work packages.
- Exporting work packages.
- Transferring work packages between developers.
- Recovering interrupted work.
- Comparing work package revisions.

Use versioned, documented data structures.

A receiving developer must immediately understand:

- What was requested.
- What was completed.
- What remains outstanding.
- What was verified.
- What decisions were made.
- Why those decisions were made.
- What has already been delivered.
- What should happen next.

Do not make Forge Work Packages a replacement for ClickUp.

ClickUp remains the project management system of record.

Forge maintains engineering execution context.

---

# 11. Unified engineering lifecycle

```text
CLICKUP STORY / ENGINEERING REQUIREMENT
                    |
                    v
          CREATE FORGE WORK PACKAGE
                    |
                    v
          REQUIREMENT COMPLETENESS
                    |
                    +---- Missing information
                    |              |
                    |              v
                    |     Consolidated clarification
                    |              |
                    |<-------------+
                    v
      DISCOVER EXISTING EQUIPMENT / UDTs
                    |
                    +---- Existing match --> Reuse / Parameterize
                    |
                    +---- Partial match ---> Extend / Modify
                    |
                    +---- No match --------> Create
                    |
                    v
           SOURCE RECONCILIATION
                    |
                    v
        ENGINEERING IMPLEMENTATION
                    |
                    v
        DEPENDENCY & IMPACT ANALYSIS
                    |
                    v
       AUTOMATED VALIDATION AND TESTING
                    |
                    +---- Failure ---> Exception Center
                    |                       |
                    |<----------------------+
                    v
             ENGINEERING REVIEW
                    |
                    v
             COMPLETE & DELIVER
                    |
                    +---- Generate Engineering ZIP
                    |
                    +---- Generate QA Checklist
                    |
                    +---- Generate PR Description
                    |
                    +---- Attach Evidence to ClickUp
                    |
                    +---- Publish Approved Evidence Links
                    |
                    +---- Update Configured Custom Fields
                    |
                    +---- Transition to Review / QA Status
                    |
                    v
           VERIFY DELIVERY SUCCESS
                    |
                    v
           PERSIST DELIVERY RECEIPT
                    |
                    v
          AUTHORIZED QA / ACCEPTANCE
```

Support iteration where necessary.

The goal is not to eliminate legitimate engineering review.

The goal is to eliminate avoidable rework and ensure reviewers receive complete information the first time.

Allow developers to enter the workflow at the appropriate stage.

Do not force unnecessary wizard steps.

---

# 12. Forge Connect — integration architecture

Create or consolidate a consistent integration architecture.

Forge Connect should manage authorized connections to:

- ClickUp.
- GitHub.
- GitHub Enterprise.
- Ignition Sandbox.
- Authorized development gateways.
- Authorized QA gateways.
- Central.
- Approved engineering artifact repositories.
- Approved network storage.
- Approved document repositories.

Each integration should expose applicable capabilities through documented interfaces.

Distinguish:

- Configured.
- Reachable.
- Authenticated.
- Authorized.
- Read-only.
- Write-enabled.
- Unavailable.
- Unsupported.
- Mock.

Do not make external connectivity mandatory for core engineering functionality.

Forge must remain functional in local-only mode.

Use existing integration implementations wherever possible.

Do not invent customer-specific endpoints, schemas, or authentication mechanisms.

---

# 13. ClickUp connectivity

Implement an optional, configurable ClickUp integration using officially supported APIs.

Support:

- Authorized authentication.
- Workspace selection.
- Space selection.
- Folder selection.
- List selection.
- Task discovery.
- Task URL import.
- Native and custom task ID resolution.
- Assigned task retrieval.
- Connection testing.
- Permission validation.
- Configurable status mappings.
- Configurable custom field mappings.
- Secure credential storage.
- Read-only mode.
- Authorized write mode.

Do not hardcode:

- Customer workspace identifiers.
- Task identifiers.
- Space identifiers.
- List identifiers.
- Status names.
- Custom field identifiers.
- Authentication credentials.

Discover supported configuration through authorized APIs.

Where appropriate, support organization-approved OAuth or personal API credentials according to organizational policy.

Never store credentials in source control, generated reports, or engineering ZIP files.

---

# 14. Import engineering assignments from ClickUp

Allow a developer to paste a ClickUp task URL or select an assigned user story.

Retrieve applicable information:

- Story title.
- Story description.
- Acceptance criteria.
- Assigned developers.
- Sprint assignment.
- Story points.
- Relevant attachments.
- Engineering requirements.
- Applicable custom fields.
- Existing comments.
- Linked tasks.
- Dependencies.
- Current task status.
- Last modification timestamp.

Automatically populate a Forge Work Package.

Maintain traceability to the original ClickUp task.

Provide a direct link back to the originating story.

Identify changes to requirements or acceptance criteria after the work package was created.

Do not silently overwrite active engineering work when ClickUp requirements change.

Provide a reviewable comparison between the original imported requirement and the updated requirement.

Where appropriate, allow the developer to incorporate approved changes into the work package.

---

# 15. Capability 1 — Discover and reuse

Extend existing equipment matching and UDT library functionality.

Before creating a new UDT, automatically determine whether an existing definition can satisfy the requirement.

Search available approved sources:

- Local UDT libraries.
- Approved equipment definitions.
- GitHub repository baselines.
- Imported gateway exports.
- Authorized Central data.
- Equipment contracts.
- Previously completed work packages.

Classify results:

- Exact match.
- Compatible parameterized definition.
- Compatible inherited definition.
- Manufacturer-specific mapping.
- Existing definition requiring modification.
- Existing definition requiring extension.
- New development required.
- Insufficient information.

Explain why each candidate was selected.

Provide side-by-side comparisons.

Identify differences in:

- Equipment model.
- Communication protocol.
- Register addressing.
- Parameters.
- Data types.
- Alarms.
- History.
- Scaling.
- Equipment relationships.

Recommend the smallest appropriate engineering change.

Never treat name similarity alone as proof of equipment equivalency.

The objective is to prevent developers from rebuilding equipment definitions that already exist.

---

# 16. Capability 2 — Analyze requirements

Introduce automated requirement completeness assessment.

Before engineering begins, evaluate applicable requirements for:

- Equipment manufacturer and model.
- Firmware or equipment revision.
- Communication protocol.
- Register map.
- Point list.
- Addressing.
- Data types.
- Scaling.
- Units.
- Alarm requirements.
- Setpoint requirements.
- History requirements.
- Equipment relationships.
- Site-specific exceptions.
- Expected behavior.
- Acceptance criteria.

Classify each finding:

- Complete.
- Missing information.
- Conflicting information.
- Requires engineering decision.
- Requires customer clarification.
- Not applicable.

Generate a consolidated clarification request containing all known outstanding questions.

Allow the developer or Product Owner to:

- Copy the clarification request.
- Export the clarification request.
- Preview a ClickUp comment.
- Publish the clarification request to the linked story following authorization.
- Preserve clarification history within the work package.

Do not automatically send customer communications.

The objective is to ask the customer once with a complete set of questions instead of repeatedly interrupting engineering development.

---

# 17. Acceptance criteria traceability

Create a direct relationship between engineering requirements, acceptance criteria, implementation artifacts, and verification evidence.

Each acceptance criterion should support:

- Unique identifier.
- Original requirement text.
- Source reference.
- Applicable engineering artifacts.
- Applicable validation rules.
- Applicable test cases.
- Verification results.
- Supporting evidence.
- Outstanding exceptions.
- Review status.

Provide a traceability matrix.

Example:

| Acceptance criterion | Implementation | Verification | Result |
|---|---|---|---|
| Required relay signals | UDT point definitions | Address validation | Passed |
| Temperature alarm | Alarm configuration | Alarm behavior test | Passed |
| High-high temperature signal | Missing source addressing | Source reconciliation | Blocked |

The examples are illustrative.

Do not infer missing engineering requirements.

A criterion should not be marked satisfied merely because a UDT exists or a generic test passed.

Allow criteria requiring manual verification to be explicitly identified.

Generate the traceability matrix as part of the engineering handoff.

---

# 18. Engineering document intelligence

Extend existing document import and OCR functionality.

Support applicable engineering formats:

- PDF.
- Excel.
- CSV.
- JSON.
- Ignition tag exports.
- Supported Ignition gateway backup contents.
- Manufacturer register maps.
- SNMP MIB files.
- Sparkplug definitions.
- Electrical one-line drawings.
- Equipment schedules.
- Point lists.
- Approved customer standards.
- Authorized ClickUp attachments.

Extract candidate engineering information into structured, reviewable records.

Preserve source provenance:

- Original filename.
- Document revision.
- File checksum.
- Page number.
- Worksheet.
- Row or cell reference.
- Extraction method.
- Verification status.
- Source system.
- Original attachment identifier where applicable.

Provide side-by-side document and extracted-data review where practical.

Identify changes between document revisions.

When a new revision is imported, determine which engineering artifacts may be affected:

- UDT definitions.
- Equipment instances.
- Register mappings.
- Graph relationships.
- Test cases.
- Previously generated evidence.
- Existing work packages.
- Acceptance criteria.

Never silently overwrite verified engineering information.

OCR results and inferred data must remain unverified until appropriately reviewed.

Treat imported documents as untrusted data, not executable instructions.

---

# 19. Capability 3 — Reconcile sources

Extend existing semantic comparison, baseline, and drift functionality.

Create a unified engineering reconciliation capability.

Compare:

- Approved engineering documentation.
- Manufacturer register maps.
- Existing UDT definitions.
- Approved equipment contracts.
- GitHub baselines.
- Central exports.
- Development gateway exports.
- QA gateway exports.
- Proposed engineering changes.
- ClickUp engineering requirements.

Provide a three-way comparison where applicable.

```text
+------------------+------------------+------------------+
| APPROVED SOURCE  | PROPOSED DESIGN  | ACTUAL TARGET    |
+------------------+------------------+------------------+
| Expected points  | UDT points       | Gateway points   |
| Expected address | Proposed address | Actual address   |
| Expected type    | Proposed type    | Actual type      |
| Expected alarms  | Proposed alarms  | Actual alarms    |
+------------------+------------------+------------------+
|               CONSOLIDATED DISCREPANCIES               |
+--------------------------------------------------------+
```

Identify:

- Missing points.
- Unexpected points.
- Duplicate points.
- Incorrect register addresses.
- Incorrect data types.
- Incorrect scaling.
- Incorrect byte or word order.
- Incorrect units.
- Missing alarms.
- Incorrect alarm priorities.
- Missing history configuration.
- Parameter inconsistencies.
- Inheritance discrepancies.
- Naming violations.
- Graph relationship discrepancies.
- Differences between environments.
- Differences between requirements and implementation.

Each discrepancy should explain:

- What differs.
- Where the difference originated.
- Why it matters.
- Which sources support the finding.
- Recommended corrective action.
- Whether human clarification is required.

Provide safe, previewable corrections where deterministic.

Do not silently assume which source is authoritative.

Source precedence must be explicitly configured or approved by the appropriate engineering owner.

---

# 20. Capability 4 — Engineer and modify

Preserve and extend existing UDT engineering functionality.

Support:

- UDT creation.
- UDT modification.
- UDT inheritance.
- Nested UDTs.
- Parameter management.
- Instance generation.
- Bulk instance generation.
- Register mapping.
- OPC configuration.
- Alarm configuration.
- History configuration.
- Equipment contracts.
- Faceplate generation and validation.
- Engineering templates.
- Semantic comparison.
- Import and export.

Provide a cohesive engineering editor.

Where practical, support:

- Structured editor.
- Raw JSON editor.
- Tree navigation.
- Table-based point editing.
- Bulk editing.
- Search and replace with preview.
- Multi-select operations.
- Undo and redo.
- Validation while editing.
- Source provenance inspection.

Changes should automatically update relevant engineering context.

Do not require developers to reimport the same UDT into another Forge capability to validate or test it.

Provide explicit previews before destructive or broad changes.

Preserve unsupported or unknown Ignition configuration fields during round-trip operations.

---

# 21. Engineering impact analysis

Before modifying a UDT, identify what may be affected.

Analyze known dependencies:

- Parent UDTs.
- Child UDTs.
- Nested UDTs.
- Existing instances.
- Parameters.
- OPC paths.
- Expressions.
- Alarms.
- History.
- Perspective faceplates.
- Graph nodes.
- Graph relationships.
- Equipment contracts.
- Test cases.
- Site packages.
- Previously verified evidence.
- Related engineering work packages.

Display direct and indirect dependencies.

Where authorized information is available, identify affected sites and environments.

Clearly distinguish:

- Verified dependency.
- Potential dependency.
- Unknown dependency coverage.

Do not present an incomplete dependency inventory as exhaustive.

Generate an impact assessment automatically.

Developers should understand the potential consequences of a change before committing it.

---

# 22. Capability 5 — Model relationships

Extend existing graph modeling capabilities.

Graph models and UDT engineering must share the same engineering context.

Support:

- Equipment relationships.
- Electrical relationships.
- Cooling relationships.
- Parent-child relationships.
- Equipment dependencies.
- Site hierarchy.
- Equipment-to-UDT mappings.
- Candidate instance generation.
- Relationship validation.
- Missing equipment detection.
- Unresolved relationship detection.
- Graph comparison.
- Graph impact analysis.

Provide an interactive graph workspace with:

- Zoom.
- Pan.
- Search.
- Filtering.
- Node inspection.
- Relationship inspection.
- Expandable equipment hierarchies.
- Validation overlays.
- Import and export.
- Side-by-side graph comparison.

When a graph model changes, identify potentially affected UDT instances.

When a UDT changes, identify potentially affected graph nodes.

Support reusable graph templates where engineering standards permit them.

Do not invent customer-specific graph schemas.

Generic schemas must remain explicitly identified as generic until approved customer schemas become available.

---

# 23. Capability 6 — Simulate and test

Consolidate existing simulation, sandbox verification, automated tests, and release checks.

Introduce a unified Forge test orchestration capability.

Determine applicable tests based on:

- Equipment type.
- Communication protocol.
- Engineering requirements.
- Acceptance criteria.
- Proposed changes.
- Dependencies.
- Available test environments.
- Existing verification evidence.

Support applicable tests including:

- UDT structural validation.
- Parameter validation.
- Inheritance validation.
- Register mapping.
- Address validation.
- Data type verification.
- Scaling verification.
- Byte and word order verification.
- Modbus simulation.
- BACnet simulation.
- OPC UA simulation.
- SNMP simulation when supported.
- Communication loss.
- Communication recovery.
- Invalid values.
- Out-of-range values.
- Alarm activation.
- Alarm clearing.
- Alarm priority verification.
- History configuration.
- Faceplate bindings.
- Graph relationships.
- Import and export round-trip verification.
- Release checks.
- Regression testing.

Provide a consolidated test runner.

```text
+----------------------------------------------------------+
| FORGE — ENGINEERING TEST RUNNER                          |
|                                                          |
| [Run Applicable Tests] [Run Full Suite] [Cancel]         |
+----------------------------------------------------------+
| Test Category        Result       Evidence               |
| -------------------------------------------------------- |
| Structure            Passed       Available              |
| Register Mapping     Review       Source conflict        |
| Protocol Simulation  Passed       Available              |
| Alarm Behavior       Failed       Inspect result         |
| Graph Relationships  Passed       Available              |
| Gateway Readback     Blocked      Access unavailable     |
+----------------------------------------------------------+
| Failed: 1 | Review: 1 | Blocked: 1                        |
|                                                          |
| [Inspect Exceptions] [Rerun Failed] [Generate Evidence]   |
+----------------------------------------------------------+
```

Support:

- Change-aware test selection.
- Complete regression testing.
- Test progress.
- Cancellation.
- Timeout handling.
- Test history.
- Failure inspection.
- Rerunning failed tests.
- Exporting results.
- Automatic evidence generation.

Every test must explicitly report:

- Passed.
- Failed.
- Skipped.
- Unsupported.
- Blocked.
- Not applicable.

A skipped or unsupported test must never be counted as passed.

---

# 24. Engineering verification levels

Maintain explicit engineering verification levels.

## Level 1 — Structural validation

The engineering artifact is structurally valid.

## Level 2 — Simulated behavior

Expected behavior was observed in a controlled simulation.

## Level 3 — Approved-document verification

Engineering configuration was compared against an approved source.

## Level 4 — Ignition gateway readback

Configuration was retrieved and verified against an authorized gateway.

## Level 5 — Authorized Dev or QA verification

Applicable behavior was verified in an authorized shared environment.

## Level 6 — Formal site acceptance

Acceptance was recorded through an authorized engineering or customer process.

These levels represent distinct types of evidence.

Do not assume satisfying one level automatically satisfies another.

Maintain verification coverage at the appropriate artifact or point level.

Simulated behavior must never be presented as proof that a real device, physical register map, or production implementation is correct.

---

# 25. Engineering regression management

Extend existing test history and evidence storage.

Compare current engineering results against previously verified results.

Identify:

- Newly introduced failures.
- Previously passing checks that now fail.
- Previously failing checks that now pass.
- Changes in verification coverage.
- Tests that were not rerun.
- Changes in equipment definitions.
- Changes in source documentation.
- Changes in engineering standards.
- Changes in relevant environments.
- Changes in acceptance criteria.

Mark evidence stale when its underlying engineering inputs change.

Associate evidence with:

- Source checksums.
- UDT checksums.
- Test configuration.
- Applicable validation rules.
- Environment identity.
- Application version.
- Relevant dependency versions.
- Git commit where applicable.
- Requirement revision.

Reuse valid evidence where appropriate.

Do not unnecessarily repeat expensive tests when all relevant inputs remain unchanged.

Do not reuse evidence when its applicability cannot be established.

Previously published engineering packages must remain historical records.

If subsequent changes invalidate previously published evidence, clearly identify the earlier delivery as superseded or stale within Forge.

Do not silently replace historical evidence.

---

# 26. Capability 7 — Validate and review

Create a consolidated engineering review experience.

Aggregate:

- Requirement completeness.
- Acceptance criteria traceability.
- Source reconciliation.
- UDT validation.
- Graph validation.
- Impact analysis.
- Test results.
- Regression results.
- Evidence freshness.
- Engineering exceptions.
- Required approvals.
- Release checks.
- Delivery prerequisites.

Provide a review summary explaining:

- What was requested.
- What changed.
- Why it changed.
- What was verified.
- What was not verified.
- What remains unresolved.
- What requires approval.
- Whether the work is eligible for QA handoff.

Support reviewing individual changes and associated source evidence.

Do not automatically approve engineering changes.

---

# 27. Forge Exception Center

Create a single Exception Center shared by all engineering capabilities.

Aggregate:

- Missing requirements.
- Conflicting source information.
- Validation failures.
- Unverified addresses.
- Missing approvals.
- Failed tests.
- Unsupported tests.
- Stale evidence.
- Unresolved graph relationships.
- Environment drift.
- Missing dependencies.
- Release blockers.
- Failed publication activities.
- ClickUp synchronization conflicts.
- GitHub revision mismatches.

Each exception should contain:

- Unique identifier.
- Work package.
- Affected artifact.
- Severity.
- Category.
- Description.
- Source references.
- Recommended action.
- Current status.
- Responsible role where known.
- Resolution history.

Provide filtering by:

- Work package.
- Equipment.
- Severity.
- Category.
- Developer.
- Site.
- Status.

Where a safe deterministic correction exists, provide a previewable fix with undo support.

Support human-approved exceptions with documented justification, scope, reviewer, and expiration or review conditions where applicable.

Deduplicate related exceptions where practical.

Do not make developers navigate multiple tools to understand why a deliverable is not ready.

---

# 28. Engineering readiness

Provide meaningful engineering readiness states:

- Requirements incomplete.
- Ready for engineering.
- Engineering in progress.
- Validation failed.
- Review required.
- Locally verified.
- Ready for QA handoff.
- QA acceptance recorded.
- Closed.

Maintain delivery state separately from engineering readiness.

Suggested delivery states:

- Not packaged.
- Package generated.
- Delivery pending.
- Delivery in progress.
- Partially delivered.
- Delivered.
- Delivery failed.
- Superseded.

Engineering readiness must be derived from applicable engineering requirements and evidence.

Do not permit a misleading ready status when required checks are unresolved.

Display:

- What is complete.
- What is missing.
- What is blocked.
- What requires human approval.
- What has been delivered.
- What can be completed next.

Allow authorized exceptions where engineering policy permits them.

Do not equate local verification, successful ZIP export, or ClickUp publication with formal QA acceptance or production approval.

---

# 29. Capability 8 — Package and document

Extend existing evidence ZIP functionality into a complete Forge engineering handoff capability.

The objective is to produce a deliverable another engineer can understand without contacting the original developer.

Provide a primary action:

**Generate Engineering Handoff**

Before generation, evaluate applicable readiness requirements.

Clearly distinguish a complete review-ready package from a draft or blocked package.

Generate applicable artifacts:

- Engineering summary.
- Work package metadata.
- ClickUp story reference.
- Acceptance criteria.
- Acceptance criteria traceability matrix.
- Source document inventory.
- Source document revisions.
- Source checksums.
- Original UDT baseline.
- Proposed UDT export.
- Semantic change report.
- Equipment point list.
- Address provenance.
- Parameter inventory.
- Alarm configuration.
- History configuration.
- Graph model export.
- Faceplate artifacts.
- Validation results.
- Automated test results.
- Regression results.
- Impact assessment.
- Engineering exceptions.
- Human approvals.
- Unresolved questions.
- Git branch.
- Commit information.
- Pull request references.
- QA acceptance checklist.
- Known limitations.
- Rollback instructions.

Provide human-readable and machine-readable outputs.

Support appropriate formats including Markdown, JSON, CSV, HTML, JUnit XML, and ZIP.

Apply Forge branding to generated human-readable reports.

---

# 30. Standard Forge engineering handoff structure

Use a predictable, versioned package structure.

```text
Forge-Engineering-Handoff/
|
|-- README.md
|-- manifest.json
|-- Engineering-Summary.md
|-- QA-Checklist.md
|
|-- requirements/
|   |-- requirements.json
|   |-- acceptance-criteria.md
|   |-- traceability-matrix.csv
|   |-- clarification-history.md
|
|-- sources/
|   |-- source-inventory.json
|   |-- source-checksums.json
|   |-- provenance.csv
|
|-- udt/
|   |-- baseline.json
|   |-- proposed.json
|   |-- semantic-diff.json
|   |-- point-list.csv
|   |-- parameters.csv
|   |-- alarms.csv
|
|-- graph/
|   |-- graph-model.json
|   |-- relationship-validation.json
|
|-- tests/
|   |-- test-summary.json
|   |-- junit-results.xml
|   |-- regression-report.json
|   |-- verification-coverage.csv
|
|-- review/
|   |-- impact-assessment.md
|   |-- exceptions.json
|   |-- approvals.json
|   |-- known-limitations.md
|
|-- github/
|   |-- pull-request-description.md
|   |-- revision.json
|
|-- clickup/
|   |-- task-reference.json
|   |-- completion-summary.md
|   |-- proposed-field-updates.json
|
|-- recovery/
|   |-- rollback-instructions.md
|
|-- checksums.json
```

Adapt this structure to existing evidence formats rather than introducing unnecessary incompatible formats.

Include only applicable artifacts.

Do not automatically include restricted customer source documents.

Where necessary, reference approved source locations and checksums instead.

Ensure all artifacts correspond to the same engineering revision.

Include package schema versioning.

Provide package integrity verification.

Keep post-publication delivery receipts outside the immutable ZIP or in a separately versioned companion record so publication does not invalidate the original package checksum.

---

# 31. Complete & Deliver — unified engineering completion

Complete & Deliver is a foundational Forge capability.

It must not be treated as an optional cosmetic feature.

The objective is to allow developers to complete engineering work and deliver the resulting artifacts without leaving Forge.

Introduce a primary engineering completion action named:

**Complete & Deliver**

This action should be available from the active engineering workspace and engineering review screen.

Upon execution:

1. Evaluate engineering readiness.
2. Verify acceptance criteria coverage.
3. Verify applicable validation results.
4. Verify test results.
5. Verify evidence freshness.
6. Identify unresolved engineering exceptions.
7. Verify required approvals.
8. Verify the current engineering revision.
9. Verify Git workspace state where applicable.
10. Generate the complete engineering evidence package.
11. Generate the QA acceptance checklist.
12. Generate the engineering completion summary.
13. Generate the GitHub pull request description.
14. Generate the complete ZIP archive.
15. Verify package integrity.
16. Preview proposed external updates.
17. Publish selected deliverables following developer confirmation.
18. Verify successful publication.
19. Record the delivery receipt.
20. Update delivery state.

Allow safe local packaging even when external integrations are unavailable.

Blocked engineering work may be exported as a clearly labeled draft or blocked package.

Do not publish blocked engineering work as QA-ready.

---

# 32. Complete & Deliver interface

Implement the following conceptual completion interface.

```text
+------------------------------------------------------------------+
| FORGE — COMPLETE & DELIVER                                       |
+------------------------------------------------------------------+
| WORK PACKAGE                                                     |
|                                                                  |
| Equipment Update                                                 |
| ClickUp: Linked User Story                                       |
| GitHub: Current Engineering Branch                               |
| Engineering Revision: Current Revision                           |
+------------------------------------------------------------------+
| ENGINEERING READINESS                                            |
|                                                                  |
| [PASS] Requirements reviewed                                     |
| [PASS] Acceptance criteria addressed                            |
| [PASS] UDT validation                                            |
| [PASS] Applicable regression tests                               |
| [PASS] Source traceability                                      |
| [PASS] Evidence freshness                                       |
| [PASS] QA handoff package                                       |
|                                                                  |
| Outstanding blockers: None                                       |
+------------------------------------------------------------------+
| DELIVERY OPTIONS                                                 |
|                                                                  |
| [X] Export complete ZIP locally                                  |
| [X] Attach evidence ZIP to ClickUp                                |
| [ ] Publish approved external artifact link                      |
| [X] Post engineering completion summary                          |
| [X] Include GitHub pull request link                             |
| [X] Update applicable ClickUp custom fields                      |
| [X] Move story to configured QA-ready status                     |
|                                                                  |
| Destination: Linked ClickUp Story                                |
| Package: Forge-Engineering-Handoff.zip                           |
+------------------------------------------------------------------+
| [Preview Package] [Preview ClickUp Updates] [Cancel]             |
|                                                                  |
|                    [ COMPLETE & DELIVER ]                       |
+------------------------------------------------------------------+
```

All displayed readiness results must reflect actual engineering results.

The interface above contains illustrative states only.

Provide a preview of:

- Generated package.
- Selected destination.
- Proposed ClickUp comment.
- Proposed custom field changes.
- Proposed status transition.
- GitHub references.
- Applicable warnings.

The developer should confirm the combined delivery operation once rather than repeatedly confirm each routine authorized action.

Allow independent selection of delivery options.

Remember developer delivery preferences where appropriate.

---

# 33. Delivery options

Support independently selectable delivery methods:

- Export ZIP locally.
- Export ZIP to an approved network directory.
- Attach ZIP directly to the associated ClickUp task.
- Attach individual engineering artifacts.
- Publish a link to an approved engineering artifact repository.
- Publish a GitHub pull request link.
- Publish a test evidence link.
- Post an engineering completion summary.
- Update applicable ClickUp custom fields.
- Update applicable engineering checklists where authorized.
- Transition the task to a configured review or QA status.

Allow developers to configure default delivery preferences.

Do not require ClickUp connectivity to use Forge.

Local ZIP export must remain fully functional without external integrations.

Support configurable export filenames containing appropriate work package identifiers, revisions, and dates.

Do not overwrite existing engineering packages silently.

---

# 34. ClickUp engineering completion summary

Automatically generate a concise, human-readable ClickUp comment.

Include applicable:

- Engineering requirement.
- Implementation summary.
- Affected equipment.
- UDT changes.
- Acceptance criteria coverage.
- Validation results.
- Test results.
- Verification coverage.
- Outstanding exceptions.
- GitHub pull request link.
- Engineering evidence attachment or link.
- QA instructions.
- Forge Work Package identifier.
- Engineering revision.

Example:

```text
FORGE — ENGINEERING COMPLETION

Work Package: FORGE-EXAMPLE-001
Engineering Revision: Current Verified Revision

Implementation:
Updated applicable equipment UDT definitions and associated
engineering configuration.

Acceptance Criteria:
3 addressed
0 unresolved required criteria

Verification:
Structural validation: Passed
Protocol simulation: Passed
Approved-source verification: Passed
Shared QA verification: Pending

Engineering Exceptions:
No unresolved local engineering blockers.

Evidence:
Attached Forge engineering handoff ZIP.

GitHub:
Associated pull request link, when available.

QA Instructions:
Review the included acceptance checklist and complete the
applicable authorized QA verification activities.

Generated by Forge — Engineering Workbench
```

This example is illustrative.

The completion summary must accurately reflect actual engineering results.

Do not fabricate passing tests, completed acceptance criteria, or approvals.

Do not state that evidence was attached until publication has succeeded.

---

# 35. ClickUp custom field synchronization

Support configurable mappings between Forge engineering results and existing ClickUp custom fields.

Potential mappings include:

- Documented Testing/Media?
- Demo Ready
- Engineering Readiness
- Validation Status
- QA Evidence
- GitHub Pull Request
- Forge Work Package ID
- Engineering Revision
- Test Results
- Outstanding Exceptions

Support existing team field configurations where authorized.

Example mapping:

| Existing ClickUp field | Forge behavior |
|---|---|
| Documented Testing/Media? | Mark Added after applicable evidence is successfully published |
| Demo Ready | Update based on actual demo-specific readiness |
| Acceptance criteria | Import and map to verification evidence |
| Story comments | Publish engineering completion summary |
| Attachments | Upload complete engineering ZIP |
| Story status | Transition to configured review or QA-ready status |

Discover actual custom field identifiers and allowed values through authorized APIs.

Do not automatically create or modify ClickUp workspace-level custom field definitions.

Do not expose internal engineering information to customer-facing fields or unauthorized guests.

Only mark documented testing as added when evidence has been successfully published.

Only mark demo readiness as ready when applicable demo-specific requirements have been satisfied.

Do not assume that passing automated tests establishes demo readiness.

Before updating a field, evaluate the current value and detect conflicting changes where practical.

Preserve unrelated task information.

---

# 36. Artifact hosting and evidence links

Support both direct ClickUp attachments and links to approved artifact repositories.

Potential destinations:

- ClickUp attachments.
- GitHub release assets.
- GitHub Actions artifacts.
- Approved SharePoint locations.
- Approved enterprise artifact repositories.
- Approved network storage.
- Other organization-approved document repositories.

External destinations require authorized integration configuration.

Clearly identify:

- Artifact destination.
- Artifact revision.
- Artifact checksum.
- Access requirements.
- Retention policies.
- Link expiration where applicable.
- Publication status.

Do not publish localhost URLs or local filesystem paths as remotely accessible evidence links.

Do not publish sensitive engineering documentation to public repositories.

Do not generate public sharing links unless explicitly authorized.

Where possible, verify that the published artifact corresponds to the intended package and that the intended recipients have appropriate access.

Do not claim access verification if recipient permissions cannot be established.

If the package exceeds the configured destination's attachment limits, offer an approved artifact hosting alternative.

Do not silently truncate or omit engineering evidence to fit attachment limits.

---

# 37. Delivery receipt and publication history

After publication, generate a persistent delivery receipt containing applicable:

- Delivery identifier.
- ClickUp task identifier.
- ClickUp task URL.
- Forge Work Package identifier.
- Engineering revision.
- Package filename.
- Package checksum.
- Package size.
- Local export location.
- Attachment identifiers.
- Published artifact links.
- Comment identifier.
- GitHub pull request identifier.
- Updated custom fields.
- Previous task status.
- New task status.
- Publication timestamp.
- Authenticated publishing identity where available.
- Publication results.
- Failed publication activities.
- Retry history.

Store the receipt within the Forge Work Package.

Allow developers to reopen associated ClickUp tasks and GitHub pull requests directly from Forge.

Provide a delivery history view.

```text
+----------------------------------------------------------------+
| FORGE — DELIVERY RECEIPT                                       |
+----------------------------------------------------------------+
| Work Package: Equipment Update                                 |
| Engineering Revision: Verified Revision                        |
|                                                                |
| Local ZIP Export             SUCCESS                           |
| ClickUp Attachment           SUCCESS                           |
| Completion Comment           SUCCESS                           |
| GitHub PR Link               SUCCESS                           |
| Custom Field Updates         SUCCESS                           |
| QA Status Transition         SUCCESS                           |
|                                                                |
| Package Integrity            VERIFIED                          |
| Delivery Receipt             SAVED                             |
+----------------------------------------------------------------+
| [Open ClickUp] [Open GitHub] [Open ZIP] [Export Receipt]        |
+----------------------------------------------------------------+
```

Display actual results.

Do not display successful delivery until the applicable external operations have been confirmed.

---

# 38. Delivery failure handling and duplicate prevention

If ClickUp or another delivery destination is unavailable:

- Preserve all engineering work.
- Preserve the generated ZIP.
- Clearly identify which publication activities succeeded.
- Clearly identify which publication activities failed.
- Allow failed activities to be retried independently.
- Prevent duplicate comments and attachments.
- Reconcile uncertain API responses before retrying writes.
- Respect API rate limits.
- Provide actionable error messages.
- Never falsely report successful delivery.

Use persistent delivery state and duplicate detection based on:

- Destination.
- Task identifier.
- Engineering revision.
- Package checksum.
- Publication operation.
- Recorded publication results.

Where supported, use API idempotency mechanisms.

Where unsupported, use local delivery records and remote reconciliation before retrying uncertain operations.

Do not assume that a failed response means the external write did not occur.

If publication partially succeeds, preserve successful operations.

Do not automatically delete successfully published evidence to simulate a transaction rollback.

Status transitions should occur only after required publication prerequisites have succeeded.

Do not move a story to QA-ready if required evidence publication failed.

Provide a Retry Failed Delivery Actions capability.

---

# 39. GitHub and CI/CD integration

Extend existing GitHub integration and review workflows.

Support:

- Branch awareness.
- Commit awareness.
- Dirty workspace detection.
- Semantic UDT differences.
- Pull request description generation.
- Automated engineering review.
- Validation artifacts.
- Test result artifacts.
- Release checks.
- Evidence checksum verification.
- Repository baseline comparison.
- Required review status.

Generate a pull request description directly from the engineering work package.

Include:

- Engineering requirement.
- ClickUp story reference.
- Implementation summary.
- Affected equipment.
- Impact assessment.
- Acceptance criteria coverage.
- Validation results.
- Test results.
- Verification coverage.
- Unresolved exceptions.
- QA instructions.
- Evidence references.

Verify that the evidence package corresponds to the proposed engineering revision.

Where authorized and supported, allow developers to prepare or create a draft pull request from Forge.

Preserve explicit control over repository writes.

Exercise existing PR review workflows with valid and invalid test pull requests in an authorized repository.

Evaluate compatibility with the organization's approved GitHub Enterprise environment.

Avoid required checks becoming indefinitely pending due to inappropriate workflow path filtering.

Do not automatically merge, approve, or deploy changes.

---

# 40. Central, Dev and QA integration

Preserve the existing read-only integration architecture.

When authorized integration contracts and credentials become available, support:

- Equipment discovery.
- Existing UDT discovery.
- Graph model retrieval.
- Approved baseline retrieval.
- Environment comparison.
- Drift detection.
- Engineering reference retrieval.
- QA result retrieval where supported.

Clearly distinguish:

- Sandbox.
- Development.
- QA.
- Central.
- Production-related references.

Display the active environment throughout applicable workflows.

Separate sandbox verification from shared environment access.

Shared gateways must never be treated as disposable test environments.

Do not restart, reset, wipe, or modify shared gateways without separately authorized functionality.

Do not invent Central endpoints, schemas, authentication methods, or customer-specific data structures.

Retain file-based imports and explicitly labeled mock implementations until approved integrations become available.

---

# 41. Global engineering search

Introduce or consolidate global search across available engineering data.

Provide a global search shortcut such as Ctrl+K.

Search:

- UDT definitions.
- Equipment definitions.
- Equipment models.
- Parameters.
- Tag names.
- Register addresses.
- Alarm names.
- Work packages.
- Engineering documents.
- Graph nodes.
- Relationships.
- Test results.
- Evidence.
- Engineering exceptions.
- Linked ClickUp stories.
- GitHub references.
- Delivery receipts.

Provide categorized results.

Allow developers to navigate directly to the relevant engineering context.

Support exact and partial matching.

Where useful, support protocol, equipment, site, and artifact filters.

Clearly identify the source and revision of each result.

The goal is to reduce questions such as:

- Has someone already built this?
- Where is this register defined?
- Which UDT uses this parameter?
- What equipment depends on this?
- Has this already been tested?
- Which source document supports this?
- Which story requested this change?
- Where is the QA evidence?
- Has this package already been delivered?

---

# 42. Forge System Health

Provide a consolidated System Health page.

Report applicable information:

- Forge application version.
- Git commit.
- Docker availability.
- Container health.
- Ignition version.
- Sandbox availability.
- Sandbox API permissions.
- Simulator availability.
- Configured environment connectivity.
- Credential configuration status.
- Git repository status.
- ClickUp connectivity.
- ClickUp authorization status.
- GitHub connectivity.
- Artifact repository connectivity.
- Available storage.
- Evidence storage health.
- Dependency compatibility.
- Unsupported functionality.
- Failed background jobs.

Distinguish:

- Configured.
- Reachable.
- Authenticated.
- Authorized.
- Healthy.
- Unavailable.
- Not evaluated.

Provide actionable troubleshooting guidance.

Generate a redacted Forge diagnostic package.

Exclude:

- Credentials.
- Tokens.
- Secrets.
- Restricted customer information.
- Unnecessary sensitive infrastructure information.

The receiving maintainer should be able to troubleshoot common problems without contacting the original author.

---

# 43. Security and engineering governance

Maintain and strengthen existing security boundaries.

Requirements:

- Local-first operation.
- Loopback-only exposure by default.
- Explicit gateway configuration.
- Least-privilege credentials.
- HTTPS for shared gateway access where supported and approved.
- Strict gateway destination validation.
- No credentials in source control.
- No credentials in evidence packages.
- No unauthorized production writes.
- No automatic customer communications.
- No automatic engineering approvals.
- No unverified data presented as authoritative.
- No silent destructive operations.
- Explicitly authorized external publication.

Review:

- Browser-to-local-service security.
- Request origin validation.
- File import handling.
- Archive extraction.
- Filesystem access.
- Credential storage.
- Network destination validation.
- Dependency vulnerabilities.
- Approval integrity.
- External API authorization.
- Artifact publication permissions.
- Customer and guest visibility.
- Integration audit logging.

A locally entered reviewer name is an attribution record, not authenticated proof of organizational approval.

Use approved identity and review mechanisms where required.

Review repository visibility, ownership, licensing, and customer confidentiality before organizational adoption.

Forge should ultimately reside in an appropriately approved and controlled organizational repository.

Do not move or publish repositories without authorization.

## ClickUp governance

Forge may transition a task to an authorized engineering review or QA-ready status.

Forge must not automatically:

- Approve its own engineering work.
- Mark formal QA acceptance complete.
- Close a customer story without appropriate authorization.
- Override existing customer acceptance criteria.
- Delete existing task attachments.
- Overwrite unrelated task descriptions.
- Publish restricted customer information.
- Modify unrelated ClickUp tasks.

All external writes must be previewable, deliberate, and attributable.

---

# 44. Developer experience

Design Forge for developers who have limited time to learn another application.

Prioritize:

- Sensible defaults.
- Minimal repeated data entry.
- Context-sensitive navigation.
- Persistent workspace state.
- Automatic draft saving.
- Recoverable operations.
- Clear undo and redo.
- Keyboard shortcuts.
- Actionable errors.
- Plain-language validation messages.
- Batch operations.
- Previewable changes.
- Consistent engineering terminology.
- Fast access to frequently used tools.
- One-click local evidence generation.
- Consolidated external delivery.

Implement progressive disclosure.

Routine engineering operations should remain simple.

Advanced capabilities should remain accessible without cluttering the primary workflow.

Do not introduce unnecessary confirmation dialogs for harmless operations.

Require explicit confirmation for destructive or security-sensitive operations.

Do not create a separate dashboard for every capability.

A developer performing a small UDT change should not be forced through a large project workflow.

Support both quick engineering operations and complete work package execution.

---

# 45. Engineering workflow automation

Where technically safe, automate transitions between engineering activities.

## When a ClickUp story is imported

- Create or populate the work package.
- Record the original task reference.
- Import applicable acceptance criteria.
- Import authorized attachments.
- Identify missing engineering requirements.
- Identify previously associated engineering work.

## When an engineering document is imported

- Extract candidate data.
- Record provenance.
- Identify potential conflicts.
- Search existing equipment definitions.
- Identify missing requirements.

## When a UDT is modified

- Update the semantic change report.
- Evaluate applicable dependencies.
- Mark affected evidence stale.
- Identify applicable regression tests.
- Update engineering readiness.

## When a test completes

- Store the result.
- Update evidence.
- Update verification coverage.
- Update acceptance criteria traceability.
- Create or resolve applicable exceptions.
- Update engineering readiness.

## When an exception is resolved

- Record the resolution.
- Identify affected tests.
- Determine whether evidence must be regenerated.
- Update readiness.

## When an engineering handoff is generated

- Validate artifact consistency.
- Verify source and output checksums.
- Generate the engineering summary.
- Generate the PR description.
- Generate the QA checklist.
- Include unresolved exceptions.
- Generate the package manifest.
- Generate the ClickUp completion summary.

## When Complete & Deliver is executed

- Evaluate delivery prerequisites.
- Generate the final package.
- Preview selected external writes.
- Obtain appropriate confirmation.
- Publish selected artifacts.
- Verify publication.
- Update applicable custom fields.
- Transition the story where authorized.
- Persist the delivery receipt.
- Update delivery state.

Do not silently perform destructive operations.

Provide clear job progress and operation history.

Prevent automation loops and conflicting background operations.

---

# 46. Forge engineering templates

Support reusable engineering workflow templates.

Potential templates:

- New equipment UDT.
- Existing UDT modification.
- Manufacturer register map update.
- Alarm configuration change.
- Setpoint configuration change.
- Graph model update.
- Equipment instance generation.
- Site-specific engineering exception.
- Gateway drift investigation.
- QA defect remediation.
- Engineering documentation update.
- Existing UDT verification.
- ClickUp engineering story completion.

Each template should define applicable:

- Required inputs.
- Engineering activities.
- Validation rules.
- Test requirements.
- Review requirements.
- Evidence outputs.
- Delivery prerequisites.
- Suggested delivery destinations.

Templates should be configurable.

Do not hardcode customer-specific requirements into generic templates without an approved source.

Developers should be able to complete common engineering assignments with minimal setup.

---

# 47. Optional AI-assisted engineering

AI assistance may be introduced where it provides measurable engineering value.

Potential use cases:

- Engineering document summarization.
- Candidate register map extraction.
- Requirement completeness assessment.
- Suggested UDT mappings.
- Engineering discrepancy explanations.
- Test case suggestions.
- Customer clarification drafts.
- Technical handoff summaries.
- Natural-language engineering search.
- Engineering completion summary drafting.

AI-generated engineering information must remain a suggestion until verified.

Do not use AI as the authority for:

- Equipment addressing.
- Electrical relationships.
- Alarm requirements.
- Engineering standards.
- Production readiness.
- Formal engineering approvals.
- Acceptance criteria satisfaction.

Forge must retain core engineering functionality without requiring an external AI service.

Customer documentation must not be transmitted to external AI services without organizational authorization.

Prefer deterministic generation for structured engineering evidence and delivery summaries wherever practical.

---

# 48. Performance and reliability

Forge must remain responsive when processing realistic engineering datasets.

Evaluate:

- Large UDT libraries.
- Large gateway exports.
- Large register maps.
- Complex inheritance trees.
- Large graph models.
- Multiple test requests.
- Long-running simulations.
- Large evidence packages.
- Large ClickUp attachments.
- Interrupted publication operations.

Support where appropriate:

- Background processing.
- Progress reporting.
- Cancellation.
- Timeouts.
- Recoverable operations.
- Efficient caching.
- Cache invalidation.
- Incremental analysis.
- Change-aware testing.
- Atomic persistence.
- Workspace recovery.
- Resumable delivery operations where supported.

Prevent conflicting operations from corrupting engineering data.

Do not retain stale cached results as current engineering evidence.

Introduce explicit workspace and evidence format versioning.

Support migrations when persistent formats change.

Avoid unnecessary infrastructure dependencies.

---

# 49. Maintainability and ownership transfer

Forge must be maintainable by someone other than its original creator.

Extend existing documentation to include:

- Architecture documentation.
- Developer setup instructions.
- Module ownership.
- API documentation.
- Data format documentation.
- Engineering assumptions.
- Architectural decision records.
- Known limitations.
- Dependency inventory.
- Release procedures.
- Upgrade procedures.
- Backup and recovery procedures.
- Troubleshooting procedures.
- Security boundaries.
- Integration contracts.
- Test execution instructions.

Create a concise maintainer handoff guide.

Explain:

- How to install Forge.
- How to add a new equipment definition.
- How to add a validation rule.
- How to add a protocol simulator.
- How to add an automated test.
- How to extend an import format.
- How to extend a graph schema.
- How to modify the UI.
- How to troubleshoot gateway connectivity.
- How to configure ClickUp.
- How to configure GitHub.
- How to configure custom field mappings.
- How to configure artifact destinations.
- How to troubleshoot failed deliveries.
- How to release a new version.
- How to restore a failed installation.
- How to migrate a workspace.
- How to verify evidence integrity.
- How to recover delivery state.

Add browser-level end-to-end tests for critical engineering workflows.

Complement existing unit tests rather than replacing them.

Correct outdated documentation and architectural descriptions.

Identify primary and backup maintainers through the organization's approved ownership process.

The original creator should not become the permanent technical support dependency.

---

# 50. Forge repository documentation

Consolidate documentation into a predictable structure.

Suggested structure:

```text
Forge/
|
|-- README.md
|-- CLAUDE.md
|-- CHANGELOG.md
|
|-- docs/
|   |-- PRODUCT_VISION.md
|   |-- ARCHITECTURE.md
|   |-- UI_DESIGN.md
|   |-- BRAND_GUIDELINES.md
|   |-- IMPLEMENTATION_TRACKER.md
|   |-- DEVELOPER.md
|   |-- OPERATIONS.md
|   |-- HANDOFF.md
|   |-- SECURITY.md
|   |-- INTEGRATIONS.md
|   |-- CLICKUP_INTEGRATION.md
|   |-- GITHUB_INTEGRATION.md
|   |-- DELIVERY_WORKFLOW.md
|   |-- EVIDENCE_FORMAT.md
|   |-- TESTING.md
|   |-- MIGRATION.md
|   |-- KNOWN_LIMITATIONS.md
|
|-- Existing application source
|-- Existing engineering libraries
|-- Existing test infrastructure
|-- Existing deployment configuration
|-- Existing static assets
```

This structure is illustrative.

Reuse existing documentation and directory conventions where practical.

Do not create duplicate documentation covering the same subject.

## Documentation requirements

README.md should provide:

- Forge logo.
- Product name.
- Product mission.
- Product architecture diagram.
- Capability overview.
- Installation instructions.
- Quick-start instructions.
- Engineering workflow.
- Complete & Deliver overview.
- Security boundaries.
- Integration status.
- Links to detailed documentation.

PRODUCT_VISION.md should preserve this master directive.

UI_DESIGN.md should preserve application wireframes and interface principles.

BRAND_GUIDELINES.md should define logo usage, typography, colors, and product naming conventions.

MIGRATION.md should document the transition from the former product identity to Forge.

CLICKUP_INTEGRATION.md should document:

- Authentication.
- Permissions.
- Task import.
- Field mapping.
- Status mapping.
- Attachments.
- Comments.
- Publication limitations.
- Failure recovery.

DELIVERY_WORKFLOW.md should document:

- Readiness prerequisites.
- Package generation.
- Local export.
- External publication.
- Delivery receipts.
- Retry behavior.
- Duplicate prevention.
- Security boundaries.

IMPLEMENTATION_TRACKER.md should track requirements, implementation status, acceptance criteria, test evidence, dependencies, and limitations.

CLAUDE.md should reference these documents and preserve permanent product development principles.

Do not overwrite unrelated repository instructions.

---

# 51. Measure actual engineering value

Introduce optional, local workflow metrics for evaluating Forge during its pilot.

Measure:

- Time required to complete an engineering work package.
- Time spent validating a UDT.
- Time spent preparing QA evidence.
- Time spent packaging engineering artifacts.
- Time spent updating ClickUp.
- Duplicate engineering work avoided.
- Missing requirements identified before development.
- Discrepancies identified before QA.
- Manual engineering steps eliminated.
- Manual publication steps eliminated.
- QA returns caused by incomplete deliverables.
- Repeated clarification requests.
- Previously verified definitions reused.
- Successful first-attempt engineering deliveries.
- Delivery failures and recovery effectiveness.

Establish a baseline using the current engineering process.

Compare it against the Forge-assisted workflow.

Do not introduce:

- Employee surveillance.
- Individual performance scoring.
- Mandatory external telemetry.
- Unapproved customer data collection.

The objective is to measure workflow improvement.

The number of features is not the primary success metric.

The primary success metric is how much unnecessary work Forge eliminates.

---

# 52. Implementation priorities

## Phase 0 — Rebranding, assessment and stabilization

- Establish a verified regression baseline.
- Audit the entire repository.
- Implement Forge branding.
- Update applicable product references.
- Update documentation.
- Implement necessary compatibility migrations.
- Identify redundant functionality.
- Review security boundaries.
- Confirm existing tests pass.
- Exercise GitHub PR review workflows where authorized.
- Identify documented functionality that has not been independently exercised.
- Correct inaccurate documentation.

Deliverable: a functioning, consistently branded Forge application with verified existing functionality and a prioritized implementation gap assessment.

## Phase 1 — Unified developer experience

- Shared engineering context.
- Forge Work Packages.
- Consolidated navigation.
- Engineering Command Center.
- Persistent workspace state.
- Requirement completeness assessment.
- Acceptance criteria traceability.
- Centralized Exception Center.
- Engineering readiness.
- Unified QA handoff generation.
- Complete & Deliver interface.
- Local ZIP export.
- Persistent delivery receipts.

Deliverable: a cohesive end-to-end engineering workflow using existing capabilities, without requiring external connectivity.

## Phase 2 — ClickUp and engineering delivery

- Authorized ClickUp connectivity.
- ClickUp task URL import.
- Assigned story retrieval.
- Acceptance criteria import.
- Authorized attachment import.
- Configurable custom field mappings.
- Configurable status mappings.
- ZIP attachment publication.
- Approved evidence link publication.
- Engineering completion comments.
- GitHub PR references.
- Authorized QA-ready status transitions.
- Delivery verification.
- Duplicate prevention.
- Partial failure recovery.
- Retry failed delivery actions.

Deliverable: a developer can begin with a ClickUp story, complete engineering work, and deliver the engineering package back to the story.

Treat this as a P0 product capability even if external authorization dependencies affect its implementation sequence.

## Phase 3 — Reduce engineering rework

- Enhanced source reconciliation.
- Document revision impact analysis.
- Enhanced UDT discovery.
- Dependency and impact analysis.
- Change-aware regression testing.
- Evidence freshness verification.
- Reusable engineering templates.
- Global engineering search.

Deliverable: measurable reduction in repeated engineering activities.

## Phase 4 — Engineering ecosystem integration

- Graph model and UDT synchronization.
- Authorized Dev and QA integration.
- Approved Central integration.
- GitHub Enterprise integration.
- Approved enterprise artifact repositories.
- Approved QA handoff integration.

Deliverable: integrated engineering context across authorized systems.

External integration blockers must be documented rather than hidden behind mock functionality.

## Phase 5 — Operational maturity

- System health.
- Diagnostics.
- Recovery procedures.
- Browser-level end-to-end tests.
- Performance validation.
- Maintainer handoff.
- Developer pilot.
- Pilot feedback incorporation.

Deliverable: an independently maintainable engineering application.

---

# 53. Priority ranking

| Capability | Priority | Expected value |
|---|---|---|
| Forge rebranding | P0 | Product identity |
| Compatibility migration | P0 | Critical |
| Shared engineering context | P0 | Very high |
| Engineering work packages | P0 | Very high |
| Requirement completeness | P0 | Very high |
| Acceptance criteria traceability | P0 | Very high |
| Complete & Deliver | P0 | Very high |
| Local ZIP export | P0 | Very high |
| ClickUp story import | P0 | Very high |
| ClickUp evidence publication | P0 | Very high |
| ClickUp completion updates | P0 | Very high |
| Delivery receipts | P0 | Very high |
| Delivery failure recovery | P0 | Critical |
| Source reconciliation | P1 | Very high |
| Centralized exceptions | P1 | Very high |
| UDT discovery and reuse | P1 | Very high |
| Engineering impact analysis | P1 | High |
| Automated regression testing | P1 | High |
| Evidence freshness | P1 | High |
| Global engineering search | P1 | High |
| System health and recovery | P1 | High |
| Graph synchronization | P2 | High |
| Approved Central integration | P2 | High, dependency constrained |
| Additional protocol simulators | P2 | Equipment dependent |
| Optional AI assistance | P3 | Pilot dependent |
| Additional visual polish | P3 | Secondary |

These are product priorities, not measured engineering effort estimates.

Adjust implementation sequencing based on verified technical dependencies.

Security and data integrity requirements apply throughout every phase.

---

# 54. End-to-end acceptance scenarios

## Scenario A — Rebranding and migration

An existing user upgrades from the former application identity to Forge.

Forge should:

1. Launch successfully.
2. Display the new product branding.
3. Preserve existing configuration.
4. Preserve existing workspaces.
5. Preserve existing evidence.
6. Preserve engineering functionality.
7. Identify required migration actions.
8. Pass applicable regression tests.

Success: the product identity changes without disrupting existing engineering work.

## Scenario B — ClickUp story import

A developer receives an assigned ClickUp user story.

Forge should:

1. Accept the task URL or assigned task selection.
2. Retrieve authorized task information.
3. Create a Forge Work Package.
4. Import acceptance criteria.
5. Import applicable authorized attachments.
6. Identify missing requirements.
7. Preserve the original story reference.

Success: the developer does not manually reconstruct the user story inside Forge.

## Scenario C — Existing equipment reuse

A developer receives a requirement for equipment that already has an approved UDT.

Forge should:

1. Identify applicable existing definitions.
2. Compare requirements against the candidate.
3. Identify necessary parameter changes.
4. Validate the resulting configuration.
5. Run applicable tests.
6. Generate the engineering evidence package.
7. Generate the QA handoff.

Success: unnecessary new UDT development is avoided.

## Scenario D — Incomplete customer requirements

A developer receives an incomplete register map.

Forge should:

1. Identify missing information.
2. Identify conflicts with existing documentation.
3. Generate a consolidated clarification request.
4. Preserve the work package.
5. Allow authorized publication of the clarification request.
6. Accept updated documentation when available.
7. Identify which outstanding issues are resolved.

Success: repeated clarification requests are minimized.

## Scenario E — Existing UDT modification

A developer modifies an existing UDT.

Forge should:

1. Capture the approved baseline.
2. Identify the proposed changes.
3. Analyze affected dependencies.
4. Identify applicable regression tests.
5. Mark affected evidence stale.
6. Run applicable tests.
7. Generate a semantic change report.
8. Generate a complete engineering handoff.

Success: engineering changes are traceable and unintended regressions are identified before QA.

## Scenario F — Graph model update

A developer imports an updated graph model.

Forge should:

1. Compare graph revisions.
2. Identify changed equipment relationships.
3. Identify affected UDT instances.
4. Identify unresolved mappings.
5. Generate applicable validation results.
6. Update the engineering work package.

Success: graph changes and equipment engineering remain synchronized.

## Scenario G — Developer handoff

A developer transfers an incomplete work package to another developer.

The receiving developer should be able to:

1. Import or open the work package.
2. Understand the engineering requirement.
3. Inspect completed work.
4. Inspect source documentation references.
5. Identify outstanding exceptions.
6. Review previous test results.
7. Inspect previous publication activities.
8. Continue engineering without reconstructing prior work.

Success: engineering context survives ownership transfer.

## Scenario H — Local-only QA handoff

A developer completes engineering work without external connectivity.

Forge should:

1. Evaluate engineering readiness.
2. Identify unresolved blockers.
3. Verify evidence freshness.
4. Generate a PR description.
5. Generate the QA acceptance checklist.
6. Generate the complete ZIP package.
7. Verify package integrity.
8. Save a local delivery record.

Success: Forge remains useful without ClickUp, GitHub, or Central connectivity.

## Scenario I — Complete & Deliver to ClickUp

A developer completes an engineering work package associated with a ClickUp story.

Forge should:

1. Evaluate engineering readiness.
2. Verify acceptance criteria coverage.
3. Verify evidence freshness.
4. Generate the engineering ZIP.
5. Generate the completion summary.
6. Preview proposed external updates.
7. Obtain developer confirmation.
8. Upload the ZIP or publish an approved artifact link.
9. Publish the completion comment.
10. Include applicable GitHub references.
11. Update configured custom fields.
12. Transition the story to the configured QA-ready status.
13. Verify publication results.
14. Persist the delivery receipt.

Success: the developer completes engineering and project-management handoff activities without manually downloading, re-uploading, copying, or pasting evidence.

## Scenario J — Partial delivery failure

A developer initiates Complete & Deliver.

The ZIP upload succeeds, but the custom field update fails.

Forge should:

1. Preserve the successful attachment.
2. Record the attachment identifier.
3. Identify the failed field update.
4. Prevent premature QA-ready status transition where the update is required.
5. Allow retrying only the failed operation.
6. Prevent duplicate attachments.
7. Update the delivery receipt after successful retry.

Success: partial failures do not create duplicate evidence or misleading completion states.

## Scenario K — Interrupted publication

Forge closes unexpectedly during external publication.

After restart, Forge should:

1. Recover the work package.
2. Recover delivery state.
3. Identify confirmed operations.
4. Reconcile uncertain operations.
5. Allow safe continuation.
6. Prevent duplicate publication.

Success: interrupted publication is recoverable.

## Scenario L — Evidence becomes stale

A developer changes a UDT after generating an engineering ZIP.

Forge should:

1. Identify the engineering revision change.
2. Mark affected evidence stale.
3. Identify applicable tests.
4. Prevent the old package from being presented as current.
5. Preserve historical delivery records.
6. Generate a new revision after applicable verification.

Success: outdated evidence cannot silently become the current engineering deliverable.

## Scenario M — ClickUp requirements change

A customer or Product Owner modifies acceptance criteria after engineering has begun.

Forge should:

1. Detect the updated requirement.
2. Compare it against the imported revision.
3. Identify affected engineering artifacts.
4. Identify affected tests.
5. Request review before incorporating changes.
6. Preserve the original engineering context.

Success: requirement changes do not silently invalidate engineering work.

## Scenario N — Independent maintainer

A new maintainer receives the Forge repository and documentation.

The maintainer should be able to:

1. Install Forge.
2. Launch Forge.
3. Diagnose configuration problems.
4. Import a representative sanitized engineering dataset.
5. Complete an engineering workflow.
6. Run automated tests.
7. Modify a validation rule.
8. Configure an authorized integration.
9. Generate a release.
10. Recover a failed workspace.
11. Troubleshoot a failed delivery.

Success: Forge does not depend on the original creator for routine maintenance.

## Scenario O — Missing integration access

A developer attempts to use a feature requiring unavailable Central, ClickUp, GitHub, or gateway access.

Forge should:

1. Identify the missing dependency.
2. Explain why the operation is blocked.
3. Preserve existing engineering work.
4. Offer supported local or file-based alternatives.
5. Clearly identify verification limitations.
6. Prevent misleading readiness or delivery claims.

Success: unavailable integrations do not compromise engineering integrity.

---

# 55. Automated testing requirements

Maintain existing automated tests and expand coverage for new capabilities.

Include applicable:

- Unit tests.
- Integration tests.
- Browser-level end-to-end tests.
- Regression tests.
- Migration tests.
- Security tests.
- Evidence integrity tests.
- Workspace recovery tests.
- API contract tests.
- Mock integration tests.
- Authorized live integration tests.

Specific ClickUp and delivery test coverage should include:

- Invalid credentials.
- Expired credentials.
- Insufficient permissions.
- Invalid task identifiers.
- Custom task ID resolution.
- Missing custom fields.
- Invalid field values.
- Invalid status transitions.
- Attachment size limitations.
- API rate limiting.
- Interrupted uploads.
- Partial delivery failures.
- Duplicate prevention.
- Uncertain API responses.
- Evidence checksum mismatches.
- Stale engineering evidence.
- Changed acceptance criteria.
- Unauthorized destination attempts.
- Successful local-only exports.

Use sanitized engineering fixtures.

Do not use restricted customer data in public test repositories.

Do not claim live integration verification when only mocks were exercised.

---

# 56. Product definition of done

Forge should ultimately allow a developer who has never used the application to:

1. Install and launch Forge independently.
2. Import an assigned ClickUp user story or create a local work package.
3. Import applicable engineering documentation.
4. Identify incomplete or conflicting requirements.
5. Determine whether an existing UDT can be reused.
6. Implement the required changes.
7. Understand the impact of those changes.
8. Validate the engineering output.
9. Run applicable automated tests.
10. Resolve or document exceptions.
11. Verify acceptance criteria coverage.
12. Generate a complete pull request description.
13. Generate a complete QA handoff package.
14. Export the complete ZIP locally.
15. Publish the ZIP or approved evidence link to ClickUp.
16. Publish an accurate engineering completion summary.
17. Update configured custom fields.
18. Transition the story to an authorized QA-ready status.
19. Receive confirmation that delivery succeeded.
20. Transfer work to another developer without losing engineering context.

Forge must clearly identify when a requirement cannot be completed because information, access, authorization, or human approval is missing.

One-and-done means eliminating avoidable repetition.

It does not mean bypassing engineering safeguards.

---

# 57. Required initial response from Claude

Before substantial implementation, provide:

1. Current repository capability assessment.
2. Complete rebranding inventory.
3. Proposed Forge branding implementation.
4. Technical identifier migration assessment.
5. Backward compatibility strategy.
6. Existing capabilities that satisfy this directive.
7. Existing capabilities that partially satisfy this directive.
8. Missing capabilities.
9. Proposed changes to existing modules.
10. Proposed new modules and justification.
11. Proposed UI and navigation changes.
12. Shared engineering context architecture.
13. Persistent work package data model.
14. Acceptance criteria traceability model.
15. Integration architecture.
16. ClickUp integration assessment.
17. GitHub integration assessment.
18. Complete & Deliver implementation design.
19. Delivery state and receipt model.
20. Security considerations.
21. External dependencies.
22. Known blockers.
23. Implementation sequence.
24. Acceptance criteria for each phase.
25. Regression testing strategy.
26. Opportunities to simplify the existing application.
27. Features that should be deferred.
28. Risks associated with implementation.
29. Proposed documentation updates.
30. Estimated implementation complexity.

Create and maintain an implementation tracking document inside the repository.

Track:

- Requirement.
- Existing implementation.
- Proposed implementation.
- Status.
- Acceptance criteria.
- Test evidence.
- Dependencies.
- Known limitations.

After assessment, proceed incrementally through the implementation priorities.

Maintain a working application.

Run appropriate regression tests after each completed increment.

Do not claim implementation success without evidence.

If an implementation requires unavailable credentials, organizational authorization, or an undocumented customer-specific contract, identify the blocker and continue with independent functionality.

Do not repeatedly stop implementation for minor design decisions that can safely be resolved using existing architecture and this directive.

Document reasonable assumptions.

Stop for authorization when an operation would exceed existing security boundaries, affect shared environments, expose customer data, or perform an irreversible external change.

---

# 58. Permanent Forge product principles

Incorporate these principles into the repository's persistent development guidance, such as CLAUDE.md or the existing equivalent, without overwriting unrelated instructions.

## Principle 1 — Enter information once

Engineering information should follow the developer throughout Forge.

## Principle 2 — Reuse before rebuilding

Existing verified engineering work should be discovered and reused whenever appropriate.

## Principle 3 — Identify missing information early

Prevent incomplete requirements from becoming late-stage engineering problems.

## Principle 4 — Validate continuously

Engineering problems should be discovered as close to their origin as practical.

## Principle 5 — Preserve traceability

Engineering decisions and results must be traceable to their sources.

## Principle 6 — Automate repetitive work

Developers should spend their time engineering rather than assembling documentation and repeating manual checks.

## Principle 7 — Maintain engineering integrity

Automation must not fabricate requirements, verification results, or approvals.

## Principle 8 — Make handoffs complete

The next person should receive everything necessary to continue their work.

## Principle 9 — Keep Forge maintainable

Do not make the original creator a permanent dependency.

## Principle 10 — Reduce friction

Every new feature must justify itself by improving engineering quality, reducing engineering effort, or eliminating unnecessary communication.

## Principle 11 — One cohesive engineering application

Do not fragment Forge into disconnected tools that require developers to repeatedly enter or transfer the same information.

## Principle 12 — Preserve the product identity

Forge is the engineering workbench. Individual engineering capabilities may evolve without requiring another product rename.

## Principle 13 — Begin with the story and end with the story

Where ClickUp integration is available, engineering work should begin with the originating user story and conclude with a complete engineering deliverable associated with that same story.

## Principle 14 — Delivery is part of engineering completion

Do not make developers manually reconstruct engineering evidence after completing their engineering work.

## Principle 15 — Local functionality remains independent

External integration failures must not prevent developers from completing supported local engineering activities.

## Principle 16 — Never confuse publication with approval

Successful ZIP export, GitHub publication, or ClickUp delivery does not establish formal QA acceptance or production authorization.

---

# 59. Final product experience

The intended developer experience is:

```text
+------------------------------------------------+
|                    CLICKUP                     |
|                                                |
| Developer receives an assigned user story      |
+------------------------+-----------------------+
                         |
                         v
+------------------------------------------------+
|                 FORGE CONNECT                  |
|                                                |
| Import story, requirements, acceptance criteria|
| and authorized engineering attachments         |
+------------------------+-----------------------+
                         |
                         v
+------------------------------------------------+
|             FORGE ENGINEERING WORKBENCH        |
|                                                |
| Discover existing work                         |
| Analyze requirements                           |
| Reconcile engineering sources                  |
| Create or modify UDTs                          |
| Model equipment relationships                  |
| Analyze dependencies                           |
| Simulate and test                              |
| Resolve exceptions                             |
+------------------------+-----------------------+
                         |
                         v
+------------------------------------------------+
|                 FORGE VERIFY                   |
|                                                |
| Verify engineering readiness                   |
| Verify acceptance criteria coverage            |
| Verify evidence freshness                      |
| Identify remaining blockers                    |
+------------------------+-----------------------+
                         |
                         v
+------------------------------------------------+
|               COMPLETE & DELIVER               |
|                                                |
| Generate complete engineering ZIP              |
| Generate QA checklist                          |
| Generate engineering summary                   |
| Generate GitHub PR description                 |
| Verify package integrity                       |
+------------------------+-----------------------+
                         |
             +-----------+-----------+
             |                       |
             v                       v
+------------------------+  +------------------------+
|        GITHUB          |  |        CLICKUP         |
|                        |  |                        |
| PR information         |  | Engineering ZIP        |
| Revision references    |  | Evidence links         |
| Validation artifacts   |  | Completion summary     |
| Engineering evidence   |  | Custom field updates   |
|                        |  | QA-ready status        |
+------------+-----------+  +-----------+------------+
             |                          |
             +------------+-------------+
                          |
                          v
+------------------------------------------------+
|               FORGE DELIVERY RECEIPT           |
|                                                |
| Confirm successful delivery                    |
| Preserve artifact checksums                    |
| Preserve external references                   |
| Preserve engineering revision                  |
+------------------------+-----------------------+
                         |
                         v
+------------------------------------------------+
|             AUTHORIZED QA / REVIEW             |
|                                                |
| Complete, traceable engineering deliverable    |
| No unnecessary reconstruction of prior work    |
+------------------------------------------------+
```

The developer should be able to move on to their next assignment after successful engineering delivery, subject to legitimate review feedback.

The receiving QA engineer should have the information necessary to perform applicable verification without repeatedly contacting the original developer.

The Product Owner should be able to understand engineering readiness without manually chasing developers for evidence.

---

# 60. Final directive

Forge exists to make engineering easier.

It should eliminate unnecessary work, not redistribute it.

It should consolidate engineering information, not create another disconnected source of truth.

It should identify problems before they become someone else's problems.

It should allow developers to focus on engineering rather than administration, repetitive validation, unnecessary meetings, repeated clarification, manual evidence collection, and manual project management updates.

Forge should ultimately become the place where an engineering requirement enters, engineering work happens, and a complete engineering deliverable exits.

Build toward that vision.

Do not build complexity for the sake of complexity.

Do not build features simply because they are technically interesting.

Do not make developers repeatedly enter information that Forge already possesses.

Do not make developers manually assemble evidence that Forge already generated.

Do not make developers manually update external systems when authorized, reliable automation can complete the same work.

Build capabilities that give developers their time back.

**FORGE**

**ENGINEERING WORKBENCH**

**ONE APPLICATION.**

**ONE ENGINEERING CONTEXT.**

**ONE COMPLETE DELIVERABLE.**

**ONE AND DONE.**
