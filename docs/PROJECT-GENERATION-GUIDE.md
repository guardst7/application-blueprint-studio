# Generate a project with the Studio CLI

This guide is for an agent or developer using Application Blueprint Studio to create a project. The Studio checkout, its runtime library, and the generated project are separate locations. **The CLI `--data-dir` selects Studio runtime databases and history; `repository_parent` selects where the new project is created.** Never use one as a substitute for the other.

## 1. Find the repository parent

Use the repository parent requested by the owner. If the owner has not given a path, inspect the current Studio checkout path: Studio is often itself checked out inside the desired repositories folder. For example, if Studio is at `C:\Repos\application-blueprint-studio`, the likely parent is `C:\Repos`.

Confirm that the candidate parent exists and that the planned project directory does not already exist. If the repository parent cannot be determined confidently, is unavailable, or conflicts with the owner's request, **stop and ask the owner where new repositories should be created**. Do not silently choose the current working directory, a workspace folder, the Studio checkout, or a guessed home-directory path.

## 2. Locate the Studio CLI and runtime library

From the Studio checkout, source commands use the checkout's Python environment and `src` directory. On Windows PowerShell:

```powershell
$studio = 'C:\Repos\application-blueprint-studio'
$python = Join-Path $studio '.venv\Scripts\python.exe'
$env:PYTHONPATH = Join-Path $studio 'src'
& $python -m application_blueprint_studio --json doctor
```

On Linux:

```bash
studio="/actual/path/to/application-blueprint-studio" # replace with the actual checkout path
python="$studio/.venv/bin/python"
PYTHONPATH="$studio/src" "$python" -m application_blueprint_studio --json doctor
```

Use `doctor` to inspect the CLI's actual runtime data directory and database state. If it reports that `blueprints.db` is missing, do not assume the library is empty or initialize a different library without checking. The desktop app and CLI may be using different runtime directories. Use the intended Studio library explicitly with the global `--data-dir PATH` option (which must appear before the command), or follow the documented database recovery/initialization procedure. This path stores Studio's blueprint library and generation history only; it does not set the new project destination.

List installed blueprint versions to check availability:

```text
abs-studio [--data-dir STUDIO_RUNTIME_DIR] --json blueprint list
```

If the requested version is not installed, inspect and import the supplied package through Studio's supported `blueprint validate` and `blueprint import` commands. A failed validation is a blocker: inspect its diagnostic and the source file before retrying. Do not copy blueprint contents into a generated project or bypass package validation.

