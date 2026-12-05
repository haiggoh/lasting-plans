# Inversion pass — why each rule has the shape it has

Item 10 of the layer. "Invert, always invert" (Jacobi, popularised by Charlie Munger's 1986 Harvard
School speech on how to guarantee a miserable life): many problems are best solved backward. In
planning that means asking what would make the plan fail, then making sure the plan does not do it.
The evidence below fixes HOW the pass is run, because a naive version measurably does little.

| Rule in item 10 | Evidence |
|---|---|
| Frame failure as **certain** ("it failed — why?"), not as possible risks | Mitchell, Russo & Pennington (1989), *Back to the future: Temporal perspective in the explanation of events*, J. Behavioral Decision Making 2(1) — explanations got richer when the outcome was treated as certain; the tense itself mattered little. The often-quoted "30% more reasons" is Gary Klein's summary in his 2007 HBR premortem article, not a figure in the abstract. Veinott, Klein & Wiggins (2010), ISCRAM — of the critique methods tested (pros/cons, cons-only, premortem), the premortem reduced overconfidence in a plan the most. |
| Each cause must become a **DETECT** at an **AT** step, not prose | Newby-Clark, Ross, Buehler, Koehler & Griffin (2000), J. Experimental Psychology: Applied 6(3) — people generated pessimistic scenarios and then disregarded them for their own predictions (they did use them for other people's). Implication: a failure story the plan author writes alone changes little unless it is converted into a check that runs. |
| Every **DON'T** carries its **INSTEAD**; keep the list short | Jang et al. (2022), *Can Large Language Models Truly Understand Prompts? A Case Study with Negated Prompts* (arXiv 2209.12711) — models often perform the task as if the negation were absent, and get worse with scale (inverse scaling). Truong et al. (2026, arXiv 2601.21433) — negated prohibitions flip into endorsements far more often than affirmative phrasing. An ironic-rebound study (2025, arXiv 2511.12381) — "do not mention X" raises X, more so under longer context load. Anthropic's prompting guidance: tell the model what to do instead of what not to do. |
| Repeat each line inside its task | Same rebound/load finding: the prohibition must sit next to the action it governs, not only in a header far upstream. Matches this repo's observation that a review gate stated only in a plan header gets skipped. |

## A worked line

Weak (bare negation, no detector): *Never edit the plugin cache.*

Done:

- **DON'T** edit `~/.claude/plugins/cache/<plugin>/` to make a test pass → **INSTEAD** edit the
  source repo, bump the version, `claude plugin update <plugin>` → **DETECT** after the refresh,
  grep the installed copy for the new text; absence = the update did not land → **AT** the ship task.

A false-success line inverts the definition of done: **False success:** tag pushed and suite green
but the installed copy is the old version → **DETECT** the same installed-copy grep → **AT** the ship
task.
