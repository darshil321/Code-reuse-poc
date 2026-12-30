# Code reuse graph: what works, where it fails

A graph of 8 big open-source repos, a search over it, and a lock that makes an agent reuse what it finds. Each stage was measured on known answers. Built and tested on 22 December 2026. The search was rebuilt on 25 December 2026. Since 28 December it follows new commits by itself and is scored on DevX's own history. What comes next is in `PLAN.md`, which is kept inside DevX.

## The answer in short

- **Finding is mostly solved, if the agent writes search terms.** The right function was in the top 5 for 27 of 38 test questions. With only the to-do text it is 15 of 38. Most of the gain comes from the agent's terms, not from the graph.
- **On DevX's own projects it finds nearly everything, with search terms.** The right function was in the top 5 for 47 of 48 test moments, and for 46 of 48 when asked from another project. With only the to-do text it is 28 of 48.
- **The index keeps itself up to date.** `graph.py watch` looks for new commits every minute and reads only what changed. A new commit in a project of DevX's size can be found about 3 seconds after it was noticed.
- **The search now says how sure it is.** When it called the first result "strong", that result was right in 14 of 16 test questions.
- **Choosing is where it breaks.** With the search tool and advice to reuse, the agent reused the right function in only 2 of 10 to-dos. It often saw the existing function, said so, and wrote its own anyway.
- **The lock fixes most of that.** When the agent had to commit to an existing function before writing, it reused the right one in 7 of 10.
- **Tests don't catch the problem.** On the 5 to-dos where tests could run, every version passed, reused or rewritten.

## Where it fails, stage by stage

| Stage | Result | What goes wrong |
|---|---|---|
| 1. Stored in the graph | 38 of 38 | In-house code under `vendor/` used to be skipped; it is indexed now |
| 2. In the top 50 | 35 of 38 (plain search 14) | The to-do talks about the feature, the function is generic |
| 3. In the top 5 | 27 of 38 (plain search 4 to 5, flat list of functions 9) | Same, plus several functions that do nearly the same job |
| 4. Reused, plain agent | 1 of 10 | It finds some with grep, then writes its own |
| 4. Reused, agent with the search tool | 2 of 10 | It sees them, then writes its own |
| 4. Reused, agent with the lock | 7 of 10 | In the other 3 it locked a small helper and wrote the main part itself |
| 5. Tests pass | 5 of 5 in all three set-ups | Tests can't tell reuse from a rewrite |
| 6. To-do state at the handover to a fresh session | 10 of 10 right | The new session was handed the half-done to-do first. Later it hit two runner bugs, listed below |

Stages 1 to 3 are the rebuilt search. Stages 4 to 6 were measured with the search as it was on 22 December and have not been repeated.

"Plain search" is word search and meaning search over raw code. "Flat list" is one index of names, signatures, comments and code words, with no graph signals and no rewritten query.

The 7 with the lock include one to-do (k82) where the exact answer can't be imported from that file because of an import cycle. The agent used the twin of that function in another package. Without it the count is 6.

## How search by meaning works

**Before 25 December it hardly did.** Every word had one fixed vector from a general-purpose model, and a function was the average of its name, comment and signature. Taking that signal out left the score at 27 of 38, so the result came from names and words.

**Now there are two steps.**

1. **Find.** `potion-code-16M-v2`, a small model trained to match requests with code, gives each function two vectors: one for its name, comment and signature, one for its comment and body. They are computed once, when the repo is indexed. This is still an average of word vectors, so it does not see word order.
2. **Re-order.** `gte-reranker-modernbert-base` reads the request and a candidate together, word order included, and re-orders the first 10 results (20 when there is only the to-do text).

Both models run on your machine. Names, words, code words, users, tests and nearness still count, and every signal is one ranked list in the same merge (`code/search/ranking/`).

On 64 practice questions, meaning alone from the to-do text put the right function in the top 5 for 25, up from 5 with the old vectors.

## What the rebuild changed

Old and new code, same questions, same search terms, right function in the top N. The 38 test questions were not used to set anything. They were run again after a code review led to fixes; the top 5 stayed the same, and one right answer went from first to second.

