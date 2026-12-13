---
name: doc-conventions
description: Use when writing, rewriting, splitting or reviewing a project doc in markdown: a README, architecture or design doc, how it works, operations guide, runbook, troubleshooting, security, scalability, configuration reference or how-to, even when the user only says "document this", "write up how it works" or "clean up the docs". Covers one doc per reader need, C4 and sequence diagrams in Mermaid before prose, short sections, a word budget, current state only, and checking every fact against the code. Not for commit messages, PR descriptions or tickets.
paths:
  - "**/README.md"
  - "**/docs/**/*.md"
---

A reader opens a doc to do one thing: understand the system, look up a value, or fix something. Give them a diagram first and the fewest words that still let them act. Write for someone new to the code whose first language isn't English.

## One doc per reader need

Split docs by what the reader came to do ([Diátaxis](https://diataxis.fr)). Never mix two in one page.

| Doc | Reader need | Holds |
| --- | --- | --- |
| `README.md` | What is this, where do I start | One diagram, how to use it, a table of the other docs |
| `docs/architecture.md` | How does it work | C4 levels, deployment, sequence and state diagrams, terms |
| `docs/<rules or config>.md` | What exactly does it check or accept | Reference tables, the full config example |
| `docs/operations.md`, `docs/customize.md` | How do I set up, change, stop or debug it | Numbered steps, a troubleshooting flowchart |
| `docs/security.md`, `docs/scalability.md` | Is it safe, how far does it go | Trust boundaries, credentials, threats; limits, scenarios, gaps |

Skip a doc the system doesn't need. A small library may need only a README.

## Open with who it's for

The first one or two sentences say what the doc covers and who reads it. In the README, also say what the thing is and where it lives: "This repo holds the code, the GitHub Actions workflows that run it, and the list of repos it may act on. There is no server."

## Diagram first, text second

Draw it when you can. Text says only what the diagram can't: a rule, a limit, a why. A doc that explains a flow in paragraphs is unfinished.

| To show | Use |
| --- | --- |
| The system and who uses it | C4 context |
| The deployable parts and how they talk | C4 containers |
| The packages inside one part | C4 components |
| Where each part runs and which secrets it reads | Deployment flowchart, secrets as dotted lines |
| A main flow, retries, and how many run at once | `sequenceDiagram` |
| A lifecycle (a request, a commit, a job) | `stateDiagram-v2` |
| Rules, decisions, troubleshooting | `flowchart TD` |
| What is trusted and what isn't | Flowchart with a `subgraph` per trust zone |

Draw C4 as a Mermaid `flowchart` with C4 labels and colours. Mermaid's own `C4Context` syntax lays out badly.

```mermaid
flowchart TB
    user["<b>PR author</b><br/>[Person]<br/>Adds the label"]:::person
    sys["<b>PR Approver</b><br/>[Software system]<br/>Approves low-risk PRs"]:::system
    job["<b>Per-PR run</b><br/>[Container: GitHub Actions job, Go]<br/>Checks one PR"]:::container
    pkg["<b>internal/judge</b><br/>[Component: Go]<br/>Builds the prompt"]:::component
    gh["<b>GitHub</b><br/>[External system]"]:::ext
    user -- "Opens PR" --> gh
    classDef person fill:#08427b,stroke:#052e56,color:#fff
    classDef system fill:#1168bd,stroke:#0b4884,color:#fff
    classDef container fill:#438dd5,stroke:#2e6295,color:#fff
    classDef component fill:#85bbf0,stroke:#5d82a8,color:#000
    classDef ext fill:#999,stroke:#6b6b6b,color:#fff
```

- Label every arrow with what flows: "workflow_dispatch repo, pr", "1 call per PR".
- Use the names from the code: package paths, job names, env vars.
- Keep a diagram to about 15 nodes. Split a bigger one by C4 level.
- Say how many run at once in the dynamic views. Parallel runs, queues and caps are what readers get wrong.
- Some words are reserved as node ids (`call`, `end`, `class`, `style`, `click`). Use `callApi` or a quoted label.

## Short sections

- About 5 bullets or one table per section. More means two sections, or a diagram.
- One fact per bullet, at most two sentences.
- Long reference tables (every rule, every env var, every limit) go in `<details><summary>...</summary>` blocks. Readers who need them open them.
- Number the steps of a how-to. Put the command right under the step.

## One fact, one place

If two docs need a fact, keep it in the one whose reader needs it most and link from the other: "The rules each PR must pass are in [rules.md](rules.md)." Two copies drift, and then one is wrong. When you move or rename a section, fix every link and code comment that points at it (`grep -rn 'README.md#'`).

## Current state only

Write as if every change is merged. Leave out history, PR numbers, "old design", "we decided", "previously" and "now". Don't keep a decision or assumption because an old doc had it. Check it against the code and drop it if the code no longer backs it. Open questions and known gaps are fine: they are current state.

## Show config

A doc about configuration has one full, commented example file. Every key appears, with a comment on what it does and its default. Then say what happens on a bad file: "Unknown keys fail the file."

## Plain words

- Short sentences, one idea each, at most about 20 words.
- Say "retries" not "implements a resilience mechanism". Put code names in backticks.
- Cut any sentence the reader can't act on or doesn't need to understand the next one.
- No em or en dashes as punctuation, no stock phrases, no marketing ("seamless", "robust", "powerful").

## Every fact checked against the code

Before you write a name, number, path, log message, env var, limit or default, find it in the code or config. Don't add a fact the code doesn't back, even a likely one. When the old doc and the code disagree, the code wins. If you can't check something, leave it out or list it under open questions.

- Sources are code, config, CI workflows, and read-only commands against the live system (`gh api`, `gcloud ... describe`, `kubectl get`).
- Other docs, `CLAUDE.md` and code comments are leads, not sources. Confirm what they say before you copy it.
- When two sources disagree, write what the code does and name the other place in your PR.

## Budget

Aim for about 500 words of visible prose a doc: everything outside code blocks, diagrams and `<details>`. A rewrite is usually a third of the old length or less. If a doc is still long, it holds two reader needs: split it.

## Check it

Run the gate plugin's checker before you commit. Name each doc you touched, not a glob that may match nothing:

```sh
python3 ${CLAUDE_SKILL_DIR}/../../scripts/doc_check.py README.md docs/runbook.md
```

It fails a doc over 600 words of visible prose (`--budget` changes it), a section with more than 6 list items or more than one table, and a Mermaid block that `mmdc` can't render, with the line of the block. It needs `mmdc` (`npm i -g @mermaid-js/mermaid-cli`) for the render check; without it, it says so and skips that part.

The checker only measures size and syntax. Whether a diagram is right, a fact is true, or a sentence is clear is still up to you. Read each doc once as someone new to the code.

## Example

A README in this style:

````markdown
# pr-approver

PR Approver lets the `dreamdata-pr-approver` GitHub App approve low-risk PRs, so they don't wait for a human. It only approves; it never merges. Platform owns it.

This repo holds the code, the GitHub Actions workflows that run it, and the list of repos it may act on. There is no server.

```mermaid
flowchart LR
    pr["PR in a lane repo"] -- "label auto-approve-request" --> run["approve.yml run"]
    run --> rules{"Rules, code checks,<br/>AI judge"}
    rules -- pass --> ok["App approves<br/>the head commit"]
    rules -- fail --> human["Normal human review"]
```

## Use it

- **Ask for an approval**: add the `auto-approve-request` label to a PR in a lane repo.
- **Opt a repo in**: [Onboard a repo](docs/operations.md#onboard-a-repo).
- **Stop it**: [Stop it](docs/operations.md#stop-it).

## Docs

| Doc | Read it to |
| --- | --- |
| [How it works](docs/architecture.md) | See the C4 diagrams, deployment, and how runs work |
| [Rules](docs/rules.md) | Know what a PR must pass |
| [Operations](docs/operations.md) | Set up, onboard, stop or debug |
````
