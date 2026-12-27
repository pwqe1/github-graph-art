# github-graph-art

write whatever text you want on your github contributions graph using python + git, no extra packages needed

```text
Sun: ▓▒█▒···▒···▓···▒█▓▒···▓▒▓····▓·
Mon: ▒···▓··▓···▒··▓···▓··▒···█··▒█·
Tue: ▓···▒··▒·█·▓··▒···▒··▓▒█▓▒···▒·
Wed: ▒···▓··▓·▒·▒··▓···█··▒·······▓·
Thu: █▓▒▓····█·▓····▓▒▓▒···▓▒▓▒··▓▒▓
Fri: ▓·················▓············
Sat: ▒·················▒············
```

you only need python 3 and git installed

## how to use

1. clone this and run it:
```bash
git clone https://github.com/pwqe1/github-graph-art.git
cd github-graph-art
python graph_art.py
```
it asks you what text, year, style, etc and shows a preview before making anything. it puts the generated repo in `output-repo/` so it doesnt mess up this folder

2. make a new empty repo on github (dont check readme/gitignore/license)

3. push `output-repo` to it:
```bash
cd output-repo
git remote add origin https://github.com/YOUR_USERNAME/YOUR_REPO.git
git push -u origin main
```

wait like 1-5 mins and refresh your profile

## examples if u dont wanna use the prompts

```bash
# just preview it first
python graph_art.py "pwqe1" --year 2026 --preview

# mixed shades + subtle bg dots
python graph_art.py "pwqe1" --year 2026 --style mixed --bg --intensity 40

# gradient or solid
python graph_art.py "HELLO" --year 2026 --style gradient
python graph_art.py "2026" --year 2026 --style solid

# tighter spacing for longer words
python graph_art.py "coding!" --year 2026 --spacing 1

# regenerate over an existing output-repo (keeps your remote)
python graph_art.py "pwqe1" --year 2026 --style gradient --force
```

## quick notes

- your `git config user.email` needs to match your github email or the squares wont show up
- works with private repos too, just turn on "Private contributions" in contribution settings on your profile (other people cant see the repo name)
- if the letters look too faint, bump `--intensity` higher than your busiest day that year
- wanna undo it? just delete the repo u pushed to on github