| 38 test questions | Top 1 | Top 3 | Top 5 | Top 10 | Top 50 |
|---|---|---|---|---|---|
| Only the to-do text, old | 4 | 7 | 10 | 13 | 18 |
| Only the to-do text, new | 6 | 13 | **15** | 17 | 19 |
| With the agent's terms, old | 19 | 23 | 26 | 27 | 32 |
| With the agent's terms, new | 19 | 25 | **27** | 28 | 35 |

- **Only the to-do text:** 5 more in the top 5 (95% interval 0 to 10 more). Rank by rank it is mixed: 13 questions moved up, 12 moved down, and the moves up matter more because they reach the top.
- **With the agent's terms:** about level. The 1 extra is `cpuset.Parse`, which is found because `vendor/` is indexed now. 9 questions moved up, 7 moved down. On the 12 questions used for setting weights there was no gain either (9 and 9).
- The 27 reported on 22 December came from a scoring script that measured nearness differently from the server. The server's own code scores 26 on the terms used here.

**How sure is it.** Each answer starts with a label for the first result. "Strong" needs a clear lead over the second result and at least three kinds of evidence that agree. A fixed cut on the model's score was tried and dropped: with the right function removed, a wrong one still scored 0.81 out of 1 in the typical case.

| Label, 38 test questions with terms | Times given | First result right |
|---|---|---|
| strong | 16 | 14 |
| likely | 5 | 3 |
| weak | 17 | 2 |

"Weak" means no clear winner. Either several similar functions exist or none does. The right one was still in the top 5 in 7 of those 17. A search with only the to-do text is always "weak". Asking again in other words helped only a little when it was tried.

## Many projects at once

An organisation has hundreds of projects, and the function you need may be in another one. Every search now covers the project you work in and, apart from it, all others.

Measured with 13 projects and 342,000 functions loaded together, about what 300 web shop projects would hold. The 38 test questions, with the agent's terms:

| Asked from | Searched | Top 1 | Top 5 | Top 10 | Top 50 |
|---|---|---|---|---|---|
| The project itself | That project | 19 | **27** | 28 | 34 |
| Another project | All others at once | 17 | **25** | 26 | 31 |

- Loading the other projects costs nothing inside the own one: 27, as with one project loaded.
- Across projects "strong" was right 11 of 12 times. With the right function taken out, the label was "weak" 28 times, "likely" 7 and "strong" 3. Some of those were a different function that does the same job.
- With only the to-do text it is 15 inside the project and 13 across.

**What is read.** TypeScript, JavaScript, Python, Go and Java with their imports. Since 25 December also Kotlin, Swift, Dart, PHP, Ruby, Rust, C#, C, C++, shell, Terraform and SQL, the scripts in Vue and Svelte files, and the code cells of notebooks. A Vue or Svelte file also counts as one component. Checked on ten real repos against the functions codebase-memory-mcp lists there, constructors left out on purpose: 99 to 100% found in Swift, Dart, PHP, Ruby, Rust, C#, C and shell, 94% in Kotlin, 66% in C++, on a library full of macros. Terraform, SQL, Vue, Svelte and notebooks were only checked on samples.

- For the added languages, calls between files are mostly not linked, so "used in" stays low.
- A search from a file in one language returns that language only.
- Not read: CSS, HTML, Liquid, prompts and other text files.

**What others see.** A result from another project cannot be imported. The agent is told to copy it and say where it came from, or to suggest a shared package. Code written for one client may not be free to use for another: `python3 graph.py private NAME` keeps a project out of everybody else's results. The mark follows the repository: it also holds for a second clone, after a rename on GitHub, and when the project is removed and indexed again. The command prints every name it hides; `share NAME` undoes it for one repository. This only hides results, it is not access control: whoever can use this machine can read the index.

## On DevX's own projects

The questions come from DevX's git history: 97 moments in 5 projects when a developer began to use an existing function in a new place. The index was made from an older commit, and the search terms were written by an agent that saw neither the code nor the answer. 49 of them were used while building, 48 only once, at the end.

