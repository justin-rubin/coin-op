# Fonts

The font files are not committed. Without them COIN·OP falls back to Godot's built-in font (emboldened for headings), so everything still works, it just looks plainer.

Both families are free under the SIL Open Font License and come from Google Fonts:

- Big Shoulders Display: https://fonts.google.com/specimen/Big+Shoulders+Display (headings, wordmark, tile names)
- Inter: https://fonts.google.com/specimen/Inter (body text)

Download each family, take the static (non-variable) files from the `static/` folder in the zip, and copy them here under exactly these names:

| File in this folder | Take from the download |
| --- | --- |
| `BigShouldersDisplay-ExtraBold.ttf` | the ExtraBold (800) static file, e.g. `static/BigShouldersDisplay-ExtraBold.ttf` |
| `Inter-Regular.ttf` | the Regular (400) static file, e.g. `static/Inter_18pt-Regular.ttf` |
| `Inter-SemiBold.ttf` | the SemiBold (600) static file, e.g. `static/Inter_18pt-SemiBold.ttf` |

Rename the files if the download names differ; the code looks only for the three names above (see `ui/theme.gd`). Open the project in the Godot editor once after adding them so they are imported, then export as usual. If `Inter-SemiBold.ttf` is missing, an emboldened Inter Regular is used instead.

Keep the `OFL.txt` license file from each download next to the fonts if you redistribute a build.
