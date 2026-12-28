# The spec for `has_dotdot` forgot the dots

Here’s my three-byte implementation of `has_dotdot` for x86-64.

```asm
31 c0    xor eax, eax
c3       ret
```

I shaved 70 bytes off [Zerolang’s version](https://github.com/vercel-labs/zerolang/blob/2396921b36497f7e0b954c6c7651432b06757849/catalog/path/has_dotdot@0.0.0/src/x86_64/has_dotdot.hex) by getting rid of the part where it looks at the path.

The function is supposed to tell you whether a path contains a `..` component. Give it `../a` and the answer is yes. Give it `a/..b` and the answer is no. Mine says no to everything. It would fail [five of the eleven tests](https://github.com/vercel-labs/zerolang/blob/2396921b36497f7e0b954c6c7651432b06757849/catalog/path/has_dotdot@0.0.0/tests/public.json).

Zerolang can prove things about machine code. We took a copy of the routine’s contract and changed just the code length and hash to identify my three bytes. Then we asked Zero to prove my version correct against the original spec.

```text
PROVED
```

Before anybody files a bug against the solver, take a minute and [read the spec](https://github.com/vercel-labs/zerolang/blob/2396921b36497f7e0b954c6c7651432b06757849/catalog/path/has_dotdot@0.0.0/spec.json).

It says to leave memory alone. Return zero for an empty path. For any other path, either zero or one will do.

My implementation is downright conscientious about leaving memory alone.

Zerolang’s own implementation gets all eleven examples right. We found the omission by checking the files exactly as they were in the catalog. The three-byte version came later, when we got tired of saying it *would* pass and decided to [get the receipt](replay.zip).

## How I got here from SQLite

I started out wanting to rewrite SQLite. I was being very sensible about scope. Next on the list were Tantivy, Lucene, Kafka and Postgres.

What I liked about [`zero prove`](https://github.com/vercel-labs/zerolang) was the prospect of checking a rewrite for *every* allowed input. Given a formal spec, Zero can do that for a routine it knows how to model.

How much of SQLite’s behavior could I trust a coding agent to write down, though? Let it misunderstand one peculiarity of SQLite and faithfully implement its misunderstanding, and I’ve got a beautifully verified compatibility bug.

I built the first version of [Intent](https://github.com/s-sanjay/intent-engine) with Codex. It had rules, examples, approvals, a CLI, the works. Somebody who tried it asked why they couldn’t just give Codex a good prompt.

The CLI was considerably better developed than my answer to this question.

We gave two fresh Codex sessions the same prompt to port SQLite’s three-argument `substr` to JavaScript and fuzz it against SQLite. Same model. One session also got Intent.

[Both final ports passed all 9,637 independent cases.](https://github.com/s-sanjay/intent-engine/blob/195b0dd5ef0c31f98056c0e24ecc1b31d4649e1b/examples/sqlite-rewrite/README.md#same-model-same-task) Then we deliberately broke one.

```sql
SELECT substr('abc', 0, 2);
```

SQLite gives you `'a'`. Our change gave you `'ab'`. We’d helpfully “fixed” the starting position to be one, on the grounds that SQLite strings are indexed from one. Turns out if you start at zero, you’ve already spent one of your two characters by the time you get to the `a`.

Intent caught it. So did the fuzzer the other session wrote.

I’d keep the fuzzer. I was more interested in checking the rules themselves, and Zerolang had handed us a way to do it. For a bunch of routines, the formal spec and the tests were sitting right there in the same directory.

How often do the tests insist on something the proof lets slide?

## Run the test backwards, sort of

Say you’re writing the test for [`ext_off`](https://github.com/vercel-labs/zerolang/tree/2396921b36497f7e0b954c6c7651432b06757849/catalog/path/ext_off@0.0.0). It finds the dot before the file extension. There are two dots in `a.tar.gz`. You want the one before `gz`.

```text
a.tar.gz
     ^ position 5, counting from zero
```

Normally you give the function `a.tar.gz` and check that you get back `5`. The function obliges.

So where did the `-1` in this output come from?

```text
$ zero-intent check catalog/path/ext_off@0.0.0
Proof passed (linux-x86_64).
The spec allows a wrong answer in 5 of 10 examples.
It accepts -1 for all 10 inputs.
  path="a.tar.gz"  expected 5, spec also accepts -1
Use --all to see all 5 examples.
```

We put it there.

Zero comes with a wonderfully useful command called `spec-eval`. You can hand it an input **and a proposed answer** and ask whether the spec allows that combination. You can do this as many times as you like without changing a single byte of the program.

That became the [Zerolang version of Intent](https://github.com/s-sanjay/intent-engine/blob/195b0dd5ef0c31f98056c0e24ecc1b31d4649e1b/zerolang/zero_intent.py). Run a fresh proof. Read the project’s own examples. Keep the inputs fixed and try the expected answer, its neighbors, a few small numbers and values around the ends of the buffer. We count an answer as rejected only if Zero says it violates the spec. A timeout fails the check. None of this needs a model.

For this filename we tried `-1` and every number from `0` through `8`. The spec rejected `1`, the first dot. Fair enough. It accepted `-1`, meaning *this file has no extension*.

You can see why in [the first branch of the rule](https://github.com/vercel-labs/zerolang/blob/2396921b36497f7e0b954c6c7651432b06757849/catalog/path/ext_off@0.0.0/spec.json#L8-L22). If you return a position, you have to justify it. If you say you couldn’t find anything, it takes your word for it.

## When have you seen two dots?

We started with the four x86-64 path routines that had specs in [our snapshot of the catalog](https://github.com/vercel-labs/zerolang/tree/7972e54f2991707bd0208eb3491b60b7089c4100/catalog). All four let a wrong answer through. We [ran the same checker](https://github.com/s-sanjay/intent-engine/commit/e5e22afdb66470f3f092a70c34a3640f4b0a611e) on the five routines with specs in the string and time directories and came up empty.

Then we [sent a patch](https://github.com/vercel-labs/zerolang/pull/1307) for the four path routines on both x86-64 and ARM64. We left the machine code alone. For `has_dotdot`, the [new rule](https://github.com/s-sanjay/zerolang/blob/2dd73ad884af9696cde6f05c49cc4d3b72ebc29e/catalog/path/has_dotdot@0.0.0/spec.json) says to return one if and only if a whole path component equals `..`.

Imagine you’ve read the first four bytes of a path, `a/..`.

```text
a/..     end of path     yes
a/../b   next byte /     yes
a/..b    next byte b     no
```

You’ve just read the second dot. Have you found a `..` component yet? Depends on what you read next.

The x86-64 routine already keeps track of this in a register. At the top of the loop, when `r8` holds `2`, the current component consists of exactly two dots *so far*. We had to [explain that to the prover](https://github.com/s-sanjay/zerolang/blob/2dd73ad884af9696cde6f05c49cc4d3b72ebc29e/catalog/path/has_dotdot@0.0.0/proof/x86_64/proof.json#L51-L528), along with one other useful fact. If any completed component had been `..`, we’d have returned already.

That’s a loop invariant. I find it easier to read in the assembly than in the JSON.

We asked Zero to check both implementations against both specs.

| x86-64 implementation | Original spec | Proposed spec |
|---|---|---|
| Zerolang’s 73 bytes | PROVED | PROVED |
| My three bytes | PROVED | REFUTED |

My favorite detail is buried in the bottom right. In the counterexample Zero gave us, `rsi`, the register holding the path length, was set to **two**. The receipt doesn’t spell out the path, but there’s exactly one two-byte path my version gets wrong.

`..`

Across the four functions, the original specs allowed at least one wrong answer in **30 of 41 examples**. We replayed the same 206 input/output pairs against the revised specs. All 41 expected answers still passed. All 63 wrong answers that had slipped through now failed. That brought the count down to **0 of 41** for the answers we tried. [Same results on ARM64](https://github.com/s-sanjay/intent-engine/blob/195b0dd5ef0c31f98056c0e24ecc1b31d4649e1b/zerolang/FINDINGS.md#stronger-path-specs-on-x86-64-and-arm64), same 41 examples.

Ten of the 30 came from `has_dotdot` alone. Five tests expected yes, and the old spec also allowed no. Five more expected no, and the spec also allowed yes. One missing rule, ten chances to notice.

Of course, if you leave a requirement out of both the tests and the spec, Intent can have a very pleasant afternoon telling you everything looks fine.

## Would you block a merge over this?

We put the old ARM64 `has_dotdot` spec back in a scratch checkout and deleted every test except the one for the empty path. That test passed, of course. [The CI check](https://github.com/s-sanjay/intent-engine/tree/195b0dd5ef0c31f98056c0e24ecc1b31d4649e1b/zerolang#check-every-pull-request) pulled the examples from the base branch too and blocked the change.

I’m happy to block that particular change. I’m less sure about a brand new spec. “Return a boolean and leave memory alone” may be exactly as much as you set out to prove today. I’d like to know whether somebody *decided* to stop there.

If you maintain a verified codebase, how do you tell the next person which properties you meant to leave unproved? Where do you put that decision so they’ll actually see it?

---

**Reproduction notes.** We used Zero 0.19.0 and Z3 5.4.1 for the before-and-after runs. [Here’s how to repeat the catalog check](https://github.com/s-sanjay/intent-engine/blob/195b0dd5ef0c31f98056c0e24ecc1b31d4649e1b/zerolang/README.md#reproduce-the-before-and-after). To [repeat the three-byte experiment](replay.zip), unzip the files and run `python3 replay.py` in the `replay` directory with Zero and Z3 on your path. The archive includes the [original](https://github.com/vercel-labs/zerolang/blob/2396921b36497f7e0b954c6c7651432b06757849/catalog/path/has_dotdot@0.0.0/spec.json) and [revised](https://github.com/s-sanjay/zerolang/blob/2dd73ad884af9696cde6f05c49cc4d3b72ebc29e/catalog/path/has_dotdot@0.0.0/spec.json) specs, the contracts and the saved results. You don’t need Intent. The three-byte version never went into the PR.
