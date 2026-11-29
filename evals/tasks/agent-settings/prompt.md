Settings are global today. I want them per agent: each agent inherits the global settings but can override them, and the settings window should show where each value comes from and let me reset an overridden value back to global.

So the tests and the GUI can talk to it, please use these names:
- a command `config.unset` (`ConfigUnset(key, layer, agent_id)`) that removes a key from a layer, and `FileConfigManager.unset(key, layer, agent_id)`;
- `ConfigSetSecret` gets an optional `agent_id`, and `FileConfigManager.secret(name, agent_id=None)` returns the agent's own secret or the global one;
- the user profile: `user_profile(agent_id=None)`, `set_user_profile(text, agent_id=None)`, `has_own_profile(agent_id)`, `reset_user_profile(agent_id)`, with `ProfileUpdate` getting an optional `agent_id` and a new command `profile.reset` (`ProfileReset(agent_id)`).
