"""Compatibility command. Implementation lives in scripts/download_models.py."""
if __name__ == "__main__":
    import runpy
    runpy.run_module("scripts.download_models", run_name="__main__")
