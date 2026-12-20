# Security

## Reporting a problem

Please report a suspected vulnerability privately, through this repository's
"Report a vulnerability" button (GitHub private vulnerability reporting), and
not in a public issue.

Never paste a real credential, a private model name or a real source tree into
an issue, a pull request or a report. To show a failure, use the synthetic
`target/` repository that ships here, as this project's tests do.

## What this project does and does not protect

`aia run` lets a language model write files and run `pytest` inside a scratch
copy of the bundled `target/` repository. Read this before you point it at
anything else.

* **It is not a sandbox.** The test subprocess runs as your user, in a scratch
  directory, with a minimal environment (no API keys, a throwaway `HOME`), a
  timeout, and a pytest plugin that makes Python's `socket.connect` and
  `connect_ex` refuse every address except this machine. That blocks outbound
  TCP connects made through those two calls; it does not cover UDP `sendto`,
  `_socket` used directly, or a child process. It stops accidents. It does not
  stop code that is written to escape: a model-written test can still read any file your user can
  read, spawn processes, or reach the network by means other than Python
  sockets. Run evaluations on a machine and account you are willing to expose
  to model-written code, or inside a container or virtual machine.
* **Paths are confined, not isolated.** The agent's file tools refuse absolute
  paths, `..` and `~`, but they act on a real directory.
* **Credentials.** The harness reads `ANTHROPIC_API_KEY` from the environment of
  the `aia run` process only, sends it only to the API address you configure
  (default `https://api.anthropic.com`), never writes it to a result file, and
  does not pass it to the test subprocess. Error messages from the API are
  clipped and stored in the run record; they contain the server's reply, not
  your key. Stored transcripts have home directories and the scratch path
  replaced, but they contain whatever the model and the tools said: read a
  results folder before you publish it.
* **Local models.** `aia run --model ollama:<name>` talks to the Ollama address
  you give (default `http://localhost:11434`) and nothing else.

## Supported versions

The latest release.
