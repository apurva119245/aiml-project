"""Keep test temp files inside the project (data/tmp), never in the system temp."""
from src.utils import use_project_temp

use_project_temp()