The command examples below use the installed `abs-studio` name for brevity. In a source checkout, replace it with the checkout Python invocation `python -m application_blueprint_studio` (and set `PYTHONPATH` to the checkout's absolute `src` path as shown above).

## 3. Prepare and plan the setup

### Color palettes

Use the Color Palette Library in the sidebar or the CLI to prepare an individual package. Place global options before the command.

```text
abs-studio palette import --source C:/Repos/color-palettes/palettes/forest-mint-dark
abs-studio --json palette list
abs-studio --json palette search --query "Chordroom #B8E8C9"
abs-studio --json palette show --id forest-mint-dark
abs-studio palette update --id forest-mint-dark --source C:/PaletteWork/updated-mint
abs-studio palette remove --id forest-mint-dark --confirm
```

For generation, use installed IDs. With no palette options the project uses the blueprint default. Change the project destination between create commands. Repeat `--palette` for multiple selections and use `--default-palette` to choose their startup default.

```text
abs-studio --json project plan --config setup.json --palette forest-mint-dark
abs-studio project create --config setup.json --palette forest-mint-dark --allow-execute
abs-studio project create --config setup-multi.json --palette forest-mint-dark --palette warm-coral-light --default-palette warm-coral-light --allow-execute
```

Setups can also store `"palettes": ["forest-mint-dark", "warm-coral-light"]` and `"default_palette": "warm-coral-light"`. Providing `--palette` replaces the setup's selection and clears its stored default unless the CLI also supplies one. A default supplied alone applies to the selection in the setup. Color definitions and IDs are included in generated provenance. Multi-palette projects remember a runtime choice locally.

Create a setup JSON using [the project setup schema](schemas/project-setup-v1.schema.json). Set `repository_parent` to the confirmed repository parent and `blueprint_id` to the chosen blueprint. When a specific version is requested, set `blueprint_version` and use the corresponding `expected_digest` to pin its content. When the version is omitted, Studio selects the highest installed version by numeric order, as in New Project. Use the pinned setup returned by the plan to generate the version you reviewed. Set the project's name, slug, Python identifier, targets, options, and Git behavior. Keep the setup file outside Studio source and outside the generated project.

Run a write-free plan:

```text
abs-studio [--data-dir STUDIO_RUNTIME_DIR] --json project plan --config SETUP.json
```

Read the JSON result. Confirm that `status` is `succeeded`, and check `data.destination` is exactly the requested `<repository_parent>/<project.slug>` path. Also review the pinned blueprint version and digest, target platform, options, required checks, prerequisites, and Git settings. If the resolved destination differs from the owner-approved repository parent, stop and correct the setup before generation.

## 4. Generate and verify

Run the planned generation only after reviewing it:

```text
abs-studio [--data-dir STUDIO_RUNTIME_DIR] --json project create --config SETUP.json --allow-execute
```

`--allow-execute` authorizes the blueprint's reviewed generation checks. It does not authorize arbitrary installs, network access, or remote Git operations. Inspect the JSON response and require `status: succeeded`, `verification: passed`, and the expected destination before treating generation as complete. A failed or blocked check is not a generated success.

For failures, inspect `history show --job JOB_ID` before retrying. Preserve its diagnostics and staging evidence. Fix the reported cause and rerun the same reviewed plan; never change the repository parent to work around a check failure. If a host restriction blocks a check, report the exact blocked check and ask for or use an approved environment that can run it. Do not convert a blocked check to a pass.

Finally, inspect the generated directory under the confirmed repository parent, verify its branch and baseline commit if requested, and run the generated project's documented checks. Report Windows and Linux results separately; launcher files or Windows results do not establish Linux verification.


## 5. Turn the generated starter into the requested product

A successful `project create` produces a working starting point. It does **not** mean the owner's application is finished. The blueprint demonstrates reusable structure and practices; its example pages, sample entities, labels, and navigation are not product requirements. The LLM owns the application-specific design and implementation requested by the owner.

Before calling the project complete, inspect the generated app from the user's point of view and adapt it to the requested product:

- Make the app open on its primary user workflow. Do not keep a generic Home or Data page as the default just because the blueprint supplied it.
- Shape the visible navigation around the owner's requested tasks. Remove or repurpose generic sample pages that compete with or confuse those tasks. Keep shared support pages such as settings, diagnostics, and about only when they still fit.
- Replace generic sample entities and forms with the owner's domain model. A generic relational example is a pattern to build on, not a finished domain feature; changing the app name or adding a separate domain page is not enough.
- Use the product's terms consistently in page titles, actions, fields, table columns, search, empty states, confirmations, shortcuts, exports, and documentation.
- Implement the requested data behavior, relationships, validation, archive/delete rules, and schema migrations. Preserve the blueprint's useful safety and accessibility practices while adapting them to the product.

Verify the actual product workflow, not only the generated starter checks. Run the app and inspect its real desktop or browser interface. Confirm that the launch screen and navigation clearly present the requested product and that no leftover sample page makes the app feel like a template with a feature attached. Test the domain CRUD behavior and relevant migrations, exports, and platform launch paths. Report visual and functional verification separately, and state any platform that was not tested.

Do not declare the owner-requested app complete until this product-specific work and its relevant checks are done. If the owner's requested behavior is too unclear to design safely, ask about that behavior; do not treat the blueprint's example behavior as the owner's answer.

## 6. Path checklist

Before `project create`, independently answer:

1. Where is the Studio checkout?
2. Where is Studio's runtime library (`--data-dir`, if supplied)?
3. What repository parent did the owner request or confirm?
4. Does the Studio plan resolve to the requested repository parent and project slug?

Only the last two determine whether it is safe to create the project. If they are unclear, ask the owner instead of guessing.
