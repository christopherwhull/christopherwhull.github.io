# christopherwhull.github.io

GitHub Pages user site. `index.html` is the table of contents for the
networking projects' documentation, with first and last commits, plus an "Other projects" table for the
rest of the public repos. Each project publishes its own pages at
`https://christopherwhull.github.io/<project>/`.

## Refreshing the tables

`tools/update_index.py` updates `index.html` from the local `Projects` folder
that contains this repo, plus GitHub. It refreshes each project's last date,
last commit and logged-action count, and adds a row for any public repo
registered in the folder's `project.json`. Only counts are taken from
`logger.json`, never its text, and private repos are skipped. It needs Python
3.10+ and a signed-in `gh` CLI.

```powershell
python tools\update_index.py           # show what would change
python tools\update_index.py --write   # save index.html
```

Review `git diff`, then commit and push to publish.

`tools/publish_index.ps1` does all of this in one step and is meant for a daily
scheduled task. It publishes nothing if the repo has other changes, is out of
step with GitHub, or the page contains a local user path or a link to a private
repo. Use `-DryRun` to test it. Results go to
`%LOCALAPPDATA%\site-index-update\update.log`.

## Rules

`project.json` describes this site and the working rules for every project it
links to: documentation updates with every change, plus privacy rules (no
client names, no real network details, no secrets in git, personal email
only).
