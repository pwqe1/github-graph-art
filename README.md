# GitHub Graph Art

Draw custom text on your GitHub contribution graph — **zero external dependencies**, works in seconds.

```text
Sun: ▓▒█▒···▒···▓···▒█▓▒···▓▒▓····▓·
Mon: ▒···▓··▓···▒··▓···▓··▒···█··▒█·
Tue: ▓···▒··▒·█·▓··▒···▒··▓▒█▓▒···▒·
Wed: ▒···▓··▓·▒·▒··▓···█··▒·······▓·
Thu: █▓▒▓····█·▓····▓▒▓▒···▓▒▓▒··▓▒▓
Fri: ▓·················▓············
Sat: ▒·················▒············
```

- Works with **lowercase (`a-z`), uppercase (`A-Z`), numbers (`0-9`), and symbols** (`- _ . ! ? + / : # @ < >`)
- Choose your look: **`mixed`** (textured shades), **`solid`** (full bright green), or **`gradient`** (smooth wave)
- Optional **`--bg`** flag adds subtle dark green dots outside a clean halo around your text
- Generates into a separate folder (`./output-repo`) so this tool repo stays spotless
- Uses `git fast-import` so thousands of commits are created in under a second
- **100% reversible** — delete the generated GitHub repo and your graph goes right back to normal

---

## Requirements

- **Python 3.9+**
- **Git**

No `pip install`, no `npm install`, no extra packages.

---

## Quick Start (3 Steps)

### 1. Clone and run the interactive wizard
```bash
git clone https://github.com/<YOUR_USERNAME>/github-graph-art.git
cd github-graph-art
python graph_art.py
```
It asks what text you want, which year, and what style — then shows you a live preview before generating anything.

### 2. Create a new empty repo on GitHub
Go to [github.com/new](https://github.com/new) and create a brand-new repository (for example, `my-graph-art`).

- Leave **Add a README**, **.gitignore**, and **license** **unchecked**.
- **Public** works automatically.
- **Private** also works! Just open your GitHub profile → **Contribution settings** → turn **Private contributions** **ON**. *(Other visitors won't see the repo name — only the green squares.)*

### 3. Push the generated repo
Copy-paste the 3 commands printed by the script:
```bash
cd output-repo
git remote add origin https://github.com/<YOUR_USERNAME>/my-graph-art.git
git push -u origin main
```

Refresh your GitHub profile in **1–5 minutes** and your text will appear!

---

## CLI Examples

Skip the prompts and pass flags directly:

```bash
# Preview only (doesn't create any repo)
python graph_art.py "pwqe1" --year 2026 --preview

# Textured mixed shades + subtle background dots
python graph_art.py "pwqe1" --year 2026 --style mixed --bg --intensity 40

# Smooth diagonal wave gradient
python graph_art.py "HELLO" --year 2026 --style gradient

# Solid brightest green
python graph_art.py "2026" --year 2026 --style solid

# Fit a longer word by tightening letter spacing to 1 column
python graph_art.py "coding!" --year 2026 --spacing 1

# Rebuild an existing output folder (keeps your git remote!)
python graph_art.py "pwqe1" --year 2026 --style gradient --force
```

### All options

| Flag | Default | Description |
| --- | --- | --- |
| `text` | *(prompt)* | Text to draw (`a-z`, `A-Z`, `0-9`, spaces, basic symbols) |
| `--year` | current year | Target calendar year |
| `--style` | `mixed` | `mixed`, `solid`, or `gradient` |
| `--intensity` | `20` | Max commits on the brightest day |
| `--bg` | off | Add sparse dark green dots outside a clean halo |
| `--seed` | `42` | Change the random texture of `mixed` / `--bg` |
| `--spacing` | `2` | Blank columns between characters (try `1` for longer text) |
| `--out` | `./output-repo` | Where to save the generated Git repository |
| `--name` / `--email` | Git config | Override author name or email |
| `--preview` | off | Preview grid and stats without creating files |
| `--force` | off | Rebuild an existing output folder (preserves remotes) |

---

## Tips & FAQ

**My squares didn't show up on GitHub!**
- Check that your Git email matches an email verified on your GitHub account (or your GitHub `noreply` address):
  ```bash
  git config --global user.email
  ```
- If the repo is **private**, make sure **Private contributions** is turned **ON** under **Contribution settings** on your profile.
- GitHub only renders commits on **past dates and today** — future dates stay hidden until they arrive.

**The letters look too faint!**
GitHub scales the 4 shades of green relative to your **busiest day of that year**. If you already have a day with 30 real commits, pass `--intensity 40` (higher than your max) so your art stands out clearly.

**How do I update my pattern after pushing?**
Re-run `graph_art.py` with `--force` (your `origin` remote is preserved automatically), then run:
```bash
cd output-repo
git push --force origin main
```

**Can other people see the repo name if it's private?**
No. On your public profile, visitors only see the green squares and a generic *"commits in private repositories"* count. Only you see the repo name when logged in.

**How do I undo everything?**
Just delete the generated repo (e.g. `my-graph-art`) on GitHub. The squares disappear right away.

---

## Running Tests

```bash
python -m unittest discover -s tests -v
```

## License

[MIT](LICENSE)
