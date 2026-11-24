# Fonts

The font files are not committed. Without them COIN·OP falls back to pygame's built-in font (freesansbold, scaled up to read at the intended size), so everything still works, it just looks plainer and wider.

Both families are free under the SIL Open Font License and come from Google Fonts:

- Big Shoulders Display: https://fonts.google.com/specimen/Big+Shoulders+Display (headings, wordmark, tile names)
- Inter: https://fonts.google.com/specimen/Inter (body text)

Take the static (non-variable) files from the `static/` folder of each download and copy them here under exactly these names:

| File in this folder | Take from the download |
| --- | --- |
| `BigShouldersDisplay-ExtraBold.ttf` | the ExtraBold (800) static file |
| `Inter-Regular.ttf` | the Regular (400) static file, e.g. `static/Inter_18pt-Regular.ttf` |
| `Inter-SemiBold.ttf` | the SemiBold (600) static file, e.g. `static/Inter_18pt-SemiBold.ttf` |

`coinop/ui/theme.py` looks only for these three names. If `Inter-SemiBold.ttf` is missing, Inter Regular with pygame's synthetic bold is used. Keep each family's `OFL.txt` next to the fonts if you redistribute them.
