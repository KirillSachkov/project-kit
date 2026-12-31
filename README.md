# Project Kit

A local Unix project directory. Python 3.10+ and Git suffice for the core. No daemon or network is needed for local commands. Treat your working registry and both views as private. Install only the executable after checking for an existing command.

```sh
python3 -m unittest
mkdir -p "$HOME/.local/bin"
test ! -e "$HOME/.local/bin/pk" && install -m 755 pk "$HOME/.local/bin/pk"
export PATH="$HOME/.local/bin:$PATH"
mkdir catalog notes
export PK_REGISTRY="$PWD/catalog/projects.json"
pk add notes --path "$PWD/notes" --purpose "Text notes" --alias memo
pk add notes --path "$PWD/notes" --purpose "Text notes" --alias memo --apply
pk list
pk find memo --json
pk show notes --live
pk doctor
pk sync
```

The registry directory must exist and be trusted. The default file is ./projects.json. Pass --registry FILE and optionally --machine NAME before the command. Append --json to any command. Exit 2 means invalid input, collision, drift or unavailable dependency. Validate the reason and state of a match before handing off. Use absolute paths for subdirectories and worktrees. Never resolve a tie by order. Live output includes local Git status, repository links and BB session/environment IDs where available. It omits thread contents and client diagnostics.

## Change data once

Use --remote OWNER/REPO for a checkout with a GitHub origin. Add --board for Task Kit, --bb for BB or --dev for the dev pack. These describe intent. Only explicit connections below affect other tools. For additional fields or corrections edit the project in projects.json and run sync. Keep the ID stable. Optional fields include paths keyed by machine, related IDs, task_options for per-project board overrides, tasks for a narrower routing description, and history to retain an inactive board entry. Set state to paused to suspend work. Use restricted for routing metadata only, never on a board. This flag limits inspection and cannot enforce operating system access controls.

The top-level tasks object supplies board settings, labels and the common rules filename. The optional map object sets columns, local label and a prefix to strip for display. Only the marked table in index.md and the whole tasks.json are generated. Preserve the marker. Never edit generated fields. Review the plan before repeating with --apply. Writers lock the directory and replace individual files atomically. After interruption inspect the diff and rerun sync. If the board or table was edited separately, reconcile it in the source and restore the last matching generated view before retrying. Do not mix writers or switch the registry directory during a run.

Move files separately under the owner's rules. Check reservations and identity first, especially for a local folder without a remote. Use pk move notes /new/path/notes once the old location is vacant. A named machine updates only its override. On macOS an existing mac override takes precedence over the shared path. The shared views use the primary path (mac override when present). Set view_machine in the registry to choose another primary. A different machine can query its override. Only attach tracker rules on the machine matching the board path. Archive with pk archive notes. These commands plan by default and never delete directories, sessions or issues.

## Optional effects

Run each command as a preview and add --apply only with authority for that target. Use trusted client binaries. Check the actual result after an error and retry the same step. Keep existing project instructions and let their owner reconcile changes.

- Point Task Kit at the generated tasks.json with its use command. Set tasks.rules to the filename of the common tracker rules beside the registry. Run `pk sync notes --connect tracker` to install missing rules. Check task-kit projects and task-kit rules. Board membership is local. Creating repositories, labels or remote board items requires its own authorization.
- Use `pk sync notes --connect bb --host HOST_ID` for one BB machine. When moving a verified project add --previous OLD_ABSOLUTE_PATH. Confirm no active consumers first. Source updates preserve threads. Archive leaves the BB project intact.
- Follow project client-link conventions before first installation. For a shared Claude directory run `pk sync notes --connect links` before dev. Run `pk sync notes --connect dev --library DIR` with a trusted Skill Library containing dev. Keep the directory basename equal to the ID. The library owns pack versions and exceptions. Review its own plan on any drift. Recheck discovery after moves. For a legacy dev target lacking a recorded remote, also verify the existing skill lock and pack before relocating it. For a registered library target preview `pk sync notes --connect skills --library DIR --previous OLD_PATH`. Only --apply invokes skl locate, which writes immediately.
- Run `pk sync notes --connect harness` to create a missing AGENTS.md after dev setup prerequisites. Project-specific checks, delivery and rules belong to setup-project and the project owner. Test discovery in each client.

Run tests in a disposable directory. The BB double simulates losing the response after creation. No real BB credentials or write operations are needed.
