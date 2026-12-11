# Forge — Engineering Workbench

> **Forge was called Forge.** The product name changed; the folder, the Python package `dcstudio`, the Docker project and container names, the `STUDIO_*` settings in `.env` and the older `DCSTUDIO_*` settings keep their old names so nothing you have stops working. See [docs/MIGRATION.md](docs/MIGRATION.md). Screenshots taken before the rename still show the old name.

**Build, check, and share Ignition UDTs for data center equipment, on your own PC, without guessing.**

Forge is a web page that runs on your computer. You use it to make the Ignition data types (UDTs) for UPSs, PDUs, chillers, CRAHs, and the rest of a data center. Before anything leaves your PC, Forge checks every UDT against the Ignition rules, imports it into a private test copy of Ignition (the **sandbox**), and shows you whether Ignition accepted it.

![Forge main window](docs/images/studio-main.png)

> **Who this is for.** Ignition developers and controls engineers. You do not need to know Python or Docker to use it. If you want to change the code, read [docs/DEVELOPER.md](docs/DEVELOPER.md) after this page. The original build directive, and a short record of what is done, is [docs/UDT Studio.md](docs/UDT%20Studio.md).

---

## What it saves you

Each feature replaces something you do by hand today, in Designer, a spreadsheet or a diff tool, or something you skip because it takes too long.

| Job | What Forge does | What you skip |
|---|---|---|
| Open and inspect | Reads a tag export, a gateway backup (`.gwbk`), a pull from the sandbox, or a Sparkplug B birth from one **Import** dialog. Shows inherited members and parameters resolved. | Restoring a backup into a gateway, and clicking down each parent type in Designer to find where a value comes from. |
| Make the repeat work | A child UDT from an approved definition, a tag per device from a spreadsheet row, a read-only faceplate per equipment class. | Typing each instance and its parameters in the Tag Browser, and drawing the same faceplate again. |
| Fill addresses | Reads a register map (PDF, scan or screenshot) or an SNMP MIB. Every address keeps its source and who signed it off. | Copying registers by hand, then asking later who typed one and from which page. |
| Prove it works | **Verify & build** imports every UDT into the sandbox and reads it back. **Prove addresses** reads each Modbus and BACnet address from a simulator, also through OPC UA. Fault checks show a dead device is noticed. | Finding a wrong register or a Bad quality tag on site, and borrowing a test PLC to check a map. |
| Hand it off | Native Ignition JSON, a faceplate zip, and an evidence package for every build, failed ones too. | Screenshots for the pull request, and working out from memory what you tested. |
| Check a release | The **Test bench** runs every check on all 74 UDTs and keeps the history. **Release checks** compare two exports field by field, check a points list against the UDTs, and flag test devices, unused UDTs and users left in a backup. | Diffing tag JSON by eye, and ticking a points list line by line before Copia. |
| Get new people going | 19 lessons, quizzes and guided tours on the real library. | Walking each new developer through UDTs yourself. |

It also catches Ignition traps that otherwise cost a debugging session:

| Trap | What happens | What Forge does |
|---|---|---|
| A `{Param}` in an OPC item path, typed as text | The tag reads Bad quality and nothing says why. | Writes a parameter binding, and fixes it on import. |
| An alarm setpoint bound as a parameter | Ignition drops the alarm. | Writes an Expression binding. |
| A Float4 UDT parameter | It comes back as Integer. | Library limits are String parameters. |
| A UDT nested inside itself | The import fails. | `nested-self` blocks the build first. |
| A memory tag named like a device point | `CB1_Closed` never changes, and looks fine. | `memory-device-point` warns. |

**When to open it.** When the job is repetitive or risky: a new equipment type, more than a few instances, a register map to apply, two revisions to compare, or a release to check. For a one-line change Designer is faster, so use Designer.

**How much time it saves has not been measured yet.** The [try-it guide](docs/PILOT.md) asks for that after one pass.

---

## Where this copy stands

Read this before the how-to. It is the state of this folder, not a wish list.

**What you can do today.** Edit UDTs, import a tag export or a gateway backup, fill addresses from a register map or an SNMP MIB, sign those addresses off, add standard alarms and history, make instance tags from a spreadsheet, export Ignition JSON, and generate read-only Perspective faceplates. **Verify & build** imports the UDTs into the sandbox and reads them back. **Prove addresses** does that for Modbus and BACnet UDTs, against simulators whose values are labeled DEMONSTRATION. It can also serve the same points from an OPC UA simulator, and run Modbus fault checks.

**What has been shown on the sandbox.** On 2026-12-07 the current library (with a tooltip on each member, a readable name on each equipment class, and a monitoring faceplate contract per class, see [library/README.md](library/README.md)) imported into Ignition 8.3.6 and came back with 0 differences across all 74 UDTs. All 18 Modbus UDTs read 296 of 296 demonstration addresses as Good, and all 18 class faceplates imported and read back unchanged. With the simulator stopped, no UPS point read Good. On 2026-12-09 all 10 BACnet UDTs read 138 of 138 demonstration points as Good from a BACnet/IP simulator, all 28 Modbus and BACnet UDTs read 434 of 434 through an OPC UA simulator, the Modbus UDTs still read 296 of 296, and the Modbus fault checks passed on all 18 Modbus UDTs (90 of 90 scenarios, each followed by recovery). A Test bench page shows every UDT against every one of these checks, runs them, and keeps each result. A Learn page teaches UDTs on the real library, with guided tours of the screens. A Release checks page looks at an export or a gateway backup before it goes to Copia. On 2026-12-11 the whole Test bench ran on the sandbox (`tools/sandbox_proof.py`) and passed all 151 checks: Verify & build on all 76 UDTs, faceplates, 28 of 28 simulator proofs, 28 of 28 OPC UA proofs and 18 of 18 Modbus fault checks. 303 automated tests pass. Verify & build writes a local evidence package and can save a baseline snapshot. Neither is pushed. A short try-it is in [docs/PILOT.md](docs/PILOT.md).

