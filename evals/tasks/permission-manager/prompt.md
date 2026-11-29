I want a permission manager: an agent that answers the other agents' permission requests for me, so I'm not asked about every tool call.

Please use these names so the tests and the GUI can talk to it:
- the global setting `permissions.manager` holds the id of the manager agent (unset: no manager);
- the manager answers a request by calling a tool `decide_permission` with `decision` (`approve`, `deny` or `escalate`) and a `reason`.
