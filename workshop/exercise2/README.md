# Exercise 2: write the instructions, see the score (25 minutes, needs a model)

1. Read `target/` for five minutes. Decide what an agent could not work out from the code alone.
2. Copy `instructions_template.md` to `my_instructions.md` and write the lines you would give an agent.
3. Run it against five development tasks:

   ```
   aia workshop 2 --file my_instructions.md --model ollama:gpt-oss:20b
   aia workshop 2 --file my_instructions.md --model ollama:gpt-oss:20b --tasks d02,d06   # two small tasks, faster
   ANTHROPIC_API_KEY=... aia workshop 2 --file my_instructions.md --model anthropic:claude-haiku-5-5
   ```

   The agent loop, the checks and the hidden tests are the ones used for the experiment. Your file replaces the
   guidance; nothing else changes. The output lists, per task, whether the tests passed and which conventions the
   change broke, then your score next to the stored baselines for the same tasks (no guidance, long file, short
   file, short file plus check) when `results/dev/` has them for your model.
4. Look at one run in full: `aia inspect --results <your results> --split dev --model <model> --transcript`
   (exercise 2 does not store runs; use `aia run --split dev ...` to keep them).

With five tasks one task moves a score by 20 points or more. A gap that size is not an effect.