**What "production ready" means here.** Forge will not call a UDT production-ready until a person has approved its equipment definition and signed off its addresses. Nobody has done that yet, so the library is **ready for test**, not production-ready.

**What is not built.** A symbol library, a topology editor, a live SNMP simulator, a live Central connection, and any command that applies or rolls back changes on a real gateway. The sandbox Ignition has a BACnet driver and no SNMP driver, so an SNMP address can be recorded from a MIB file and still cannot be read live here. Faceplates are proven in the sandbox. Putting them on a production gateway is a person's decision.

**Where the commits are.** This folder's branch is `main`, and it tracks `https://github.com/jhowes99/UDT.git`. A commit, including one made from the **Changes** button, is saved on the branch that is checked out. Today that is `main`. A commit does not create a new branch, and Forge never pushes. Testers clone that GitHub repository. `git push` is a separate step a person runs.

---

## Contents

- [What it saves you](#what-it-saves-you)
- [Where this copy stands](#where-this-copy-stands)
1. [The 30-second picture](#1-the-30-second-picture)
2. [Start it in 5 minutes](#2-start-it-in-5-minutes)
3. [One-time step: the sandbox API key](#3-one-time-step-the-sandbox-api-key)
4. [Using Forge, screen by screen](#4-using-forge-screen-by-screen)
5. [The sandbox is your most up-to-date gateway](#5-the-sandbox-is-your-most-up-to-date-gateway)
6. [The daily routine](#6-the-daily-routine)
7. [Docker, explained from zero](#7-docker-explained-from-zero)
8. [How to share this with your team](#8-how-to-share-this-with-your-team)
- [A short try-it guide](docs/PILOT.md)
- [What is finished and what is not](docs/IMPLEMENTATION.md)
- [Getting Central data in](docs/CENTRAL.md)
- [Forge and ClickUp (proposal)](docs/CLICKUP.md)
- [Taking over or adding to Forge](docs/HANDOFF.md), with [security boundaries](docs/SECURITY.md), [known limitations](docs/KNOWN_LIMITATIONS.md) and the [changelog](CHANGELOG.md)
- [Leadership materials](docs/reference/README.md): the "One and Done" overview and the operating model diagram
9. [Safety rules built into Forge](#9-safety-rules-built-into-forge)
10. [Troubleshooting](#10-troubleshooting)
11. [Where everything lives](#11-where-everything-lives)
12. [Glossary](#12-glossary)

---

## 1. The 30-second picture

These run on your PC, all inside Docker:

| Piece | What it is | Where you see it |
|---|---|---|
| **Forge** | The editor web page. Reads, edits, checks, and saves UDTs. | http://127.0.0.1:8420 |
| **Sandbox gateway** | A real Ignition 8.3.6 gateway in trial mode. Forge imports UDTs here to prove Ignition accepts them. | http://127.0.0.1:18088 |
| **Simulators** | Pretend Modbus TCP, BACnet/IP and OPC UA devices that return labeled demonstration values, so you can see addresses read **Good** without real hardware. The Modbus one can also misbehave on purpose. | Only the sandbox can reach them |

```mermaid
flowchart LR
    you([You, in a browser]) -->|127.0.0.1:8420| studio[Forge]
    studio -->|imports and reads back UDTs| sandbox[(Sandbox<br/>Ignition 8.3.6)]
    sandbox -->|Modbus TCP, BACnet/IP, OPC UA| sim[Simulators<br/>DEMONSTRATION values]
    studio <-->|saves, commits| repo[(This folder<br/>git repository)]
    repo <-->|git push / pull<br/>when you choose| gh[(Private GitHub)]
    you -.->|127.0.0.1:18088<br/>gateway web page, Designer| sandbox
```

Everything listens on **127.0.0.1 only**. Nobody else on the network can open your Forge or your sandbox.

---

## 2. Start it in 5 minutes

### What you need, once

| Install | Why | Where |
|---|---|---|
| **Docker Desktop** | Runs Forge, the sandbox, and the simulators | https://www.docker.com/products/docker-desktop/ |
| **Git** | Gets the code and shares changes | https://git-scm.com/download/win |

After installing Docker Desktop, open it once and wait until the bottom-left corner says **Engine running**.

### Start

Open **PowerShell** in this folder (in File Explorer: click the address bar, type `powershell`, press Enter) and run:

```powershell
.\start.ps1
```

If Windows says scripts are disabled, run this once and try again:

```powershell
Set-ExecutionPolicy -Scope CurrentUser RemoteSigned
```

What `start.ps1` does, in order:

1. Checks Docker is running, and tells you if it is not.
2. Makes your private settings file `.env` from `.env.example` (first run only).
3. Makes a random admin password for the sandbox in `sandbox\secrets\` (first run only).
4. Builds and starts everything. **The first run downloads Ignition and takes a few minutes.** Later starts take seconds.
5. Waits until the sandbox says `RUNNING`.
6. Opens Forge in your browser.

### Stop

```powershell
.\start.ps1 -Stop
```

Your work, the sandbox, and its settings are all kept. `.\start.ps1` brings everything back.

> **Without Docker** (optional). Forge itself only needs Python 3.12: `python -m dcstudio.server`. Then the sandbox and simulator need `docker compose -f sandbox/docker-compose.yml up -d`, and reading PDFs needs `docker build -t dcstudio-ocr ocr`.

---

## 3. One-time step: the sandbox API key

Forge talks to the sandbox with an API key. Ignition 8.3 only lets a person create one in the gateway web page, so this step is manual. It takes about five minutes, once per PC. **Until you do it Forge still works**: you can edit, check, and export. Only the sandbox checks are skipped.

1. Open http://127.0.0.1:18088 and sign in as `admin`. The password is in `sandbox\secrets\gateway-admin-password`.
2. Go to **Platform > Security > API Keys > Create API Key**. Choose **Basic Token**. Untick **Require secure connections** (the sandbox is plain HTTP on your own PC).
3. Copy the key it shows (it is shown **once**) into a new file: `sandbox\secrets\gateway-api-token`.
4. Give the key permission to read and write tags. In PowerShell in this folder, run `.\sandbox\Grant-SandboxApiKey.ps1` to see what it will change, then `.\sandbox\Grant-SandboxApiKey.ps1 -Apply`. It adds a `StudioApi` security level, grants it to the key, and restarts the sandbox (about a minute). Details: [sandbox/README.md](sandbox/README.md#api-key).

Check it worked: in Forge, open **Import > Pull UDTs from a gateway on this PC > Find providers**. You should see `default`.

---

## 4. Using Forge, screen by screen

### The main window

| Area | What it does |
|---|---|
| **Left: UDT definitions** | Every UDT, grouped by folder. **Imported types** are ones you brought in; **Data center library** is the built-in set of 74. Type in the filter box to find one. Up and Down arrows move through the list. |
| **Middle: members** | The tags inside the selected UDT. Change name, data type, value source, address, units, and read-only right in the table. Inherited members show where they come from. Tick **Show inherited members** to see the whole UDT. |
| **Right: Parameters** | The UDT's parameters (`{DeviceName}`, address parameters like `{Addr_Input_VoltageL1}`). |
| **Right: Validation** | Problems with this UDT, each with **Why it matters** and **How to fix**. Only shown here, never as scary counters on the screen. |
| **Right: Equipment match** | Whether this UDT matches an approved equipment definition. Only an exact match to an *approved* definition can be called production-ready. |
| **Bottom: Native JSON** | The exact Ignition JSON for this UDT. **Copy** puts it on your clipboard. |
| **Bottom: Log** | What just happened, in plain words. |

Keys: **Ctrl+K** jump to any UDT or run any command, **Ctrl+S** save, **Ctrl+Z / Ctrl+Y** undo and redo, **Ctrl+Enter** verify and build.

Your edits are saved automatically every two minutes. A fresh start saves to `work\datacenter-all.edited.json`. If you already have a working copy, set `STUDIO_SAVE` in `.env` to that file. The file you started from is never overwritten.

### The top bar

| Button | What it does |
|---|---|
| **Go to** (Ctrl+K) | Search box for UDTs and every command. |
| **Import** | One window for every way in: drop or choose a UDT export (`.json`), a gateway backup (`.gwbk`), or a PDF/scan/screenshot of a register map; open a file from the library; **Pull UDTs from a gateway on this PC**; or make an **MQTT UDT from a Sparkplug birth message**. Choose **Merge in** or **Replace all** there. You can also drag files anywhere onto the page. |
| **Verify & build** | Runs every check, proves the UDTs in the sandbox, and writes files ready for the Designer. |
| **☰** (far right) | **Save**, **Undo / Redo** (the last 100 edits), **Changes**, **Export**, **Evidence**, **Graph**, and **How it works**. |

**Changes** shows what changed, member by member, compared with: the file you started from, your last save, the last commit, or **a gateway on this PC** (drift). **Commit** writes a local git commit on the branch that is checked out. It does not push, and it does not switch branches.

**Export** downloads Ignition JSON for **this UDT** or **everything**, or **Perspective faceplates** (a project zip).

### Around the members table

**+ New child UDT** makes a UDT that inherits everything from this one. Use it for one UDT per OEM model, for example `UPS_Modbus` > `UPS_Modbus_Eaton9PX`.

**Tools** holds the rest. It only lists what fits the selected UDT:

| Tool | When you see it | What it does |
|---|---|---|
| **Device addresses** | Protocol UDTs (`_Modbus`, `_SNMP`, `_BACnet`) | Fill each address from the manufacturer's document, record which document, and have a person sign it off. See below. |
| **Prove addresses (simulator)** | `_Modbus` and `_BACnet` UDTs | Imports the UDT into the sandbox, points it at the Modbus or BACnet simulator, and shows every address reading **Good** with the expected demonstration value. **Run through OPC UA** serves the same points from the OPC UA simulator instead, to prove the `OPCServer` parameter works with a server other than Ignition's own. For `_Modbus` UDTs, **Run the fault checks** makes the simulator misbehave on purpose (an exception, no answer, slow answers, a dropped connection) and checks every member goes Bad, `CommOK` goes false, and both come back. **Leave the simulator in** keeps a fault on, so you can look at a faceplate in that state. SNMP UDTs have no live proof in this sandbox. |
| **Add standard alarms & history** | UDTs with a standard | Adds the alarms and tag history your site standard says this equipment should have (from `library/standards`). One undo removes it. |
| **Make tags from a device list** | Always | Download a spreadsheet template, fill one row per device, upload it, and get Ignition tag JSON for every instance. It can also prove them in the sandbox. |

The right column has three tabs: **Parameters**, **Issues** (what the checks found, why it matters, and how to fix it; the badge counts them), and **Equipment** (how this UDT compares with the approved equipment definitions). The reasons in the yellow "Not ready" line open the matching tab.

The strip along the bottom shows the newest log line. **Native JSON** and **Log** open above it; click again to fold them away.

### Device addresses: where every address comes from

Addresses are never guessed. Each one records the document it came from and the person who checked it.

```mermaid
flowchart LR
    doc[Manufacturer document<br/>register map PDF, scan, or MIB] --> read{Read it}
    read -->|PDF / scan / screenshot| ocr[OCR on this PC]
    read -->|SNMP MIB file| mib[MIB reader]
    ocr --> pick[You pick a value per point]
    mib --> pick
    pick --> save[Save values with their source<br/>file, SHA-256, page, line]
    save --> sign[A named person signs off]
    sign --> ok([Signed off])
    save -.->|value changed later| changed([Changed: sign again])
```

In the **Device addresses** window:

- **Read a register map (PDF, scan, screenshot)** reads the document on your PC (nothing is uploaded) and lists every address it finds. Each row gets a pick list; nothing is filled in for you.
- **Load MIB files (SNMP)** reads the vendor's MIB files and suggests an OID for each point, with the object name, units, and warnings, for example "table column: row 1 is a guess" or "this returns a number code, not true or false". Load the vendor's root MIB too if the main one imports it.
- **Where do I get the map or MIB?** lists official download links for APC/Schneider, Eaton, Vertiv, ABB, Mitsubishi, Riello, Socomec, CyberPower, Delta, Huawei, and Toshiba (from `library/oem/ups.sources.json`). Links only; you download each file under the vendor's terms.
- **Save values with their source**, then tick rows, type your name, tick the confirmation, and **Sign off ticked addresses**.

If a value changes after sign-off, Forge marks it **Changed** and it needs a new sign-off.

### Verify & build

Runs five checks and writes a dated folder under `work\builds\`:

| Check | Passes when |
|---|---|
| **Structure** | Every parent and nested UDT is present and nothing inherits in a loop. |
| **Ignition 8.3 rules** | Data types, value sources, parameters, write access, history, and alarms are valid. |
| **Device addresses** | Every address is filled in and signed off. |
| **Equipment match** | Every UDT matches an approved equipment definition exactly. |
| **Sandbox** | Ignition imported the UDTs and gave them back unchanged. |

The result is one of three: **not ready**, **ready for test** (Forge checks and sandbox pass), or **production ready** (everything passes, including signed-off addresses and approved equipment). The UDT file is in the build folder, ready for **Designer > Tag Browser > UDT Definitions > right-click > Import Tags**.

### Perspective faceplates

**Export > Perspective faceplates** makes one read-only view per equipment class (UPS, PDU, CRAH, and the rest) and downloads `StudioFaceplates.zip`. Each view takes one parameter, `tagPath`, the path of a UDT instance, and reads every member relative to it, so one UPS view works for every UPS, whatever the protocol. The same click imports the views into the sandbox, reads them back, and gives you a live preview link.

![Live UPS faceplate in the sandbox](docs/images/faceplate-ups-live.png)

*The UPS faceplate in the sandbox, reading the Modbus simulator. Every value is demonstration data.*

To use them on a gateway: gateway web page > **Projects > Import**, pick the zip. The project is marked **inheritable**, so your real projects can inherit the faceplates instead of copying them.

### Learn: lessons and guided tours

New to UDTs? Open the ☰ menu, **Learn**, or go to http://127.0.0.1:8420/learn.html. It is written for engineers who have not built Ignition UDTs before, and for handing knowledge on.

- **19 short lessons in five parts:** UDT basics, parameters and addressing, alarms, history and standards, proving it works, and mistakes found in real releases. Each takes about 3 to 6 minutes.
- **Every lesson shows the idea on the real library.** For example, the UPS family tree, UPS_Modbus's parameters, the binding JSON of one member, and what the standard would add to UPS (worked out on a copy, so nothing changes). The proving lessons show the newest test bench result for UPS_Modbus and can run that check on the sandbox.
- **Watch out** boxes list the common mistakes, including the Ignition behaviours already proven in the sandbox.
- **Check yourself:** one or two questions per lesson, with the reason for the right answer. Answering them all marks the lesson done. Progress is kept in your browser only.
- **Guided tours** dim the screen and outline one part of it at a time, with a short explanation: the editor screen (14 steps), parameters and addresses (5 steps), and the test bench (6 steps). Use Next, Back, the arrow keys, or Esc. A lesson's **Try it yourself** button starts the right tour at the right step.
- A **glossary** of the words used.

### Test bench

Open it from the ☰ menu, **Test bench**, or go to http://127.0.0.1:8420/test.html. It shows the whole picture on one page, so anyone can see what has been proven and run the checks themselves.

- **Along the top:** Forge (which file it checks, and whether it has unsaved edits), the sandbox gateway (state and trial time left), and each simulator. A simulator's health is what the sandbox reports for Forge's own device or connection to it. Each card also shows how many DEMONSTRATION points the simulator is serving, which UDT loaded them, and any Modbus fault that is on.
- **Totals:** how many UDTs pass each check, how many fail, and how many have not been run.
- **Whole library:** Verify & build for every UDT at once, and the faceplates.
- **The grid:** one row per UDT and one column per check: Verify & build, Simulator (Modbus or BACnet), Through OPC UA, and Modbus faults. A check that does not apply shows n/a. Each cell shows its newest result and when it ran. "was Pass" means the run before it passed, and "fixed" means the one before it did not.
- **Running checks:** use **Run row**, **Run** in a column heading, or **Run every check shown**. Filter the rows first by name, protocol or result. Checks run one at a time on Forge, so you can close the page and come back. **Stop** empties the queue, and the check that is running finishes first. While the test bench is running, Forge's own simulator, fault, Verify & build and faceplate buttons wait for it.
- **Click a cell** for the detail: every point with its address, expected value, quality and the value read back; every fault scenario; or every build check. The history of that check for that UDT is underneath, oldest to newest. Click an older run to see it.

Every result is kept in `work/testbench/` on this PC and is never committed. A pass says the sandbox behaved with DEMONSTRATION data. It approves nothing and signs off no address.

### Release checks

Open it from the ☰ menu, **Release checks**, or go to http://127.0.0.1:8420/release.html. It looks at an export or a gateway backup the way a reviewer would, before the release goes to Copia. It reads files only and contacts no gateway.

- **Load a release into A, and another into B to compare.** Pick a Designer tag export (`.json`) or a gateway backup (`.gwbk`), or use the working copy. From a backup Forge opens the UDTs, the tags, the device connections and the user names with their roles. It never reads password fields. Files are held in Forge's memory only, until you press Clear or Forge restarts.
- **Clean release:** UDTs no instance uses, device connections that no tag names or that look like simulators, every user account (a site artifact should carry only the agreed admin), secret-looking values, and the release checks below.
- **Points list:** a vendor points list (Excel or CSV, any sheet) against one UDT, point by point: register, data type, and points the vendor marks as not available (such as `E`). Pick the columns if the guess is wrong, and set an offset for a list that counts from 1. Download the check table as CSV for the story.
- **Compare A and B:** every UDT parameter, member source, data type and device address, and every instance parameter, in two releases. Only differences are listed. Names meant to differ can be mapped first, for example `RSB-02=RSB-01`.
- **Alarms:** every alarm in A, or what changed from A (before) to B (after), setting by setting.
- **Parent types:** each UDT's parent data type against a parent type table, including a chain such as `Base > Profile > Device`.

The Issues tab and Verify & build now also flag what these defects looked like in real releases: a UDT that contains an instance of itself (blocking), a memory tag where a device point such as a breaker position should be read, a fixed `Summary_Alert`, a command point saved as 1, a name with a space at the start or end, and a `{[.]...}` reference to a member that does not exist. A pipeline can run the clean check with `python -m dcstudio.cli release check file.gwbk`; it exits 1 when there is something to look at. Every finding is for a person to confirm. Nothing here signs anything off.

### Other tools

| Where | Tool |
|---|---|
| **Equipment** tab (right) | **Review & approve equipment definitions**: a person approves or revokes a definition with their name and reason. Forge never approves anything by itself. |
| **☰ > How it works** | How it works, and links to Inductive Automation and vendor pages. |

---

## 5. The sandbox is your most up-to-date gateway

Think of the sandbox as **the gateway that always has the newest version of your UDTs**. It is a real Ignition 8.3.6 gateway, it is yours alone, and nothing you do there can touch production.

```mermaid
flowchart TB
    subgraph pc [Your PC]
        studio[Forge] -->|Verify & build<br/>Prove addresses<br/>Faceplates| sandbox[(Sandbox gateway<br/>newest UDTs, proven)]
        sandbox -->|Pull UDTs / Changes: compare with gateway<br/>read only| studio
        designer[Ignition Designer] <-->|edit UDTs by hand| sandbox
        studio -->|Commit| repo[(git repository)]
    end
    repo <-->|push / pull| gh[(Private GitHub<br/>the team's shared copy)]
    prod[(Production gateways)] -.->|backup .gwbk or tag export,<br/>taken by hand per your policy| studio
```

Why treat it as the up-to-date gateway:

- **It runs the real thing.** If Ignition 8.3.6 accepts a UDT in the sandbox, it was Ignition that said yes, not a guess.
- **You can build in it with the Designer.** Open the Designer Launcher, add the gateway `http://127.0.0.1:18088`, and sign in as `admin`. Anything you build there can be pulled into Forge.
- **You can pull from it every day.** Forge reads the sandbox's UDTs (read only) and shows exactly what differs from your working copy, member by member.
- **It holds proof.** Faceplates, the simulator device, and verified UDTs live there, so you can open them and look.

### What "pull from the sandbox" does

| Forge action | What it reads | What it changes |
|---|---|---|
| **Changes > Compare with: a gateway on this PC** | The sandbox's UDT definitions | Nothing. It only shows the differences (drift). |
| **Pull UDTs from a gateway on this PC** with **Merge in** | The sandbox's UDT definitions | Adds UDTs you do not have. **It skips UDTs you already have, even if the sandbox version is newer.** |
| **Pull UDTs** with **Replace all** | The sandbox's UDT definitions | Replaces your whole working copy with the sandbox's. One undo brings yours back. |

Forge's own test folder on the sandbox (`_StudioVerify`) is ignored by both. A UDT that exists only on the sandbox is reported, never deleted.

### Getting production's latest into the sandbox

Forge talks to gateways on your own PC, and to the Dev and QA gateways once they are set up (next section); it refuses any other address. To bring in what a production gateway has today:

1. On the production gateway, take a backup (`.gwbk`) or a tag export (`.json`), following your company's information-security policy.
2. Drop the file onto Forge. From a backup it reads only the UDT definitions. The backup itself is not kept, because it holds secrets.
3. **Verify & build** puts those UDTs into the sandbox, where they become your up-to-date baseline.

### Is the daily pull automatic?

**Not yet.** It is one click (or two), done by a person, by design: you look at the differences before you accept them. If you want it scheduled, ask for a "daily drift report" task; it would only ever read.

### The Dev and QA gateways (being set up)

The team's shared Dev and QA gateways hold the most up-to-date UDTs from all of our projects. Forge treats them as **read-only sources**: it pulls from them and compares your work with them, and never writes to them. They are **off** until a person sets them up, and nothing contacts them before that.

| Step | Who | What |
|---|---|---|
| 1. Address | You, once per PC | In `.env`, set `DEV_GATEWAY_URL` and `QA_GATEWAY_URL` to `http://<IP address>:<port>` of each gateway. The IP address, not a host name; a private address only (10.x, 172.16-31.x, 192.168.x). The addresses stay in `.env`, which git ignores. |
| 2. API key | The gateway's owner | On each gateway, create an API key for Forge (as in section 3, on that gateway), and save it to `sandbox\secrets\dev-gateway-api-token` or `qa-gateway-api-token`. Never the sandbox's key. The owner decides the key's security level; the sandbox's config-file workaround (`sandbox/README.md`) is not for shared gateways. Over HTTPS the gateway's certificate must be one this PC trusts (not tried). |
| 3. Restart | You | `.\start.ps1`. `http://127.0.0.1:8420/api/v1/gateways` then shows each gateway as `ready`, `no token` or `refused` (with the reason). It contacts none of them. |

Once a gateway is `ready`, Forge can list its providers, check drift and pull UDTs from it, using its own key. **Verify & build, Prove addresses and the Test bench still use the sandbox.** Pointing them at Dev or QA is the next step, after the keys exist and a first read has been tried. Other people's work is on those gateways, so whatever Forge imports there should be what you meant to import.

Not tried yet: no key exists, so Forge has not read from Dev or QA.

---

## 6. The daily routine

About five minutes a day keeps everyone in step.

```mermaid
sequenceDiagram
    autonumber
    participant You
    participant Git as GitHub (private)
    participant Forge
    participant Sandbox
    You->>Git: git pull (get the team's latest)
    You->>Forge: .\start.ps1
    You->>Forge: Changes > compare with a gateway on this PC
    Forge->>Sandbox: read UDTs (read only)
    Forge-->>You: what differs, member by member
    alt the sandbox has newer work you want
        You->>Forge: Pull UDTs > Replace all (or Merge in for new UDTs only)
    end
    You->>Forge: edit, fill addresses, sign off
    You->>Forge: Verify & build
    Forge->>Sandbox: import and read back
    Forge-->>You: ready for test / production ready
    You->>Forge: Changes > Commit (with a message)
    You->>Git: git push (when your team agrees)
```

As commands:

```powershell
git pull                 # 1. the team's latest
.\start.ps1              # 2. start everything
# 3-8. in Forge: Changes > compare with gateway, pull if needed, edit, Verify & build, Commit
git push                 # 9. share, when agreed
```

---

## 7. Docker, explained from zero

### What Docker is, in one paragraph

Docker runs programs in **containers**: sealed boxes that bring everything the program needs (the right Python, Ignition, Tesseract) so it runs the same on every PC. An **image** is the recipe; a **container** is the running box; a **volume** is a storage drawer that survives when a box is thrown away. **Docker Compose** starts several containers together from one file, here `compose.yaml`.

### The services

```mermaid
flowchart LR
    subgraph host [Your PC]
        browser([Browser])
        folder[(This folder<br/>the repository)]
    end
    subgraph docker [Docker: project dcstudio-sandbox]
        studio["studio<br/>image dcstudio-studio<br/>port 8420"]
        gateway["gateway<br/>image inductiveautomation/ignition:8.3.6<br/>port 8088"]
        sim["sim-modbus, sim-bacnet, sim-opcua<br/>profile: sim<br/>internal only"]
        vol[(volume gw-data)]
    end
    browser -->|127.0.0.1:8420| studio
    browser -->|127.0.0.1:18088| gateway
    studio -->|http://gateway:8088| gateway
    gateway -->|sim-modbus:502<br/>sim-bacnet:47808 UDP<br/>sim-opcua:4840| sim
    studio <-->|mounted at /app| folder
    gateway <--> vol
    sim -.->|reads work/sim, read only| folder
```

| Service | What | Why | Port on your PC | Where its data lives |
|---|---|---|---|---|
| `studio` | The Forge web page, with git and OCR built in | The editor | `127.0.0.1:8420` | This folder, mounted at `/app`. Saves go to `work\`. |
| `gateway` | Ignition 8.3.6 Standard, trial mode | The sandbox | `127.0.0.1:18088` | Docker volume `dcstudio-sandbox_gw-data` |
| `sim-modbus` | Read-only Modbus TCP server, demonstration values, several unit IDs, faults on request | Prove Modbus addresses and fault handling without hardware | none (only the sandbox reaches it) | Reads `work\sim\modbus-registers.json` and `work\sim\modbus-faults.json` |
| `sim-bacnet` | Read-only BACnet/IP device 4194, demonstration values | Prove BACnet object paths without hardware | none (only the sandbox reaches it) | Reads `work\sim\bacnet-objects.json` |
| `sim-opcua` | Read-only OPC UA server, no security, anonymous, demonstration values | Prove a UDT works through a third-party OPC UA server | none (only the sandbox reaches it) | Reads `work\sim\opcua-nodes.json` |

### The files

| File | What it is |
|---|---|
| `compose.yaml` | The whole environment. It includes `sandbox/docker-compose.yml` and adds Forge. |
| `Dockerfile` | Forge image recipe: Python 3.12, git, Tesseract, Poppler. |
| `sandbox/docker-compose.yml` | The sandbox gateway and the simulators. Can be used on its own. |
| `sim/modbus/`, `sim/bacnet/`, `sim/opcua/` | Each simulator's code and image recipe. |
| `ocr/` | The OCR image for running Forge without Docker. |
| `.env.example` → `.env` | Your settings (below). `.env` is never committed. |
| `start.ps1` | Starts and stops everything for you. |

### Your settings: `.env`, line by line

| Line | Meaning | Change it when |
|---|---|---|
| `STUDIO_PORT=8420` | Forge's address is `http://127.0.0.1:8420` | Something else already uses port 8420 |
| `STUDIO_SOURCE=library/udts/datacenter-all.json` | The UDT file Forge opens | You want to start from another file |
| `STUDIO_SAVE=work/datacenter-all.edited.json` | Where your edits are saved (never the same as the source) | You want a separate working copy |
| `GIT_NAME=Your Name` | Name on commits made from **Changes** | Always, the first time |
| `GIT_EMAIL=you@example.com` | Email on those commits | Always, the first time |
| `DEV_GATEWAY_URL=`, `QA_GATEWAY_URL=` | The shared Dev and QA gateways, as `http://<IP>:<port>`. Empty means unused | When the API keys for them exist (section 5) |

After changing `.env`, run `.\start.ps1` again.

### Every command you will need

Run these in PowerShell in this folder.

| I want to... | Command |
|---|---|
| Start everything | `.\start.ps1` |
| Start without the simulators | `.\start.ps1 -NoSim` |
| Stop everything (keeps data) | `.\start.ps1 -Stop` |
| See what is running | `docker compose ps` |
| Watch Forge's log | `docker compose logs -f studio` |
| Watch the sandbox's log | `docker compose logs -f gateway` |
| Restart Forge (after changing code) | `docker compose restart studio` |
| Get the newest version | `git pull` then `.\start.ps1` |
| Rebuild Forge image from scratch | `docker compose build --no-cache studio` then `.\start.ps1` |
| Empty the sandbox's tags | `.\sandbox\Reset-SandboxTags.ps1` |
| Restart the sandbox's 2-hour trial | See below |
| Remove everything, **including the sandbox and its API key** | `docker compose --profile sim down -v` |
| Also delete the images | `docker image rm dcstudio-studio dcstudio-sandbox-sim-modbus dcstudio-sandbox-sim-bacnet dcstudio-sandbox-sim-opcua` |

**The trial.** The sandbox runs Ignition's free trial, which stops device reads and scripts after 2 hours. Tags and UDTs stay. Forge restarts the trial for you whenever it proves addresses or faceplates. To restart it by hand, use the banner on the gateway web page, or:

```powershell
$t = Get-Content sandbox\secrets\gateway-api-token
Invoke-RestMethod -Method Post http://127.0.0.1:18088/data/api/v1/trial -Headers @{ 'X-Ignition-API-Token' = $t } -ContentType 'application/json' -Body '{}'
```

Restarting the container does **not** reset the trial.

### What survives what

| Action | Your saves (`work\`) | Commits | Sandbox UDTs, projects, API key | Images |
|---|---|---|---|---|
| `.\start.ps1 -Stop` | kept | kept | kept | kept |
| PC restart | kept | kept | kept | kept |
| `docker compose down` | kept | kept | kept | kept |
| `docker compose down -v` | kept | kept | **deleted** | kept |
| Delete this folder | **deleted** | only what you pushed | kept | kept |

---

## 8. How to share this with your team

Follow your company's information-security policy first: what may go on GitHub, and whether the repository must be private. This project keeps every secret out of git: `.env`, `sandbox/secrets/`, `work/`, and `*.gwbk` are all ignored.

### Option A: a private GitHub repository (recommended)

**This folder already has a remote:** `https://github.com/jhowes99/UDT.git`. Do not add a second `origin`. Follow your company's information-security policy before you push, and keep the repository private if that policy says so.

**You, to publish the commits that are waiting on this PC:**

1. The push is refused with `refusing to allow an OAuth App to create or update workflow` until the GitHub login may update Actions files. Sign in again and allow the **workflow** permission. GitHub requires that permission because `.github/workflows/tests.yml` is in the new commits.
2. In PowerShell in this folder:
   ```powershell
   git push origin main
   ```
3. On GitHub: **Settings > Collaborators** and invite your teammates.

**Only if this remote is the wrong place,** create a new **private** repository on GitHub, leave it empty (do not add a README), then point this folder at it and push:

```powershell
git remote set-url origin https://github.com/YOUR-ORG/your-new-repo.git
git push -u origin main
```

**Each teammate, once:**

1. Install Docker Desktop and Git (see [section 2](#2-start-it-in-5-minutes)).
2. Get the code:
   ```powershell
   git clone https://github.com/jhowes99/UDT.git
   cd UDT
   .\start.ps1
   ```
3. Do the [one-time API key step](#3-one-time-step-the-sandbox-api-key) on their own sandbox.
4. Put their name and email in `.env`.

**Everyone, every day:** `git pull` before starting, commit from Forge's **Changes** window (that commit stays local, on the current branch), and `git push` when the team agrees. Every push runs the tests on GitHub.

```mermaid
flowchart LR
    you[Your PC<br/>studio + sandbox] -->|git push| gh[(Private GitHub)]
    gh -->|git clone / pull| t1[Teammate PC<br/>own Forge + own sandbox]
    gh -->|git clone / pull| t2[Teammate PC<br/>own Forge + own sandbox]
    gh -->|every push| ci[Tests run on GitHub]
```

What is shared and what is not:

| Shared through git | Stays on each PC |
|---|---|
| Code, the UDT library, standards, equipment definitions and approvals, address sign-offs, OEM source links, docs | `.env`, sandbox passwords and API keys, `work\` (saves, builds, imports), the sandbox gateway itself |

Each person has **their own sandbox**. The team's single source of truth is the repository; each sandbox is that person's up-to-date proving ground.

### Pull requests: the udt-review check

When a pull request changes a tag export, GitHub runs **udt-review** (`.github/workflows/udt-review.yml`). Its job summary shows, per file, pass, look at or fail, then the errors, the release findings, and every changed parameter, member and address, base branch against this branch. The same results are in the `udt-review` artifact as CSV. It fails on a validation error, a blocking issue or a secret. It reads files only, so it does not replace the sandbox: attach the evidence package from Verify & build, as the pull request template asks.

To run it before you push:

```powershell
python -m dcstudio.cli review --base origin/main
```

On GitHub Enterprise Server, the workflow's comments list the two settings to change (runner label and artifact action).

### Option B: a zip file

For someone without GitHub access:

```powershell
git archive -o forge.zip HEAD
```

This zips the last commit only, so secrets and `work\` are never included. They unzip it, install Docker Desktop, and run `.\start.ps1`.

---

## 9. Safety rules built into Forge

These are enforced in code and covered by tests, not just written down.

- **Nothing leaves your PC, except to Dev and QA once set up.** Forge and the sandbox listen on 127.0.0.1 only. Forge contacts only the sandbox on this PC, and the Dev and QA gateways named in `.env` by a private IP address, each with its own API key. It refuses any other address.
- **No invented addresses.** Device addresses come from the manufacturer's document and record which one. OCR and MIB results are suggestions a person picks.
- **A person signs.** Addresses need a named sign-off. Equipment definitions are approved only by a person, with a reason. Forge never approves anything.
- **Production-ready is earned.** Only UDTs that pass every check, with signed addresses and an exact match to an approved definition, are called production-ready.
- **Read-only by default.** Faceplates never write. Pull and drift only read. Nothing is deleted from a gateway automatically.
- **No secrets in files you share.** From a backup (`.gwbk`) only the UDT definitions are kept, never the backup. Deployment packages made with the command line refuse secret-looking values. `.env` and `sandbox/secrets/` are never committed.
- **Demonstration data is labeled.** Simulator values are marked DEMONSTRATION everywhere they appear.

---

## 10. Troubleshooting

| What you see | Why | Fix |
|---|---|---|
| `Docker is not running` | Docker Desktop is closed or starting | Open Docker Desktop and wait for **Engine running**. |
| `port is already allocated` / `Only one usage of each socket address` | Another program uses 8420 or 18088 | Change `STUDIO_PORT` in `.env`, or close the other program (another copy of Forge started with `python -m dcstudio.server`, for example). |
| Sandbox checks say **skipped** / `No API token` | The one-time API key step is not done | [Section 3](#3-one-time-step-the-sandbox-api-key). |
| `HTTP 403` from the sandbox | The key has no tag permission | Step 4 of section 3. |
| Addresses read **Bad** in the simulator proof, or scripts stop | The 2-hour trial ran out | Run the proof again (it restarts the trial), or reset it by hand (section 7). |
| `Sandbox not reachable` | The sandbox is still starting (1-2 minutes after start) | Wait, then `docker compose ps` should show `gateway` as `healthy`. |
| The simulator proof says no device, or every value is `Uncertain_InitialValue` | A simulator is not running | `.\start.ps1` (without `-NoSim`), then `docker compose ps` should list `sim-modbus`, `sim-bacnet` and `sim-opcua`. |
| Values stay **Bad** after the fault checks | A fault was left on with **Leave the simulator in** | Pick **Normal** and **Apply**, or delete `work\sim\modbus-faults.json`. |
| Faceplate preview shows blank values | No simulator instance yet | Run **Prove addresses (simulator)** on a `_Modbus` UDT first. |
| `Pull UDTs` did not bring in a changed UDT | **Merge in** skips UDTs you already have | Use **Replace all**, or look at **Changes > compare with gateway** first. |
| Reading a PDF finds no addresses | The page is not a register table, or the scan is poor | Try a clearer scan or the vendor's PDF with a text layer. Type the value and the document name by hand. |
| `Refusing http://...` | Forge only talks to gateways on this PC | Take a backup or export on that gateway and drop the file onto Forge. |
| `refusing to allow an OAuth App to create or update workflow` | The GitHub login cannot change Actions files | Allow the **workflow** permission for that login, then `git push origin main`. See [section 8](#8-how-to-share-this-with-your-team). |
| A commit showed up on `main` | **Changes > Commit**, and a commit from this chat, write to the branch that is checked out. This folder is on `main`. | Check out another branch before you commit if the work should not be on `main`. A commit does not make a branch by itself. |
| Everything is weird | | `.\start.ps1 -Stop`, then `.\start.ps1`. Your work is kept. |

---

## 11. Where everything lives

```text
UDT/
├─ README.md                  this page
├─ CLAUDE.md                  one-page briefing for AI agents (Claude reads it automatically)
├─ AGENTS.md                  rules every AI agent must follow
├─ ARCHITECTURE.md            short picture of the code
├─ ROADMAP.md                 what is done and what is next
├─ CHANGELOG.md               what changed, version by version
├─ start.ps1                  start / stop everything
├─ compose.yaml               the whole Docker environment
├─ Dockerfile                 Forge image
├─ .env.example               settings template (copy to .env); Dev and QA gateway addresses go in .env
├─ .github/                   CI (tests.yml), the udt-review pull-request check, the pull request template
├─ .claude/                   Claude Code setup: the forge-status skill, and settings that keep it out of .env and secrets
├─ dcstudio/                  Forge's code (Python, standard library only)
│  └─ static/                 the web pages: index.html, graph.html, test.html, learn.html, release.html, css/, js/
├─ library/
│  ├─ udts/                   the 74 data center UDTs (generated by tools/build_udt_library.py)
│  ├─ equipment/              equipment definitions and their approvals
│  ├─ standards/              alarm and history standards per class
│  ├─ oem/                    official UPS register map and MIB links
│  ├─ faceplates/             one monitoring contract per class, plus the synthetic UPS example
│  └─ README.md               what to import, and what is still a draft
├─ sandbox/                   the sandbox gateway (compose file, scripts, secrets/ ignored)
├─ sim/                       the Modbus, BACnet and OPC UA simulators
├─ ocr/                       OCR image for running without Docker
├─ examples/                  synthetic examples (labeled)
├─ tools/                     the library generator, the sandbox API key tool, the sandbox proof run
├─ tests/                     automated tests (no gateway needed)
├─ docs/
│  ├─ reference/              leadership materials kept as written: the One and Done overview and the operating model
│  ├─ HANDOFF.md              for a developer taking over: owners, contribution flow, how-tos, releasing
│  ├─ DEVELOPER.md            how the code works, layer by layer
│  ├─ SECURITY.md             security boundaries in one place
│  ├─ KNOWN_LIMITATIONS.md    what does not work yet
│  ├─ MIGRATION.md            the rename from UDT Studio, and the names kept
│  ├─ BRAND_GUIDELINES.md     naming, icon, colors
│  ├─ PRODUCT_VISION.md       the Forge directive, with FORGE_ASSESSMENT.md and IMPLEMENTATION_TRACKER.md
│  ├─ adr/                    decision records
│  ├─ PILOT.md                a short try-it guide
│  ├─ IMPLEMENTATION.md       what is finished and what is not
│  ├─ CENTRAL.md              getting Central data in
│  ├─ CLICKUP.md              Forge and ClickUp: proposal for POs and customers
│  ├─ REFERENCES.md           links to Ignition and vendor documentation
│  ├─ REQUIREMENTS.md         the original requirements
│  └─ UDT Studio.md           the original directive, with a status section at the top
└─ work/                      your saves, builds, imports, and status/latest.md, the daily status (never committed)
```

---

## 12. Glossary

| Word | Meaning |
|---|---|
| **UDT** | User Defined Type: an Ignition template for a kind of equipment, for example "UPS". |
| **Instance** | One real device made from a UDT, for example "UPS-A1". |
| **Child UDT** | A UDT that inherits everything from a parent and adds or changes a little. `UPS_Modbus` is a child of `UPS`. |
| **Class** | The protocol-free UDT for a kind of equipment, for example `UPS`. Faceplates are made per class. |
| **Address parameter** | A parameter that holds a device address: `Addr_` (Modbus), `Obj_` (BACnet), `Oid_` (SNMP). |
| **Register map / MIB** | The manufacturer's list of addresses (Modbus) or OIDs (SNMP). |
| **Sign-off** | A named person confirming an address matches its document. |
| **Sandbox** | Your private Ignition gateway in Docker, for proving things. Never production. |
| **Drift** | Differences between a gateway's UDTs and your working copy. |
| **Faceplate** | A small Perspective screen for one device. |
| **Sparkplug B** | An MQTT format; a device's "birth message" lists every value it sends. |

---

*Not affiliated with Inductive Automation. Ignition is a trademark of Inductive Automation. Vendor names belong to their owners. Simulator values are DEMONSTRATION data.*
