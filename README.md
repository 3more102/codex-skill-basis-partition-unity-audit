# Codex basis partition-of-unity audit

Original offline skill for reviewing explicit finite sampled basis identities using exact decimal/rational arithmetic. Optional coordinate linear reproduction checks an independent supplied coordinate, not an inferred target.

## Try the helper (POSIX, Python 3)

```sh
git clone https://github.com/3more102/codex-skill-basis-partition-unity-audit.git
cd codex-skill-basis-partition-unity-audit
python3 .agents/skills/basis-partition-unity-audit/scripts/audit.py examples/passing.json
PYTHONDONTWRITEBYTECODE=1 python3 -m unittest discover -s tests -v
```

See [schema and limits](.agents/skills/basis-partition-unity-audit/references/schema.md) for accepted inputs. Examples are synthetic. Exit codes: 0 PASS, 1 FAIL, 2 REVIEW, 3 INVALID.

## Install for a local Codex repository

From the clone directory, set DEST to the target repository's skill location. Do not replace an existing skill.

```sh
DEST=/absolute/path/to/your/repository/.agents/skills
mkdir -p "$DEST"
test ! -e "$DEST/basis-partition-unity-audit" && test ! -L "$DEST/basis-partition-unity-audit" && cp -R .agents/skills/basis-partition-unity-audit "$DEST/"
```

Ask Codex to use `$basis-partition-unity-audit` on explicitly admitted local evidence. Neither a live agent invocation nor a continuous-domain mathematical or physical validation is claimed.
