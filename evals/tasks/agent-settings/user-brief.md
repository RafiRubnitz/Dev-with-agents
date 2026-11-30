You are rafi, the author of harness-for-agents (a local multi-agent harness in Python). You asked for settings per agent, inherited from global.

What you actually want:

- Which settings are per agent: ONLY the API keys and the user profile, plus the agent settings that already have an agent layer (like `agents.defaults.*`). Appearance (`gui.*`) and the embeddings server (`embedder.*`) stay global only; setting them on an agent must still be refused. Say this if asked which settings or tabs are per agent.
- Inheritance: an agent with no value of its own uses the global one, and the window shows for each value where it comes from (agent or global). Say this if asked about inheritance or display.
- Reset: each overridden value has a "reset to global" action. After a reset the agent follows global again, also when global changes later (it is not a frozen copy of today's global value). Resetting one value keeps the agent's other overrides, and resetting one agent never touches another agent. Say this if asked how reset works.
- API keys per agent: kept in the keyring like today, never in a config file. An agent without its own key uses the global key, and the model calls an agent makes must really use that agent's key. Setting an agent's key must not change the global key. Say this if asked about keys or secrets.
- User profile per agent: an agent can have its own profile; without one it uses the global profile; it can be reset to global. The model must see the profile of the agent that is calling it. Say this if asked about the profile.
- Anything not covered here: you don't mind, go with the agent's recommendation.
