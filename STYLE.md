# Coding style

How Joseph wants code written and reviewed, in this repo and in his other projects (the Spanish
flashcard app too). Every rule here is one he stated himself; the link after each goes to where he
said it. The first part holds for any language; the Python part adds what's specific to this repo's
Python. The last part holds only for this repo, the Echo House fight simulator.

Abbreviations in the links: #11 is [issue 11](https://github.com/aaron-p-lehmann/echo-house-sim/issues/11),
and PR numbers are this repo's pull requests.

## Any language

### Readable first

- Write code Joseph can read, review and change himself: "The goal is so I can read it, both to
  provide you with better reviews and so I can branch and code myself, if necessary."
  ([#11](https://github.com/aaron-p-lehmann/echo-house-sim/issues/11#issuecomment-8044324700))
- No single-letter names, for variables, parameters or attributes. "Letters for variable names are
  almost always a code smell." The one near-exception is an index into an array, "although in that
  case you probably want to be iterating over the iterable directly."
  ([#11](https://github.com/aaron-p-lehmann/echo-house-sim/issues/11#issuecomment-8041843335),
  [#11](https://github.com/aaron-p-lehmann/echo-house-sim/issues/11#issuecomment-8044324700))
- One statement per line. "Definitely disallow a; b." A one-line `if x: y` is a judgment call that
  "usually should be split", depending on how complex the condition and the result are; one that
  stays is marked so the linters accept it.
  ([#11](https://github.com/aaron-p-lehmann/echo-house-sim/issues/11#issuecomment-8041843335),
  [PR 14](https://github.com/aaron-p-lehmann/echo-house-sim/pull/14#discussion_r5049229200))
- Lines up to 100 characters.
  ([#11](https://github.com/aaron-p-lehmann/echo-house-sim/issues/11#issuecomment-8041843335))
- Clear function names. Tiny helpers need no docstring if their name says what they do; larger
  functions have one.
  ([#11](https://github.com/aaron-p-lehmann/echo-house-sim/issues/11#issuecomment-8041843335))
- Be explicit rather than clever: for example, test labels written out on each test file, not
  looked up through a dict-based alias.
  ([PR 3](https://github.com/aaron-p-lehmann/echo-house-sim/pull/3#discussion_r5039135223))
- "Dead code is bad code."
  ([PR 3](https://github.com/aaron-p-lehmann/echo-house-sim/pull/3#discussion_r5039559031))

### Don't repeat yourself

- A fact lives in one place. Don't restate in a comment or a data file what the code or a document
  already says: "Putting it here is a DRY violation and is asking for bitrot." A monster's
  capabilities and tactics belong in the campaign document (for the table) and in the code (for the
  simulation): "monster tactics go in the docs, because they'll be in the campaign regardless of
  party composition." The party's tactics belong in the simulation only. A data file's note holds
  only the fight's name and the document it comes from.
  ([PR 14](https://github.com/aaron-p-lehmann/echo-house-sim/pull/14#discussion_r5049566562);
  monster tactics: Dec 25, the ghouls task)

### Linters and formatters

- Lint the code and the data files with linters, not with tests: "This should not be part of the
  automated tests. We should run a linter on our json and python files."
  ([PR 8](https://github.com/aaron-p-lehmann/echo-house-sim/pull/8#discussion_r5041643638))
- Never turn a check off globally: "Somewhere or other there will almost always be a situation
  where the check would be useful." Allow an exception on the line or block where it applies.
  ([#11](https://github.com/aaron-p-lehmann/echo-house-sim/issues/11#issuecomment-8041843335))
- No autoformatter as a standing tool: "I don't like running autoformatters as a general thing."
  One run to clean up existing code is fine.
  ([#11](https://github.com/aaron-p-lehmann/echo-house-sim/issues/11#issuecomment-8041843335))

### Data files (JSON)

- Two-space indents.
  ([PR 8](https://github.com/aaron-p-lehmann/echo-house-sim/pull/8#discussion_r5040754040))
- A coordinate goes on one line, like `"at": [4.5, 6]`, because it is one value: splitting its x, y
  and z apart is like splitting a number's whole and decimal parts. A short array isn't kept on one
  line just for being short.
  ([PR 14](https://github.com/aaron-p-lehmann/echo-house-sim/pull/14#discussion_r5049280448),
  [PR 17](https://github.com/aaron-p-lehmann/echo-house-sim/pull/17#discussion_r5049986854))
- Don't bake in what should be passed in when the code runs (in this repo: a fight doesn't fix the
  party's level or members).
  ([PR 8](https://github.com/aaron-p-lehmann/echo-house-sim/pull/8#discussion_r5040786649))

### Tests

- Test each function on its own, and parametrize tests that differ only in their inputs and
  expected results (Dec 23, shared tests task).
- Don't write automated tests of individual settings files. Test how settings files are built in
  general, and check a file when it's loaded for use, raising a clear error then (Dec 24).
- Name each test so it says what it checks.
  ([PR 3](https://github.com/aaron-p-lehmann/echo-house-sim/pull/3#discussion_r5039607201))
- Keep the test suite small enough to follow: it "shouldn't be so complex that it needs 1000
  tests." ([issue 12](https://github.com/aaron-p-lehmann/echo-house-sim/issues/12))
- Tests must pass, with line coverage of at least 90%, before a pull request can merge (Dec 23,
  when this repo was set up).

### Pull requests and issues

- Open a draft pull request as soon as work starts on a branch, so Joseph can follow the changes
  (Dec 24).
- One concern per pull request ("New PR for the readability cleanup", "Yes make the package PR"),
  and separate commits for separate changes in one pull request.
  ([PR 8](https://github.com/aaron-p-lehmann/echo-house-sim/pull/8#discussion_r5047670891),
  [PR 14](https://github.com/aaron-p-lehmann/echo-house-sim/pull/14#discussion_r5049432782),
  [#11](https://github.com/aaron-p-lehmann/echo-house-sim/issues/11#issuecomment-8043730851))
- Ask design questions as replies on the pull request, so other people and agents working on it
  can follow the conversation (Dec 24). Ask each one as a review comment on the line of the diff
  it's about, so Joseph can reply in a thread and resolve it; a top-level comment is only for a
  question that touches no code (Dec 24).
- When a review comment needs a code change: reply first with what will change, then push, then
  reply again (Dec 24).
- Future work goes into the issue tracker, not TODO comments: "you should make issues, rather than
  TODOs."
  ([PR 3](https://github.com/aaron-p-lehmann/echo-house-sim/pull/3#issuecomment-8012183372))
- In a public repo, commits carry a placeholder email, never Joseph's real address.

## Python

- The code conforms to PEP 8.
  ([PR 17](https://github.com/aaron-p-lehmann/echo-house-sim/pull/17#discussion_r5050053094))
- flake8 and pylint, both at 100 characters, run by `./lint.sh`.
  ([PR 8](https://github.com/aaron-p-lehmann/echo-house-sim/pull/8#discussion_r5041643638))
- A method's first parameter is `self`: "self. Always self."
  ([#11](https://github.com/aaron-p-lehmann/echo-house-sim/issues/11#issuecomment-8041843335))
- A one-line `if x: y` that stays carries `# noqa: E701  # pylint: disable=multiple-statements`.
  ([#11](https://github.com/aaron-p-lehmann/echo-house-sim/issues/11#issuecomment-8041843335))
- Import the modules you use directly, not a parent module imported only for what it does to the
  path. ([PR 14](https://github.com/aaron-p-lehmann/echo-house-sim/pull/14#discussion_r5049300495))
- Import the module by its full path and name things through it: `import a.b`, then `a.b.c` in the
  code, never `from a import b`, for modules too. A name pulled in with `from` reads as an undefined
  variable until you scroll to the top. The exception is a third-party library whose docs show
  another style.
  ([PR 17](https://github.com/aaron-p-lehmann/echo-house-sim/pull/17#discussion_r5050049047),
  [PR 17](https://github.com/aaron-p-lehmann/echo-house-sim/pull/17#discussion_r5050469677))
- Organize code as packages, with imports handled through the packages' `__init__.py`, rather than
  adding folders to `sys.path`.
  ([PR 14](https://github.com/aaron-p-lehmann/echo-house-sim/pull/14#discussion_r5049396468))
- Use dataclasses and type hints, and check that the typing is correct as part of the tests: mypy
  in strict mode, run by `./lint.sh` in the tests check on GitHub, so every function has hints and
  a wrong type fails the check like a failing test (Dec 24,
  [PR 19](https://github.com/aaron-p-lehmann/echo-house-sim/pull/19#issuecomment-8048251906)).
- Mark tests with explicit labels, written out on each test file, like
  `pytestmark = [pytest.mark.mara_banshee, pytest.mark.room_30, pytest.mark.present]`.
  ([PR 3](https://github.com/aaron-p-lehmann/echo-house-sim/pull/3#discussion_r5039135223))

## This repo only (the Echo House fight simulator)

These come from Joseph's reviews here and don't necessarily hold in other projects.
([PR 17](https://github.com/aaron-p-lehmann/echo-house-sim/pull/17#discussion_r5050009257))

### Settings files

- A field that belongs to every object of a kind is in that kind's schema and has a default, even
  if it's a sentinel meaning "not set", rather than being optional.
  ([PR 8](https://github.com/aaron-p-lehmann/echo-house-sim/pull/8#discussion_r5041613435),
  [PR 8](https://github.com/aaron-p-lehmann/echo-house-sim/pull/8#discussion_r5041664885))
- Every object must follow its schema, but objects needn't all start from the same defaults file.
  ([PR 8](https://github.com/aaron-p-lehmann/echo-house-sim/pull/8#discussion_r5041628321))

### Settings objects

From Joseph's standard of Dec 23 (in the shared tests task):

- Code takes a settings object built from a generic object (JSON, YAML or a dict) that checks
  every value and gives a clear error message.
- One function per setting (settings that can't work apart share one), and the functions don't
  depend on each other.
- A bad value raises an exception, so it's easy to test.
