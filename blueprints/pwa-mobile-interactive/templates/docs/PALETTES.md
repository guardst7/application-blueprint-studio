# Color palettes

The project contains its selected token definitions in `app/palette-bundle.json`. The bundle includes the designated default and source metadata. `app/theme.mjs` maps the common roles to CSS variables and applies any readable optional navigation pairs.

Without imported palettes the application uses its built-in default. One imported palette is applied automatically. When multiple palettes are included, open **Settings** to choose one. The selection persists in the application preference key scoped to the project and deployment directory. An unavailable choice falls back to the designated default.

The static build includes the bundle in its release inventory and derives initial manifest colors from the default. Changing the palette does not change manifest identity, the deployment directory, or storage ownership.

Unreadable optional navigation, hover and status roles fall back to common foreground and surface pairs.

The chart tries chartOutput, liveSignal, primary, and text in order against its surface. It uses the first role with 4.5:1 contrast.
