"""Compatibility command. Implementation lives in scripts/setup_n8n.py."""
if __name__ == "__main__":
    import runpy
    runpy.run_module("scripts.setup_n8n", run_name="__main__")
else:
    import sys
    from scripts import setup_n8n as implementation
    sys.modules[__name__] = implementation
