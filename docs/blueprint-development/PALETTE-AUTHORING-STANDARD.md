# Palette authoring standard

UI-capable blueprints are expected to support imported palettes. Framework adapters live in each blueprint. ABS validates packages, filters compatible palettes, and writes a deterministic JSON bundle during project generation.

## Palette packages

An individual palette directory contains a root UTF-8 `tokens.json`. Its lowercase, hyphenated directory name (up to 63 characters) becomes its library ID. An explicit update keeps the installed ID. The token file requires a nonblank `name` and a nonempty `colors` object. Each role name starts with an ASCII letter and uses letters, digits, underscores or hyphens. Values are six-digit hex strings beginning with `#`. `variant` and `colorSpace` are optional nonblank strings. The common runtime contract interprets absent `colorSpace` as sRGB and accepts explicit sRGB case-insensitively. Use `light` or `dark` when the palette provides a color scheme.

Preserve source attribution, descriptions and additional JSON metadata. Keep Markdown documentation, swatches and examples beside the token file. ABS stores the original token bytes, other files and directory entries in the library. Use portable paths and regular files. Links and reparse points are rejected. The token file is limited to 64 KiB and the tree uses the normal ABS package size limits.

## Capability declaration

Add an optional `palette` object to `blueprint.json`. A version without it uses its existing generation behavior.

```json
{
  "output": "app/palette-bundle.json",
  "required_roles": ["background", "surface", "text", "textMuted", "border",
                     "primary", "onPrimary", "primaryHover", "selection"],
  "optional_roles": ["navigation", "onNavigation"],
  "contrast_pairs": [["text", "background"], ["text", "surface"],
                     ["text", "selection"], ["textMuted", "background"],
                     ["textMuted", "surface"], ["onPrimary", "primary"],
                     ["onPrimary", "primaryHover"]]
}
```

- Use the common roles for the canvas, surfaces, foregrounds, borders, primary actions and selected states. Require the roles the adapter needs. Declare optional roles it uses, such as paired navigation roles, charts, diagrams and status colors. Future roles and metadata stay in the bundle even when the current blueprint does not use them.
- Specify an unused relative `.json` output in the project root or an existing template directory. An entire path segment of `__PROJECT_ID__` resolves to the configured identifier. Include the output in the application's source, packaging, and offline build paths where applicable.
- Optional `contrast_pairs` name required foreground and background roles that carry ordinary text. ABS checks these at a minimum sRGB contrast ratio of 4.5:1. List the actual rendering pairs, including hover and selected states. A missing required role or failed declared contrast check makes the palette incompatible.
- For optional pairs, use both roles together when supplied and readable. Fall back to a documented common pair when either is missing or unreadable. Apply this to links, action states, navigation, tables, dialogs and any native controls that bypass shared styling. Preserve semantic status labels independently of hue.

## Generation and runtime

Setups may contain a `palettes` array of up to 16 installed IDs and a `default_palette` ID. Multiple palettes require an explicit default among the selected IDs. A single palette defaults to itself. ABS emits `{"default":null,"palettes":[]}` for zero selections. Each selected entry has `id`, `digest` and `tokens`. The generated provenance repeats that snapshot. Gallery images and documents stay in ABS. Projects use their local copy independently of subsequent library updates or removals.

Keep one coherent default in the blueprint. Zero selections use that default without a picker. One selection applies the supplied palette without a picker. Multiple selections start with the designated default and expose only selected entries in an accessible chooser. Persist the ID locally and fall back to the designated default if the saved ID is unavailable. Keep unrelated preferences intact when recovering. Scope browser storage by stable application identity and deployment mount, and use project-local settings on desktop. Preserve manifest identity, worker scope and cache ownership in PWAs.

## Verification

Generate from the normal ABS workflow with zero, one and multiple palettes. Verify actual component colors and readable foreground/background pairs, chooser presence, default selection, switching, persistence through restart, and fallback from an unavailable saved ID. For browser projects, compare persisted preferences for sibling mounts on the same origin. Confirm the generated project loads from its own assets, and rerun the blueprint's normal tests and launch workflow.
