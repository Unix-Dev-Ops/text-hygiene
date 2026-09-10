# GitHub setup - text-hygiene (Hermes skill)

Do this in the browser. Takes ~3 minutes.

## What you are creating

| Field | Value |
| --- | --- |
| Owner | **Unix-Dev-Ops** |
| Repo name | **text-hygiene** |
| Visibility | **Public** |
| Description | `Hermes Agent skill: strip hidden Unicode/AI watermarks and normalize em dashes in data files` |
| Initialize | **No** README, **No** .gitignore, **No** license (local repo already has all of that) |

This is a **Hermes drop-in skill** under `skills/software-development/`.

## Step 1 - Create empty repo on GitHub

1. Open: https://github.com/new
2. Owner: **Unix-Dev-Ops**
3. Repository name: **text-hygiene**
4. Public
5. Description: paste the line from the table above
6. **Uncheck** "Add a README file"
7. **Uncheck** .gitignore / license
8. Click **Create repository**

You should land on an empty repo page with push instructions. Stop there.

## Step 2 - Tell Hermes / me

Reply in chat:

```text
Repo created. Push text-hygiene.
```

I will run from `~/.hermes/hermes-skills-manager/local/text-hygiene/`:

```bash
git remote add origin git@github.com:Unix-Dev-Ops/text-hygiene.git
git push -u origin main
```

## Step 3 - After first push (you, in GitHub UI)

### About box

- Website: `https://hermes-agent.nousresearch.com/` (optional)
- Topics: `hermes-agent`, `hermes-skill`, `unicode`, `watermarks`, `text-hygiene`, `qa`

### What friends install

```bash
git clone https://github.com/Unix-Dev-Ops/text-hygiene.git
cp -a text-hygiene/skills/software-development/text-hygiene \
  ~/.hermes/skills/software-development/
```

Then in Hermes: `/reload-skills` then `/text-hygiene`

## Do not

- Do not initialize the GitHub repo with a README (it blocks a clean first push)
- Do not commit `.env`, tokens, live datasets, or `*.dewatermarked.*` / `*.normalized.*` siblings
- Do not vendor other people's corpora as "examples"
