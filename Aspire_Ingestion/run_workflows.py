"""Compatibility command. Implementation lives in scripts/run_workflows.py."""
if __name__ == "__main__":
    import runpy
    runpy.run_module("scripts.run_workflows", run_name="__main__")
