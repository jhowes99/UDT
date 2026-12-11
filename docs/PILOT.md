# Try Forge

This is a short way to try Forge on one piece of work. It is optional. You can keep editing in Ignition Designer and only use Forge to check a file you already have.

## Start

Install Docker Desktop, open a terminal in this folder, and run `.\start.ps1`. Forge opens at http://127.0.0.1:8420. The sandbox gateway is http://127.0.0.1:18088. The first start takes a few minutes.

The sandbox API key is created once, in the gateway web page. Until it exists, editing and export still work. Verify & build skips the sandbox until the key is there. The steps are in the README, under "One-time step: the sandbox API key"; `.\sandbox\Grant-SandboxApiKey.ps1 -Apply` does the permission step.

## One pass

1. Open Forge. It loads the data center library, or use Import to open a UDT export you already made in Designer.
2. Click **Evidence**, then search for a name such as `UPS`. A hit means that definition is already in the file you opened. A miss means it is not in this file. It does not mean Central has nothing like it.
3. In **Verify & build**, click **Save baseline**. That writes a snapshot on this PC. Later edits do not change it.
4. Change a UDT, or import a changed file.
5. Click **Run checks**. The result is one of: Not verified, Validation failed, Review required, Locally verified, or Ready for QA. Ready for QA means the local checks and the evidence package are ready for the existing QA process. It does not mean QA has passed, and it is not a release approval.
6. Click **Download evidence**. The zip stays on this PC. Attach it to a pull request yourself if the team wants it there. Forge does not push.
7. Optional: before you open the pull request, run `python -m dcstudio.cli review --base origin/main`. It shows what the **udt-review** check will say on the pull request: errors, release findings, and every changed field.

Evidence and snapshots are under `work\`, which git does not track. They are still there after you restart Forge.

## What a result means

- **Validation failed.** A check that Ignition needs, such as a missing parent or a bad data type, did not pass.
- **Review required.** Something is unsigned, unapproved, skipped, or only a warning. Unknown is not the same as failed.
- **Locally verified.** The checks that ran passed, including the sandbox import when it ran.
- **Ready for QA.** The local package and evidence are ready to hand to the existing QA process.

A check that did not run is marked skipped, untested, or unsupported. It is not marked passed.

## After you try it

Useful notes for the next pass, if you want to send them: did it save time, what was useful, what was confusing, and what would stop you using it again. There is no survey in the app.
