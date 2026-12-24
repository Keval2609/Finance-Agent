"""Keep local credentials out of offline tests."""

import os

os.environ["PYTHON_DOTENV_DISABLED"] = "1"
