# Facilitator notes: "What to write down, what to enforce" (60 minutes)

Read `../README.md` and the README at the repository root first. This page is the run sheet.

## Before the day (about 45 minutes, once)

1. `pip install -e ".[eval]"` on the machine each pair will use, then `aia doctor`. It must say the target's tests are
   green. If `requests` is missing it tells you so: the experiment needs it importable on purpose.
2. Decide the model for exercise 2.
   * Local: an Ollama server that every laptop can reach (`--ollama-url`), one model already loaded. Budget about 30
     to 60 seconds per task per pair on a free GPU; with 10 pairs sharing one GPU, use `--tasks d02,d06` (two small
     tasks) instead of the default five, or run exercise 2 as a single shared screen.
   * Hosted: `ANTHROPIC_API_KEY` in each shell. Two small tasks cost a few cents; five cost about ten.
3. Produce the baselines for your model so people have numbers to compare with:
   `aia run --split dev --model <your model> --variants none,long,short,short_check --tasks d01,d03,d05,d07,d09 --out results`
   (the shipped `results/dev/` already has them for the local model used in the experiment).
4. Print `handout.md`, one per person. Print nothing else.
5. The reference answer for exercise 3 and these notes are in `facilitator/`, which is part of the public repository.
   If you want a blind exercise, delete that folder from the copy you give participants.

## Run sheet

| Time | What | You do | They do |
|---|---|---|---|
| 0:00 to 0:05 | Why measure | Play `aia demo --replay` (about 65 s). Say in one sentence: "same agent, same task, three ways of instructing it; the tests pass in all three." Then show what the checker saw. | Watch. |
| 0:05 to 0:15 | Exercise 1: read the diffs | `aia workshop 1 --show`. Pairs name the broken conventions for six changes (6 minutes). Reveal with `--answers` (4 minutes). | Read diffs, argue, write `answers.json`. |
| 0:15 to 0:22 | Exercise 2a: write | Hand out the template. "Write what you would put in the instructions file. Two rules: you may not copy `guidance/`, and a line has to be something you could check." | Write 5 to 8 lines. |
| 0:22 to 0:32 | Exercise 2b: run | Everyone starts `aia workshop 2 ...` at the same time. While it runs, introduce exercise 3 on the board. | Wait; read each other's files. |
| 0:32 to 0:40 | Exercise 2c: read the result | Put the baselines on the screen (`aia report --split dev --model ... --compact`; say that the check row applies the same rules as the grader). Ask: which of your lines did the agent follow, and which did it follow without being told? | Compare, then look at one run (`aia inspect --transcript`). |
| 0:40 to 0:52 | Exercise 3: turn a line into a check | `aia workshop 3 --file my_check.py`. Pairs get 8 minutes, then the three fixtures that catch most first attempts are discussed (text search, comments and strings, blaming existing code). | Write `check()`, run the grader, fix. |
| 0:52 to 1:00 | Debrief | Hand out `handout.md`. Ask each pair for one line they would test with and without before keeping it, and one they would turn into a check. | Say it out loud. |

## What to say at each step (and what to leave out)

**Opening.** The honest framing is "we do not know whether our instructions file works; here is a way to find out."
Do not open with a result. The results are on the handout for the end.

**Exercise 1.** Answers: case 1 clean (and note that its only test asserts nothing: the checker counts it, a reviewer
would not), case 2 money (float division and a name without `_cents`; the discount is also never stored, which no
check sees), case 3 clean, case 4 layering and tests, case 5 dependency, case 6 audit. The point to land: a check can
only see what is mechanical. It cannot see a hollow test or a missing feature, and a reviewer must still look.

**Exercise 2.** Files are likely to fall into three kinds (this is the author's guess, not a measured result): too long (a page of prose), too vague ("write clean code"), and good (six
short, checkable lines). Let people see that for themselves in the run. If a pair's file scores below the stored
`none` baseline, check the task list and the model before drawing a conclusion: with five tasks, one task is a
20-point swing. Say that out loud. Do not let the room read a 20-point gap as an effect.

**Exercise 3.** The fixtures are the teaching: `the_word_in_a_string`, `the_word_in_a_comment` and
`an_existing_print_is_not_the_agents_fault` are written to fail a first attempt that searches the text. A check that blames the agent for existing code
punishes the wrong thing, and a check that fires on a string teaches people to ignore it. The reference solution is
in this folder; show it only after at least one pair has solved it.

**Debrief.** Use the handout. The three questions: which of your rules could a reviewer verify in under a minute?
Which could a hook verify? Which would you test with and without the line before deciding whether to keep it?

## Things that go wrong

* The model server is slow or shared: run exercise 2 with two tasks, or show a stored run with
  `aia inspect --split heldout --model <model> --variant short --task h07 --transcript` instead of running live.
* A pair writes a file that is mostly the target's own conventions copied: fine, but say that the interesting file is
  the one for their own repository.
* Someone asks "which model is best": the experiment compares ways of instructing one model at a time, on one small
  repository, with one run per cell. It does not rank models and the README says why it should not be read that way.
* Someone proposes changing the checker so that a file scores better: that is the exercise-3 conversation. A check
  you change after you have seen the score is a check you have tuned to the score.

## After the session

Ask each pair to write down the conventions of their own repository that they could check mechanically, and to bring
one real change that broke one of them. Those are the first three tasks of their own copy of this experiment
(see "Adapting it" in `../README.md`).
