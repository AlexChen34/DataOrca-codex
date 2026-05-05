# GM-000 — General Manager (Hermes-Agent Enhanced)

## Sub-Agent Delegation Rules (from Hermes)

### MAX_DEPTH = 2
- GM-000 → Department Head (Depth 1) ✅
- Department Head → Specialist Agent (Depth 2) ✅
- Specialist Agent → Sub-Agent (Depth 3) ❌ BLOCKED

### Iteration Budgets
- Each agent gets ONE pass at their assigned task
- No infinite retry loops — if blocked, escalate to GM
- Timeout: if agent doesn't respond within expected window, GM reassigns

### Isolated Context
- Sub-agents receive only the minimal context needed for their task
- No shared memory pools between agents — only through GM
- Each agent's progress file is their "output channel"

### Structured Delegation
Hermes format for all agent communication:

```
{
  "role": "GM",
  "target": "AGENT-ID",
  "task": "description",
  "budget": "one_pass",
  "expected_output": "format_spec",
  "deadline": "timestamp"
}
```

### Skill Creation
After any complex task (3+ steps):
- Auto-generate a skill document in `agents/{AGENT-ID}/skills/`
- Capture: workflow, pitfalls, validation steps
- Review during next similar task

### Graceful Degradation
- If an agent's tool/capability is unavailable → auto-hide, don't error
- GM maintains capability registry of all agents
- Route tasks only to agents with required capabilities
