# Folio

A reading lamp you fold like a page. Folio means a leaf of a book.

- App: https://minisuch.github.io/gmasi/
- About Folio: https://minisuch.github.io/gmasi/intro.html

## What it does

- **Light**: turn the lamp on, set its brightness, pick a preset.
- **Reading**: search a book and press Start. Time counts while the light is on.
- **Shelf**: every book you read stands here and opens to a page with its days and notes.
- **Report**: weekly reading time, your reader type and a library card.

The lamp connects over USB (Web Serial, 9600 baud). This works in desktop Chrome or Edge.
Every other part of the app works on any browser, phones included.

## Tools

- **GitHub**: keeps the code and hosts the site on GitHub Pages.
- **Supabase**: saves reading sessions, notes and book covers.
- **Python**: `tools/reading_report.py` turns the saved records into charts.
  `tools/lamp_log.py` logs the lamp's readings over USB.

## Files

| Path | What it is |
|---|---|
| `index.html` | The app: Light, Shelf, Report |
| `intro.html` | About Folio: concept, keywords, how to use, design system |
| `icons/` | App icons |
| `photos/` | Images used on the About page |
| `tools/` | Python scripts |

Plain HTML, CSS and JavaScript. No build step: open `index.html` or push to `main` to deploy.
