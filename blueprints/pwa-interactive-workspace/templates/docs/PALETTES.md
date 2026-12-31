# Color scheme inventory

Six schemes are embedded in `app/palettes.mjs`. `app/theme.mjs` maps their source tokens to shared workspace roles.

| Scheme | Source |
| --- | --- |
| Open Foto Touch Default | Open Foto Touch `index.html`, originally unnamed. Preserves the root theme tokens and the header and primary-control colors used in the workspace adaptation. |
| Forest Mint Dark | color-palettes `palettes/forest-mint-dark/tokens.json` |
| Slate Blue Dark | color-palettes `palettes/slate-blue-dark/tokens.json` |
| Slate Blue Light | color-palettes `palettes/slate-blue-light/tokens.json` |
| Warm Coral Dark | color-palettes `palettes/warm-coral-dark/tokens.json` |
| Warm Coral Light | color-palettes `palettes/warm-coral-light/tokens.json` |

The first-launch default is Open Foto Touch Default. The two local sources were inventoried at `e730356bcf6d39309a15cc083df2b5dc0a6f70fc` and `30186759e99c4e273e63f2e6af4f297f23e01446`, respectively. Source token names and values remain available even when a token’s original role has no equivalent in the workspace. The runtime has no dependency on either source repository.
