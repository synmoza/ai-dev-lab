---
description: Ask the read-only contract-reviewer subagent to look for loopholes in a task contract before the human owner approves it.
argument-hint: TB-LAB-NNN | <path to a draft contract>
disable-model-invocation: true
---

Delegate to the `contract-reviewer` subagent. Pass it `$ARGUMENTS`: a task ID
means `tasks/$ARGUMENTS.md`; anything else is a path to a draft contract.
Do not review the contract yourself and do not edit anything. Relay the
reviewer's structured result verbatim, then add one line on what the human
owner should decide next. The verdict is advice; approving the task is the
human owner's decision.
