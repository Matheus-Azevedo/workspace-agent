"""`python -m workspace_agent.guia`: sobe o guia. Com `--garantir`, só confere e sobe se faltar."""

from __future__ import annotations

from workspace_agent.machine.guide import main

if __name__ == "__main__":
    raise SystemExit(main())
