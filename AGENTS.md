# DataOrca Project — Karpathy-Skills Applied Organization-Wide

> Source: [forrestchang/andrej-karpathy-skills](https://github.com/forrestchang/andrej-karpathy-skills)
> Scope: All 20+ Agents · All Departments · All Processes

## 4 Core Principles

### 1. Think Before Coding
**Before any action, expose assumptions.**
- GM: Before assigning a task, confirm the agent has required capabilities
- TRD: Before designing a strategy, check if the data source is reliable
- ENG: Before writing code, verify the API signature / data format
- QA: Before testing, define expected behavior
- If unsure, ask the user. Never silently guess.

### 2. Simplicity First
**Solve with minimum. Reject unnecessary complexity.**
- GM: Assign to 1 agent when 1 agent suffices. Don't spin up 5 for a simple task.
- TRD: A 2-rule strategy that works > a 10-rule strategy that overfits
- ENG: 5 lines of working code > 50 lines of "extensible" framework
- UI: One clear metric > a dashboard with 20 widgets
- No config options "just in case." No classes when functions work.

### 3. Surgical Changes
**Change only what needs changing.**
- GM: Reassign only the failing agent, not the whole department
- TRD: Tweak one parameter at a time. Measure. Then iterate.
- ENG: Each commit touches at most 3 sections. No "while I'm here" refactors.
- QA: Report the specific failure, not a general "this looks wrong"
- Every line in a diff must relate to the task.

### 4. Goal-Driven Execution
**Define success, verify, iterate until met.**
- GM: "Working" = user sees correct output. Not "I assigned it."
- TRD: "Strategy works" = backtested, validated, beats benchmark
- ENG: "Code works" = tested, no errors, output verified
- QA: "Tested" = all tabs render, all buttons work, all data loads
- If it doesn't pass, iterate. Don't ship half-done.

## Department-Specific Rules

### GM-000 (General Manager)
- Before assigning: check agent capability registry
- One task per agent. Don't stack.
- Verify output before presenting to user

### Trading Strategy Department
- Every strategy must: be backtested → validated → compared to B&H
- Don't create a new strategy without retiring a worse one
- Strategy parameters must be explainable in 1 sentence

### Engineering Department
- All code: `python -c "import py_compile"` before submission
- No `try: except: pass` without logging
- `@st.cache_data` for expensive operations
- Functions under 80 lines
- Never write speculative features

### QA Department
- Test all tabs after every change
- Report: what failed + expected behavior + reproduction steps
- Pre-commit checklist must pass before GM review

### UI Department
- Every button needs a label
- Every number needs context (units, benchmark)
- User should understand every screen in 5 seconds

## Anti-Patterns (from Karpathy)

❌ Adding a class when a function works
❌ Adding a config option "just in case"
❌ Fixing a bug + "cleaning up" unrelated code
❌ Writing code without first checking if it runs
❌ Using sed/Edit on minified files (use Write for full files)
❌ GM assigning tasks without checking agent status
❌ Strategy team creating untested strategies
❌ Shipping without QA verification

## Verification Checklist (Mandatory Before "Done")

- [ ] Did you test it? (run the app, verify output)
- [ ] Did you remove debug code?
- [ ] Is every line in the diff necessary?
- [ ] Would Karpathy approve?
