"""Allow ``python -m flywheel_loop`` to invoke the CLI."""
from flywheel_loop.cli import main

if __name__ == "__main__":
    raise SystemExit(main())
