"""Compatibility command. Implementation lives in scripts/reprocess.py."""
if __name__ == "__main__":
    import runpy
    runpy.run_module("scripts.reprocess", run_name="__main__")