The 48 test moments, right function in the top N:

| Asked from | With | Top 1 | Top 3 | Top 5 | Top 10 |
|---|---|---|---|---|---|
| The project itself | the agent's terms | 35 | 43 | **47** | 47 |
| Another project | the agent's terms | 31 | 42 | **46** | 46 |
| The project itself | only the to-do text | 14 | 26 | 28 | 32 |
| Another project | only the to-do text | 11 | 22 | 23 | 26 |

| Label, asked from the project itself with terms | Times given | First result right |
|---|---|---|
| strong | 7 | 7 |
| likely | 30 | 21 |
| weak | 11 | 7 |

- **"Strong" can be trusted, "likely" has to be read first.** It was right in 21 of 30. With the right function taken out, a search over the other projects still said "strong" 5 times and "likely" 18 times out of 48. DevX projects share copies of the same functions, so some of those are right in their own way; this was not checked one by one.
- **These questions are easier than the 38 above.** DevX names things clearly, so in 14 of the 48 the agent guessed the exact name. Of the other 34 the top 5 had 33.
- They show whether a function that was reused is found. They cannot show what nobody noticed.
- 354 functions and components exist in two or more of 12 DevX projects with nearly the same code, about 12,600 lines. Part of that comes from shared starters.

**Links through shortcuts.** DevX projects import most things as `@/lib/price`. Since 28 December these are followed: through `tsconfig.json` and whatever it extends, the repo's own packages, default exports and `require()`. Before, 39% of the exported TypeScript functions in 12 DevX projects had a known user, now 73%. TypeScript's own resolver gives the same file for all 13,232 imports in 6 projects that both could resolve, and it found none that is missing here.

## How new commits get in

`graph.py watch` asks once a minute what the newest commit of every repo is, with one question to GitHub per 100 repos. It then fetches only the repos that changed, reads only the files that changed, and makes only the vectors that are missing. The result is the same index as one made from the start; a test compares them.

| Measured on one Mac | Time |
|---|---|
| Nothing new in 300 projects | 0.3 s a round |
| One new commit among 300 small projects | 0.9 s, plus fetching it |
| A new commit in a DevX project, from noticing it to finding the function | about 3 s |
| 3 changed files in Kibana, 94,000 files | 29 s (from the start 48 s) |
| 12 DevX projects from the start | 9 to 14 s |
| The running server takes in a changed project, 343,000 functions loaded | 1.4 s |
| 24 people searching 12 DevX projects at the same moment | 1.2 s each, 14 answers a second |

- **What failed is tried again** after 2, 4, 8 minutes, at most an hour, and does not hold up the other projects. Until then the old index stays in use.
- **Once an hour everything is checked,** also without a new commit. An index that was damaged, deleted or made by an older version of this tool is made again.
- **Only what is committed counts,** and only on the main branch. `graph.py follow` shows your own branch instead.
- `watch FOLDER` sees what is in the clones on this machine and never fetches: a merge on GitHub is seen after your next `git pull`. `watch --github` sees it by itself.

## What moved the search result

All on the 38 test questions, right function in the top 5. These rows are from 22 December, before the rebuild.

| Set-up | Top 5 | Top 50 |
|---|---|---|
| Plain search, raw code by words | 4 | 14 |
| Plain search, raw code by meaning | 5 | 11 |
| Index, words only | 9 | 14 |
| Index, words and meaning | 7 | 17 |
| The same, re-ranked by users and tests | 11 | 17 |
| Plus generic names, phrases, a draft of the code and nearness | 27 | 32 |

The biggest step is the query, not the graph. The agent first writes 4 to 6 names such a function might have, 2 or 3 general descriptions and a short draft. All of them are searched and merged. Re-ranking by users and tests added about 4.

**One line per function.** Only 33% of exported functions have a comment. A model wrote one line each for a pool of 448 functions. Searching with the to-do text alone, the top 5 went from 27 to 37 of 49. This pool is small, so read it as a direction, not a score for a full repo. It is not part of the 27 of 38.

## How good the links are

Guessed links were compared with exact ones: SCIP for Backstage (TypeScript), Go's own type checker for Kubernetes. The small Go program that did the second one was removed on 29 December 2026.

| How the link was guessed | Backstage, right | Kubernetes, right |
|---|---|---|
| Through an import | 97% | 98% |
| Same file | 95% | 100% |
| Same package | does not apply | 99.7% |
| Only one function has that name | **33%** | **53%** |
| All guesses | 88% | 84% |
| Share of exact links the guesses found | 91% | 69% |

Name-only guesses are marked `guess` in the edge table. Don't rank or decide on them. Most missed links are method calls, which need SCIP or a type checker.

## Compared with codebase-memory-mcp

[codebase-memory-mcp](https://github.com/DeusData/codebase-memory-mcp) (0.13.0) also builds a code graph for agents, for a wider purpose. It was given the same 38 questions and the same search terms, in every search mode it has.

| | This project | codebase-memory-mcp |
|---|---|---|
| Right function in the top 5 | **27 of 38** | 13 of 38 (its best mode) |
| Right function first | **19 of 38** | 4 of 38 (its best mode) |
| Meaning search | Code-trained word vectors, then a model that reads request and code together | Code-trained word vectors, given as keywords |
| Says how sure a match is | **Label, checked on test questions** | A raw score |
| Makes the agent reuse what it found | **Yes, with the lock** | No |
| Languages | 17, and Vue, Svelte and notebooks | **About 165** |
| Links between functions | Guessed, exact ones optional | **Built-in type resolution** |
| Keeps its index fresh | Updates by itself, from commits | Updates by itself, from files |
| Searches other projects in the same question | **Yes** | One project per search |
| Install | Python and packages | **One file** |

For "does this function already exist", use this one. For exploring a codebase, following calls or other languages, use theirs. The search comparison is not fully even: it was not built for this task, and this project also uses the draft and the file being edited.

Taken over from it: vectors trained on code, computed when indexing; database indexes; a warning when the index is behind; a finished index replaces the old one only at the end; pinned and checksummed models; indexing in-house vendor code; a real test suite.

## Real failures

- **se10, Sentry, rewritten knowingly.** The to-do was to pick the checks for a detector type. The plain agent wrote 27 lines and reported that they largely duplicate `get_detector_validator` in the next file. With the lock it wrapped that function.
- **kb12, Kibana, rewritten knowingly.** `useCancellableSearch` already exists under the same name. Both unlocked agents found it, listed faults in it, and wrote about 70 lines each. With the lock it became 4 lines. A real change would also need the package added to two config files.
- **gr3, Grafana, weak lock.** The agent locked a small styling helper and still wrote about 70 lines of drag code by hand.
- **se4, Sentry, not found by search.** The to-do talks about Microsoft Teams cards. The answer is a general nested lookup, `get_path`. The first query missed, and still does. A locked agent found it by asking again in general words.
- **kb8, Kibana, and se8, Sentry,** are not in the first 200 results, before or after the rebuild.
- **k84, Kubernetes, fixed.** `cpuset.Parse` is under `vendor/` and was not stored. It now comes first.
- **A text check on the finished code is not enough.** Comparing new code with existing code caught 15 of 48 real rewrites, and also stopped 49 of 240 ordinary functions. Some of those 49 are real duplicates already in the repos.

## What to fix first

1. **Lock before writing.** This moved reuse from 2 to 7 of 10, more than any search change would.
2. **Make the lock cover the main job.** The check now refuses more than 30 new lines around one locked call unless there is a reason. It flags gr3 and kb6. This was added after this agent test.
3. **Ask in general words.** Make names and phrases required, as the runner and the MCP tool do.
4. **Write one line per exported function,** starting with those that have no comment. This is the largest search gain not yet built.
5. **Use exact links where you can,** and drop name-only guesses from ranking.

Your first version was not available to look at, so where it failed is an inference. If it indexed raw code and searched with the to-do's own words, stage 3 would fail. If it only advised the agent to reuse, stage 4 would.

## Runner bugs the fresh session found

- It took any `TODO(...)` in the file as unfinished work, so one finished to-do was refused three times. Fixed, then the same code passed.
- It let a session submit to-dos it had never been handed. Fixed: `find`, `lock` and `submit` now need `next` first.

## What was not tested

- **Plain search with the agent's search terms.** It was not run on these questions, so part of the gap to 27 may not be the graph's.
- **Private code.** These repos are public and the model may remember them. The search scores use guesses made without the feature's real names to limit that. The agent test has no such protection.
- **Size and luck.** 10 to-dos, one run each, one model. The gap between 2 and 7 is clear, the exact numbers are not.
- **Fairness of the questions.** They come from later commits where a maintainer replaced a hand-written function with an existing one. That is real, but it leans towards small helpers. None came from Medusa or Beam, so those two and Java are indexed but not scored.
- **Tests.** Only 5 of the 10 to-dos could run without installing the projects: k82, k83 and kb6 with the projects' own tests, kb15 and se4 with short tests written here. The other 5 were only parsed and checked for the call.
- **Exact links** were checked on 2 of the 8 repos.
- **Reuse by agents with the rebuilt search.** The rebuild was scored on finding only. Finding with terms is about level, so expect the lock, not the search, to decide stage 4.
- **Larger embedding models.** `bge-small` and a Jina code model gave no clear gain on the practice questions and took about 100 times longer to index. Bigger ones were not tried.
- **`watch --github` on the DevX organisation.** It was run on a public one with 11 repos, and `sync FOLDER` on 12 real DevX clones, which are indexed in this folder now.
- **Weeks without a restart.** The longest run of `watch` was minutes. Failures, retries and the hourly check were tested with a clock set by hand.
- **More than one machine.** Everything here runs on one computer, for whoever can use it.
- **Whether agents make good use of results from other projects.** Only finding them was scored.
- **The hook inside a live Claude Code session,** and pgvector. The hook and the MCP server were run by hand and answered correctly. The Postgres tables were loaded with Backstage and queried.

## The repos

Indexed at their mid-June 2026 commits, about 170,000 code files, 618,000 functions and classes, 1.6 million links. Later commits were kept back to make the questions.

Kibana, Sentry, Grafana, Kubernetes, Airflow, Beam, Backstage, Medusa.

## Run it on your own repos

Needs git and Python 3.11 or newer (tested on 3.13). It reads the repo through git and does not run or install anything in it. The `models` step downloads about 180 MB from Hugging Face, once; after that nothing leaves your machine, unless you set up the shared index below.

```
python3 -m venv .venv && source .venv/bin/activate
cd code
python3 -m pip install -r requirements.txt
python3 graph.py models
python3 graph.py add /path/to/repo --name myrepo
python3 server.py
```

**Many projects.** `sync` indexes the main branch of every project it finds, once. `watch` does the same and then keeps running. A running server picks the changes up by itself.

```
python3 graph.py sync ~/projects --owner my-org      # the clones on this machine; --owner leaves other people's repos out
python3 graph.py sync --github my-org                # everything in the organisation, through your `gh` login
python3 graph.py watch --github my-org               # the same, and then every new commit within a minute or so
python3 graph.py follow ~/projects/shop              # my own branch of this one, as soon as I commit; undo: unfollow shop
```

With `--github` a copy of each repo is kept under `code/repos/`. For to-dos with the lock, run `todo.py add` inside your own clone of the project.

A project is recognised by where it was cloned from. It keeps its name in later runs, and a second clone does not become a second project. Of two different projects called `backend`, the second gets its owner's name in front. `graph.py remove NAME` deletes a project's index and copy, never your clone. `sync --github` names the projects whose repo has left the organisation, so that you can remove them.

**After an update of this tool** the next `sync` makes every index again, and a running `watch` does so within the hour. Restart `watch` and the server to run the new code themselves.

In this folder that is done: `.venv` has the packages, `code/models` the two models, and 12 DevX projects are indexed. `source .venv/bin/activate`, `cd code` and `python3 server.py` are enough.

In a second terminal, with `.venv` active as well:

```
python3 find_existing.py myrepo "what you need" --file src/file/you/edit.ts --names formatPrice,toMoney --phrases "format an amount with currency|price to string"
claude mcp add code-graph -- "$(which python3)" "$PWD/mcp_server.py"
```

To-dos with the lock, one fresh session each. Give each session its own `TODO_SESSION` name:

```
python3 todo.py add t1 --repo myrepo --file src/cart/total.ts --title "show the cart total with currency" --test "npm test -- total"
TODO_SESSION=s1 python3 todo.py next
```

`next` tells the session what to run after that. `hook.py` holds the settings snippet that blocks edits to a file until its to-do is locked.

With 13 projects and 342,000 functions loaded, about what 300 such projects would hold, the server starts in 2.5 seconds and uses 2.7 GB of memory, for a moment more while it takes in changes. A search takes about 0.5 seconds in the own project and as much again for the others.

`graph.py list` shows how far each index is behind its repo and which projects are private. Indexes and models are kept next to the code; set `CODE_GRAPH_HOME` and `CODE_GRAPH_MODELS` to keep them elsewhere. The server listens on port 8765 of this machine only; `CODE_INDEX_PORT` changes it, for the server and for the tools that call it.

## One shared index for millions of functions, on Spanner

The index above lies in the memory of one machine: about 4 GB for every million functions, on each machine that searches. With `CODE_GRAPH_SPANNER` set, all projects are in one Google Spanner database instead, and the server keeps nothing per function. The search, its ranking, the labels and the agent's tools are the same.

**It has not run on a real Spanner yet.** What was checked is listed under "What is checked" below.

```
python3 -m pip install -r spanner/requirements.txt
export CODE_GRAPH_SPANNER=my-project/my-instance/code      # project/instance/database
python3 shared.py setup                                    # makes the database and its tables
python3 graph.py sync ~/projects                           # indexes here as before, then sends what changed
python3 shared.py vectors                                  # once, when the first projects are in
python3 server.py                                          # answers from Spanner
```

Without a Google account, on a laptop with Docker, in Google's free emulator. It forgets everything when it stops:

```
docker run -p 9010:9010 gcr.io/cloud-spanner-emulator/emulator
export SPANNER_EMULATOR_HOST=localhost:9010 CODE_GRAPH_SPANNER=test-project/test-instance/code
python3 -m pytest spanner/tests        # the same questions to the emulator and to the stand-in that the tests use
```

**On Google Cloud** the instance has to be of the Enterprise edition, because word search, search by meaning and the graph need it. Sign in once with `gcloud auth application-default login`. A free trial instance has all three. An instance costs money from the moment it exists, so `setup` makes only the database, never the instance.

| Command | What it does |
| --- | --- |
| `shared.py publish [NAME]` | sends what changed in the projects indexed here; `graph.py sync` and `watch` do it by themselves |
| `shared.py vectors` | makes the vector indexes; run it again when much of the code is new, because Spanner does not regroup vectors by itself |
| `shared.py list` | which projects are in it |
| `shared.py remove NAME` | takes one out; `graph.py remove` only forgets it on this machine |

**How a question is answered.** All lists of one question (names, words, words of the code, meaning) are one query. Spanner's own word score does not know how rare a word is in your code, so the server weighs the words itself, lets Spanner pick 300 functions, and puts those in order with the same formula as before. In the own project every vector is compared. Over all other projects the vector index is used, which is faster and can miss a few.

**What a commit costs.** Only functions and links that changed are written. A project goes on answering from its old index until the last step. A machine that indexes and a machine that serves can be two different ones.

**What Google gets.** Names, paths, signatures, comments, owners from CODEOWNERS, the words of the code and the vectors. Not the code itself: it is read from git, and the server makes a copy of a GitHub repo when somebody reads code that is not on its machine. Ask before you publish code of a client.

**Private** projects are marked in the shared index before anything of them is sent. One machine can make a project private for everybody; only `graph.py share NAME` undoes it. As before this hides results. It is not access control: whoever may read the database can read all of it.

**What is checked.**

- On a stand-in for Spanner that lives in memory, with the 8 big repos and the benchmark's 114 questions, asked with search terms in the project itself: the right function was in the top 5 for 86 of them, and for 87 with the index in memory. This was with a simple stand-in for the embedding model and without the reranker, so read it as a comparison of the two, not as a score.
- The tables and every query pass a checker for Spanner's grammar.
- Not checked: speed, cost and the vector index at millions of functions, on a real instance. That is the next thing to measure.

**Exact links, optional.** For TypeScript run `python3 -m optional.scip_tsconfig`, then `scip-typescript`, `optional/scip_dump.mjs` and `python3 -m optional.exact_scip`. **Postgres:** run `optional/schema_postgres.sql`, then `python3 -m optional.to_postgres`. All from `code/`.

## Check it

```
python3 -m pip install pytest coverage
python3 -m pytest code
python3 benchmark/run.py --repo sentry --split dev --out /tmp/ranks/new
python3 benchmark/report.py /tmp/ranks/new
```

The 434 tests take about three minutes. Two of them need the models and four files need `spanner/requirements.txt` or the emulator; they are skipped without. The benchmark needs the repo indexed at the commit named in `questions.csv`. Set weights on `dev` and `practice` only, and score `test` once at the end.

**House rules.** No file has more than 80 lines and no folder more than 10 files; a test fails otherwise. A file reads from top to bottom: a function stands above the smaller ones it calls. Only a few files that hold small helpers for the whole tool have the most basic one first. The tests of a folder are in its own `tests/`.

## What is in the folder

The programs you start are directly in `code/`: `graph.py` (index and keep up to date), `server.py`, `find_existing.py`, `mcp_server.py`, `todo.py`, `hook.py` and `shared.py` (the shared index). `step.py` is started by `graph.py`. Each is short and calls the folders below, which are listed in the order in which a repo goes through them.

| Folder in `code/` | What it does |
| --- | --- |
| `commands/` | what `graph.py` does, one file per command; `upkeep/` looks for new commits and indexes only what changed |
| `projects/` | the git repos outside this tool: finding, naming and copying them, asking git and GitHub |
| `settings/` | what is remembered between runs: which repos are known, which are private, which version made an index |
| `parse/` | from the text of a file to its functions, imports and calls; `scan/` does that for a repo |
| `link/` | from an import to the file it means |
| `indexing/` | from a scan to the database (`inventory/`, `links/`) and the vectors (`vectors/`) |
| `indexed/` | one indexed project as it lies on disk |
| `meaning/` | the two small models |
| `search/` | from a request to a short list of functions; `finder.py` is one question from start to end, `ranking/` has all weights and the label |
| `bring/` | bring code of one project into another, with all it needs |
| `tools/` | what a coding agent such as Claude Code connects to; there is no agent in here: `server/`, `mcp/`, `todo/`, `check/`, and the `texts/` it reads |
| `spanner/` | the shared index: its tables (`schema/`), sending a project to it (`publishing/`), asking it (`store/`) and searching it (`searching/`) |
| `optional/` | exact links and Postgres |
| `testing/` | small repos and stand-ins that all tests share |

Next to `code/`:

- `benchmark/`: scores the search that ships on questions with known answers.
- `questions/questions.csv`: the 50 questions with their answers and the commit each came from. 12 were used to set the weights, 38 only to score.
- `questions/blind_terms.json`: search terms for those 50, written by an agent that saw neither the repo nor the answer.
- `questions/practice.json`: 64 written questions, only for setting weights.
- `questions/devx.json`: 97 questions from the history of 5 DevX projects. They quote client code, so they are kept inside DevX and are not in the git repository.
- `results/`: rank per question and search scores. `first_version/` is from 22 December, with what each agent wrote and the to-do store after both sessions; `second_version/` is the rebuilt search; `third_version/` is the search over many projects. Results on the DevX questions are not in the git repository, because they name client projects.
